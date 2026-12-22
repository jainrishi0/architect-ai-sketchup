"""Background remover: any picture -> the same picture with a transparent background, on this computer (nothing is uploaded).

Uses FurniMaker's own cut-out (furnimaker_mesh.prepare_image): SAM 2.1 when it is there, a local rembg model, else the cut of a
plain backdrop from the picture's own border. A picture that already has transparency keeps it. Runs in the FurniMaker
environment on A: as a separate process, started by the extension (`image_remove_background`).

    python furnimaker_cutout.py PICTURE OUT.json [--out-dir DIR] [--crop X0 Y0 X1 Y1]

--include: a box round a part the cut-out missed (a glossy or mirror panel); repeatable. The subject's own pixels inside it are
filled by their bounding rectangle.
--crop: a box round the subject, fractions of the picture; the cut-out is made inside it and everything outside becomes
transparent (the result keeps the picture's size, so it lines up with the original).
OUT.json: {"ok", "png", "mask", "how", "share", "size", "warning"?} or {"ok": false, "error"}. Writes <name>_cutout.png
and <name>_mask.png in the output folder, replacing earlier ones of the same name.
"""
import argparse
import json
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MAX_PIXELS = 80_000_000


def birefnet_mask(rgb, boost=False):
    """BiRefNet's soft mask of the picture's subject (tools/ai_models/birefnet_run.py, run in the TRELLIS.2 environment that has
    its libraries; weights on A:, MIT licence, on this computer): a PIL 'L' mask the picture's size, or None when it is not
    installed or fails (the other cut-outs then take over). boost: the contrast-stretched second look, for a subject close to a
    plain backdrop in tone (on a busy picture it also picks up dark clutter, so it is not used there). BIREFNET_PYTHON overrides
    the interpreter."""
    import subprocess

    from PIL import Image

    here = os.path.dirname(os.path.abspath(__file__))
    script = next((os.path.abspath(os.path.join(d, 'birefnet_run.py')) for d in (os.environ.get('ARCHITECT_AI_TOOLS'), os.path.join(here, '..', '..', '..', 'tools', 'ai_models'))
                   if d and os.path.isfile(os.path.join(d, 'birefnet_run.py'))), None)
    py = os.environ.get('BIREFNET_PYTHON') or os.path.join(os.environ.get('TRELLIS2_ROOT') or 'A:/AI_MODELS/trellis2', '.venv', 'Scripts', 'python.exe')
    if not (script and os.path.isfile(py)):
        return None
    with tempfile.TemporaryDirectory(prefix='fm_bir_') as d:
        src, out = os.path.join(d, 'in.png'), os.path.join(d, 'mask.png')
        rgb.save(src)
        try:
            r = subprocess.run([py, script, '--in', src, '--out', out] + ([] if boost else ['--plain']), capture_output=True, text=True, timeout=300,
                               creationflags=0x08000000 if os.name == 'nt' else 0)
            res = json.loads((r.stdout.strip().splitlines() or ['{}'])[-1])
        except Exception as e:  # not installed, timed out, unreadable answer: the other cut-outs take over
            print(f'BiRefNet unavailable ({type(e).__name__}: {e})')
            return None
        if not res.get('ok'):
            print(f"BiRefNet failed: {res.get('error')}")
            return None
        m = Image.open(out).convert('L')
        m.load()
    return m


def _centre(alpha):
    """How much of the middle fifth of a mask is kept (0-1)."""
    h, w = alpha.shape
    return float((alpha[int(h * 0.4):int(h * 0.6), int(w * 0.4):int(w * 0.6)] > 127).mean())


def _ring(alpha):
    """How much of the outer band of a mask (the box's edge) is kept: a cut that took the backdrop keeps most of it."""
    h, w = alpha.shape
    b = max(1, int(min(h, w) * 0.06))
    band = np.ones((h, w), bool)
    band[b:h - b, b:w - b] = False
    return float((alpha[band] > 127).mean())


def include_hull(alpha, boxes):
    """Parts of the subject the cut-out took for background (a mirror or glossy panel reflects the room, so it looks like the room):
    inside each box the owner drew (fractions x0 y0 x1 y1 of the whole picture) the subject's own pixels are joined by their bounding
    rectangle, so a metal table's panel between its legs and its top is filled down to the floor. Returns the new alpha and how many boxes did anything."""
    from PIL import Image, ImageDraw

    h, w = alpha.shape
    out, used = alpha.copy(), 0
    for x0, y0, x1, y1 in boxes:
        bx0, by0, bx1, by1 = round(x0 * w), round(y0 * h), round(x1 * w), round(y1 * h)
        ys, xs = np.nonzero(alpha[by0:by1, bx0:bx1] > 127)
        if len(xs) < 10:
            continue
        filled = np.zeros((h, w), bool)  # the subject's own bounding rectangle inside the box: a panel is a flat slab down to the floor
        filled[by0 + ys.min():by0 + ys.max() + 1, bx0 + xs.min():bx0 + xs.max() + 1] = True
        if (filled & (out <= 127)).any():
            out[filled & (out <= 127)] = 255
            used += 1
    return out, used


def sam_parts(rgb, boxes):
    """SAM 2.1's mask of the part inside each box (fractions x0 y0 x1 y1): its true outline, where the bounding rectangle of
    include_hull also takes what lies between (the carpet seen past a leg). One bool array per box, None for a box SAM found
    nothing in; None when SAM is not installed or fails (the rectangles then take over)."""
    import subprocess

    from PIL import Image

    import furnimaker_mesh as fm

    script = fm.sam_script()
    if not script:
        return None
    w, h = rgb.size
    px = [[b[0] * w, b[1] * h, b[2] * w, b[3] * h] for b in boxes]
    with tempfile.TemporaryDirectory(prefix='fm_part_') as d:
        src, pj = os.path.join(d, 'in.png'), os.path.join(d, 'p.json')
        rgb.save(src)
        with open(pj, 'w', encoding='utf-8') as f:
            json.dump({'prompts': [{'name': f'part{i}', 'box': b} for i, b in enumerate(px)]}, f)
        py = os.path.join(os.path.dirname(sys.executable), 'python.exe')  # pythonw has no stdout for the tool's JSON answer
        try:
            r = subprocess.run([py if os.path.isfile(py) else sys.executable, script, '--in', src, '--prompts', pj, '--out-dir', d], capture_output=True,
                               text=True, timeout=300, creationflags=0x08000000 if os.name == 'nt' else 0)
            res = json.loads((r.stdout.strip().splitlines() or ['{}'])[-1])
            if not res.get('ok'):
                raise RuntimeError(res.get('error') or f'exit {r.returncode}')
            out = []
            for b, m in zip(px, res['masks']):
                a = np.asarray(Image.open(m['mask']).convert('L')) > 127
                clip = np.zeros_like(a)  # the part is what lies in the drawn box, never what SAM joined to it outside
                x0, y0, x1, y1 = (max(0, int(b[0]) - 2), max(0, int(b[1]) - 2), int(b[2]) + 3, int(b[3]) + 3)
                clip[y0:y1, x0:x1] = a[y0:y1, x0:x1]
                out.append(clip if clip.sum() >= 12 else None)
            return out
        except Exception as e:
            print(f'SAM parts unavailable ({type(e).__name__}: {e})')
            return None


def _envelope(t, v, sign):
    """Line v = a*t + b along the outer side of the points (sign +1: larger v is outside): the edge of their convex hull on
    that side that the most points lie on. A shadow or a soft model edge only ever eats a part inward, so the longest straight
    outer run is the part's real edge, and a rounded-off corner does not tilt it."""
    t, v = np.asarray(t, float), np.asarray(v, float) * sign
    order = np.argsort(t)
    t, v = t[order], v[order]
    hull = []  # upper hull, monotone chain
    for p in zip(t, v):
        while len(hull) >= 2 and (hull[-1][0] - hull[-2][0]) * (p[1] - hull[-2][1]) - (hull[-1][1] - hull[-2][1]) * (p[0] - hull[-2][0]) >= 0:
            hull.pop()
        hull.append(p)
    best, line = -1, (0.0, float(v.max()))
    for (t0, v0), (t1, v1) in zip(hull, hull[1:]):
        if t1 - t0 < 1e-9:
            continue
        a = (v1 - v0) / (t1 - t0)
        b = v0 - a * t0
        n = int((np.abs(v - (a * t + b)) <= 1.2).sum())
        if n > best:
            best, line = n, (a, b)
    if best < 0.5 * len(t):  # no straight run holds half the side (a corner rounded off in shadow): level or plumb, at its outer extent
        ext = float(np.percentile(v, 97))
        if (v >= ext - 3).mean() < 0.2:  # nor does it sit at its extent: the part has no side here (a three-sided part)
            return None
        line = (0.0, ext)
    return line[0] * sign, line[1] * sign


def _fill(polys, w, h, k=4):
    """Polygons (each a list of pixel points) as one soft 0-255 mask: drawn k times larger and reduced, so a slanted edge is
    smooth, not stepped. Drawn together, so two that share an edge leave no half-transparent seam between them."""
    from PIL import Image, ImageDraw

    im = Image.new('L', (w * k, h * k), 0)
    for pts in polys:
        ImageDraw.Draw(im).polygon([(x * k, y * k) for x, y in pts], fill=255)
    return np.asarray(im.resize((w, h), Image.BOX))


def straight_part(m, soft=False):
    """A part's mask with straight sides: the four-sided shape through its outer edges when the part is one (a leg, a panel),
    else the mask as it is. Returns (mask, how); soft: the mask as 0-255 with smooth edges, for the cut-out's alpha."""
    out = (lambda q, s: s) if soft else (lambda q, s: q)
    as_is = m.astype(np.uint8) * 255 if soft else m
    ys, xs = np.nonzero(m)
    if len(ys) < 30:
        return as_is, 'small'
    rows, cols = np.unique(ys), np.unique(xs)
    lo_x = np.array([xs[ys == r].min() for r in rows]); hi_x = np.array([xs[ys == r].max() for r in rows])
    lo_y = np.array([ys[xs == c].min() for c in cols]); hi_y = np.array([ys[xs == c].max() for c in cols])
    L = _envelope(rows, lo_x, -1); R = _envelope(rows, hi_x, +1)   # x = a*y + b
    T = _envelope(cols, lo_y, -1); B = _envelope(cols, hi_y, +1)   # y = a*x + b
    def meet(side, cap):  # x = a1*y + b1 with y = a2*x + b2
        a1, b1 = side; a2, b2 = cap
        d = 1 - a1 * a2
        if abs(d) < 1e-6:
            return None
        y = (a2 * b1 + b2) / d
        return (a1 * y + b1, y)
    h, w = m.shape
    pts = None if None in (L, R, T, B) else [meet(L, T), meet(R, T), meet(R, B), meet(L, B)]
    if pts is None or None in pts:  # not four-sided: its convex outline when it is convex (a triangle), else as it came
        from scipy.spatial import ConvexHull

        p = np.column_stack([xs, ys])
        s = _fill([[(float(x) + 0.5, float(y) + 0.5) for x, y in p[ConvexHull(p).vertices]]], w, h)
        q = s > 127
        return (out(q, s), 'hull') if q.sum() <= 1.15 * m.sum() else (as_is, 'kept')
    s = _fill([[(p[0] + 0.5, p[1] + 0.5) for p in pts]], w, h).copy()
    box = np.zeros((h, w), bool)  # never past the part's own extents: two nearly parallel sides meet far away
    box[max(0, ys.min() - 2):ys.max() + 3, max(0, xs.min() - 2):xs.max() + 3] = True
    s[~box] = 0
    q = s > 127
    inter, union = (q & m).sum(), (q | m).sum()
    return (out(q, s), 'quad') if union and inter / union >= 0.72 and q.sum() <= 1.5 * m.sum() else (as_is, 'kept')


def add_polygons(alpha, polys):
    """Parts no pixel of the cut-out kept (a thin rail, a mesh tray): each polygon the owner drew (flat fractions x1 y1 x2 y2 ...
    of the whole picture, 3 or more points) is added to the subject."""
    h, w = alpha.shape
    for p in polys:
        if len(p) < 6 or len(p) % 2 or not all(0 <= v <= 1 for v in p):
            raise ValueError(f'add {p}: 3 or more points as fractions 0-1: x1 y1 x2 y2 x3 y3 ...')
    # pixel centres: a point at fraction 0 or 1 is the first or last pixel's middle
    return np.maximum(alpha, _fill([[(p[i] * (w - 1) + 0.5, p[i + 1] * (h - 1) + 0.5) for i in range(0, len(p), 2)] for p in polys], w, h))


def tidy_alpha(alpha):
    """The cut-out's own soft mask, cleaned where it was clearly wrong: small gaps closed (padded, so the picture's edge is
    not eaten), islands under 1 % of the biggest piece removed, holes under 1 % of the subject filled. Pixels the cleaning did
    not touch keep their own alpha (glass, sheer cloth and fine edges stay soft)."""
    from scipy import ndimage as ndi

    h, w = alpha.shape
    m = alpha > 127
    if not m.any():
        return alpha
    r = int(np.clip(min(h, w) // 150, 2, 12))
    padded = ndi.binary_closing(np.pad(m, r, mode='edge'), structure=np.ones((3, 3)), iterations=r)
    closed = padded[r:r + h, r:r + w]
    lab, n = ndi.label(closed)
    sizes = np.bincount(lab.ravel(), minlength=n + 1)[1:]
    keep_ids = np.zeros(n + 1, bool)
    keep_ids[1:] = sizes >= max(0.01 * sizes.max(), 0.001 * h * w if sizes.max() > 0.001 * h * w else 0)
    final = keep_ids[lab]
    holes, hn = ndi.label(~final)
    if hn:
        hs = np.bincount(holes.ravel(), minlength=hn + 1)
        on_edge = np.zeros(hn + 1, bool)
        for side in (holes[0], holes[-1], holes[:, 0], holes[:, -1]):
            on_edge[np.unique(side)] = True
        fill = np.zeros(hn + 1, bool)
        fill[1:] = (hs[1:] < 0.01 * int(final.sum())) & ~on_edge[1:]
        final = final | fill[holes]
    out = alpha.copy()
    out[m & ~final] = 0  # an island the cleaning removed
    out[final & ~m] = 255  # a gap or a hole the cleaning filled
    return out


def _normalised(src):
    """The picture as 8-bit RGBA (16-bit greys scaled, palettes with transparency opened), and whether it carried transparency."""
    from PIL import Image

    if src.mode.startswith('I') or src.mode == 'F':  # 16- and 32-bit greys: scaled to 8 bits, never clipped to white
        a = np.asarray(src).astype(np.float64)
        src = Image.fromarray((a / (257.0 if a.max() > 255 else 1.0)).clip(0, 255).astype('uint8'))
    rgba = src.convert('RGBA')
    own = float((np.asarray(rgba.getchannel('A')) < 250).mean()) > 0.01
    return rgba, own


def remove_background(photo, out_dir, crop=None, include=None, add=None, erase=None):
    """Writes <name>_cutout.png (RGBA) and <name>_mask.png (white = subject) in out_dir; returns the answer dict."""
    from PIL import Image, ImageOps

    import furnimaker_mesh as fm

    name = os.path.splitext(os.path.basename(photo))[0]
    try:
        with Image.open(photo) as probe:
            if probe.width * probe.height > MAX_PIXELS:
                raise ValueError('the picture is too large (over 80 megapixels)')
        src = ImageOps.exif_transpose(Image.open(photo))
        src.load()
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f'{os.path.basename(photo)} is not a readable picture ({type(e).__name__})') from e
    rgba, own = _normalised(src)
    W, H = rgba.size
    box = None
    if crop:
        x0, y0, x1, y1 = crop
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            raise ValueError(f'crop {crop}: fractions 0-1, left < right, top < bottom')
        box = (round(x0 * W), round(y0 * H), round(x1 * W), round(y1 * H))
    note = None
    if own:  # already cut out: its own transparency is the answer (inside the box, when there is one)
        cut, how = (rgba.crop(box) if box else rgba), 'photo'
    else:
        rgb = rgba.convert('RGB')
        if float(np.asarray(rgb.convert('L')).std()) < 2:
            raise ValueError('there is no subject: the picture is one flat colour (nothing to tell from a background)')
        region = rgb.crop(box) if box else rgb
        try:
            plain = fm.border_is_plain(region)
        except Exception:
            plain = False
        bm = birefnet_mask(region, boost=plain)  # the best cut-out first: it finds the subject on a busy picture too
        if bm is not None and 0.005 < float((np.asarray(bm) > 127).mean()) < 0.995:
            cut, how = region.convert('RGBA'), 'birefnet'
            cut.putalpha(bm)
        else:
            with tempfile.TemporaryDirectory(prefix='fm_cut_') as d:
                tmp = os.path.join(d, 'in.png')
                rgb.save(tmp)
                cut, how = fm.prepare_image(tmp, crop=list(crop) if crop else None)  # the box, the other cut-outs
        if how != 'birefnet' and crop and _centre(np.asarray(cut.getchannel('A'))) < 0.5:
            # a drawn box on a plain backdrop: SAM, given the whole box, can take the backdrop for the subject. Only a mask
            # that kept most of the box's edge did that; a hollow subject (an open chair back, a ring) is left as it came.
            if _ring(np.asarray(cut.getchannel('A'))) > 0.5:
                try:
                    region = rgb.crop(box)
                    alt = fm.border_cutout(region) if fm.border_is_plain(region) else None
                except ValueError:
                    alt = None
                if alt is not None and _centre(np.asarray(alt.getchannel('A'))) >= 0.5:
                    cut, how = alt, 'border'
            if how != 'border':
                note = 'the middle of the box came out transparent: check the result, or draw the box tighter round the subject'
        if how != 'birefnet':  # BiRefNet's mask is clean and soft as it is; the others are tidied
            cut = cut.copy()
            cut.putalpha(Image.fromarray(tidy_alpha(np.asarray(cut.getchannel('A'))), 'L'))
    if box:  # back onto a canvas the picture's size, so the mask lines up with the original
        full = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        full.paste(cut, box[:2])
        cut = full
    for b in erase or []:  # areas the owner marked as not the piece (a leg's side face in a front view, a shadow kept by mistake)
        if not (len(b) == 4 and 0 <= b[0] < b[2] <= 1 and 0 <= b[1] < b[3] <= 1):
            raise ValueError(f'erase {b}: fractions 0-1 as x0 y0 x1 y1, left < right, top < bottom')
    if erase:  # before the kept and added parts: a part marked inside an erased area stays
        al = np.asarray(cut.getchannel('A')).copy()
        for b in erase:
            al[round(b[1] * H):round(b[3] * H), round(b[0] * W):round(b[2] * W)] = 0
        cut = cut.copy()
        cut.putalpha(Image.fromarray(al, 'L'))
    if include and how != 'photo':
        for b in include:
            if not (len(b) == 4 and 0 <= b[0] < b[2] <= 1 and 0 <= b[1] < b[3] <= 1):
                raise ValueError(f'include {b}: fractions 0-1 as x0 y0 x1 y1, left < right, top < bottom')
        new, used = np.asarray(cut.getchannel('A')).copy(), 0
        parts = sam_parts(rgb, include) or [None] * len(include)
        for b, part in zip(include, parts):
            if part is not None:  # the part's own outline
                new = np.maximum(new, straight_part(part, soft=True)[0])  # its sides straightened when it is a four-sided part
                used += 1
            else:  # SAM found nothing there, or is not installed: the bounding rectangle of what was kept inside the box
                new, n = include_hull(new, [b])
                used += n
        cut = cut.copy()
        cut.putalpha(Image.fromarray(new, 'L'))
        if not used:
            note = (note + '; ' if note else '') + 'the include box found no subject to join: draw it over the part, touching what was kept'
    if add and how != 'photo':
        cut = cut.copy()
        cut.putalpha(Image.fromarray(add_polygons(np.asarray(cut.getchannel('A')), add), 'L'))
    alpha = np.asarray(cut.getchannel('A'))
    share = float((alpha > 127).mean())
    if share < 0.005:
        raise ValueError('nothing of a subject was found: draw a box round it (crop) or use a picture where it stands out')
    os.makedirs(out_dir, exist_ok=True)
    png, mask = (os.path.join(out_dir, f'{name}_{k}.png') for k in ('cutout', 'mask'))
    cut.save(png)
    Image.fromarray(((alpha > 127) * 255).astype('uint8'), 'L').save(mask)
    res = {'ok': True, 'png': png, 'mask': mask, 'how': how, 'share': round(share, 4), 'size': list(cut.size)}
    if note:
        res['warning'] = note
    if share > 0.97 and not crop and how != 'photo':
        res['warning'] = 'almost the whole picture was kept: no background was told apart; draw a box round the subject (crop)'
    return res


def _write_answer(path, res):
    """The answer file, written whole before it appears (the extension polls for it)."""
    tmp = path + '.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(res, f)
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('photo')
    ap.add_argument('out')
    ap.add_argument('--out-dir')
    ap.add_argument('--crop', type=float, nargs=4)
    ap.add_argument('--add', type=float, nargs='+', action='append', help='a polygon (x1 y1 x2 y2 x3 y3 ... fractions) round a part nothing kept: a thin rail, a mesh tray')
    ap.add_argument('--erase', type=float, nargs=4, action='append', help='a box round an area that is not the piece: made transparent')
    ap.add_argument('--include', type=float, nargs=4, action='append', help='a box round a part the cut-out missed (a mirror or glossy panel)')
    a = ap.parse_args(argv)
    try:
        res = remove_background(a.photo, a.out_dir or os.path.dirname(os.path.abspath(a.out)), a.crop, a.include, a.add, a.erase)
    except Exception as e:  # always an answer file: the extension waits on it
        res = {'ok': False, 'error': str(e) if isinstance(e, ValueError) else f'{type(e).__name__}: {e}'}
    _write_answer(a.out, res)
    print(json.dumps(res))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
