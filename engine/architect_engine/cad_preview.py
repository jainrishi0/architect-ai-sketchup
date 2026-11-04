"""Visual inventory preview: the drawing as an SVG with one colour per layer and a legend.

For inspection only (no recognition). Blocks are expanded so their contents appear on their real layers;
arcs, splines and ellipses are flattened for drawing only. The source file is never changed.
"""

import colorsys
import html
from collections import Counter

from .cad_inventory import read

WIDTH = 1600
LEGEND_W = 360
MAX_SEGMENTS = 400_000  # keeps huge drawings renderable; the SVG says when it was truncated


def _colour(i, n):
    r, g, b = colorsys.hls_to_rgb((i / max(n, 1)) % 1.0, 0.42, 0.75)
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def _flatten(e, step, depth=0):
    """(layer, [points]) polylines for drawable entities, expanding blocks up to a safe depth.
    step: max deviation when flattening curves (relative to the drawing size; must be > 0)."""
    from ezdxf import path as ezpath

    t = e.dxftype()
    if t in ("INSERT", "DIMENSION") and depth < 8:  # dimensions are anonymous blocks: lines, arrows, text
        try:
            for v in e.virtual_entities():
                yield from _flatten(v, step, depth + 1)
        except Exception:
            return
        return
    if t in ("TEXT", "MTEXT"):
        yield e.dxf.layer, [tuple(e.dxf.insert)[:2]]
        return
    try:
        paths = list(ezpath.from_hatch(e)) if t == "HATCH" else [ezpath.make_path(e)]
    except Exception:
        return  # unreadable geometry is listed by the quality report
    for pth in paths:
        pts = [(v.x, v.y) for v in pth.flattening(distance=step)] if len(pth) else []
        if not pts and pth.start is not None:
            pts = [(pth.start.x, pth.start.y)]
        if pts:
            yield e.dxf.layer, pts


def preview_svg(path, out_path):
    from ezdxf import bbox

    p, doc, _auditor, _digest = read(path)
    msp = doc.modelspace()
    ext = bbox.extents(msp, fast=True)
    if not ext.has_data:
        raise ValueError("the drawing has no model-space geometry to preview")
    x0, y0 = ext.extmin.x, ext.extmin.y
    w, h = max(ext.size.x, 1e-9), max(ext.size.y, 1e-9)
    scale = (WIDTH - 40) / max(w, h)
    height = max(int(h * scale) + 40, 420)

    shapes, counts, segments, truncated = [], Counter(), 0, False
    step = max(w, h) / (WIDTH * 2)  # half a preview pixel: curves look smooth, point count stays bounded
    for e in msp:
        for layer, pts in _flatten(e, step):
            counts[layer] += 1
            segments += max(len(pts) - 1, 1)
            if segments > MAX_SEGMENTS:
                truncated = True
                break
            shapes.append((layer, pts))
        if truncated:
            break

    layers = sorted(counts, key=str.lower)
    colours = {name: _colour(i, len(layers)) for i, name in enumerate(layers)}

    def xy(pt):
        return f"{(pt[0] - x0) * scale + 20:.2f},{height - ((pt[1] - y0) * scale + 20):.2f}"

    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" '  # scales to any window; viewBox keeps proportions
           f'viewBox="0 0 {WIDTH + LEGEND_W} {height}" font-family="Segoe UI, sans-serif">',
           f'<rect width="100%" height="100%" fill="#ffffff"/>', f"<title>{html.escape(p.name)}</title>"]
    for layer, pts in shapes:
        c = colours[layer]
        if len(pts) == 1:
            svg.append(f'<circle cx="{xy(pts[0]).split(",")[0]}" cy="{xy(pts[0]).split(",")[1]}" r="2.5" fill="{c}"/>')
        else:
            svg.append(f'<polyline points="{" ".join(xy(q) for q in pts)}" fill="none" stroke="{c}" '
                       f'stroke-width="1" vector-effect="non-scaling-stroke"/>')
    lx = WIDTH + 10
    svg.append(f'<rect x="{WIDTH}" y="0" width="{LEGEND_W}" height="{height}" fill="#f6f7f9"/>')
    svg.append(f'<text x="{lx}" y="28" font-size="15" font-weight="700">{html.escape(p.name)}</text>')
    svg.append(f'<text x="{lx}" y="48" font-size="12" fill="#667085">Layers (entities drawn) — inspection only</text>')
    for i, name in enumerate(layers):
        y = 74 + i * 20
        if y > height - 30:
            svg.append(f'<text x="{lx}" y="{y}" font-size="12">… {len(layers) - i} more layers</text>')
            break
        svg.append(f'<rect x="{lx}" y="{y - 10}" width="14" height="10" fill="{colours[name]}"/>')
        svg.append(f'<text x="{lx + 22}" y="{y}" font-size="12">{html.escape(name)} ({counts[name]})</text>')
    if truncated:
        svg.append(f'<text x="20" y="{height - 8}" font-size="13" fill="#c0362c">Preview truncated at '
                   f'{MAX_SEGMENTS} segments — see the inventory for full counts</text>')
    svg.append("</svg>")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg))
    return {"svg": str(out_path), "layers": {n: {"colour": colours[n], "entities": counts[n]} for n in layers},
            "truncated": truncated}
