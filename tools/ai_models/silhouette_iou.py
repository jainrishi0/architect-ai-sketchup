"""Silhouette IoU of an image-to-3D result against the cut-out mask it was made from (backend comparison: TRELLIS.2 vs Hunyuan3D).
usage: silhouette_iou.py MESH.glb MASK.png     ->  {"iou","view","mask_px"}  (last stdout line)   |   silhouette_iou.py selftest
The mesh is projected orthographically (cv2.fillConvexPoly of every triangle) from horizontal view directions every 15 degrees and both up axes (Y-up and Z-up GLBs),
each fitted to the mask's bounding box (scale by height, centred); the best IoU is reported with its view, so the comparison does not depend on how a
backend orients its output. Needs trimesh, numpy, cv2 (any venv that has them, e.g. the photo_match or hunyuan3d venv)."""
import json, sys


def silhouette(mesh, up, yaw_deg, size):
    import cv2, numpy as np
    v = np.asarray(mesh.vertices, float).copy()
    if up == "z":  # make Y the vertical axis
        v = v[:, [0, 2, 1]] * [1, 1, -1]
    t = np.radians(yaw_deg); c, s = np.cos(t), np.sin(t)
    x = v[:, 0] * c + v[:, 2] * s
    y = v[:, 1]
    return x, y


def fit_raster(x, y, faces, mask):
    import cv2, numpy as np
    ys, xs = np.nonzero(mask)
    h = ys.max() - ys.min() + 1
    sc = h / max(y.max() - y.min(), 1e-9)
    px = (x - (x.max() + x.min()) / 2) * sc + (xs.max() + xs.min()) / 2
    py = (y.max() - y) * sc + ys.min()
    img = np.zeros(mask.shape, np.uint8)
    pts = np.stack([px, py], 1).astype(np.int32)[faces]
    for t in pts:  # one triangle at a time: a single fillPoly call fills overlaps even-odd
        cv2.fillConvexPoly(img, t, 255)
    return img > 0


def best_iou(mesh, mask):
    import numpy as np
    faces = np.asarray(mesh.faces)
    best = (0.0, None)
    for up in ("y", "z"):
        for yaw in range(0, 360, 15):  # no mirroring: a mirrored result is not a valid match
            x, y = silhouette(mesh, up, yaw, mask.shape)
            r = fit_raster(x, y, faces, mask)
            iou = float((r & mask).sum() / max((r | mask).sum(), 1))
            if iou > best[0]:
                best = (iou, f"up={up} yaw={yaw}")
    return best


def main(mesh_path, mask_path):
    import numpy as np, trimesh
    from PIL import Image
    m = trimesh.load(mesh_path, force="mesh")
    mask = np.asarray(Image.open(mask_path).convert("L")) > 127
    iou, view = best_iou(m, mask)
    return {"iou": round(iou, 4), "view": view, "mask_px": int(mask.sum())}


def selftest():
    import numpy as np, trimesh
    sph = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
    yy, xx = np.mgrid[0:200, 0:200]
    mask = ((xx - 100) ** 2 + (yy - 100) ** 2) < 60 ** 2
    iou, _ = best_iou(sph, mask)
    assert iou > 0.95, iou
    print("silhouette_iou selftest ok", round(iou, 3))


if __name__ == "__main__":
    selftest() if sys.argv[1:2] == ["selftest"] else print(json.dumps(main(*sys.argv[1:3])))
