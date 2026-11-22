"""Reusable furniture parts. A part is a node of the component tree sent to SketchUp:

node = {name, role, material, at [mm], rot (deg about z), tilt (deg about x), key (shared definition),
        meshes [{v, f, smooth}], children [node], bom [line]}

`key` makes identical parts (four legs, eight hinges' handles, repeated cushions) ONE SketchUp definition.
BOM lines carry `basis`: "fabrication" (exact from the model) or "estimate" (needs confirmation).
"""

import hashlib
import json
from pathlib import Path

from . import geom as g

# W1: edge-band thickness (mm) from the standards file: a visible edge and a hidden one
_BOARD_STD = json.loads((Path(__file__).parent / "standards" / "india.json").read_text(encoding="utf-8"))["boards"]
BAND_VISIBLE_MM, BAND_HIDDEN_MM = _BOARD_STD["edge_band_visible_mm"], _BOARD_STD["edge_band_hidden_mm"]
KINDS = ("side", "partition", "top", "bottom", "plinth", "back", "shelf_fixed", "shelf_adj", "shutter", "drawer_front", "drawer_side",
         "drawer_back", "drawer_bottom", "drawer_box_front", "shutter_stile", "shutter_rail", "shutter_panel", "glass")

SEGMENTS = {1: 1, 2: 3, 3: 5}  # rounded-edge segments per LOD
ROUND_SEG = {1: 8, 2: 12, 3: 20}  # segments for round legs, rods, handles
EASE_MM = 1.5  # milestone A: arris (eased edge) on boards, block legs and profile handles; outer size unchanged


def eased(size, r=EASE_MM):
    """Box 0..size with every edge chamfered by r (one 45-degree facet): catches light like a real sanded or
    banded edge. Clamped for thin parts, so the outer size never changes."""
    return g.rounded_box(*size, r, 1)


def key(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:12]


def node(name, meshes=(), children=(), at=(0, 0, 0), rot=0.0, tilt=0.0, role=None, material=None, k=None, bom=(), part=None, hw=None):
    """part: the board's manufacturing record (the ai_part contract, written on the SketchUp instance by builder.rb);
    hw: a fitting's record (hinge cup, handle holes, runner boxes), written as the ai_hw attributes of the instance."""
    out = {"name": name, "role": role or name, "at": [round(c, 3) for c in at], "rot": rot, "tilt": tilt,
           "meshes": [m.data(smooth) for m, smooth in meshes], "children": list(children), "bom": list(bom)}
    if material:
        out["material"] = material
    if k:
        out["key"] = k
    if part:
        out["part"] = part
    if hw:
        out["hw"] = hw
    return out


def walk(n, origin=(0, 0, 0)):
    """Yield (node, absolute origin) — used for schedules and tests (rotation ignored for positions)."""
    o = tuple(origin[i] + n["at"][i] for i in range(3))
    yield n, o
    for c in n["children"]:
        yield from walk(c, o)


# --- boards (casework) -------------------------------------------------------------------------------

AXIS = {"x": 0, "y": 1, "z": 2}


def _axes(size, thickness_axis):
    """(length axis, width axis) of a panel: the longer face dimension is the length; on a tie the vertical one, then x (as the
    Ruby side reads a measured panel)."""
    rest = [i for i in range(3) if i != thickness_axis]
    la = max(rest, key=lambda i: (round(size[i] / 0.5), i == 2, -i))
    return la, next(i for i in rest if i != la)


def band_tokens(size, thickness_axis, edges_visible=(), edges_hidden=()):
    """Edge banding in the shared 'L1 L2 W1 W2' notation (L: an edge along the length, W: along the width) and the band
    thickness of each token: visible edges first (2.0 mm), hidden ones after (0.8 mm), thicknesses from standards/india.json."""
    la, wa = _axes(size, thickness_axis)
    tokens, thick = {"L": [], "W": []}, {}
    for e, mm in [(e, BAND_VISIBLE_MM) for e in edges_visible] + [(e, BAND_HIDDEN_MM) for e in edges_hidden]:
        letter = "L" if AXIS[e] == la else "W"
        if len(tokens[letter]) == 2:
            raise ValueError(f"a panel has only two {letter} edges")
        tokens[letter].append(f"{letter}{len(tokens[letter]) + 1}")
        thick[tokens[letter][-1]] = mm
    return " ".join(tokens["L"] + tokens["W"]), thick


def board(name, size, at, material, thickness_axis, edges_visible=(), edges_hidden=(), role="board", note=None,
          bom_material=None, kind=None, grain="L"):
    """A sheet-material panel. size = (x, y, z) in mm; thickness_axis 0/1/2.
    material: the finish dict shown in SketchUp; bom_material: what the schedule calls the board
    (default: the finish name). edges_visible / edges_hidden: one letter per banded edge, the axis the edge
    runs along (a side panel's front edge runs along "z"; a shelf's front edge along "x").
    kind: the semantic kind of the part (KINDS); grain: 'L' (along the length) or '-' (none: it may turn to nest)."""
    finish = material if isinstance(material, dict) else None
    material = bom_material or ((finish.get("bom") or finish["name"]) if finish else material)
    t = size[thickness_axis]
    others = [size[i] for i in range(3) if i != thickness_axis]
    length, width = max(others), min(others)
    for e in (*edges_visible, *edges_hidden):
        if AXIS[e] == thickness_axis:
            raise ValueError(f"{name}: an edge cannot run along the thickness")
    if kind is not None and kind not in KINDS:
        raise ValueError(f"{name}: part kind {kind!r} is not one of {KINDS}")
    band, band_t = band_tokens(size, thickness_axis, edges_visible, edges_hidden)
    line = {"type": "board", "part": name, "material": material, "thickness_mm": t, "length_mm": round(length, 1),
            "width_mm": round(width, 1), "qty": 1, "basis": "fabrication", "band": band, "grain": grain,
            "edge_band_visible_m": round(sum(size[AXIS[e]] for e in edges_visible) / 1000, 3),
            "edge_band_hidden_m": round(sum(size[AXIS[e]] for e in edges_hidden) / 1000, 3)}
    if note:
        line["note"] = note
    m = eased(size)
    # the ai_part contract (numbers as floats: the nesting groups sheets by thickness)
    rec = {"part": name, "kind": kind or "", "board": material, "t": float(t), "len": float(round(length, 1)), "wid": float(round(width, 1)),
           "band": band, "band_t": band_t, "grain": grain, "hw": []}
    return node(name, [(m, False)], at=at, role=role, material=finish, k=key("board", size, material, finish, EASE_MM), bom=[line], part=rec)


def hardware(item, qty, note=None, basis="fabrication", modelled=False):
    """modelled: True only when the item also exists as geometry in the model; False = schedule only."""
    return {"type": "hardware", "item": item, "qty": qty, "basis": basis, "modelled": modelled, **({"note": note} if note else {})}


# --- legs --------------------------------------------------------------------------------------------

LEG_STYLES = ("tapered_round", "tapered_square", "block", "turned", "metal_round", "splayed", "plinth", "none")


def leg(style, height, top, at, lod, material, splay=(0, 0)):
    """top = section size at the top (mm). splay = (dx, dy) foot offset for splayed legs."""
    seg = ROUND_SEG[lod]
    if style == "tapered_round":
        m = g.frustum((0, 0, 0), (0, 0, height), top * 0.32, top * 0.5, seg)
    elif style == "tapered_square":
        m = g.frustum((0, 0, 0), (0, 0, height), top * 0.3, top * 0.5, square=True)
    elif style == "block":
        m = g.translate(eased((top, top, height), 2 * EASE_MM), -top / 2, -top / 2, 0)
    elif style == "metal_round":
        m = g.frustum((0, 0, 0), (0, 0, height), top * 0.22, top * 0.22, seg)
    elif style == "splayed":
        m = g.frustum((splay[0], splay[1], 0), (0, 0, height), top * 0.3, top * 0.5, seg)
    elif style == "turned":
        r = top / 2
        # thickest-practical turning: waist never below 0.58 r; full-section top block (20 %) receives the rails
        prof = [(r * .7, 0), (r * .8, height * .04), (r * .62, height * .12), (r * .58, height * .5), (r * .85, height * .66),
                (r * .68, height * .74), (r, height * .8), (r, height)]
        m = g.lathe(prof, seg)
    else:
        raise ValueError(f"leg style {style!r}")
    return node(f"Leg - {style.replace('_', ' ')}", [(m, style in ('tapered_round', 'turned', 'metal_round', 'splayed'))],
                at=at, role="leg", material=material, k=key("leg", style, height, top, lod, splay, EASE_MM))


# --- upholstery --------------------------------------------------------------------------------------

def cushion(name, w, d, h, r, lod, material, at, rz=None, tilt=0.0, role="cushion", fabric_wastage=0.2, welt=False):
    """welt: piping cord (5 mm) on the top and bottom seams, as on tailored cushions (docs/mastery/REVIEWS.md F); LOD 2+."""
    m = g.rounded_box(w, d, h, r, SEGMENTS[lod], rz=rz, mid=4 if welt and lod >= 2 else 0)
    if welt and lod >= 2:  # filled cushions crown: the top rises toward the middle and is flat at the seams
        crown = min(12.0, h * 0.08)

        def _crown(p):
            f = max(0.0, 1 - (2 * p[0] / w - 1) ** 2) * max(0.0, 1 - (2 * p[1] / d - 1) ** 2)
            return (p[0], p[1], p[2] + crown * f * max(0.0, (p[2] - h / 2) / (h / 2)))
        m = m.transformed(_crown)
    meshes = [(m, True)]
    if welt and lod >= 2:
        rz_ = r if rz is None else rz
        k = 0.29  # the seam sits on the 45 deg point of the rounded edge: offset r (1 - cos 45)
        for z in (h - k * rz_, k * rz_):
            meshes.append((g.translate(g.welt(w - 2 * k * r, d - 2 * k * r, r * (1 - k), 5, SEGMENTS[lod]), k * r, k * r, z), True))
    bom = [{"type": "foam", "part": name, "volume_m3": round(g.volume(m) / 1e9, 4), "basis": "estimate"},
           {"type": "fabric", "part": name, "area_m2": round(g.area(m) / 1e6 * (1 + fabric_wastage), 3), "basis": "estimate",
            "note": f"surface area + {int(fabric_wastage * 100)} % cutting allowance"}]
    return node(name, meshes, at=at, tilt=tilt, role=role, material=material,
                k=key("cushion", w, d, h, r, rz, lod, welt), bom=bom)


def upholstered(name, w, d, h, r, lod, material, at, rz=None, role="upholstered frame", fabric_wastage=0.2):
    """Upholstered frame body: fabric over foam over a frame we cannot see (frame is an assumption)."""
    m = g.rounded_box(w, d, h, r, SEGMENTS[lod], rz=rz)
    bom = [{"type": "fabric", "part": name, "area_m2": round(g.area(m) / 1e6 * (1 + fabric_wastage), 3), "basis": "estimate"},
           {"type": "frame", "part": name, "envelope_mm": [round(w), round(d), round(h)], "basis": "estimate"}]
    return node(name, [(m, True)], at=at, role=role, material=material, k=key("uph", w, d, h, r, rz, lod), bom=bom)


# --- handles -----------------------------------------------------------------------------------------

HANDLE_STYLES = ("bar", "knob", "profile", "none")


def handle(style, length, lod, material, at, vertical=True):
    seg = ROUND_SEG[lod]
    if style == "bar":  # round bar on two posts, standing off the face (front faces -y)
        L, rr, stand = length, 6, 28
        bar = g.frustum((0, -stand, 0), (0, -stand, L), rr, rr, seg) if vertical else g.frustum((0, -stand, 0), (L, -stand, 0), rr, rr, seg)
        posts = [g.frustum((0, 0, z), (0, -stand, z), 4, 4, seg) for z in (L * 0.12, L * 0.88)] if vertical else \
                [g.frustum((x, 0, 0), (x, -stand, 0), 4, 4, seg) for x in (L * 0.12, L * 0.88)]
        meshes = [(bar, True)] + [(p, True) for p in posts]
    elif style == "knob":
        meshes = [(g.lathe([(6, 0), (8, 8), (14, 18), (14, 26), (6, 30)], seg), True)]
        meshes = [(m.transformed(lambda p: (p[0], -p[2], p[1])), s) for m, s in meshes]  # point out of the face (-y)
    elif style == "profile":  # slim aluminium/brass profile along the shutter edge
        meshes = [(g.translate(eased((16, 18, length), 1.0), -8, -18, 0), False)] if vertical else \
                 [(g.translate(eased((length, 18, 16), 1.0), 0, -18, -8), False)]
    else:
        raise ValueError(f"handle style {style!r}")
    # W1: where the handle is screwed through its door or drawer front (node-local mm; the front face is y = 0)
    if style == "knob":
        holes = [[0, 0, 0]]
    else:
        holes = [[0, 0, length * f] if vertical else [length * f, 0, 0] for f in (0.12, 0.88)]
    return node(f"Handle - {style}", meshes, at=at, role="handle", material=material,
                k=key("handle", style, length, lod, vertical, EASE_MM),
                bom=[hardware("Handle (knob)" if style == "knob" else f"Handle ({style}, {round(length)} mm)", 1, modelled=True)],
                hw={"type": "handle", "style": style, "holes": holes, "d": 5.0})
