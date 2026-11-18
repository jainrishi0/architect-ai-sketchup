"""One command: organic lattice pendant package from a SAM mask. usage:
  python tools/organic_lattice_build.py VOXEL_M WORKDIR     (WORKDIR holds sam/chandelier.png; writes WORKDIR/work/pkg.json, clay.png, sil.png)
then run tools/organic_lattice_skp.rb in a hidden SketchUp (see docs/FURNIMAKER.md, "Organic lattice").
The outlet rims and rod anchors below are the reading of the owner's terracotta chandelier photo (SPEC.md there)."""
import sys, json, time, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import numpy as np, cv2
from architect_engine import organic_lattice as OL
W = (sys.argv[2] if len(sys.argv) > 2 else "A:/SKETCHUP/FurniMaker/review/chandelier_terracotta").rstrip("/") + "/"
mask = cv2.imread(W + "sam/chandelier.png", 0)
dm = np.load(W + "moge/moge.npz")  # MoGe-2 metric depth of the photo (tools/ai_models/moge_run.py)
f_px = float(sys.argv[4]) if len(sys.argv) > 4 else 1529.2  # MoGe's own focal length; 2133 would be a 50 mm lens
pitch = float(sys.argv[5]) if len(sys.argv) > 5 else 5.5
cam = OL.Cam(f=f_px, pitch=pitch, z0=float(np.median(dm["depth"][mask > 0])), origin_px=(762.0, 383.0))
depth = OL.fill_depth(dm["depth"], mask)
SCALE = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0  # 1.0 = MoGe's metric scale (1.67 m long); 1.44 = the owner's 2.4 m
OUT = [OL.Outlet(243, 493, 93), OL.Outlet(394, 607, 56), OL.Outlet(765, 592, 70), OL.Outlet(880, 521, 45),
       OL.Outlet(1105, 598, 70), OL.Outlet(1290, 518, 58), OL.Outlet(600, 520, 40, 0.30)]
RODS = [(368, 297), (662, 340), (797, 148), (1127, 360)]
p = OL.Params(voxel=float(sys.argv[1]) if len(sys.argv) > 1 else 0.0095, rmax=0.075)
t = time.time()
axes, phi, cav, info, _ = OL.build_field(mask, cam, OUT, p, bounds=((-1.05, 1.05), (-0.7, 0.7), (-0.5, 0.5)), depth=depth)
v, f = OL.mesh_from_field(axes, phi, p.voxel)
sil = OL.silhouette(v, f, cam)
print("faces", len(f), "verts", len(v), "t", round(time.time() - t, 1))
print("IoU", round(OL.iou(sil, mask), 4), "bbox m", ((v.max(0) - v.min(0)) * SCALE).round(3))
res, summ = OL.hole_match(mask, sil)
print(summ, [r["iou"] for r in res])
cv2.imwrite(W + "work/sil.png", sil)
cls = OL.classify(v, f, axes, cav, mask, cam)
print("cls", np.bincount(cls, minlength=3))
rods = OL.rods(v, RODS, cam, p)
shift = np.array([(v[:, 0].max() + v[:, 0].min()) / 2, (v[:, 1].max() + v[:, 1].min()) / 2, v[:, 2].min()])
vs = (v - shift) * 1000 * SCALE
eye = (cam.eye() - shift) * 1000 * SCALE
right, up, fwd = cam.basis()
tgt = eye + fwd * 1000
for r in rods:
    r["x"] = (r["x"] - shift[0]) * 1000 * SCALE; r["y"] = (r["y"] - shift[1]) * 1000 * SCALE
    r["z0"] = (r["z0"] - shift[2]) * 1000 * SCALE; r["z1"] = (r["z1"] - shift[2]) * 1000 * SCALE
discs = []
for o in info:
    c = (np.array(o["centre"]) - shift) * 1000 * SCALE
    discs.append({"x": float(c[0]), "y": float(c[1]), "z": float(c[2]) + 30, "r": o["r_outer"] * 1000 * SCALE * 0.83})
uv = OL.triplanar_uv(v, f, 0.5)
data = {"verts": np.round(vs, 2).tolist(), "faces": f.tolist(), "cls": cls.tolist(), "uv": np.round(uv, 4).tolist(),
        "rods": rods, "discs": discs, "eye": eye.tolist(), "target": tgt.tolist(), "up": up.tolist(),
        "hfov": 2 * np.degrees(np.arctan(cam.w / 2 / cam.f)), "w": cam.w, "h": cam.h, "shift": shift.tolist()}
json.dump(data, open(W + "work/pkg.json", "w"), default=float)
cv2.imwrite(W + "work/clay.png", cv2.cvtColor(OL.clay_texture(), cv2.COLOR_RGB2BGR))
print("rods", len(rods), "discs", len(discs), "eye mm", np.round(eye))
