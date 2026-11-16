"""CPU self-check of ai_render.py helpers (no models): aspect crops, prompt, grading, line map, geometry gate."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
import ai_render as R

assert R.aspect_box(1920, 1080, "view") == (0, 0, 1920, 1080)
assert R.aspect_box(1920, 1080, "9:16")[2] - R.aspect_box(1920, 1080, "9:16")[0] == 608
assert R.aspect_box(1080, 1920, "16:9")[3] - R.aspect_box(1080, 1920, "16:9")[1] == 608
p = R.build_prompt({"room_type": "living", "materials": [{"words": "natural oak wood", "surface": "floor"}], "view_kind": "top"}, "moody")
assert "top-down" in p and "oak" in p and "LED" in p, p

img = Image.new("RGB", (640, 360), (200, 190, 180))
d = ImageDraw.Draw(img)
d.rectangle([200, 120, 440, 300], fill=(120, 80, 50))
lines = Image.new("L", (640, 360), 255)
ImageDraw.Draw(lines).rectangle([200, 120, 440, 300], outline=0)
lm = R.line_map(lines, None, (640, 360))
assert np.asarray(lm).max() == 255 and np.asarray(lm).mean() < 20
g = R.grade(img, "evening", [{"x": 0.5, "y": 0.2}])
assert np.asarray(g).mean() < np.asarray(img).mean()

depth = np.zeros((360, 640), np.float32); depth[120:300, 200:440] = 1
same, _ = R.gate(lm, img, img, depth, depth, None, 0.6)
moved = Image.new("RGB", (640, 360), (200, 190, 180))
ImageDraw.Draw(moved).rectangle([20, 20, 200, 160], fill=(120, 80, 50))
d2 = np.zeros((360, 640), np.float32); d2[20:160, 20:200] = 1
bad, mask = R.gate(lm, img, moved, depth, d2, None, 0.6)
assert same["pass"] and not bad["pass"] and mask.any(), (same, bad)
print("ok", same["score"], bad["why"])
