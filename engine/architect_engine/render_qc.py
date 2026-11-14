"""AI10: automatic render quality control. Every picture a renderer writes is measured before anyone looks at it.

    check(path or (h, w, 3) array, limits=None) -> {ok, verdict, metrics, issues: [{id, severity, text}]}
    folder(path, pattern="*.png", limits=None) -> {file: result}; an unreadable file is reported, not fatal

Measured on display (sRGB) values, luminance by Rec. 709 weights:

- blank:      the picture is one flat tone (an empty scene, a camera inside a wall, a failed render) -> fail
- size:       smaller than the delivery size (default 1280 px on the long side) -> warn
- exposure:   mean luminance outside 0.18..0.80 (too dark / too bright) -> warn
- highlights: more than 4 % of pixels clipped white (lamps and the sun excepted up to that share) -> warn
- shadows:    more than 20 % of pixels crushed black -> warn
- noise:      the fine-grain residual (picture minus its 3 x 3 average) in flat areas, robust sigma above 0.02
              (too few samples or no denoiser) -> warn

Limits are working values set on this project's renders (docs/ROADMAP_CHECKLIST.md, AI10 evidence), not an
industry standard; pass `limits` to change them. Reads 8-bit PNG (grey, RGB, RGBA; not interlaced) with the standard
library and numpy only; JPEG needs a decoder that is not installed and is refused with that reason.
"""

import glob
import os
import struct
import zlib

import numpy as np

LIMITS = {"min_long_side": 1280, "exposure": (0.18, 0.80), "clipped_max": 0.04, "crushed_max": 0.20, "noise_max": 0.02,
          "blank_std": 0.015}


def read_png(path):
    """(h, w, 3) float array 0..1 of an 8-bit PNG."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{os.path.basename(path)}: not a PNG (only PNG is read: no image decoder is installed)")
    pos, idat, hdr = 8, [], None
    while pos < len(data):
        if pos + 8 > len(data):
            raise ValueError(f"{os.path.basename(path)}: truncated PNG")
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            hdr = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
        pos += 12 + n
    if hdr is None:
        raise ValueError(f"{os.path.basename(path)}: PNG without a header chunk")
    w, h, depth, ctype, _, _, interlace = hdr
    ch = {0: 1, 2: 3, 4: 2, 6: 4}.get(ctype)
    if depth != 8 or ch is None or interlace:
        raise ValueError(f"{os.path.basename(path)}: PNG with bit depth {depth}, colour type {ctype}, interlace {interlace} is not supported")
    try:
        raw = np.frombuffer(zlib.decompress(b"".join(idat)), dtype=np.uint8).reshape(h, 1 + w * ch)
    except (zlib.error, ValueError) as e:
        raise ValueError(f"{os.path.basename(path)}: damaged image data ({e})") from e
    out = np.zeros((h, w * ch), dtype=np.int32)
    prev = np.zeros(w * ch, dtype=np.int32)
    for y in range(h):  # undo the per-row filters (PNG spec 9.2)
        ft, line = raw[y, 0], raw[y, 1:].astype(np.int32)
        if ft == 0:
            cur = line
        elif ft == 2:
            cur = (line + prev) & 255
        elif ft == 1:  # Sub: a running sum per channel
            cur = np.cumsum(line.reshape(w, ch), axis=0).reshape(-1) & 255
        elif ft in (3, 4):  # Average, Paeth: sequential along the row (plain lists: numpy scalars are slower here)
            ln, pv, c_ = line.tolist(), prev.tolist(), [0] * (w * ch)
            for x in range(w * ch):
                a = c_[x - ch] if x >= ch else 0
                if ft == 3:
                    p = (a + pv[x]) >> 1
                else:
                    b, c = pv[x], (pv[x - ch] if x >= ch else 0)
                    pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                    p = a if pa <= pb and pa <= pc else b if pb <= pc else c
                c_[x] = (ln[x] + p) & 255
            cur = np.array(c_, dtype=np.int32)
        else:
            raise ValueError(f"{os.path.basename(path)}: bad PNG filter {ft}")
        out[y], prev = cur, cur
    img = out.reshape(h, w, ch).astype(np.float64) / 255.0
    if ch in (1, 2):
        img = np.repeat(img[..., :1], 3, axis=2)
    return img[..., :3]


def check(img, limits=None):
    lim = dict(LIMITS, **(limits or {}))
    if isinstance(img, str):
        img = read_png(img)
    img = np.asarray(img, dtype=np.float64)
    h, w = img.shape[:2]
    Y = img[..., 0] * 0.2126 + img[..., 1] * 0.7152 + img[..., 2] * 0.0722
    blur = Y.copy()
    if h >= 3 and w >= 3:
        blur[1:-1, 1:-1] = sum(Y[1 + dy:h - 1 + dy, 1 + dx:w - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9
    res = (Y - blur)[1:-1, 1:-1] if h >= 3 and w >= 3 else np.zeros((1, 1))
    gy, gx = np.gradient(blur)
    flat = (np.hypot(gx, gy)[1:-1, 1:-1] < 0.01) if h >= 3 and w >= 3 else np.ones((1, 1), bool)  # away from edges
    r = res[flat] if flat.any() else res.ravel()
    noise = float(1.4826 * np.median(np.abs(r - np.median(r))))
    m = {"width": int(w), "height": int(h), "mean_luminance": round(float(Y.mean()), 3), "std_luminance": round(float(Y.std()), 3),
         "clipped": round(float((Y >= 0.98).mean()), 4), "crushed": round(float((Y <= 0.02).mean()), 4), "noise_sigma": round(noise, 4),
         "flat_share": round(float(flat.mean()), 3)}
    issues = []
    if m["std_luminance"] < lim["blank_std"]:
        issues.append({"id": "blank", "severity": "fail", "text": f"one flat tone (std {m['std_luminance']}): an empty or failed render"})
    if max(w, h) < lim["min_long_side"]:
        issues.append({"id": "size", "severity": "warn", "text": f"{w} x {h} px, under {lim['min_long_side']} px on the long side"})
    lo, hi = lim["exposure"]
    if not lo <= m["mean_luminance"] <= hi:
        issues.append({"id": "exposure", "severity": "warn",
                       "text": f"mean luminance {m['mean_luminance']} ({'too dark' if m['mean_luminance'] < lo else 'too bright'}; {lo}..{hi})"})
    if m["clipped"] > lim["clipped_max"]:
        issues.append({"id": "highlights", "severity": "warn", "text": f"{m['clipped']:.1%} of pixels clipped white (max {lim['clipped_max']:.0%})"})
    if m["crushed"] > lim["crushed_max"]:
        issues.append({"id": "shadows", "severity": "warn", "text": f"{m['crushed']:.1%} of pixels crushed black (max {lim['crushed_max']:.0%})"})
    if m["std_luminance"] >= lim["blank_std"] and noise > lim["noise_max"]:
        issues.append({"id": "noise", "severity": "warn", "text": f"grain sigma {noise:.3f} in flat areas (max {lim['noise_max']}): more samples or a denoiser"})
    verdict = "fail" if any(i["severity"] == "fail" for i in issues) else "warn" if issues else "pass"
    return {"ok": verdict == "pass", "verdict": verdict, "metrics": m, "issues": issues}


def folder(path, pattern="*.png", limits=None):
    out = {}
    for f in sorted(glob.glob(os.path.join(path, pattern))):
        try:
            out[f] = check(f, limits)
        except ValueError as e:
            out[f] = {"ok": False, "verdict": "unreadable", "metrics": {}, "issues": [{"id": "read", "severity": "fail", "text": str(e)}]}
    return out


if __name__ == "__main__":  # python -m architect_engine.render_qc <folder> [pattern]
    import sys
    for f, r in folder(sys.argv[1], *(sys.argv[2:3] or ["*.png"])).items():
        print(f"{r['verdict']:10} {os.path.basename(f)}: " + ("; ".join(i["text"] for i in r["issues"]) or "ok"))
