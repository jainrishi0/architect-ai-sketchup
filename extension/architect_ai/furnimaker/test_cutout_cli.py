"""Self-check for furnimaker_cutout.py (the background remover). Run with the FurniMaker venv:
A:/SKETCHUP/FurniMaker/venv/Scripts/python.exe test_cutout_cli.py"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import furnimaker_cutout as fc

tmp = tempfile.mkdtemp(prefix='aai_cut_')


def piece(path, size=(400, 300), turned=False):
    a = np.full((size[1], size[0], 3), (236, 232, 226), np.uint8)
    a[80:260, 120:300] = (90, 70, 60)  # the subject: 180 x 180 of 400 x 300 = 27 %
    im = Image.fromarray(a)
    if turned:
        ex = Image.Exif()
        ex[0x0112] = 6
        im.save(path, exif=ex, quality=95)
    else:
        im.save(path)
    return path


# 1 a plain backdrop: the subject kept, the backdrop transparent, mask and picture the same size
r = fc.remove_background(piece(os.path.join(tmp, 'a.png')), os.path.join(tmp, 'o1'))
al = np.asarray(Image.open(r['png']).getchannel('A'))
mk = np.asarray(Image.open(r['mask']))
assert r['ok'] and r['size'] == [400, 300] and mk.shape == (300, 400)
assert al[100:240, 140:280].min() > 200 and al[:50].max() < 30 and al[:, :60].max() < 30, 'subject kept, backdrop gone'
assert abs(r['share'] - 0.27) < 0.06, r['share']
assert r['how'] in ('sam', 'border', 'rembg') or r['how'], r['how']  # whichever cut-out this computer has

# 2 a phone photo stored sideways is stood up first
r = fc.remove_background(piece(os.path.join(tmp, 'b.jpg'), turned=True), os.path.join(tmp, 'o2'))
assert r['size'] == [300, 400], r['size']
al = np.asarray(Image.open(r['png']).getchannel('A'))
assert al[170:230, 120:180].min() > 200 and abs(r['share'] - 0.27) < 0.08, 'the subject is in the middle of the stood-up picture'

# 3 a box: the result keeps the picture's size, everything outside the box is transparent
r = fc.remove_background(piece(os.path.join(tmp, 'c.png')), os.path.join(tmp, 'o3'), crop=[0.25, 0.15, 0.85, 0.95])
al = np.asarray(Image.open(r['png']).getchannel('A'))
assert r['size'] == [400, 300] and al[:, :95].max() == 0 and al[:30].max() == 0, 'outside the box is clear'
assert al[100:240, 140:280].min() > 200

# 4 a picture that is already cut out keeps its own transparency
rgba = np.zeros((200, 200, 4), np.uint8)
rgba[50:150, 50:150] = (200, 30, 30, 255)
Image.fromarray(rgba).save(os.path.join(tmp, 'd.png'))
r = fc.remove_background(os.path.join(tmp, 'd.png'), os.path.join(tmp, 'o4'))
assert r['how'] == 'photo' and abs(r['share'] - 0.25) < 0.01, r

# 4b a palette picture with transparency (GIF-style) keeps it; a 16-bit grey picture is read, not refused as flat
pal = Image.new('P', (120, 120), 0)
pal.putpalette([255, 255, 255, 200, 30, 30] + [0] * 250 * 3)
for yy in range(30, 90):
    for xx in range(30, 90):
        pal.putpixel((xx, yy), 1)
pal.info['transparency'] = 0
pal.save(os.path.join(tmp, 'p.png'), transparency=0)
r = fc.remove_background(os.path.join(tmp, 'p.png'), os.path.join(tmp, 'o4b'))
assert r['how'] == 'photo' and abs(r['share'] - 0.25) < 0.02, r
deep = np.full((120, 160), 65535, np.uint16)
deep[30:90, 40:120] = 4000
Image.fromarray(deep).save(os.path.join(tmp, 'g.png'))
r = fc.remove_background(os.path.join(tmp, 'g.png'), os.path.join(tmp, 'o4c'))
assert r['ok'] and r['share'] > 0.1, r

# 4c the tidying (no model needed): the picture's edge is not eaten, a real opening stays, a thin subject and a soft edge stay
m = np.zeros((600, 800), np.uint8)
m[100:500, 0:400] = 255  # a subject touching the left edge
m[250:350, 150:250] = 0  # an opening 100 x 100 in a 400 x 400 subject: over 1 % of it, so it is a real opening, not noise
m[260:262, 300:302] = 0  # a speck of a hole: noise
t = fc.tidy_alpha(m)
assert t[300, 0] == 255 and t[:, :4].max() == 255 and (t[:, 0] == m[:, 0]).all(), 'the left edge is kept'
assert t[300, 200] == 0, 'a real opening stays open'
assert t[261, 301] == 255, 'a speck of a hole is filled'
line = np.zeros((300, 400), np.uint8)
line[150, 20:380] = 255
assert (fc.tidy_alpha(line) > 127).sum() >= 300, 'a thin subject is not erased'
soft = np.zeros((300, 400), np.uint8)
soft[100:200, 100:300] = 255
soft[100:200, 90:100] = 90  # a soft fringe
assert (fc.tidy_alpha(soft)[100:200, 90:100] == 90).all(), 'a soft edge keeps its own alpha'

# 4d include boxes: a panel between two legs that the cut-out took for background is filled by the bounding rectangle of what was kept
m = np.zeros((300, 300), np.uint8)
m[50:70, 100:220] = 255  # the top
m[50:250, 100:120] = 255  # left leg
m[50:250, 200:220] = 255  # right leg
filled, used = fc.include_hull(m, [[0.3, 0.1, 0.8, 0.9]])
assert used == 1 and filled[150, 160] == 255 and filled[260, 160] == 0 and filled[150, 60] == 0, 'the panel is filled, nothing outside the legs'
none, used0 = fc.include_hull(m, [[0.0, 0.9, 0.1, 0.99]])
assert used0 == 0 and (none == m).all(), 'a box with no subject changes nothing'

# 4e add polygons: a rail nothing kept is added as drawn; a polygon with 2 points is refused
added = fc.add_polygons(np.zeros((100, 200), np.uint8), [[0.1, 0.5, 0.9, 0.5, 0.9, 0.6, 0.1, 0.6]])
assert added[55, 100] == 255 and added[20, 100] == 0 and added[55, 5] == 0, 'the polygon is added, nothing around it'
try:
    fc.add_polygons(np.zeros((10, 10), np.uint8), [[0.1, 0.1, 0.5, 0.5]])
    raise SystemExit('a 2-point polygon must be refused')
except ValueError:
    pass

# 5 refused in words: a flat picture (no subject), a file that is no picture
Image.fromarray(np.full((200, 200, 3), 120, np.uint8)).save(os.path.join(tmp, 'e.png'))
open(os.path.join(tmp, 'f.png'), 'w').write('hello')
for name, word in (('e.png', 'background'), ('f.png', 'not a readable')):
    try:
        fc.remove_background(os.path.join(tmp, name), os.path.join(tmp, 'o5'))
        raise SystemExit(f'{name} must be refused')
    except ValueError as e:
        assert word in str(e), str(e)

# 5a an erased area is transparent, the rest as it was; a box outside 0-1 is refused
r0 = fc.remove_background(os.path.join(tmp, 'a.png'), os.path.join(tmp, 'o5a'))
r1 = fc.remove_background(os.path.join(tmp, 'a.png'), os.path.join(tmp, 'o5b'), erase=[[0.5, 0.0, 1.0, 1.0]])
m0, m1 = (np.asarray(Image.open(r['mask']).convert('L')) > 127 for r in (r0, r1))
half = m0.shape[1] // 2
assert not m1[:, half + 1:].any() and (m1[:, :half - 1] == m0[:, :half - 1]).all() and m0[:, half + 1:].any()
try:
    fc.remove_background(os.path.join(tmp, 'a.png'), os.path.join(tmp, 'o5c'), erase=[[0.5, 0.0, 1.2, 1.0]])
    raise AssertionError('an erase box outside the picture was accepted')
except ValueError:
    pass

# 5b a kept part's sides are straightened: a slab with one corner rounded off (lost in shadow) comes back a rectangle;
# an L-shaped part is not four-sided and stays as it came
slab = np.zeros((120, 100), bool)
slab[20:100, 30:70] = True
yy, xx = np.mgrid[84:100, 54:70]
slab[84:100, 54:70] = (yy - 84) ** 2 + (xx - 54) ** 2 <= 15 ** 2  # the bottom right corner rounded off
q, how = fc.straight_part(slab)
assert how == 'quad' and q[20:100, 30:70].mean() > 0.97 and q.sum() <= 1.05 * 80 * 40, (how, int(q.sum()))
ell = np.zeros((100, 100), bool)
ell[10:90, 10:30] = True
ell[70:90, 10:90] = True
assert fc.straight_part(ell)[1] == 'kept'
tri = np.fromfunction(lambda y, x: (y >= 20) & (y <= 80) & (x >= 10) & (x - 10 <= (y - 20) * 1.3), (100, 100))  # three-sided: its own outline
q, how = fc.straight_part(tri)
assert how == 'hull' and abs(int(q.sum()) - int(tri.sum())) <= 0.06 * tri.sum(), (how, int(q.sum()), int(tri.sum()))

# 6 the command line always leaves its answer file, success or failure
out = os.path.join(tmp, 'ans.json')
py = os.path.join(os.path.dirname(sys.executable), 'python.exe')
p = subprocess.run([py if os.path.isfile(py) else sys.executable, os.path.join(HERE, 'furnimaker_cutout.py'), os.path.join(tmp, 'a.png'), out, '--out-dir', os.path.join(tmp, 'o6')],
                   capture_output=True, text=True)
assert p.returncode == 0 and json.load(open(out))['ok'], p.stdout + p.stderr
subprocess.run([sys.executable, os.path.join(HERE, 'furnimaker_cutout.py'), os.path.join(tmp, 'f.png'), out], capture_output=True, text=True)
assert json.load(open(out))['ok'] is False
print('furnimaker cut-out command self-check ok')
