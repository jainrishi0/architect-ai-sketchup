"""Organic lattice pendant package from TRELLIS.2 geometry aligned to the fitted camera (env OL_GLB). usage:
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
pitch = float(sys.argv[5]) if len(sys.argv) > 5 else 13.0
cam = OL.Cam(f=f_px, pitch=pitch, z0=float(np.median(dm["depth"][mask > 0])), origin_px=(762.0, 383.0))
depth = OL.fill_depth(dm["depth"], mask, 8.0)
SCALE = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0  # 1.0 = MoGe's metric scale (1.67 m long); 1.44 = the owner's 2.4 m
OUT = [OL.Outlet(243, 493, 93), OL.Outlet(394, 607, 56), OL.Outlet(765, 592, 70), OL.Outlet(880, 521, 45),
       OL.Outlet(1105, 598, 70), OL.Outlet(1290, 518, 58), OL.Outlet(603, 528, 20)]
RODS = [(368, 297), (662, 340), (797, 148), (1127, 360)]  # rod bottoms in the photo (also in the graph json)
p = OL.Params(voxel=float(sys.argv[1]) if len(sys.argv) > 1 else 0.0098, rmax=0.075, bell_h=0.15, blend=0.03, blur=0.5)
t = time.time()
from architect_engine import organic_trellis as OT
GLB = os.environ["OL_GLB"]  # the TRELLIS.2 geometry (tools/ai_models/trellis2_run.py), geometry only
V0, F0 = OT.load_glb(GLB)
P0 = V0 - (V0.max(0) + V0.min(0)) / 2
apath = W + "work/trellis_align.json"
if os.path.isfile(apath) and os.environ.get("OL_REALIGN") != "1":
    A = json.load(open(apath))
else:
    par, fname, aiou = OT.align(P0, cam, mask, size_m=1.72)
    A = {"par": par, "fix": fname, "iou": aiou, "glb": GLB}
    json.dump(A, open(apath, "w"))
print("alignment", A["fix"], "silhouette IoU (points)", round(A["iou"], 4))
Vw = OT.place(P0, A["par"], OT.UP_FIXES[A["fix"]])
BOUNDS = ((-1.05, 1.05), (-0.8, 0.8), (-0.5, 0.5))
# 1. clean voxel copy of the TRELLIS body (floaters out, closed), then the small deformation toward the mask and MoGe depth
axes, sdf0 = OT.voxel_sdf(Vw, F0, BOUNDS, 0.0098)
V1, F1 = OL.mesh_from_field(axes, sdf0, 0.0098, 3)
print("clean TRELLIS body: faces", len(F1), "silhouette IoU", round(OL.iou(OT.render_depth(V1, F1, cam) > 0, mask), 4))
if os.environ.get("OL_NOFLOW") != "1":
    V1 = OT.flow_deform(V1, F1, cam, mask, dm["depth"], iters=int(os.environ.get("OL_FLOW_ITERS", "9")))
    print("deformed silhouette IoU", round(OL.iou(OT.render_depth(V1, F1, cam) > 0, mask), 4))
# 2. the deformed body as SDF, the 7 revolved bells / hollows / liners cut in at the measured rims, marching cubes
for _try in range(4):  # the voxel grows until the mesh is within the 120k face budget
    axes, sdf = OT.voxel_sdf(V1, F1, BOUNDS, p.voxel)
    phi, cav, info = OT.carve_outlets(axes, sdf, cam, OUT, p, depth)
    v, f = OL.mesh_from_field(axes, phi, p.voxel)
    if len(f) <= 120000: break
    p.voxel *= (len(f) / 112000) ** 0.5
sil = OL.silhouette(v, f, cam)
print("faces", len(f), "verts", len(v), "t", round(time.time() - t, 1))
print("IoU", round(OL.iou(sil, mask), 4), "bbox m", ((v.max(0) - v.min(0)) * SCALE).round(3))
res, summ = OL.hole_match(mask, sil)
print(summ, [r["iou"] for r in res])
cv2.imwrite(W + "work/sil.png", sil)
cls = np.zeros(len(f), np.uint8)  # all clay: the glow is the separate liners below, never a face threshold
liner = OL.liners(info, p)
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
    discs.append({"x": float(c[0]), "y": float(c[1]), "zr": float(c[2]), "z": float(c[2]) + min(p.recess, 0.4 * o.get("cav_h", p.cavity_h)) * 1000 * SCALE, "ro": o["r_outer"] * 1000 * SCALE, "r": o["r_outer"] * (1 - p.rim_wall) * 1000 * SCALE * 0.95})

# warm point lights along the hole walls: the mean of the vertices that frame each see-through hole lies on its tunnel axis
hole_lights = []
_lab, _hl = OL.holes(mask, 250)
_u, _v, _ = cam.project(v[:, 0], v[:, 1], v[:, 2])
_ui, _vi = np.clip(_u.astype(int), 0, cam.w - 1), np.clip(_v.astype(int), 0, cam.h - 1)
for _h in _hl:
    _H = (_lab == _h["id"]).astype(np.uint8)
    _ring = (cv2.dilate(_H, np.ones((25, 25), np.uint8)) > 0) & (_H == 0)
    _sel = _ring[_vi, _ui]
    if _sel.sum() > 20:
        hole_lights.append(((v[_sel].mean(0) - shift) * 1000 * SCALE).tolist())
uv = OL.triplanar_uv(v, f, 0.5)
data = {"liners": [{"verts": np.round((lv - shift) * 1000 * SCALE, 2).tolist(), "faces": lf.tolist()} for lv, lf in liner], "verts": np.round(vs, 2).tolist(), "faces": f.tolist(), "cls": cls.tolist(), "uv": np.round(uv, 4).tolist(),
        "rods": rods, "discs": discs, "eye": eye.tolist(), "target": tgt.tolist(), "up": up.tolist(),
        "hfov": 2 * np.degrees(np.arctan(cam.w / 2 / cam.f)), "w": cam.w, "h": cam.h, "shift": shift.tolist()}
data["voxel"] = p.voxel
data["hole_lights"] = hole_lights
json.dump(data, open(W + "work/pkg.json", "w"), default=float)
cv2.imwrite(W + "work/clay.png", cv2.cvtColor(OL.clay_texture(), cv2.COLOR_RGB2BGR))
print("rods", len(rods), "discs", len(discs), "eye mm", np.round(eye))
