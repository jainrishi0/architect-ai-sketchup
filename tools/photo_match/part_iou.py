"""Silhouette IoU per part: render part mask (part_masks.py) against the traced photo polygons.

Usage: python part_iou.py <masks.png> <masks.png.json> <parts_polygons.json> <out_prefix> [crop_y0]
The mask is the 937 x 940 frame; the photo is the 832 x 760 crop starting at crop_y0 (default 180).
Writes <out_prefix>_metrics.json (scorer input: {"parts": {...}}) and <out_prefix>_overlay.png
(photo with the part masks in colour, so each part can be checked by eye).
"""
import json, sys
from PIL import Image, ImageDraw
import numpy as np

mask_path, meta_path, poly_path, out = sys.argv[1:5]
crop_y0 = int(sys.argv[5]) if len(sys.argv) > 5 else 180
meta = json.load(open(meta_path))
colours = meta["colours"]
polys = json.load(open(poly_path))
W, H = polys["photo"]
frame = np.asarray(Image.open(mask_path).convert("RGB")).astype(int)[crop_y0:crop_y0 + H, 0:W]
parts = {}
for name, val in colours.items():
    if name not in polys["parts"]:
        continue
    d = np.abs(frame - val).max(axis=2)
    parts[name] = d <= 10
photo = Image.open("A:/SKETCHUP/FurniMaker/test/office/office_ref.jpg").convert("RGB")
result = {}
overlay = np.asarray(photo).copy()
palette = [(230, 25, 75), (60, 180, 75), (255, 225, 25), (0, 130, 200), (245, 130, 48), (145, 30, 180),
           (70, 240, 240), (240, 50, 230), (210, 245, 60), (250, 190, 190), (0, 128, 128)]
for i, (name, m) in enumerate(parts.items()):
    pm = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(pm)
    for poly in polys["parts"][name]:
        dr.polygon([tuple(p) for p in poly], fill=255)
    p = np.asarray(pm) > 0
    inter = (m & p).sum()
    union = (m | p).sum()
    result[name] = round(float(inter) / float(union), 3) if union else 0.0
    col = np.array(palette[i % len(palette)])
    overlay[m] = (0.5 * overlay[m] + 0.5 * col).astype(np.uint8)
    edge = p ^ np.roll(p, 1, 0)
    overlay[edge] = col
Image.fromarray(overlay).save(out + "_overlay.png")
json.dump({"parts": result}, open(out + "_metrics.json", "w"), indent=1)
print(json.dumps(result))
