"""MoGe-2 (Microsoft, MIT) monocular metric geometry from one photo. usage:
  moge_run.py --in photo.jpg --out-dir DIR [--device auto|cuda|cpu] [--room-box] [--fov-x DEG]
  moge_run.py --selftest                         (no GPU / no weights)
Writes DIR/moge.npz (points HxWx3 m, depth, normal, mask, intrinsics), depth.png, normal.png; prints one JSON object
(last stdout line): fov_x_deg, fov_y_deg, intrinsics (normalised, K[0][0]=fx/W), npz path, optional room_box.
Camera frame = OpenCV (x right, y down, z forward), metres. room_box: floor plane, camera height, ceiling height, wall planes."""
import argparse, json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import emit, pick_device
import _photomatch as PM

MODEL_DIR = os.path.join(PM.WEIGHTS, "moge-2-vitl-normal")


def fov_from_intrinsics(K, w, h):
    """K normalised by image size. Returns (fov_x, fov_y) degrees."""
    return (math.degrees(2 * math.atan(0.5 / K[0][0])), math.degrees(2 * math.atan(0.5 / K[1][1])))


def _plane_ransac(P, mask, rng, n_iter=300, tol=0.03):
    import numpy as np
    idx = np.flatnonzero(mask)
    if len(idx) < 50:
        return None
    best = None
    for _ in range(n_iter):
        s = P[rng.choice(idx, 3, replace=False)]
        n = np.cross(s[1] - s[0], s[2] - s[0])
        nn = np.linalg.norm(n)
        if nn < 1e-9:
            continue
        n /= nn
        d = -n @ s[0]
        inl = mask & (np.abs(P @ n + d) < tol)
        if best is None or inl.sum() > best[2].sum():
            best = (n, d, inl)
    if best is None:
        return None
    n, d, inl = best
    for _ in range(2):  # least-squares refit
        Q = P[inl]
        c = Q.mean(0)
        n = np.linalg.svd(Q - c, full_matrices=False)[2][-1]
        d = -n @ c
        inl = mask & (np.abs(P @ n + d) < tol)
    return n, d, inl


def fit_room_box(points, mask, max_pts=60000, seed=0):
    """points HxWx3 metric (camera frame, y down); mask HxW bool. Floor = big plane with normal ~ camera y, below the eye;
    ceiling = parallel plane above; walls = big planes whose normal is ~ perpendicular to the floor normal."""
    import numpy as np
    rng = np.random.default_rng(seed)
    P = points.reshape(-1, 3).astype(np.float64)
    ok = mask.reshape(-1) & np.isfinite(P).all(1)
    sel = np.flatnonzero(ok)
    if len(sel) > max_pts:
        sel = rng.choice(sel, max_pts, replace=False)
    P = P[sel]
    left = np.ones(len(P), bool)
    planes = []
    for _ in range(8):
        r = _plane_ransac(P, left, rng)
        if r is None or r[2].sum() < 0.03 * len(P):
            break
        n, d, inl = r
        planes.append({"n": n, "d": d, "frac": float(inl.sum() / len(P)), "inl": inl})
        left &= ~inl
    out = {"floor": None, "ceiling": None, "walls": [], "camera_height_m": None, "ceiling_height_m": None,
           "camera_pitch_deg": None, "planes_found": len(planes)}
    ydown = np.array([0.0, 1.0, 0.0])
    floors, ceils = [], []
    for p in planes:
        if abs(p["n"] @ ydown) > 0.8:
            my = float(np.median(P[p["inl"]][:, 1]))
            (floors if my > 0 else ceils).append(p)
    if not floors:
        return out
    p = max(floors, key=lambda q: q["frac"])
    n, d = p["n"], p["d"]
    if d < 0:  # orient so the normal points from the floor toward the camera (up); then d = camera height
        n, d = -n, -d
    up = n
    out["floor"] = {"normal_cam": n.tolist(), "inlier_frac": p["frac"]}
    out["camera_height_m"] = float(d)
    out["camera_pitch_deg"] = float(np.degrees(np.arcsin(np.clip(up @ np.array([0, 0, 1.0]), -1, 1))))
    if ceils:
        pc = max(ceils, key=lambda q: q["frac"])
        above = float(np.median(P[pc["inl"]] @ up))  # height of the ceiling above the eye along up
        out["ceiling"] = {"inlier_frac": pc["frac"], "above_eye_m": above}
        out["ceiling_height_m"] = float(d + above)
    for q in planes:
        if abs(q["n"] @ up) < 0.25 and q["frac"] > 0.04:
            w, dd = (q["n"], q["d"]) if q["d"] <= 0 else (-q["n"], -q["d"])  # normal faces the camera
            out["walls"].append({"normal_cam": w.tolist(), "distance_m": float(abs(dd)),
                                 "yaw_deg": float(np.degrees(np.arctan2(w[0], -w[2]))), "inlier_frac": q["frac"]})
    return out


def selftest():
    import numpy as np
    K = [[1.0, 0, 0.5], [0, 1.0, 0.5], [0, 0, 1]]
    fx, fy = fov_from_intrinsics(K, 100, 100)
    assert abs(fx - 53.13) < 0.05 and abs(fy - fx) < 1e-9, (fx, fy)
    # synthetic box room: eye 1.3 m above floor, ceiling 2.8 m (1.5 m above eye), back wall 4 m ahead
    rng = np.random.default_rng(1)
    u, v = np.meshgrid(np.linspace(-0.7, 0.7, 120), np.linspace(-0.45, 0.45, 80))
    ray = np.stack([u, v, np.ones_like(u)], -1)  # y down
    with np.errstate(divide="ignore"):
        ts = [1.3 / ray[..., 1], -1.5 / ray[..., 1], 4.0 / ray[..., 2]]
    t = np.min([np.where(x > 0, x, np.inf) for x in ts], 0)
    pts = ray * t[..., None] + rng.normal(0, 0.003, ray.shape)
    r = fit_room_box(pts, np.isfinite(pts).all(-1))
    assert abs(r["camera_height_m"] - 1.3) < 0.05, r
    assert abs(r["ceiling_height_m"] - 2.8) < 0.08, r
    assert any(abs(w["distance_m"] - 4.0) < 0.1 for w in r["walls"]), r
    print("moge_run selftest ok", round(r["camera_height_m"], 3), round(r["ceiling_height_m"], 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp")
    ap.add_argument("--out-dir")
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--room-box", action="store_true")
    ap.add_argument("--fov-x", type=float, default=None, help="known horizontal FOV in degrees (optional)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not a.inp or not a.out_dir:
        ap.error("--in and --out-dir are required")
    PM.reexec_in_venv()
    try:
        import numpy as np, torch
        from PIL import Image
        from moge.model.v2 import MoGeModel
        t0 = time.time()
        dev = pick_device(a.device)
        im = Image.open(a.inp).convert("RGB")
        W, H = im.size
        model = MoGeModel.from_pretrained(os.path.join(MODEL_DIR, "model.pt")).to(dev).eval()
        x = torch.tensor(np.asarray(im) / 255.0, dtype=torch.float32, device=dev).permute(2, 0, 1)
        with torch.inference_mode():
            o = model.infer(x, fov_x=a.fov_x)
        o = {k: (v.cpu().numpy() if v.dtype == torch.bool else v.float().cpu().numpy()) for k, v in o.items()}
        os.makedirs(a.out_dir, exist_ok=True)
        K = o["intrinsics"].tolist()
        fovx, fovy = fov_from_intrinsics(K, W, H)
        mask = o["mask"]
        npz = os.path.join(a.out_dir, "moge.npz")
        pts = np.where(mask[..., None], o["points"], np.nan).astype(np.float32)
        np.savez_compressed(npz, points=pts, depth=np.where(mask, o["depth"], np.nan).astype(np.float32),
                            normal=o.get("normal", np.zeros_like(pts)).astype(np.float32), mask=mask, intrinsics=o["intrinsics"])
        d = o["depth"][mask]
        dn = np.zeros(o["depth"].shape, np.uint8)
        if d.size:
            lo, hi = np.percentile(d, [1, 99])
            dn = np.where(mask, 255 - np.clip((o["depth"] - lo) / max(hi - lo, 1e-6), 0, 1) * 255, 0).astype(np.uint8)
        Image.fromarray(dn).save(os.path.join(a.out_dir, "depth.png"))
        if "normal" in o:
            Image.fromarray(((o["normal"] * 0.5 + 0.5).clip(0, 1) * 255).astype(np.uint8)).save(os.path.join(a.out_dir, "normal.png"))
        res = {"ok": True, "tool": "moge", "model": "Ruicheng/moge-2-vitl-normal", "size": [W, H], "device": dev,
               "fov_x_deg": round(fovx, 3), "fov_y_deg": round(fovy, 3), "intrinsics_normalised": K,
               "focal_px": [K[0][0] * W, K[1][1] * H], "valid_frac": float(mask.mean()),
               "depth_m_range": [float(d.min()), float(d.max())] if d.size else None, "npz": npz,
               "depth_png": os.path.join(a.out_dir, "depth.png"), "normal_png": os.path.join(a.out_dir, "normal.png")}
        if a.room_box:
            res["room_box"] = fit_room_box(o["points"], mask)
        res["seconds"] = round(time.time() - t0, 2)
        emit(res)
    except Exception as e:
        emit({"ok": False, "tool": "moge", "error": f"{type(e).__name__}: {e}"}, 1)


if __name__ == "__main__":
    main()
