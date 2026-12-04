"""Still to video: one picture becomes a short camera move (2.5D depth parallax), on this computer.
The picture is split by depth (SketchUp's true depth pass for the current view, else Depth Anything V2 estimated from the
image) and re-projected for every frame of a small camera move, so near things move more than far ones. It is a camera move
only: nothing in the scene moves by itself (no wind, water or people; that needs a video diffusion model, not installed).
Optional end picture: the move cross-fades into it (both pictures move with the same camera); with a day render and a night render
of the same view this is a day-to-night shot (AI Studio chains the two renders and this tool).
Optional --effects rain,snow,fog: procedural weather drawn over the moving picture, using its depth (near drops are bigger and
faster, fog thickens with distance and drifts). Real motion in the scene, but drawn, not generated: no wind in the trees, no people.

usage: still_video.py --in pic.png --out-dir DIR [--depth depth.png] [--end pic2.png] [--end-depth d2.png]
         [--move push_in|pull_out|pan_left|pan_right|rise|fall|orbit_left|orbit_right] [--seconds 5] [--fps 24]
         [--amount 1.0] [--long 1920] [--effects rain,snow,fog] [--intensity 1.0] [--seed 1] [--status status.json] [--job job.json] [--force]
Prints one JSON object (last stdout line). Exit 0 ok, 1 error, 2 GPU busy (only when depth must be estimated)."""
import argparse, json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _common import emit, HF, take_gpu_lock, release_gpu_lock, write_status, load_job

# camera travel at amount 1.0: (x, y) shift in image widths at the nearest depth, z = dolly (+ toward the scene), yaw (orbit)
MOVES = {"push_in": (0, 0, 0.10, 0), "pull_out": (0, 0, -0.10, 0), "pan_left": (-0.035, 0, 0, 0), "pan_right": (0.035, 0, 0, 0),
         "rise": (0, -0.03, 0, 0), "fall": (0, 0.03, 0, 0), "orbit_left": (-0.04, 0, 0.02, 1), "orbit_right": (0.04, 0, 0.02, -1)}
EFFECTS = ("rain", "snow", "fog")
OVERSCAN = 1.06  # the least crop; clip_zoom raises it until no frame samples outside the picture


def ease(t):
    return t * t * (3 - 2 * t)  # smoothstep: starts and stops gently


def load_depth(path, size):
    import numpy as np
    from PIL import Image
    d = np.asarray(Image.open(path).convert("L").resize(size, Image.BILINEAR), dtype=np.float32) / 255.0
    return d  # near = bright, as SketchUp's fog pass and Depth Anything


def estimate_depth(img):
    import numpy as np, torch
    from transformers import AutoImageProcessor, AutoModelForDepthEstimation
    p = os.path.join(HF, "Depth-Anything-V2-Small-hf")
    proc, model = AutoImageProcessor.from_pretrained(p), AutoModelForDepthEstimation.from_pretrained(p).to("cuda").eval()
    with torch.inference_mode():
        d = model(**proc(images=img, return_tensors="pt").to("cuda")).predicted_depth
        d = torch.nn.functional.interpolate(d[None] if d.ndim == 3 else d, size=img.size[::-1], mode="bicubic", align_corners=False)[0, 0]
    d = d.float().cpu().numpy()
    del model
    torch.cuda.empty_cache()
    return (d - d.min()) / max(float(d.max() - d.min()), 1e-6)


def prepare(rgb_img, depth):
    """float RGB and a smoothed nearness map in 0..1 (edges softened so the warp stretches instead of tearing)."""
    import cv2, numpy as np
    d = cv2.GaussianBlur(depth.astype(np.float32), (0, 0), max(1.0, rgb_img.size[0] / 400))
    d = (d - d.min()) / max(float(d.max() - d.min()), 1e-6)
    return np.asarray(rgb_img, dtype=np.float32), d


def offsets(near, t, move, amount):
    """where each output pixel samples the picture, relative to the centre, before the clip's crop (zoom)."""
    import numpy as np
    H, W = near.shape
    mx, my, mz, yaw = (v * amount for v in move)
    e = ease(t)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = (W - 1) / 2, (H - 1) / 2
    par = 0.25 + 0.75 * near  # far things still move a little (camera translation never freezes the background entirely)
    scale = 1.0 + mz * e * par  # dolly in: near things grow faster than far ones
    u = (xs - cx) / scale - mx * e * W * par
    v = (ys - cy) / scale - my * e * H * par
    if yaw:  # orbit: far things slide against the move, near things with it
        u = u + yaw * e * W * 0.02 * (1 - near)
    return u, v, cx, cy


def clip_zoom(nears, move, amount):
    """one crop for the whole clip (no breathing): the least that keeps every frame's samples inside the picture."""
    import numpy as np
    z = OVERSCAN
    for near in nears:
        for t in (0.25, 0.5, 0.75, 1.0):
            u, v, cx, cy = offsets(near, t, move, amount)
            z = max(z, float(np.abs(u).max()) / cx * 1.002, float(np.abs(v).max()) / cy * 1.002)
    return z


def warp(rgb, near, t, move, amount, zoom=OVERSCAN):
    """backward warp of one frame: pixel shift grows with nearness (parallax); dolly scales about the centre by nearness."""
    import cv2, numpy as np
    u, v, cx, cy = offsets(near, t, move, amount)
    return cv2.remap(rgb, (u / zoom + cx).astype(np.float32), (v / zoom + cy).astype(np.float32), cv2.INTER_CUBIC,
                     borderMode=cv2.BORDER_REFLECT_101)


class Weather:
    """procedural, depth-aware weather over the frames: rain streaks, snow flakes, drifting fog. Deterministic for a seed."""

    def __init__(self, kinds, W, H, fps, intensity=1.0, seed=1):
        import numpy as np
        self.kinds, self.W, self.H, self.fps, self.k = kinds, W, H, fps, max(0.2, min(2.0, intensity))
        r = np.random.default_rng(seed)
        n = int(W * H / 2600 * self.k)
        self.rain = dict(x=r.uniform(0, W, n), y=r.uniform(0, H, n), z=r.uniform(0.15, 1, n) ** 2) if "rain" in kinds else None
        m = int(W * H / 5200 * self.k)
        self.snow = dict(x=r.uniform(0, W, m), y=r.uniform(0, H, m), z=r.uniform(0.15, 1, m) ** 2, ph=r.uniform(0, 6.3, m)) if "snow" in kinds else None
        if "fog" in kinds:  # two octaves of smooth noise, tiled sideways so it can drift without a seam
            import cv2
            base = r.uniform(0, 1, (max(4, H // 48), max(8, W // 48))).astype(np.float32)
            a = cv2.resize(base, (W * 2, H), interpolation=cv2.INTER_CUBIC)
            b = cv2.resize(r.uniform(0, 1, (max(4, H // 16), max(8, W // 16))).astype(np.float32), (W * 2, H), interpolation=cv2.INTER_CUBIC)
            self.fog = np.clip(0.65 * a + 0.35 * b, 0, 1)
        else:
            self.fog = None

    def apply(self, fr, near, i):
        """fr float RGB 0..255 (H x W x 3), near 0..1 (warped like the frame), i = frame index. Returns the new frame."""
        import cv2, numpy as np
        t = i / self.fps
        H, W = near.shape
        if self.fog is not None:
            sh = int(t * W * 0.03) % W  # slow drift
            noise = self.fog[:, sh:sh + W]
            dens = np.clip((1 - near) ** 1.5 * (0.55 + 0.45 * noise) * 0.75 * self.k, 0, 0.85)[..., None]
            fr = fr * (1 - dens) + np.array([214, 220, 226], np.float32) * dens
        if self.rain is not None:
            R = self.rain
            fr = fr * (1 - 0.08 * self.k)  # wet, overcast
            layer = np.zeros((H, W), np.float32)
            speed = 900 + 1700 * R["z"]  # px per second, near drops fall faster
            y = (R["y"] + speed * t) % (H + 60) - 30
            x = (R["x"] - 0.18 * speed * t) % W  # a little wind slant
            ln = (6 + 34 * R["z"]).astype(int)
            for xi, yi, li, zi in zip(x.astype(int), y.astype(int), ln, R["z"]):
                cv2.line(layer, (xi, yi), (int(xi - 0.18 * li), yi + li), 0.25 + 0.55 * float(zi), 1, cv2.LINE_AA)
            fr = fr + layer[..., None] * 150
        if self.snow is not None:
            S = self.snow
            layer = np.zeros((H, W), np.float32)
            y = (S["y"] + (40 + 120 * S["z"]) * t) % (H + 20) - 10
            x = (S["x"] + 18 * np.sin(S["ph"] + t * 1.3) * (0.4 + S["z"])) % W
            for xi, yi, zi in zip(x.astype(int), y.astype(int), S["z"]):
                cv2.circle(layer, (xi, yi), max(1, int(1 + 3.5 * zi)), 0.55 + 0.45 * float(zi), -1, cv2.LINE_AA)
            layer = cv2.GaussianBlur(layer, (0, 0), 0.8)
            fr = fr * (1 - layer[..., None] * 0.9) + layer[..., None] * 0.9 * 250
        return fr


AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac")


def add_audio(video, audio, seconds, volume=1.0):
    """The sound laid under the video in place: cut (or padded with silence) to the clip, 0.5 s fade in, 1 s fade out, AAC.
    Returns the sound's file name. Needs ffmpeg."""
    if not os.path.isfile(audio) or not audio.lower().endswith(AUDIO_EXT):
        raise ValueError("--audio must be a sound file: " + ", ".join(AUDIO_EXT))
    ff = shutil.which("ffmpeg")
    if not ff:
        raise RuntimeError("adding sound needs ffmpeg on PATH")
    vol = min(2.0, max(0.0, float(volume)))
    tmp = video[:-4] + "_sound.mp4"
    fade = f"volume={vol},apad,afade=t=in:d=0.5,afade=t=out:st={max(0.0, seconds - 1):.2f}:d=1"
    r = subprocess.run([ff, "-y", "-loglevel", "error", "-i", video, "-protocol_whitelist", "file", "-i", audio,  # local file only
                        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-af", fade, "-t", f"{seconds:.3f}", "-movflags", "+faststart", tmp],
                       capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0 or not os.path.isfile(tmp):
        if os.path.isfile(tmp):
            os.remove(tmp)  # a half-written file is never left beside the video
        raise RuntimeError("ffmpeg could not add the sound: " + (r.stderr or "")[-300:])
    os.replace(tmp, video)
    return os.path.basename(audio)


def writer(path, W, H, fps):
    ff = shutil.which("ffmpeg")
    if ff:
        p = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                              "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium",
                              "-movflags", "+faststart", path], stdin=subprocess.PIPE,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return "ffmpeg-h264", (lambda fr: p.stdin.write(fr.tobytes())), (lambda: (p.stdin.close(), p.wait()))
    import cv2
    v = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    return "opencv-mp4v", (lambda fr: v.write(cv2.cvtColor(fr, cv2.COLOR_RGB2BGR))), v.release


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job"); ap.add_argument("--out-dir"); ap.add_argument("--status")
    ap.add_argument("--in", dest="inp"); ap.add_argument("--depth"); ap.add_argument("--end"); ap.add_argument("--end_depth", "--end-depth")
    ap.add_argument("--move", default="push_in", choices=list(MOVES))
    ap.add_argument("--seconds", type=float, default=5.0)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--amount", type=float, default=1.0)
    ap.add_argument("--long", type=int, default=1920)
    ap.add_argument("--effects", default="", help="comma list of rain, snow, fog")
    ap.add_argument("--intensity", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--audio", default="", help="a sound or music file laid under the clip: trimmed to it, faded in and out")
    ap.add_argument("--audio-volume", type=float, default=1.0)
    ap.add_argument("--name", default="video")
    ap.add_argument("--force", action="store_true")
    a = load_job(ap, sys.argv[1:], "still_video")
    st, t0, locked = a.status, time.time(), False
    try:
        if not a.inp or not os.path.isfile(a.inp):
            raise ValueError("--in: a picture is needed")
        if not a.out_dir:
            raise ValueError("--out-dir is needed")
        if not 1 <= float(a.seconds) <= 20:
            raise ValueError("seconds must be 1 to 20")
        if int(a.fps) not in (24, 25, 30):
            raise ValueError("fps must be 24, 25 or 30")
        a.amount = min(2.0, max(0.2, float(a.amount)))
        effects = [e.strip() for e in str(a.effects).split(",") if e.strip()]
        bad = [e for e in effects if e not in EFFECTS]
        if bad:
            raise ValueError("unknown effect(s) " + ", ".join(bad) + ": " + ", ".join(EFFECTS))
        if a.audio:  # checked before any frame is rendered, not after
            if not os.path.isfile(a.audio) or not a.audio.lower().endswith(AUDIO_EXT):
                raise ValueError("--audio must be a sound file: " + ", ".join(AUDIO_EXT))
            if not shutil.which("ffmpeg"):
                raise RuntimeError("adding sound needs ffmpeg on PATH")
        os.makedirs(a.out_dir, exist_ok=True)
        import numpy as np
        from PIL import Image
        src = Image.open(a.inp).convert("RGB")
        s = min(1.0, a.long / max(src.size))
        W, H = (round(src.size[0] * s / 2) * 2, round(src.size[1] * s / 2) * 2)  # even, for yuv420p
        src = src.resize((W, H), Image.LANCZOS)
        end = Image.open(a.end).convert("RGB").resize((W, H), Image.LANCZOS) if a.end and os.path.isfile(a.end) else None
        need = [(src, a.depth)] + ([(end, a.end_depth)] if end else [])
        depths, sources = [], []
        for im, dp in need:
            if dp and os.path.isfile(dp):
                depths.append(load_depth(dp, (W, H)))
                sources.append("sketchup")
            else:
                if not locked:
                    if not take_gpu_lock(a.force):
                        emit({"ok": False, "tool": "still_video", "error": "gpu_busy"}, 2)
                    locked = True
                write_status(st, stage="depth", progress=0.05, message="Estimating depth")
                depths.append(estimate_depth(im))
                sources.append("depth-anything-v2")
        if locked:
            release_gpu_lock()
            locked = False
        layers = [prepare(im, d) for im, d in zip([src] + ([end] if end else []), depths)]
        n = max(2, round(float(a.seconds) * int(a.fps)))
        stamp = time.strftime("%H%M%S")
        path = os.path.join(a.out_dir, f"{a.name}_{stamp}.mp4")
        enc, put, close = writer(path, W, H, int(a.fps))
        move = MOVES[a.move]
        zoom = clip_zoom([d for _, d in layers], move, a.amount)
        weather = Weather(effects, W, H, int(a.fps), a.intensity, a.seed) if effects else None
        poster = None
        for i in range(n):
            t = i / (n - 1)
            fr = warp(*layers[0], t, move, a.amount, zoom)
            if end is not None:  # cross-fade over the middle half, both pictures on the same camera move
                k = ease(min(1.0, max(0.0, (t - 0.25) / 0.5)))
                if k > 0:
                    fr = fr * (1 - k) + warp(*layers[1], t, move, a.amount, zoom) * k
            if weather is not None:
                fr = weather.apply(fr, warp(layers[0][1], layers[0][1], t, move, a.amount, zoom), i)  # the depth moved like the frame
            fr = np.clip(fr, 0, 255).astype(np.uint8)
            put(fr)
            if i == 0:
                poster = os.path.join(a.out_dir, f"{a.name}_{stamp}_poster.png")
                Image.fromarray(fr).save(poster)
            if i % 12 == 0:
                write_status(st, stage="frames", progress=0.1 + 0.85 * i / n, message=f"Frame {i + 1} of {n}")
        Image.fromarray(fr).save(os.path.join(a.out_dir, f"{a.name}_{stamp}_last.png"))
        close()
        if not os.path.isfile(path) or os.path.getsize(path) < 1000:
            raise RuntimeError("the video encoder wrote no file")
        audio = None
        if a.audio:
            write_status(st, stage="audio", progress=0.97, message="Adding the sound")
            audio = add_audio(path, a.audio, n / int(a.fps), a.audio_volume)
        out = {"ok": True, "tool": "still_video", "outputs": [{"path": path, "poster": poster, "size": [W, H]}], "frames": n,
               "fps": int(a.fps), "seconds": round(n / int(a.fps), 2), "move": a.move, "amount": a.amount, "crop_zoom": round(zoom, 3), "encoder": enc,
               "depth_source": sources, "end": a.end or None, "effects": effects, "audio": audio,
               "method": "2.5D depth parallax camera move" + (" + procedural weather (" + ", ".join(effects) + ")" if effects else ""),
               "seconds_total": round(time.time() - t0, 1)}
        with open(os.path.join(a.out_dir, f"{a.name}_{stamp}.json"), "w", encoding="utf8") as f:
            json.dump(out, f, indent=2)
        write_status(st, stage="done", progress=1.0, message="Done", result=out)
        emit(out)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        import traceback
        err = {"ok": False, "tool": "still_video", "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-1500:]}
        write_status(st, stage="failed", progress=1.0, message=err["error"], result=err)
        emit(err, 1)
    finally:
        if locked:
            release_gpu_lock()


if __name__ == "__main__":
    main()
