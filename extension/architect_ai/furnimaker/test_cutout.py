"""Self-check for furnimaker_mesh.border_cutout (the background cut used when no cut-out model is installed).
Run with the FurniMaker venv: A:/SKETCHUP/FurniMaker/venv/Scripts/python.exe test_cutout.py"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import furnimaker_mesh as fm

# a plain cream background with a dark piece that touches the bottom border (legs) and has a hole (a gap between the arms)
a = np.full((300, 400, 3), (236, 232, 226), np.uint8)
a[60:290, 80:320] = (90, 70, 60)
a[290:300, 100:130] = (90, 70, 60)
a[120:160, 160:240] = (236, 232, 226)
out = fm.border_cutout(Image.fromarray(a))
al = np.asarray(out.getchannel('A')).astype(float) / 255
assert out.size == (400, 300) and out.mode == 'RGBA'
assert al[150:250, 120:280].min() > 0.9, 'the piece is kept, its enclosed gap too'
assert al[5:40, :].max() < 0.1 and al[:, :40].max() < 0.1, 'the plain background goes'
assert abs(al.mean() - (230 * 240 / (400 * 300))) < 0.05, 'the piece is about its true share'
# no piece at all: refused with the reason, never a blank model
try:
    fm.border_cutout(Image.fromarray(np.full((200, 200, 3), 120, np.uint8)))
    raise SystemExit('a flat photo must be refused')
except ValueError as e:
    assert 'background' in str(e)
print('furnimaker cut-out self-check ok')
