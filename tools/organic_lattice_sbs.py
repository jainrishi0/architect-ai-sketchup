"""Side-by-side proofs. usage: python tools/organic_lattice_sbs.py WORKDIR NAME
Writes WORKDIR/sbs.jpg (photo | SketchUp fitted view | Blender Cycles), WORKDIR/sbs_blender.jpg (photo | Blender) and
WORKDIR/views_sheet.jpg (the seven SketchUp orbit views)."""
import sys
import cv2
import numpy as np

W = sys.argv[1].rstrip("/") + "/"
N = sys.argv[2] if len(sys.argv) > 2 else "terracotta_chandelier"


def lab(img, text):
    img = img.copy()
    cv2.putText(img, text, (16, 38), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
    return img


ref, su, bl = cv2.imread(W + "ref.png"), cv2.imread(W + N + "_su.png"), cv2.imread(W + "blender_render.png")
q = [cv2.IMWRITE_JPEG_QUALITY, 92]
cv2.imwrite(W + "sbs.jpg", cv2.resize(np.hstack([lab(ref, "photo"), lab(su, "SketchUp, fitted camera"), lab(bl, "Blender Cycles, 2700 K emissive")]), None, fx=0.5, fy=0.5), q)
cv2.imwrite(W + "sbs_blender.jpg", np.hstack([lab(ref, "photo"), lab(bl, "Blender Cycles, same camera")]), q)
names = ["front", "back", "left", "right", "top", "below", "three_quarter_below"]
tiles = [lab(cv2.imread(W + "%s_view_%s.png" % (N, n)), n) for n in names]
tiles.append(np.zeros_like(tiles[0]))
cv2.imwrite(W + "views_sheet.jpg", cv2.resize(np.vstack([np.hstack(tiles[i:i + 2]) for i in range(0, 8, 2)]), None, fx=0.6, fy=0.6), q)
