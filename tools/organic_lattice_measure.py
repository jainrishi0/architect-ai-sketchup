"""Measures the organic lattice model against the photo, beyond the silhouette. usage:
  python tools/organic_lattice_measure.py WORKDIR [blender_render.png]
WORKDIR holds ref.png, sam/chandelier.png, moge/moge.npz, work/pkg.json (scale 1.0 package). Prints and writes
WORKDIR/measure.json: silhouette IoU, per-hole IoU + see-through precision/recall, outlet rim ellipse error (geometry)
and glow blob error (Blender render, if given), edge chamfer (photo Canny vs render depth edges), MoGe depth error and
depth-order agreement."""
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
from architect_engine import organic_lattice as OL  # noqa: E402

W = sys.argv[1].rstrip("/") + "/"
ref = cv2.imread(W + "ref.png")
mask = cv2.imread(W + "sam/chandelier.png", 0)
moge = np.load(W + "moge/moge.npz")["depth"]
d = json.load(open(W + "work/pkg.json"))
v = np.array(d["verts"]) / 1000.0
shift = np.array(d["shift"])
v = v + shift  # back to the camera's world frame (scale 1.0 package)
f = np.array(d["faces"])
cam = OL.Cam(f=1529.2, pitch=float(sys.argv[3]) if len(sys.argv) > 3 else 13.0,
             z0=float(np.median(moge[mask > 0])), origin_px=(762.0, 383.0))
out = {}

# z-buffer by painter's order: depth along the optical axis, like MoGe
u, vv, zc = cam.project(v[:, 0], v[:, 1], v[:, 2])
tri = np.round(np.stack([u, vv], 1)[f]).astype(np.int32)
zf = zc[f].mean(1)
depth = np.zeros((cam.h, cam.w), np.float32)
for i in np.argsort(-zf):
    cv2.fillConvexPoly(depth, tri[i], float(zf[i]))
sil = (depth > 0).astype(np.uint8) * 255
sil_c = cv2.morphologyEx(sil, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
out["silhouette_iou"] = round(OL.iou(sil_c, mask), 4)

# holes: per-hole IoU and see-through precision / recall (background pixels visible inside the photo's hole)
lab_r, hr = OL.holes(mask, 250)
res = []
for h in hr:
    reg = lab_r == h["id"]
    see = sil_c == 0  # pixels where the model shows the background
    inter = (reg & see).sum()
    iou = inter / max((reg | (see & cv2.dilate(reg.astype(np.uint8), np.ones((31, 31), np.uint8)).astype(bool))).sum(), 1)
    res.append({"centroid": [round(c, 1) for c in h["centroid"]], "area_px": h["area"], "iou": round(float(iou), 3),
                "see_through_recall": round(float(inter / reg.sum()), 3),
                "see_through_precision": round(float(inter / max((see & cv2.dilate(reg.astype(np.uint8), np.ones((31, 31), np.uint8)).astype(bool)).sum(), 1)), 3)})
out["holes"] = res
out["holes_ge_0.85"] = sum(1 for r in res if r["iou"] >= 0.85)

# chamfer between internal edges: photo (Canny on a blurred grey) vs the render's depth edges, away from the outline
inner = cv2.erode((mask > 0).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
g = cv2.GaussianBlur(cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY), (0, 0), 3.0)
e_photo = (cv2.Canny(g, 12, 36) > 0) & inner
dn = np.where(depth > 0, depth, np.nan)
dn8 = np.nan_to_num((dn - np.nanmin(dn)) / (np.nanmax(dn) - np.nanmin(dn)) * 255, nan=255).astype(np.uint8)
e_model = (cv2.Canny(cv2.GaussianBlur(dn8, (0, 0), 1.5), 6, 18) > 0) & inner
dt_m = cv2.distanceTransform((~e_model).astype(np.uint8), cv2.DIST_L2, 5)
dt_p = cv2.distanceTransform((~e_photo).astype(np.uint8), cv2.DIST_L2, 5)
a2b = dt_m[e_photo]
b2a = dt_p[e_model]
out["edge_chamfer_px"] = {"photo_to_model": round(float(a2b.mean()), 1), "model_to_photo": round(float(b2a.mean()), 1),
                          "photo_edges_within_8px": round(float((a2b < 8).mean()), 3), "n_photo": int(e_photo.sum()), "n_model": int(e_model.sum())}

# depth against MoGe inside the silhouette overlap, and depth order of overlapping branches
both = (depth > 0) & (mask > 0)
err = np.abs(depth[both] - moge[both])
out["depth_vs_moge_m"] = {"mean_abs_err": round(float(err.mean()), 3), "median": round(float(np.median(err)), 3), "p90": round(float(np.percentile(err, 90)), 3)}
ys, xs = np.nonzero(both)
rng = np.random.default_rng(1)
a, b = rng.integers(0, len(ys), 200000), rng.integers(0, len(ys), 200000)
dm = moge[ys[a], xs[a]] - moge[ys[b], xs[b]]
dd = depth[ys[a], xs[a]] - depth[ys[b], xs[b]]
big = np.abs(dm) > 0.12
out["depth_order_agreement"] = {"pairs": int(big.sum()), "agree": round(float((np.sign(dm[big]) == np.sign(dd[big])).mean()), 3)}

# outlets: rim circles projected (geometry) against the ellipses read from the photo
OUTL = [(243, 493, 93), (394, 607, 56), (765, 592, 70), (880, 521, 45), (1105, 598, 70), (1290, 518, 58), (603, 528, 20)]
rim = []
for (pu, pv, pa), c, di in zip(OUTL, d["discs"], range(7)):
    centre = np.array([c["x"], c["y"], c["zr"]]) / 1000.0 + shift  # rim centre = diffuser centre minus the recess
    r = c["r"] / 0.66 / 1000.0
    ang = np.linspace(0, 2 * np.pi, 90)
    ring = np.stack([centre[0] + r * np.cos(ang), centre[1] + r * np.sin(ang), np.full_like(ang, centre[2])], 1)
    ru, rv, _ = cam.project(ring[:, 0], ring[:, 1], ring[:, 2])
    cu, cv_ = float((ru.max() + ru.min()) / 2), float((rv.max() + rv.min()) / 2)
    wa = float((ru.max() - ru.min()) / 2)
    rim.append({"photo": [pu, pv, pa], "model": [round(cu, 1), round(cv_, 1), round(wa, 1)],
                "centre_err_px": round(float(np.hypot(cu - pu, cv_ - pv)), 1), "width_ratio": round(wa / pa, 2)})
out["outlet_rims"] = rim

# glow blobs, photo against a Blender render (same thresholds idea as the first pass), when a render is given
if len(sys.argv) > 2 and os.path.isfile(sys.argv[2]):
    su = cv2.imread(sys.argv[2])

    def blob(img, uu, v2, aa, photo):
        x0, x1, y0, y1 = int(uu - aa - 30), int(uu + aa + 30), int(v2 - 45), int(v2 + 40)
        roi = img[y0:y1, x0:x1].astype(int)
        b_, g_, r_ = roi[..., 0], roi[..., 1], roi[..., 2]
        m = ((r_ > 215) & (g_ > 150) & (b_ > 70) & (g_ > 0.66 * r_)) if photo else ((r_ > 215) & (g_ > 150) & (b_ > 70) & (g_ > 0.66 * r_))
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, lab, st, cen = cv2.connectedComponentsWithStats(m)
        if n < 2:
            return None
        i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        return {"cx": float(cen[i][0] + x0), "cy": float(cen[i][1] + y0), "w": int(st[i][2])}
    gl = []
    for (pu, pv, pa) in OUTL[:6]:
        p_, s_ = blob(ref, pu, pv, pa, True), blob(su, pu, pv, pa, False)
        gl.append({"outlet": [pu, pv], "photo": p_, "render": s_,
                   "centre_err_px": round(float(np.hypot(p_["cx"] - s_["cx"], p_["cy"] - s_["cy"])), 1) if p_ and s_ else None,
                   "width_ratio": round(s_["w"] / p_["w"], 2) if p_ and s_ else None})
    out["glow_blobs_blender"] = gl
json.dump(out, open(W + "measure.json", "w"), indent=1)
print(json.dumps(out, indent=1))
