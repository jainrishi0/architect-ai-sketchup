"""Image to CAD: a raster plan drawing (PNG / JPEG, dark lines on a light page) becomes an editable DXF.

Local only, classical image work (numpy, scipy, shapely): no cloud, no vision model. What it reads is horizontal and vertical
strokes: thick ones become wall outlines (closed LWPOLYLINEs, corners merged), thin ones LINEs. Everything else (curves, door
swings, text, hatching, diagonals) is counted, boxed on its own layer and left out of the "explained" share, never dropped
silently. Scale is never guessed: without one the DXF is in pixel units and says so.

CLI:  .venv\\Scripts\\python -m architect_engine.image_to_cad plan.png [--mm-per-px 12.5 | --known-mm 3000 --known-px 240 |
      --overall-width-mm 12000] [--out DIR]
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

MAX_SIDE = 6000  # a larger picture is shrunk to this before reading (the answer scales back to the original pixels)
LAYERS = {"A-WALL": 7, "A-LINE": 8, "A-UNCLASSIFIED": 1}
BOX_LIMIT = 500  # unclassified boxes written to the DXF (all are counted in the report)
LIMITS = ("Reads horizontal and vertical strokes only. Arcs (door swings), text, hatching, diagonals and furniture are not "
          "vectorised; they are counted and boxed on A-UNCLASSIFIED. Perspective photos, coloured renders and hand sketches "
          "are not read. Rooms are counted only where the walls close (a door gap opens a room).")


def _noop(progress, message=""):
    pass


def _load(path):
    try:
        from PIL import Image
    except ImportError as e:  # the engine's own environment lacks it
        raise ValueError("Pillow is not installed in the engine (pip install pillow)") from e
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"No such picture: {path}")
    try:
        im = Image.open(p)
        im.load()
    except Image.DecompressionBombError as e:
        raise ValueError(f"{p.name} is far too large to read as a plan picture") from e
    except Exception as e:
        raise ValueError(f"{p.name} is not a readable PNG or JPEG picture") from e
    from PIL import ImageOps

    im = ImageOps.exif_transpose(im)  # a phone photo or scan saved sideways stands up
    if im.mode.startswith("I"):  # 16-bit and 32-bit greys: scaled to 8 bits, never clipped to white
        a = np.asarray(im).astype(np.float64)
        im = Image.fromarray((a / (257.0 if a.max() > 255 else 1.0)).clip(0, 255).astype("uint8"))
    if im.mode in ("RGBA", "LA", "P"):
        rgba = im.convert("RGBA")
        page = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        page.alpha_composite(rgba)
        im = page
    return im.convert("L"), p


def _otsu(gray):
    hist = np.bincount(gray.ravel(), minlength=256).astype(float)
    total = hist.sum()
    sum_all = (hist * np.arange(256)).sum()
    wb = sb = 0.0
    best, thr = -1.0, 127
    for t in range(256):
        wb += hist[t]
        if wb == 0:
            continue
        wf = total - wb
        if wf == 0:
            break
        sb += t * hist[t]
        between = wb * wf * (sb / wb - (sum_all - sb) / wf) ** 2
        if between > best:
            best, thr = between, t
    return thr


def _opening_1d(ink, length, axis):
    """Opening by a straight line of `length` pixels along `axis` (1 = horizontal runs, 0 = vertical): linear time."""
    u = ink.astype(np.uint8)
    return ndi.maximum_filter1d(ndi.minimum_filter1d(u, length, axis=axis), length, axis=axis).astype(bool)


def _scale(params, ink_width_px):
    """(mm per original pixel or None, how it was given). Never guessed."""
    p = params or {}

    def num(k):
        v = p.get(k)
        if v in (None, ""):
            return None
        try:
            v = float(v)
        except (TypeError, ValueError) as e:
            raise ValueError(f"{k} must be a number") from e
        if not (v > 0 and math.isfinite(v)):
            raise ValueError(f"{k} must be above zero")
        return v

    given = [bool(num("mm_per_px")), bool(num("known_mm") or num("known_px")), bool(num("overall_width_mm"))]
    if sum(given) > 1:
        raise ValueError("Give one scale only: mm_per_px, or known_mm with known_px, or overall_width_mm")

    if num("mm_per_px"):
        return num("mm_per_px"), "mm_per_px"
    if num("known_mm") or num("known_px"):
        if not (num("known_mm") and num("known_px")):
            raise ValueError("known_mm and known_px go together: one measured length in the picture")
        return num("known_mm") / num("known_px"), "known_mm / known_px"
    if num("overall_width_mm"):
        return num("overall_width_mm") / ink_width_px, "overall_width_mm"
    return None, "none"


def _components(mask, horizontal):
    """Straight strokes of a run mask: (x0, y0, x1, y1 exclusive ends in pixels, thickness, length). A piece that does not
    fill its own box (a slanted band, a thick curve) is not straight: it is cleared from the mask, so it stays unexplained."""
    lab, n = ndi.label(mask, structure=[[0, 1, 0], [1, 1, 1], [0, 1, 0]])
    out = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        ys, xs = sl
        here = lab[sl] == i
        area = int(here.sum())
        x0, x1, y0, y1 = xs.start, xs.stop, ys.start, ys.stop
        if area < 0.85 * (x1 - x0) * (y1 - y0):
            mask[sl][here] = False
            continue
        length = (x1 - x0) if horizontal else (y1 - y0)
        out.append((x0, y0, x1, y1, area / max(length, 1), length))
    return out


def vectorise(image, out_dir=None, params=None, progress=_noop):
    """Read a plan picture and write <name>.dxf, <name>_overlay.png and <name>_report.json beside it (or in out_dir)."""
    import ezdxf

    progress(0.05, "reading the picture")
    from PIL import Image

    gray_im, path = _load(image)
    w0, h0 = gray_im.size
    down = max(1.0, max(w0, h0) / MAX_SIDE)
    if down > 1.0:
        gray_im = gray_im.resize((round(w0 / down), round(h0 / down)), Image.LANCZOS)
    gray = np.asarray(gray_im)
    h, w = gray.shape
    ink = gray <= _otsu(gray)
    if ink.mean() > 0.5:  # light lines on a dark page
        ink = ~ink
    if ink.sum() < 50:
        raise ValueError(f"{path.name}: no drawing found (a blank page?)")
    if ink.mean() > 0.4:
        raise ValueError(f"{path.name}: this is not a line drawing (too much of the page is dark: a photo or a render?)")
    raw_ink = int(ink.sum())
    ink = ndi.binary_opening(ink, structure=np.ones((2, 2))) | _opening_1d(ink, 3, 1) | _opening_1d(ink, 3, 0)  # specks out, thin lines kept
    if ink.sum() < 50:
        raise ValueError(f"{path.name}: no drawing found (only specks)")
    cleaned_away = 1 - ink.sum() / raw_ink
    xs_any = np.where(ink.any(axis=0))[0]
    ys_any = np.where(ink.any(axis=1))[0]
    ink_w_orig = (xs_any.max() - xs_any.min() + 1) * down
    mm_per_px, how = _scale(params, ink_w_orig)
    scaled = mm_per_px is not None
    k = (mm_per_px if scaled else 1.0) * down  # internal pixel to drawing unit (mm, or pixels of the original)

    progress(0.25, "finding straight strokes")
    run = max(13, int(0.03 * min(h, w))) | 1  # odd: an even window shifts every stroke a pixel
    hs, vs = _opening_1d(ink, run, 1), _opening_1d(ink, run, 0)
    wall_px = max(4.0, 0.005 * max(h, w))
    walls, lines = [], []
    comps = [(True, _components(hs, True)), (False, _components(vs, False))]  # (clears what is not straight from hs / vs)
    for horizontal, found in comps:
        for x0, y0, x1, y1, thick, length in found:
            if thick >= wall_px:
                walls.append(box(x0, y0, x1, y1))
            elif horizontal:
                lines.append(((x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)))
            else:
                lines.append((((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)))

    progress(0.55, "joining walls")
    polys, tiny_walls = [], 0
    if walls:
        merged = unary_union([r.buffer(0.6, join_style=2) for r in walls]).buffer(-0.6, join_style=2).simplify(0.5)
        every = [g for g in getattr(merged, "geoms", [merged]) if isinstance(g, Polygon)]
        polys = [g for g in every if g.area > 4]
        tiny_walls = len(every) - len(polys)

    progress(0.7, "counting what is left")
    covered = ndi.binary_dilation(hs | vs, iterations=2)
    explained = float((ink & covered).sum() / ink.sum())
    left = ink & ~covered
    # the rest grouped by closeness (letters make a word, a swing's strokes make one piece), each group boxed with its ink
    lab, n = ndi.label(ndi.binary_dilation(left, iterations=max(3, run // 10)), structure=np.ones((3, 3)))
    ink_per = ndi.sum(left, lab, index=np.arange(1, n + 1)) if n else []
    boxes, specks, speck_ink = [], 0, 0
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        area = int(ink_per[i - 1])
        if area < 20:  # a few stray pixels: counted, with their ink, never boxed
            specks += 1
            speck_ink += area
        else:
            boxes.append((sl[1].start, sl[0].start, sl[1].stop, sl[0].stop, area))

    progress(0.8, "writing the DXF")
    out = Path(out_dir) if out_dir else path.parent / f"{path.stem}_cad"
    out.mkdir(parents=True, exist_ok=True)
    stem = path.stem

    def pt(x, y):  # internal pixel (y down) to drawing units (y up)
        return (x * k, (h - y) * k)

    doc = ezdxf.new("R2018", units=4 if scaled else 0)
    if not scaled:
        doc.header["$INSUNITS"] = 0
    for name, colour in LAYERS.items():
        doc.layers.add(name, color=colour)
    msp = doc.modelspace()
    rooms = []
    for g in polys:
        msp.add_lwpolyline([pt(*c) for c in g.exterior.coords[:-1]], close=True, dxfattribs={"layer": "A-WALL"})
        for hole in g.interiors:
            msp.add_lwpolyline([pt(*c) for c in hole.coords[:-1]], close=True, dxfattribs={"layer": "A-WALL"})
            hp = Polygon(hole)
            bx0, by0, bx1, by1 = hp.bounds
            lo, hi = pt(bx0, by1), pt(bx1, by0)  # y up, as the DXF
            rooms.append({"area_m2": round(hp.area * k * k / 1e6, 3) if scaled else None, "bbox": [round(v, 1) for v in (*lo, *hi)]})
    for a, b in lines:
        msp.add_line(pt(*a), pt(*b), dxfattribs={"layer": "A-LINE"})
    for x0, y0, x1, y1, _ in sorted(boxes, key=lambda b: -b[4])[:BOX_LIMIT]:
        msp.add_lwpolyline([pt(x0, y0), pt(x1, y0), pt(x1, y1), pt(x0, y1)], close=True, dxfattribs={"layer": "A-UNCLASSIFIED"})
    dxf = out / f"{stem}.dxf"
    doc.saveas(dxf)

    progress(0.9, "drawing the overlay")
    overlay = out / f"{stem}_overlay.png"
    _overlay(gray_im, polys, lines, boxes, overlay)

    allx = [c[0] for g in polys for c in g.exterior.coords] + [p[0] for a, b in lines for p in (a, b)]
    ally = [c[1] for g in polys for c in g.exterior.coords] + [p[1] for a, b in lines for p in (a, b)]
    bbox = [*pt(min(allx), max(ally)), *pt(max(allx), min(ally))] if allx else None
    wall_area = sum(g.area for g in polys) * k * k / 1e6 if scaled else None
    warnings = []
    if not scaled:
        warnings.append("No scale given: the DXF is in pixels of the picture (units unset). Give mm_per_px, known_mm with known_px, or overall_width_mm.")
    if not polys and not lines:
        warnings.append("No straight horizontal or vertical strokes found.")
    if explained < 0.6:
        warnings.append(f"Only {explained:.0%} of the ink is explained by straight strokes: the drawing has curves, hatching or diagonals this version does not read.")
    rep = {
        "ok": True, "image": str(path), "image_px": [w0, h0], "dxf": str(dxf), "overlay": str(overlay),
        "scaled": scaled, "units": "mm" if scaled else "pixels", "mm_per_px": round(mm_per_px, 6) if scaled else None, "scale_source": how,
        "walls": len(polys), "lines": len(lines), "rooms": rooms, "rooms_found": len(rooms), "walls_dropped_tiny": tiny_walls, "wall_area_m2": round(wall_area, 3) if scaled else None,
        "unclassified_boxes": len(boxes), "boxes_omitted": max(0, len(boxes) - BOX_LIMIT), "ink_removed_by_cleaning": round(cleaned_away, 5), "specks_dropped": specks, "ink_in_specks": round(speck_ink / ink.sum(), 5), "ink_explained": round(explained, 4),
        "bbox": [round(v, 2) for v in bbox] if bbox else None, "warnings": warnings, "limits": LIMITS,
    }
    (out / f"{stem}_report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    rep["report"] = str(out / f"{stem}_report.json")
    progress(1.0, "done")
    return rep


def _overlay(gray_im, polys, lines, boxes, path):
    from PIL import Image, ImageDraw

    base = Image.blend(gray_im.convert("RGB"), Image.new("RGB", gray_im.size, (255, 255, 255)), 0.55)
    d = ImageDraw.Draw(base)
    for x0, y0, x1, y1, _ in boxes:
        d.rectangle([x0, y0, x1, y1], outline=(0, 160, 60), width=2)
    for a, b in lines:
        d.line([a, b], fill=(0, 90, 220), width=2)
    for g in polys:
        for ring in [g.exterior, *g.interiors]:
            d.line([*ring.coords], fill=(220, 0, 0), width=2)
    base.save(path)


def summary(rep):
    s = (f"{rep['walls']} wall outline(s), {rep['lines']} line(s), {rep['rooms_found']} closed room(s); "
         f"{rep['ink_explained']:.0%} of the ink explained, {rep['unclassified_boxes']} piece(s) left on A-UNCLASSIFIED"
         + (f" ({rep['boxes_omitted']} smaller ones counted but not drawn)" if rep["boxes_omitted"] else "") + ". "
         + (f"Scale {rep['mm_per_px']} mm per pixel ({rep['scale_source']})." if rep["scaled"] else "UNSCALED: the DXF is in pixels."))
    return s + " " + " ".join(rep["warnings"])


def job(params, report):
    img = params.get("image") or ""
    if not img:
        raise ValueError("Give the picture: image = path of a PNG or JPEG")
    return vectorise(img, params.get("dir") or None, params, report)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    prm, out = {}, None
    flags = {"--mm-per-px": "mm_per_px", "--known-mm": "known_mm", "--known-px": "known_px", "--overall-width-mm": "overall_width_mm"}
    i = 1
    while i < len(a):
        if a[i] in flags:
            prm[flags[a[i]]] = a[i + 1]
            i += 2
        elif a[i] == "--out":
            out = a[i + 1]
            i += 2
        else:
            sys.exit(f"unknown option {a[i]}")
    r = vectorise(a[0], out, prm)
    print(summary(r))
    print(r["dxf"])
