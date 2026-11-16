"""Native AutoCAD objects for a generated sheet.

The DXF R12 sheets carry plain lines and text (portable, independently
validated). During DWG export, AutoCAD Core Console runs the AutoLISP this
module writes for each sheet. It replaces the stand-in geometry with native
objects:

- dimension chains become DIMLINEAR dimensions in a dimension style "ARCHCAD"
  set to the sheet scale (they measure themselves and update when stretched);
- 45-degree hatch lines become HATCH objects (ANSI31) over the same regions;
- room tags, room numbers and grid bubbles become block references with
  attributes (ROOMTAG, ROOMNUM, GRID), so the values can be extracted with
  DATAEXTRACTION or edited with ATTEDIT.

`expected` returns the entity counts the verification step must find in the
DWG: the DXF count, less what is erased, plus what is created.
"""
from __future__ import annotations

from typing import Any

from archcad.building import Rect
from archcad.design_check import standards

GRID_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"


def hatch_rects(outer: Rect, holes: list[Rect]) -> list[Rect]:
    """`outer` minus `holes` as non-overlapping rectangles (grid cells merged into rows, then rows into blocks)."""
    xs = sorted({outer.x0, outer.x1} | {min(max(v, outer.x0), outer.x1) for h in holes for v in (h.x0, h.x1)})
    ys = sorted({outer.y0, outer.y1} | {min(max(v, outer.y0), outer.y1) for h in holes for v in (h.y0, h.y1)})

    def free(x0: float, y0: float, x1: float, y1: float) -> bool:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        return not any(h.x0 < cx < h.x1 and h.y0 < cy < h.y1 for h in holes)

    rows: list[tuple[float, float, list[tuple[float, float]]]] = []
    for y0, y1 in zip(ys, ys[1:]):
        spans: list[tuple[float, float]] = []
        for x0, x1 in zip(xs, xs[1:]):
            if x1 - x0 > 1e-6 and y1 - y0 > 1e-6 and free(x0, y0, x1, y1):
                if spans and abs(spans[-1][1] - x0) < 1e-6:
                    spans[-1] = (spans[-1][0], x1)
                else:
                    spans.append((x0, x1))
        rows.append((y0, y1, spans))
    out: list[Rect] = []
    open_: dict[tuple[float, float], float] = {}  # span -> y where its block started
    prev: set[tuple[float, float]] = set()
    for y0, y1, spans in rows:
        cur = set(spans)
        for sp in prev - cur:
            out.append(Rect(sp[0], open_.pop(sp), sp[1], y0))
        for sp in cur - prev:
            open_[sp] = y0
        prev = cur
    top = ys[-1]
    for sp, start in open_.items():
        out.append(Rect(sp[0], start, sp[1], top))
    return [r for r in out if r.w > 1 and r.h > 1]


def _pt(x: float, y: float) -> str:
    return f"'({x:.3f} {y:.3f} 0.0)"


def _str(v: str) -> str:
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def script(sheet: Any) -> str:
    """AutoLISP that turns one opened sheet into native objects."""
    n, s = sheet.native, sheet.scale
    # MEASUREMENT 1: metric drawing, so hatches use acadiso.pat (ANSI31 lines 3.175 apart, not 0.125)
    out = ['(setvar "CMDECHO" 0) (setvar "OSMODE" 0) (setvar "ATTREQ" 0) (setvar "MEASUREMENT" 1)',
           '(defun archcad-erase (flt / ss) (if (setq ss (ssget "_X" flt)) (command "_.ERASE" ss "")))']
    if n["dims"]:
        # feet-and-inch drawings: architectural units, model millimetres shown in inches (DIMLFAC 1/25.4)
        units = '(cons "DIMLUNIT" 4) (cons "DIMLFAC" 0.0393700787) ' if n.get("display_ft") else '(cons "DIMLUNIT" 2) '
        out += ['(archcad-erase (list (cons 8 "A-DIMS")))',
                f'(foreach v (list (cons "DIMSCALE" {s}) (cons "DIMTXT" 2.2) (cons "DIMASZ" 1.2) (cons "DIMTSZ" 1.2) (cons "DIMEXO" 1.5) '
                '(cons "DIMEXE" 2.0) (cons "DIMGAP" 0.8) (cons "DIMDEC" 0) ' + units + '(cons "DIMTAD" 1) (cons "DIMTIH" 0) '
                '(cons "DIMTOH" 0) (cons "DIMATFIT" 3) (cons "DIMTMOVE" 1) (cons "DIMDLE" 2.0) (cons "DIMTXSTY" "ARCH")) (setvar (car v) (cdr v)))',
                '(if (not (tblsearch "DIMSTYLE" "ARCHCAD")) (command "_.-DIMSTYLE" "_S" "ARCHCAD"))',
                '(setvar "CLAYER" "A-DIMS")']
        for axis, a, c, at, ref in n["dims"]:
            if axis == "x":
                out.append(f'(command "_.DIMLINEAR" {_pt(a, ref)} {_pt(c, ref)} "_H" {_pt((a + c) / 2, at)})')
            else:
                out.append(f'(command "_.DIMLINEAR" {_pt(ref, a)} {_pt(ref, c)} "_V" {_pt(at, (a + c) / 2)})')
    if n["hatches"]:
        layers = sorted({h[3] for h in n["hatches"]})
        out += [f'(archcad-erase (list (cons 8 {_str(lay)})))' for lay in layers]
        for outer, holes, spacing, layer in n["hatches"]:
            out.append(f'(setvar "CLAYER" {_str(layer)})')
            for r in hatch_rects(outer, holes):
                # ANSI31 lines are 3.175 apart at scale 1
                out.append(f'(command "_.RECTANG" {_pt(r.x0, r.y0)} {_pt(r.x1, r.y1)}) (setq e (entlast))'
                           f' (command "_.-HATCH" "_P" "ANSI31" {spacing / 3.175:.4f} 0 "_S" e "" "") (entdel e)')
    blocks = []
    if n["room_tags"]:
        blocks.append(('ROOMTAG', [("NAME", 0, 1.0, 3.0), ("AREA", 0, -3.5, 2.0)], []))
    if n["room_numbers"]:
        blocks.append(('ROOMNUM', [("NUMBER", 0, 0.8, 2.0)], [(-3, 0, 3, 3.5)]))
    if n["grids"]:
        blocks.append(('GRID', [("GRID", 0, -1.2, 2.5)], []))
    for name, attrs, boxes in blocks:
        out.append(f'(if (not (tblsearch "BLOCK" {_str(name)})) (progn')
        out.append(f' (entmake (list (cons 0 "BLOCK") (cons 2 {_str(name)}) (cons 70 2) (list 10 0.0 0.0 0.0) (cons 8 "0")))')
        if name == "GRID":
            out.append(' (entmake (list (cons 0 "CIRCLE") (cons 8 "0") (list 10 0.0 0.0 0.0) (cons 40 3.0)))')
        for x0, y0, x1, y1 in boxes:
            for (a, b_), (c, d) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
                out.append(f' (entmake (list (cons 0 "LINE") (cons 8 "0") (list 10 {a} {b_} 0.0) (list 11 {c} {d} 0.0)))')
        for tag, x, y, h in attrs:
            out.append(f' (entmake (list (cons 0 "ATTDEF") (cons 8 "0") (list 10 {x} {y} 0.0) (list 11 {x} {y} 0.0) (cons 40 {h}) (cons 1 "")'
                       f' (cons 3 {_str(tag)}) (cons 2 {_str(tag)}) (cons 70 0) (cons 72 1) (cons 7 "ARCH")))')
        out.append(' (entmake (list (cons 0 "ENDBLK")))))')

    def insert(block: str, layer: str, x: float, y: float, values: list[tuple[str, float, float, float, str]]) -> str:
        parts = [f'(entmake (list (cons 0 "INSERT") (cons 2 {_str(block)}) (cons 8 {_str(layer)}) (list 10 {x:.3f} {y:.3f} 0.0)'
                 f' (cons 41 {s}) (cons 42 {s}) (cons 43 {s}) (cons 66 1)))']
        for tag, dx, dy, h, val in values:
            px, py = x + dx * s, y + dy * s
            parts.append(f'(entmake (list (cons 0 "ATTRIB") (cons 8 {_str(layer)}) (list 10 {px:.3f} {py:.3f} 0.0) (list 11 {px:.3f} {py:.3f} 0.0)'
                         f' (cons 40 {h:.3f}) (cons 1 {_str(val)}) (cons 2 {_str(tag)}) (cons 70 0) (cons 72 1) (cons 7 "ARCH")))')
        parts.append('(entmake (list (cons 0 "SEQEND") (cons 8 ' + _str(layer) + ')))')
        return " ".join(parts)

    if n["room_tags"]:
        out.append('(archcad-erase (list (cons 8 "A-AREA-IDEN")))')
        for x, y, name, area, h in n["room_tags"]:
            out.append(insert("ROOMTAG", "A-AREA-IDEN", x, y, [("NAME", 0, 1.0, h, name), ("AREA", 0, -3.5, 2.0 * s, area)]))
    if n["room_numbers"]:
        out.append('(archcad-erase (list (cons 8 "A-ROOM-NUMB")))')
        for x, y, num in n["room_numbers"]:
            out.append(insert("ROOMNUM", "A-ROOM-NUMB", x, y, [("NUMBER", 0, 0.8, 2.0 * s, num)]))
    if n["grids"]:
        out.append('(archcad-erase (list (cons 8 "A-GRID") (cons 0 "CIRCLE,TEXT")))')
        for x, y, label in n["grids"]:
            out.append(insert("GRID", "A-GRID", x, y, [("GRID", 0, -1.2, 2.5 * s, label)]))
    # line weights from the office layer standard (DXF R12 cannot carry them)
    items = standards()["layers"]["items"]
    for name in sorted({e.layer for e in sheet.entities}):
        if name in items:
            out.append(f'(if (tblsearch "LAYER" {_str(name)}) (command "_.-LAYER" "_LW" "{items[name]["lineweight_mm"]:.2f}" {_str(name)} ""))')
    out.append('(setvar "LWDISPLAY" 1)')
    out.append('(setvar "CLAYER" "0") (princ "\\nARCHCAD_NATIVE_DONE\\n") (princ)')
    return "\n".join(out) + "\n"


def expected(sheet: Any) -> dict[str, Any]:
    """Counts the DWG must have after the native script: per type and in total."""
    n, ents = sheet.native, sheet.entities
    erased = 0
    if n["dims"]:
        erased += sum(e.layer == "A-DIMS" for e in ents)
    for layer in {h[3] for h in n["hatches"]}:
        erased += sum(e.layer == layer for e in ents)
    if n["room_tags"]:
        erased += sum(e.layer == "A-AREA-IDEN" for e in ents)
    if n["room_numbers"]:
        erased += sum(e.layer == "A-ROOM-NUMB" for e in ents)
    if n["grids"]:
        erased += sum(e.layer == "A-GRID" and e.kind in ("CIRCLE", "TEXT") for e in ents)
    dims = len(n["dims"])
    hatches = sum(len(hatch_rects(o, h)) for o, h, _, _ in n["hatches"])
    # furniture / fixture blocks: their geometry lives in the block definitions, one INSERT each in model space
    from archcad.drawing import block_members
    grouped = sum(len(block_members(sheet, a, z)) for _, _, _, a, z in n.get("blocks", []))
    furniture = len(n.get("blocks", []))
    inserts = len(n["room_tags"]) + len(n["room_numbers"]) + len(n["grids"]) + furniture
    return {"erased": erased, "dimensions": dims, "hatches": hatches, "inserts": inserts,
            "entities": len(ents) - erased - grouped + dims + hatches + inserts,
            "layers_added": ["DEFPOINTS"] if dims else []}
