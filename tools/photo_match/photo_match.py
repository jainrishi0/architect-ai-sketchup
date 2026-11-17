"""Measured photo-to-model loop: rasterise generator meshes at a fitted camera, compare each part with traced photo polygons.

No SketchUp needed (about 5-10 s per frame). Uses numpy + opencv only.

Inputs (all JSON; keep real photos and traces OUT of git, store them on A:):
  camera  {"eye":[x,y,z], "target":[x,y,z], "vfov":60, "w":1080, "h":1350}   (mm, z up)
  ops     list of {"name", "at":[x,y,z], "rot":deg, "tree": generator tree}  (a tree is the engine's node dict: meshes {v,f}, children, at)
  trace   {"order":[names, back to front], "polys":{name: [[x,y],...] | [[cx,cy],rx,ry]}}   pixel space of the photo
  partmap {trace_name: [generator part names]}   (the node 'name' of each mesh group)
CLI:  python photo_match.py iou camera.json ops.json trace.json partmap.json [photo.png overlay.png]
"""
import json
import math
import sys

import cv2
import numpy as np


class Camera:
    def __init__(self, eye, target, vfov, w, h):
        self.eye = np.array(eye, float)
        f = np.array(target, float) - self.eye
        self.f = f / np.linalg.norm(f)
        r = np.cross(self.f, [0, 0, 1.0])
        self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.r, self.f)
        self.w, self.h = int(w), int(h)
        self.fl = (self.h / 2) / math.tan(math.radians(vfov) / 2)

    @classmethod
    def load(cls, path):
        c = json.load(open(path))
        return cls(c["eye"], c["target"], c["vfov"], c["w"], c["h"])

    def ray(self, px, py):
        d = self.f + self.r * ((px - self.w / 2) / self.fl) + self.u * ((self.h / 2 - py) / self.fl)
        return d / np.linalg.norm(d)

    def on_plane_z(self, px, py, z):
        """World point where the pixel's ray meets the plane z (floor contact, a known tabletop height). Ill-conditioned at grazing angles."""
        d = self.ray(px, py)
        return self.eye + d * ((z - self.eye[2]) / d[2])

    def on_plane_y(self, px, py, y):
        d = self.ray(px, py)
        return self.eye + d * ((y - self.eye[1]) / d[1])


def collect(ops, only=None):
    """-> list of (op name, part name, Nx3 vertices in world mm, faces)."""
    parts = []
    for o in ops:
        if only and not o["name"].startswith(tuple(only)):
            continue
        a, rot = o["at"], math.radians(o.get("rot", 0) or 0)
        c, s = math.cos(rot), math.sin(rot)

        def walk(n, off, o=o, a=a, c=c, s=s):
            off = off + np.array(n.get("at", [0, 0, 0]), float)
            for m in n.get("meshes", []) or []:
                V = np.array(m["v"], float) + off
                parts.append((o["name"], n["name"], np.stack([V[:, 0] * c - V[:, 1] * s + a[0], V[:, 0] * s + V[:, 1] * c + a[1], V[:, 2] + a[2]], 1), m["f"]))
            for k in n.get("children", []) or []:
                walk(k, off)
        walk(o["tree"], np.zeros(3))
    return parts


def render(parts, cam, sc=1.0):
    """Id map (part index per pixel, -1 empty) with a real z-buffer. Tiny triangles are splatted (fast), big ones filled exactly."""
    W, H, fl = int(cam.w * sc), int(cam.h * sc), cam.fl * sc
    names, TV, TP = [], [], []
    for on, pn, V, F in parts:
        key = on + "|" + pn
        if key not in names:
            names.append(key)
        d = V - cam.eye
        zc = d @ cam.f
        zs = np.maximum(zc, 1)
        P3 = np.stack([(d @ cam.r) / zs * fl + W / 2, H / 2 - (d @ cam.u) / zs * fl, zc], 1)
        tri = np.array([(f[0], f[k], f[k + 1]) for f in F for k in range(1, len(f) - 1)], int)
        if len(tri) == 0:
            continue
        tri = tri[(zc > 50)[tri].all(1)]
        TV.append(P3[tri])
        TP.append(np.full(len(tri), names.index(key)))
    img = np.full((H, W), -1, np.int32)
    if not TV:
        return img, names
    TV, TP = np.concatenate(TV), np.concatenate(TP)
    zb = np.full((H, W), 1e18)
    ext = np.maximum(np.ptp(TV[:, :, 0], 1), np.ptp(TV[:, :, 1], 1))
    sm = ext < 2.5
    ts, ps = TV[sm], TP[sm]
    if len(ts):
        cen = ts.mean(1)
        pts = np.concatenate([cen, ts[:, 0], ts[:, 1], ts[:, 2]])
        pp, zz = np.concatenate([ps] * 4), np.concatenate([cen[:, 2]] * 4)
        xi, yi = np.floor(pts[:, 0]).astype(int), np.floor(pts[:, 1]).astype(int)
        ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
        lin, pp, zz = (yi * W + xi)[ok], pp[ok], zz[ok]
        if len(lin):
            o = np.lexsort((zz, lin))
            lin, pp, zz = lin[o], pp[o], zz[o]
            first = np.r_[True, lin[1:] != lin[:-1]]
            img.ravel()[lin[first]] = pp[first]
            zb.ravel()[lin[first]] = zz[first]
    for tv, pid in zip(TV[~sm], TP[~sm]):
        (x0, x1, x2), (y0, y1, y2), (zi, zj, zl) = tv[:, 0], tv[:, 1], tv[:, 2]
        xa, xb = int(max(0, math.floor(min(x0, x1, x2)))), int(min(W - 1, math.ceil(max(x0, x1, x2))))
        ya, yb = int(max(0, math.floor(min(y0, y1, y2)))), int(min(H - 1, math.ceil(max(y0, y1, y2))))
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if xa > xb or ya > yb or abs(den) < 1e-9:
            continue
        X, Y = np.meshgrid(np.arange(xa, xb + 1) + .5, np.arange(ya, yb + 1) + .5)
        l0 = ((y1 - y2) * (X - x2) + (x2 - x1) * (Y - y2)) / den
        l1 = ((y2 - y0) * (X - x2) + (x0 - x2) * (Y - y2)) / den
        l2 = 1 - l0 - l1
        mk = (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
        z = 1 / (l0 / zi + l1 / zj + l2 / zl + 1e-12)
        sub, si = zb[ya:yb + 1, xa:xb + 1], img[ya:yb + 1, xa:xb + 1]
        w = mk & (z < sub)
        sub[w] = z[w]
        si[w] = pid
    return img, names


def trace_labels(trace, w, h, sc=1.0):
    """Painter-resolved label image of the traced polygons (later in 'order' wins), so only the visible part of each is scored."""
    lab = np.full((int(h * sc), int(w * sc)), -1, np.int32)
    for i, k in enumerate(trace["order"]):
        p = trace["polys"][k]
        if len(p) == 3 and isinstance(p[1], (int, float)):
            (cx, cy), rx, ry = p
            cv2.ellipse(lab, (int(cx * sc), int(cy * sc)), (int(rx * sc), int(ry * sc)), 0, 0, 360, i, -1)
        else:
            cv2.fillPoly(lab, [np.round(np.array(p) * sc).astype(np.int32)], i)
    return lab


def part_iou(img, names, trace, partmap, w, h, sc=1.0, clip=None):
    """{trace name: (IoU, traced px, model px)}; clip=(x0,y0,x1,y1) in photo px limits the comparison."""
    lab = trace_labels(trace, w, h, sc)
    keep = np.ones(img.shape, bool)
    if clip:
        keep[:] = False
        keep[int(clip[1] * sc):int(clip[3] * sc), int(clip[0] * sc):int(clip[2] * sc)] = True
    out = {}
    for i, k in enumerate(trace["order"]):
        t = (lab == i) & keep
        m = np.isin(img, [j for j, n in enumerate(names) if n.split("|")[1] in partmap[k]]) & keep
        out[k] = (float((t & m).sum() / max(1, (t | m).sum())), int(t.sum()), int(m.sum()))
    return out


def overlay(photo_bgr, img, names, trace, partmap, cam, out_path):
    """Photo with traced outlines (green) and model outlines (red)."""
    lab = trace_labels(trace, cam.w, cam.h)
    vis = photo_bgr.copy()
    for i, k in enumerate(trace["order"]):
        m = np.isin(img, [j for j, n in enumerate(names) if n.split("|")[1] in partmap[k]])
        for mask, col in (((lab == i), (0, 255, 0)), (m, (0, 0, 255))):
            cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            cv2.drawContours(vis, cs, -1, col, 2)
    cv2.imwrite(out_path, vis)


def patch_stats(img_rgb, mask):
    """Colour and texture numbers for one surface: mean RGB, std, high-pass contrast (detail left after a sigma-6 blur) and dominant pitch in px.
    Run it on the photo and on the model render with the same mask and compare."""
    im = img_rgb.astype(float)
    hp = (im - cv2.GaussianBlur(im, (0, 0), 6)).mean(2)
    px = im[mask]
    v = (hp - hp[mask].mean()) * mask
    f = np.abs(np.fft.rfft2(v))
    f[0, 0] = 0
    ky, kx = np.unravel_index(np.argmax(f[1:, 1:]), f[1:, 1:].shape)
    pitch = 1.0 / max(1e-6, math.hypot((kx + 1) / mask.shape[1], (ky + 1) / mask.shape[0]))
    return {"rgb": [round(float(x)) for x in px.mean(0)], "std": round(float(px.std()), 1), "hp_std": round(float(hp[mask].std()), 2), "pitch_px": round(pitch, 1)}


def main(argv):
    if len(argv) < 6 or argv[1] != "iou":
        print(__doc__)
        return 1
    cam = Camera.load(argv[2])
    ops = json.load(open(argv[3]))
    ops = ops["ops"] if isinstance(ops, dict) else ops
    trace, pm = json.load(open(argv[4])), json.load(open(argv[5]))
    img, names = render(collect([o for o in ops if o.get("op", "furniture") == "furniture"]), cam)
    for k, (v, t, m) in part_iou(img, names, trace, pm, cam.w, cam.h).items():
        print(f"{k:22s} IoU {v:.3f}  traced {t:6d} px  model {m:6d} px")
    if len(argv) >= 8:
        overlay(cv2.imread(argv[6]), img, names, trace, pm, cam, argv[7])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
