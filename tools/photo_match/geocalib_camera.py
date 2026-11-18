"""GeoCalib (cvg, Apache-2.0 code, CC-BY-4.0 weights) single-image camera: focal, gravity, roll, horizon row. Optional; level_camera.py stays the default.

  geocalib_camera.py photo.png            -> one JSON line: {"f","cx","horizon","roll_deg","pitch_deg","vfov_deg","yaw_deg":null,"source":"geocalib"}
  geocalib_camera.py --selftest
Same field names as level_camera.estimate() (f, cx, horizon). No yaw: GeoCalib knows gravity only, so take yaw from level_camera. GeoCalib assumes the
principal point is at the picture centre, so a lens-shifted render shows up as pitch; `horizon` is the row where the gravity plane cuts the picture
(= the level camera's horizon). Missing tool or venv: estimate() returns None and the caller keeps level_camera / MoGe (current behaviour).
Runs in A:/AI_MODELS/geocalib/.venv (own torch 2.6 cu124); weights in A:/AI_MODELS/geocalib/torch (never C:).
"""
import json
import math
import os
import subprocess
import sys

ROOT = os.environ.get("GEOCALIB_ROOT", r"A:\AI_MODELS\geocalib")
VENV_PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")


def horizon_row(g, f, cy):
    """Row where the horizon crosses the picture centre column. g = gravity (down) in camera frame x right, y down, z forward."""
    return cy - f * g[2] / g[1]


def _inner(path):
    os.environ.setdefault("TORCH_HOME", os.path.join(ROOT, "torch"))
    import torch
    from geocalib import GeoCalib
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = GeoCalib(weights="pinhole").to(dev)
    img = model.load_image(path).to(dev)
    r = model.calibrate(img)
    h, w = img.shape[-2:]
    g = r["gravity"].vec3d.reshape(-1).tolist()
    f = float(r["camera"].f.reshape(-1, 2)[0].mean())
    roll, pitch = [math.degrees(float(x)) for x in r["gravity"].rp.reshape(-1)]
    return {"f": round(f, 1), "cx": w / 2.0, "horizon": round(horizon_row(g, f, h / 2.0), 1), "roll_deg": round(roll, 3), "pitch_deg": round(pitch, 3),
            "vfov_deg": round(math.degrees(2 * math.atan(h / 2 / f)), 2), "yaw_deg": None, "size": [w, h], "source": "geocalib"}


def estimate(path):
    """dict, or None when GeoCalib is not installed / fails (caller falls back)."""
    if not os.path.exists(VENV_PY):
        return None
    try:
        p = subprocess.run([VENV_PY, os.path.abspath(__file__), "--inner", path], capture_output=True, text=True, timeout=300,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        return None


def selftest():
    assert abs(horizon_row([0, 1, 0], 900, 500) - 500) < 1e-9          # level camera: horizon at the centre row
    t = math.radians(10)                                              # camera pitched up 10 deg: gravity tilts toward the camera axis
    assert abs(horizon_row([0, math.cos(t), math.sin(t)], 900, 500) - (500 - 900 * math.tan(t))) < 1e-6
    if not os.path.exists(VENV_PY):
        print("geocalib_camera selftest ok (math only; GeoCalib not installed)")
        return
    import tempfile
    import cv2
    import numpy as np
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from level_camera import LevelCamera
    cam = LevelCamera(900.0, 540.0, 540.0, 25.0, (3000.0, 0.0, 1300.0))
    img = np.full((1080, 1080, 3), 235, np.uint8)
    for z in range(0, 3001, 250):
        cv2.line(img, tuple(int(c) for c in cam.proj((600, 4000, z))), tuple(int(c) for c in cam.proj((3200, 4000, z))), (60, 60, 60), 2)
    for x in range(600, 3201, 200):
        cv2.line(img, tuple(int(c) for c in cam.proj((x, 4000, 0))), tuple(int(c) for c in cam.proj((x, 4000, 3000))), (60, 60, 60), 2)
    p = os.path.join(tempfile.mkdtemp(dir=os.path.join(ROOT, "tmp")), "t.png")
    cv2.imwrite(p, img)
    r = estimate(p)
    assert r and 400 < r["f"] < 2500 and abs(r["roll_deg"]) < 5 and abs(r["horizon"] - 540) < 200, r
    print("geocalib_camera selftest ok", r["f"], r["horizon"], r["roll_deg"])


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        selftest()
    elif a[:1] == ["--inner"]:
        print(json.dumps(_inner(a[1])))
    else:
        print(json.dumps(estimate(a[0]) or {"available": False}))
