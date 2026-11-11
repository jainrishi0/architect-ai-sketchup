"""AI7-M3: glass and timber partitions: a framed screen filling an open passage between two rooms.

Same wall-local frame as `openings.py`: x along the gap (0..w), y across the wall (0 = one face, t = the other),
z up from the finished floor (0..h, h = the underside of the passage lintel).

    validate(spec)                      -> the spec with defaults, or ValueError
    screen(spec, w, t, h, face_off=0)   -> {"tree", "clear_mm", "note"}

spec: {"type": glass | timber | slats, "door": None | hinged | sliding | open, "glass": clear_glass | fluted_glass |
frosted_glass, "frame": a finish id}.

- glass: slim 40 x 50 mm metal sections. The jambs and head sit in a 5 mm perimeter seal, a floor channel runs
  under the fixed panes, mullions keep every pane at 1000 mm or less, and the panes are 10 mm toughened glass. Doors
  are frameless 10 mm toughened glass: hinged on patch fittings and a floor spring, or sliding on a top track.
- timber: 60 x 90 mm hardwood stiles, rails and mullions, a 150 mm kick rail, 8 mm toughened glass held by beads on
  both faces. Doors are glazed timber leaves on butt hinges, or sliding on a top track.
- slats: 30 x 60 mm timber slats at 100 mm centres between a head rail and a floor rail. It takes no door, only an
  open walkway.

A door bay is 850 mm clear at the x = 0 end, with a transom at 2100 mm and a fixed pane over it. A sliding leaf hangs
on the y = t room face, clear of the wall finish (`face_off`), and parks over the fixed panes. Sizes are typical
values (not a glazier's design): the bill of materials says so.
"""

import math

from . import openings as O
from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

KINDS = ("glass", "timber", "slats")
DOORS = (None, "hinged", "sliding", "open")
GLASSES = ("clear_glass", "fluted_glass", "frosted_glass")
FRAME = {"glass": "black_metal", "timber": "oak", "slats": "oak"}
SECTION = {"glass": (40, 50), "timber": (60, 90), "slats": (40, 60)}  # member face (along the screen) x depth (across)
SEAL = 5           # perimeter seal at the jambs and head
DOOR_CLEAR = 850   # door bay, clear between its jamb and post
DOOR_H = 2100      # door head (the transom's underside)
BAY = 1000         # the widest fixed pane
KICK = {"glass": 30, "timber": 150, "slats": 40}  # floor channel / kick rail / floor rail height
SLAT, SLAT_PITCH = 30, 100


def validate(spec):
    s = dict(spec or {})
    s.setdefault("type", "glass")
    s.setdefault("door", None)
    if s["type"] not in KINDS:
        raise ValueError(f"partition type must be one of {', '.join(KINDS)}")
    if s["door"] not in DOORS:
        raise ValueError("partition door must be hinged, sliding, open or none")
    if s["type"] == "slats" and s["door"] in ("hinged", "sliding"):
        raise ValueError("a slatted screen takes an open walkway, not a door")
    s.setdefault("glass", "clear_glass")
    if s["glass"] not in GLASSES:
        raise ValueError(f"partition glass must be one of {', '.join(GLASSES)}")
    s.setdefault("frame", FRAME[s["type"]])
    if s["frame"] not in FINISHES:
        raise ValueError(f"unknown frame finish {s['frame']}")
    return s


def _pane(name, x0, x1, z0, z1, yc, th, mat):
    return P.node(name, [(g.box(x0, yc - th / 2, z0, x1, yc + th / 2, z1), False)], role="glass", material=mat,
                  bom=[{"type": "item", "item": f"Toughened glass {round(x1 - x0)} x {round(z1 - z0)} x {th} mm ({mat['name'][3:]})",
                        "qty": 1, "basis": "fabrication"}])


def _beads(x0, x1, z0, z1, yc, th, mat, b=15):
    """Glazing beads on both faces of a timber pane, one group per face."""
    out = []
    for f0, f1 in ((yc + th / 2, yc + th / 2 + b), (yc - th / 2 - b, yc - th / 2)):
        out.append(O._members("Glazing bead", [g.box(x0, f0, z0, x1, f1, z0 + b), g.box(x0, f0, z1 - b, x1, f1, z1),
                                               g.box(x0, f0, z0 + b, x0 + b, f1, z1 - b), g.box(x1 - b, f0, z0 + b, x1, f1, z1 - b)],
                              "bead", mat))
    return out


def screen(spec, w, t, h, face_off=0.0):
    s = validate(spec)
    kind, door = s["type"], s["door"]
    f, d = SECTION[kind]
    frame, glass, metal = FINISHES[s["frame"]], FINISHES[s["glass"]], FINISHES["brushed_steel"]
    seal = FINISHES["epdm_black"]
    yc = t / 2
    y0, y1 = yc - d / 2, yc + d / 2
    xa, xb, top = SEAL, w - SEAL, h - SEAL
    if xb - xa < 2 * f + 300:
        raise ValueError(f"opening of {round(w)} mm is too narrow for a partition")
    if h < DOOR_H + 200:
        raise ValueError(f"opening of {round(h)} mm height is too low for a partition")
    kick = KICK[kind]
    head = (xa, top - f)  # the head runs full width under the seal
    verts = [("Jamb left", xa, xa + f), ("Jamb right", xb - f, xb)]  # (name, x0, x1), floor to head
    dx0 = dx1 = None
    if door:
        dx0 = xa + f
        dx1 = dx0 + DOOR_CLEAR
        if xb - f - (dx1 + f) < 300:  # no room for a fixed pane beside the door: the door bay takes the whole width
            dx1 = xb - f
        else:
            verts.append(("Door post", dx1, dx1 + f))
        if dx1 - dx0 < 750:
            raise ValueError(f"opening of {round(w)} mm leaves {round(dx1 - dx0)} mm clear: under 750 mm for a door or walkway")
    fixed0 = (dx1 + f) if door else (xa + f)  # a door bay taking the whole width leaves no fixed bay
    fixed1 = xb - f
    bays = []
    if fixed1 - fixed0 > 1:
        if kind == "slats":
            bays = [(fixed0, fixed1)]
        else:
            n = max(1, math.ceil((fixed1 - fixed0 + f) / (BAY + f)))
            pw = (fixed1 - fixed0 - (n - 1) * f) / n
            for k in range(n):
                b0 = fixed0 + k * (pw + f)
                bays.append((b0, b0 + pw))
                if k < n - 1:
                    verts.append((f"Mullion {k + 1}", b0 + pw, b0 + pw + f))
    hb = head[1]
    members, labels = [g.box(xa, y0, hb, xb, y1, top)], ["Head"]
    for name, x0, x1 in verts:
        members.append(g.box(x0, y0, 0, x1, y1, hb))
        labels.append(name)
    for k, (b0, b1) in enumerate(bays):  # floor channel / kick rail / floor rail between the uprights
        members.append(g.box(b0, y0, 0, b1, y1, kick))
        labels.append(f"Floor rail {k + 1}" if kind != "glass" else f"Floor channel {k + 1}")
    if door and kind != "slats":  # a slatted screen's walkway runs up to the head
        members.append(g.box(dx0, y0, DOOR_H, dx1, y1, DOOR_H + f))
        labels.append("Transom")
    sec = f"{f} x {d} mm"
    what = {"glass": f"powder-coated steel / aluminium section {sec} ({frame['name'][3:]})",
            "timber": f"hardwood section {sec} ({frame['name'][3:]})", "slats": f"hardwood rail {sec} ({frame['name'][3:]})"}[kind]
    run = sum(max(b[0] - a[0], b[2] - a[2], b[1] - a[1]) for a, b in (g.bounds(m) for m in members))
    kids = [O._members("Frame", members, "frame", frame, labels=labels,
                       bom=[{"type": "item", "item": f"Partition frame, {what}", "qty": round(run / 1000, 2), "unit": "m",
                             "basis": "fabrication", "note": "member lengths as modelled; typical section, to confirm with the fabricator"}])]
    # perimeter seal (the junction with the plastered reveals and the lintel): both jambs and the head
    seals = [g.box(0, y0, 0, SEAL, y1, h), g.box(w - SEAL, y0, 0, w, y1, h), g.box(SEAL, y0, top, w - SEAL, y1, h)]
    kids.append(O._members("Perimeter seal", seals, "seal", seal, labels=["Seal left", "Seal right", "Seal head"]))
    kids[-1]["bom"] = [{"type": "item", "item": "Perimeter seal (silicone / EPDM), 5 mm joint to the plastered reveal and lintel",
                        "qty": round((2 * h + w) / 1000, 2), "unit": "m", "basis": "fabrication"}]
    # infill
    infill = []
    if kind == "slats":
        for b0, b1 in bays:
            n = max(1, int((b1 - b0 - SLAT) // SLAT_PITCH) + 1)
            gap = (b1 - b0 - n * SLAT) / (n + 1)
            for k in range(n):
                sx = b0 + gap + k * (SLAT + gap)
                infill.append(g.box(sx, y0, kick, sx + SLAT, y1, hb))
        if infill:
            kids.append(O._members("Slats", infill, "slat", frame, labels=[f"Slat {k + 1}" for k in range(len(infill))],
                                   bom=[{"type": "item", "item": f"Hardwood slat {SLAT} x {d} x {round(hb - kick)} mm", "qty": len(infill),
                                         "basis": "fabrication", "note": f"about {SLAT_PITCH} mm centres"}]))
    else:
        th = 10 if kind == "glass" else 8
        panes = [(b0, b1, kick, hb) for b0, b1 in bays]
        if door and h - SEAL - f - (DOOR_H + f) >= 100:
            panes.append((dx0, dx1, DOOR_H + f, hb))  # the fixed pane over the door
        glass_kids = []
        for k, (p0, p1, z0, z1) in enumerate(panes):
            glass_kids.append(_pane(f"Pane {k + 1}", p0, p1, z0, z1, yc, th, glass))
            if kind == "timber":
                glass_kids += _beads(p0, p1, z0, z1, yc, th, frame)
        kids.append(P.node("Glazing", children=glass_kids, role="glass"))
    clear = None
    if door:
        clear = round(dx1 - dx0)
        kids += _door(kind, door, dx0, dx1, y0, y1, yc, t, face_off, glass, frame, metal)
    tree = P.node(f"Partition - {kind}", children=kids, role="partition")
    note = (f"{kind} partition {round(w)} x {round(h)} mm, {len(bays)} fixed {'bays' if len(bays) != 1 else 'bay'}"
            + (f", {door} {'walkway' if door == 'open' else 'door'} {clear} mm clear" if door else ""))
    return {"tree": tree, "clear_mm": clear, "note": note}


def _door(kind, door, dx0, dx1, y0, y1, yc, t, face_off, glass, frame, metal):
    if door == "open":
        return []
    lw = dx1 - dx0
    if door == "hinged":
        if kind == "glass":  # frameless 10 mm toughened leaf on patch fittings, pivoting 60 mm in from the jamb
            lx0, lx1, z0, z1 = dx0 + 3, dx1 - 3, 10, DOOR_H - 3
            leaf = _pane("Glass leaf", lx0, lx1, z0, z1, yc, 10, glass)
            patches = [g.box(lx0, y_0, z_0, lx0 + 180, y_1, z_0 + 60) for z_0 in (z0, z1 - 60)  # clamp plates on both faces of the glass
                       for y_0, y_1 in ((yc + 5, yc + 17), (yc - 17, yc - 5))]
            bars = [g.box(lx1 - 100, yc + 5 + 40, 700, lx1 - 75, yc + 5 + 65, 1300), g.box(lx1 - 100, yc - 5 - 65, 700, lx1 - 75, yc - 5 - 40, 1300)]
            stand = [g.box(lx1 - 97, yc + 5, z_, lx1 - 78, yc + 45, z_ + 20) for z_ in (760, 1220)] + \
                    [g.box(lx1 - 97, yc - 45, z_, lx1 - 78, yc - 5, z_ + 20) for z_ in (760, 1220)]
            own = [leaf, O._members("Patch fittings", patches, "hardware", metal, labels=["Patch bottom outer", "Patch bottom inner", "Patch top outer", "Patch top inner"],
                                    bom=[P.hardware("Patch fitting set (top and bottom), stainless steel", 1, modelled=True),
                                         P.hardware("Floor spring, concealed in the screed", 1, note="not modelled")]),
                   O._members("Pull handles", bars + stand, "handle", metal,
                              labels=["Pull bar outer", "Pull bar inner"] + [f"Stand-off {k + 1}" for k in range(4)],
                              bom=[P.hardware("Ladder pull handle 600 mm, both faces", 1, modelled=True)])]
            ax, ay = lx0 + 60, yc
        else:  # a glazed timber leaf on three butt hinges, swinging to the y = t face
            ly0, ly1 = yc - 20, yc + 20
            lx0, lx1 = dx0 + 3, dx1 - 3
            own = [O._leaf("glazed", lx0, lx1, 10, DOOR_H - 3, ly0, ly1, {"door_frame": frame["id"], "door_shutter": frame["id"],
                                                                         "glass": glass["id"]})]
            levers = [g.box(lx1 - 120, ly1, 990, lx1 - 40, ly1 + 55, 1010), g.box(lx1 - 120, ly0 - 55, 990, lx1 - 40, ly0, 1010)]
            own.append(P.node("Door handles", [(m, False) for m in levers], role="handle", material=metal,
                              bom=[P.hardware("Lever handle set (both faces) with sash lock", 1, modelled=True)]))
            ax, ay = dx0, ly1
        node = P.node("Door leaf", children=own, role="leaf")
        node["motion"] = {"type": "hinge", "axis": [[ax, ay, 0], [ax, ay, 1000]], "min": 0, "max": 90, "unit": "deg"}
        out = [node]
        if kind == "timber":
            hinges = [g.box(dx0, yc - 15, z, dx0 + 3, yc + 15, z + 100) for z in (200, 1050, DOOR_H - 300)]
            out.append(P.node("Door hinges", [(m, False) for m in hinges], role="hardware", material=metal,
                              bom=[P.hardware("Butt hinge 100 mm, stainless steel", 3, modelled=True)]))
        sym = P.node("Door swing", role="plan symbol")
        sym["curves"] = O._swing(ax, ay, lw - (60 if kind == "glass" else 0), 0, 90)
        sym["tag"] = "AI Plan Symbols"
        return out + [sym]
    # sliding: the leaf hangs on the y = t room face, clear of the wall finish, and parks over the fixed panes
    st = 10 if kind == "glass" else 40
    ly0 = t + face_off + 25
    ly1 = ly0 + st
    lx0, lx1 = dx0 - 50, dx1 + 50
    if kind == "glass":
        leaf = [_pane("Glass leaf", lx0, lx1, 10, DOOR_H - 60, (ly0 + ly1) / 2, 10, glass),
                P.node("Top rail clamp", [(g.box(lx0, ly0 - 10, DOOR_H - 60, lx1, ly1 + 10, DOOR_H), False)], role="hardware",
                       material=metal, bom=[P.hardware("Glass clamp rail with hangers", 1, modelled=True)])]
    else:
        leaf = [O._leaf("glazed", lx0, lx1, 10, DOOR_H, ly0, ly1, {"door_frame": frame["id"], "door_shutter": frame["id"],
                                                                     "glass": glass["id"]})]
    pull = g.box(lx0 + 60, ly1 + (10 if kind == "glass" else 0), 800, lx0 + 85, ly1 + (35 if kind == "glass" else 25), 1400)
    leaf.append(P.node("Door handles", [(pull, False)], role="handle", material=metal,
                       bom=[P.hardware("Bar pull 600 mm (room face); flush pull (wall side)", 1, modelled=True)]))
    mover = P.node("Door leaf", children=leaf, role="leaf")
    mover["motion"] = {"type": "slide", "dir": [1, 0, 0], "min": 0, "max": round(lx1 - lx0 - 100, 1), "unit": "mm"}  # parks beside the bay
    track = g.box(lx0, t + face_off, DOOR_H, lx1 + (lx1 - lx0), ly1 + 20, DOOR_H + 60)
    trk = P.node("Sliding track", [(track, False)], role="hardware", material=FINISHES["aluminium"],
                 bom=[P.hardware(f"Top-hung sliding gear, track {round(2 * (lx1 - lx0))} mm, wall-fixed", 1, modelled=True),
                      P.hardware("Floor guide", 1, note="not modelled"), P.hardware("Soft-close damper", 1, note="not modelled")])
    sym = P.node("Door slide", role="plan symbol")
    sym["curves"] = [[[lx0, (ly0 + ly1) / 2, 2.0], [lx1 + (lx1 - lx0) * 0.6, (ly0 + ly1) / 2, 2.0]]]
    sym["tag"] = "AI Plan Symbols"
    return [mover, trk, sym]
