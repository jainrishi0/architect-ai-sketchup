"""True-scale architectural sheets from the validated building model.

Everything is drawn 1:1 in millimetres at real coordinates (origin = south-west
external corner). Each sheet carries a declared plot scale; its A3 frame and
title block are sized in model units so AutoCAD plots it at exactly that
scale. Text sizes are given in paper millimetres and multiplied by the scale.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import html
import math
import re
from pathlib import Path
from typing import Any, Callable

from archcad import cadlib
from archcad.building import Building, Opening, Rect, Room, load_building
from archcad.design_check import check_zoning, door_links, standards as standards_data, touch_across, zone_of
from archcad.interiors import Fixture, _against, _door_openings, _front, _wall_span, door_swings, fixtures, on_wall
from archcad.vastu import CELLS, Mandala, check_vastu
from archcad.fire import check_fire, escape_routes
from archcad.boq import boq
from archcad import symbols
from archcad.joinery import cutting_list, hinges, modules, shutters
from archcad.stairs import design
from archcad.mep import AC_ROOMS, FAN_ROOMS, SOCKETS, fan_points, electrical, fittings_needed, hvac, light_points, plumbing
from archcad.services import outdoor_units, stacks
from archcad.structure import frame, grid_label

DISCLAIMER = "SYNTHETIC COORDINATION STUDY - NOT FOR CONSTRUCTION OR CODE COMPLIANCE"
# Printable A3 area used for frames (paper mm). The AutoCAD plot step picks the
# largest standard scale whose 395 x 272 mm area holds the extents, so a frame
# of 390 x 267 at the sheet's scale plots at exactly that scale.
FRAME_LANDSCAPE = (390.0, 267.0)
TITLE_STRIP = 32.0
TEXT_STYLE = "ARCH"
REVISION, ISSUE_STATUS = "P1", "PRELIMINARY - FOR COORDINATION"  # generated sets are never construction issue
MIN_TEXT_MM = 1.8  # smallest ISO 3098 lettering height (see data/standards.json)
# drafting abbreviations for room names that will not fit a small room at the minimum text height
ROOM_ABBREV = {"ACCESSIBLE": "ACC.", "SERVICE": "SVC",
                 "ELECTRICAL": "ELEC.", "HOUSEKEEPING": "H.K.", "RESTAURANT": "REST.", "KITCHEN": "KIT.",
                 "LUGGAGE": "LUGG.", "STAIR": "ST.", "BUSINESS": "BUS.", "CENTRE": "CTR", "MEETING": "MTG",
                 "OFFICE": "OFF.", "DINING": "DIN.", "PRIVATE": "PVT.", "RECEPTION": "RECEP.", "ENTRANCE": "ENT.",
                 "CORRIDOR": "CORR.", "DISHWASH": "D/WASH", "STORE": "STORE", "ROOM": "RM",
                 "ENTRY": "ENT.", "BEDROOM": "BED", "DRESSING": "DRS.", "BATHROOM": "BATH",
                 "WAITING": "WAIT.", "LOUNGE": "LNG.", "CHANGE": "CHG.", "MASTER": "M.", "COMMON": "C.",
                 "UTILITY": "UTIL.", "PARKING": "PKG."}
# the short names Indian drawings write in rooms too small for the full one
SMALL_ROOM = {"MASTER BATH": "M.TOI", "COMMON BATH": "C.TOI", "BATH": "TOI", "BATH 2": "TOI 2", "BATH 3": "TOI 3", "WASH AREA": "WASH",
              "DRESS": "DRS", "UTILITY": "UTIL", "STORE": "STORE", "FOYER": "FOY.", "DUCT": "DT", "C. BATH": "C.TOI",
              "M. BATH": "M.TOI", "WASH": "WASH", "TOILETS MEN": "TOI (M)", "TOILETS WOMEN": "TOI (W)"}
LAYER_COLORS = {n: v["color"] for n, v in standards_data()["layers"]["items"].items()}  # one layer standard (standards.json)


@dataclass(frozen=True)
class Entity:
    kind: str
    values: tuple[Any, ...]
    layer: str = "A-ANNO"


class SheetFitError(ValueError):
    """Sheet content does not fit A3 at the sheet's scale."""


@dataclass
class Sheet:
    name: str
    title: str
    scale: int = 50
    number: str = ""
    entities: list[Entity] = field(default_factory=list)
    frame: Rect | None = None
    _lines: set = field(default_factory=set, repr=False)  # (layer, endpoints) already drawn
    key: tuple | None = field(default=None, repr=False)  # (building, room) for a room sheet's key plan
    anchors: dict = field(default_factory=dict, repr=False)  # room name -> where its tag group stands (clear of arcs)
    keepout: list = field(default_factory=list, repr=False)  # zones a room's tags keep clear of (light fittings, fans)
    # what the plain DXF geometry stands for, so AutoCAD can rebuild it as native objects
    native: dict = field(default_factory=lambda: {"dims": [], "hatches": [], "room_tags": [], "room_numbers": [], "grids": [],
                                                  "blocks": []})

    def __post_init__(self) -> None:
        # A sheet that did not fit at its preferred scale is rebuilt at a
        # coarser standard scale; text sizes follow because they use self.scale.
        self.scale = max(self.scale, _SCALE_FLOOR.get(self.name, 0),
                         _SCALE_FLOOR.get("superhatch-" + self.name, 0) if _SUPERHATCH["on"] else 0)

    # -- primitives (model units = mm) --------------------------------------
    def line(self, x1: float, y1: float, x2: float, y2: float, layer: str = "A-WALL") -> None:
        if math.isclose(x1, x2, abs_tol=1e-6) and math.isclose(y1, y2, abs_tol=1e-6):
            return
        key = (layer, *sorted([(round(x1, 3), round(y1, 3)), (round(x2, 3), round(y2, 3))]))
        if key in self._lines:  # an exact repeat on the same layer adds nothing (OVERKILL)
            return
        self._lines.add(key)
        self.entities.append(Entity("LINE", (round(x1, 3), round(y1, 3), round(x2, 3), round(y2, 3)), layer))

    def rect(self, x: float, y: float, width: float, height: float, layer: str = "A-WALL") -> None:
        self.polyline([(x, y), (x + width, y), (x + width, y + height), (x, y + height)], layer)

    def polyline(self, points: list[tuple[float, float]], layer: str = "A-WALL", closed: bool = True) -> None:
        pairs = zip(points, points[1:] + points[:1]) if closed else zip(points, points[1:])
        for a, b in pairs:
            self.line(*a, *b, layer=layer)

    def fill(self, points: list[tuple[float, float]], material: str) -> None:
        """A material fill under the linework (the superhatch version of a sheet only): a convex outline in DXF SOLIDs
        of at most four corners each, on the material's A-MATL-* layer. The line version of a sheet draws none."""
        if not _SUPERHATCH["on"] or len(points) < 3:
            return
        layer = "A-MATL-" + material.upper()
        pts = [(round(x, 3), round(y, 3)) for x, y in points]
        if len(pts) <= 4:
            self.entities.append(Entity("SOLID", tuple(pts), layer))
            return
        for k in range(1, len(pts) - 2, 2):  # a fan of quads (and a last triangle) from the first corner
            self.entities.append(Entity("SOLID", tuple(pts[i] for i in (0, k, k + 1, k + 2) if i < len(pts)), layer))
        if len(pts) % 2 == 0:
            self.entities.append(Entity("SOLID", (pts[0], pts[-2], pts[-1]), layer))

    def section_marker(self, x: float, y: float, label: str, ref: str, look: tuple[float, float] = (-1.0, 0.0),
                       cut_to: tuple[float, float] | None = None, layer: str = "A-SECT") -> None:
        """Standard section marker: split bubble (section letter over the sheet it is drawn on), a filled arrow
        towards the view direction `look`, and a dash-dot cut line from the bubble to `cut_to`.
        (cadkit review 2026-11-21: a plain 'A' circle is not a section marker.)"""
        s = self.scale
        r = 4.0 * s
        self.circle(x, y, r, layer)
        self.line(x - r, y, x + r, y, layer)
        self.text(x, y + 0.8 * s, label, 3.0, layer, "center")
        self.text(x, y - 2.9 * s, ref, 1.8, layer, "center")
        lx, ly = look
        n = math.hypot(lx, ly) or 1.0
        lx, ly = lx / n, ly / n
        px, py = -ly, lx
        tip = (x + lx * 2.1 * r, y + ly * 2.1 * r)
        b1 = (x + lx * 0.95 * r + px * 0.75 * r, y + ly * 0.95 * r + py * 0.75 * r)
        b2 = (x + lx * 0.95 * r - px * 0.75 * r, y + ly * 0.95 * r - py * 0.75 * r)
        self.entities.append(Entity("SOLID", (tip, b1, b2), layer))
        self.line(*tip, *b1, layer); self.line(*b1, *b2, layer); self.line(*b2, *tip, layer)
        if cut_to is not None:
            dx, dy = cut_to[0] - x, cut_to[1] - y
            d = math.hypot(dx, dy)
            if d > r:
                ux, uy = dx / d, dy / d
                stub = min(d, r + 3.0 * s)    # a short cut-line stub: never through the dimension strings
                self.dashed(x + ux * r, y + uy * r, x + ux * stub, y + uy * stub, layer, 6.0, 1.5)

    def fill_rect(self, x: float, y: float, width: float, height: float, material: str) -> None:
        if width > 0.5 and height > 0.5:
            self.fill([(x, y), (x + width, y), (x + width, y + height), (x, y + height)], material)

    def circle(self, x: float, y: float, radius: float, layer: str = "A-FURN") -> None:
        self.entities.append(Entity("CIRCLE", (round(x, 3), round(y, 3), round(radius, 3)), layer))

    def arc(self, x: float, y: float, radius: float, start_deg: float, end_deg: float, layer: str = "A-DOOR") -> None:
        self.entities.append(Entity("ARC", (round(x, 3), round(y, 3), round(radius, 3), round(start_deg % 360, 3), round(end_deg % 360, 3)), layer))

    def text(self, x: float, y: float, value: str, size_mm: float = 2.5, layer: str = "A-ANNO",
             align: str = "left", rotation: float = 0.0) -> None:
        """size_mm is the printed height on paper; align is left, center or right.
        Never below MIN_TEXT_MM, the smallest ISO 3098 lettering height."""
        size_mm = max(size_mm, MIN_TEXT_MM)
        layer = iden(layer)  # text never sits on a geometry layer: it goes to the matching -IDEN layer
        self.entities.append(Entity("TEXT", (round(x, 3), round(y, 3), round(size_mm * self.scale, 3), value, align, rotation), layer))

    def fit_text(self, x: float, y: float, value: str, size_mm: float, max_width: float, layer: str = "A-ANNO", align: str = "left") -> None:
        """Text at up to size_mm, shrunk so it never runs past max_width (model units)."""
        def size(v: str) -> float:
            return min(size_mm, max_width / (max(len(v), 1) * 0.95 * self.scale))
        if size(value) < MIN_TEXT_MM:  # too long at the ISO minimum: the drafting abbreviations first
            short = " ".join(ROOM_ABBREV.get(w, w) for w in value.split(" "))
            if size(short) < MIN_TEXT_MM and " " in short:  # then two lines, split nearest the middle
                # fields separated by 3 spaces (title-block "REV   STATUS   DATE") split between fields, never
                # mid-phrase (review: "PRELIMINARY - FOR / COORDINATION")
                sep = "   " if short.count("   ") else " "
                words = short.split(sep)
                cut = min(range(1, len(words)), key=lambda k: abs(len(sep.join(words[:k])) - len(sep.join(words[k:]))))
                top, bottom = sep.join(words[:cut]), sep.join(words[cut:])
                if min(size(top), size(bottom)) >= MIN_TEXT_MM:
                    f = min(size(top), size(bottom))
                    if "ROOM-TAG" in layer:
                        # room tags grow upwards: the bottom line takes the single line's place, so the size /
                        # area lines stacked under the name stay clear (cadkit audit: '/ DRY STORE' over the size)
                        self.text(x, y + 1.4 * f * self.scale, top, f, layer, align)
                        self.text(x, y, bottom, f, layer, align)
                    else:   # everything else (title block disclaimer ...) keeps the original split about y
                        self.text(x, y + 0.6 * f * self.scale, top, f, layer, align)
                        self.text(x, y - 0.8 * f * self.scale, bottom, f, layer, align)
                    return
                if "DISCLAIMER" in layer:   # narrow title cell (key plan beside it): three lines, stacked upwards
                    n = len(words)
                    a, b = min(((i, j) for i in range(1, n - 1) for j in range(i + 1, n)),     # most even rows
                               key=lambda c: max(len(" ".join(words[:c[0]])), len(" ".join(words[c[0]:c[1]])), len(" ".join(words[c[1]:]))))
                    rows = [" ".join(words[:a]), " ".join(words[a:b]), " ".join(words[b:])]
                    f = min(size(r) for r in rows)
                    if f >= MIN_TEXT_MM:
                        for i, r in enumerate(rows):
                            self.text(x, y + (2 - i) * 1.4 * f * self.scale, r, f, layer, align)
                        return
            value = short
        fitted = size(value)
        if fitted < MIN_TEXT_MM:
            # Never cut a label short with "..." (cadkit audit 2026-11-21: "K05...", "RECEIVI..." on every sheet).
            # A tagged item (K05, B01, D3 ...) keeps just its tag - the schedule carries the full name;
            # anything else stays one full line at the ISO minimum (callers stack size / area lines under it,
            # so wrapping here would collide with them).
            tag = re.match(r"^([A-Z]{1,2}\d{1,3}[A-Z]?)\s", value)
            if tag:
                self.text(x, y, tag.group(1), min(size_mm, max(size(tag.group(1)), MIN_TEXT_MM)), layer, align)
                return
            self.text(x, y, value, MIN_TEXT_MM, layer, align)
            return
        self.text(x, y, value, fitted, layer, align)

    def dashed(self, x1: float, y1: float, x2: float, y2: float, layer: str, dash_mm: float = 3.0, gap_mm: float = 1.5) -> None:
        """Dashed line drawn as segments, so it plots dashed without linetype tables."""
        length = math.hypot(x2 - x1, y2 - y1)
        if length == 0:
            return
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        dash, gap = dash_mm * self.scale, gap_mm * self.scale
        pos = 0.0
        while pos < length:
            end = min(pos + dash, length)
            self.line(x1 + ux * pos, y1 + uy * pos, x1 + ux * end, y1 + uy * end, layer)
            pos = end + gap

    def bounds(self) -> Rect:
        xs: list[float] = []
        ys: list[float] = []
        for e in self.entities:
            v = e.values
            if e.kind == "LINE":
                xs += [v[0], v[2]]; ys += [v[1], v[3]]
            elif e.kind == "SOLID":
                xs += [p[0] for p in v]; ys += [p[1] for p in v]
            elif e.kind in ("CIRCLE", "ARC"):
                xs += [v[0] - v[2], v[0] + v[2]]; ys += [v[1] - v[2], v[1] + v[2]]
            elif e.kind == "TEXT":
                w = _text_width(v[3], v[2])
                x0 = v[0] - (w / 2 if v[4] == "center" else w if v[4] == "right" else 0)
                if v[5]:
                    xs += [v[0] - v[2], v[0]]; ys += [v[1], v[1] + w]
                else:
                    xs += [x0, x0 + w]; ys += [v[1], v[1] + v[2]]
        if not xs:
            return Rect(0, 0, 1, 1)
        return Rect(min(xs), min(ys), max(xs), max(ys))


def _text_width(value: str, height: float) -> float:
    return len(str(value)) * height * 0.82


def _spread(positions: list[float], min_gap: float) -> list[float]:
    """Shift sorted label positions apart (keeping order) so none are closer than min_gap."""
    order = sorted(range(len(positions)), key=lambda i: positions[i])
    out = list(positions)
    for prev, cur in zip(order, order[1:]):
        out[cur] = max(out[cur], out[prev] + min_gap)
    return out


# --------------------------------------------------------------------------
# plan primitives
# --------------------------------------------------------------------------

def _face_gaps(b: Building, axis: str, at: float) -> list[tuple[float, float]]:
    """Opening intervals on a wall face line (axis 'y' = horizontal face at y)."""
    gaps = []
    for o in b.openings:
        r = o.rect
        if axis == "y" and o.side in ("N", "S") and (math.isclose(r.y0, at) or math.isclose(r.y1, at)):
            gaps.append((r.x0, r.x1))
        if axis == "x" and o.side in ("E", "W") and (math.isclose(r.x0, at) or math.isclose(r.x1, at)):
            gaps.append((r.y0, r.y1))
    return gaps


def _gapped(sheet: Sheet, axis: str, at: float, lo: float, hi: float, gaps: list[tuple[float, float]], layer: str) -> None:
    spans = [(lo, hi)]
    for a, c in gaps:
        nxt = []
        for s, e in spans:
            if c <= s or a >= e:
                nxt.append((s, e)); continue
            if a > s: nxt.append((s, a))
            if c < e: nxt.append((c, e))
        spans = nxt
    for s, e in spans:
        if axis == "y":
            sheet.line(s, at, e, at, layer)
        else:
            sheet.line(at, s, at, e, layer)


def _rect_faces(sheet: Sheet, b: Building, r: Rect, layer: str) -> None:
    _gapped(sheet, "y", r.y0, r.x0, r.x1, _face_gaps(b, "y", r.y0), layer)
    _gapped(sheet, "y", r.y1, r.x0, r.x1, _face_gaps(b, "y", r.y1), layer)
    _gapped(sheet, "x", r.x0, r.y0, r.y1, _face_gaps(b, "x", r.x0), layer)
    _gapped(sheet, "x", r.x1, r.y0, r.y1, _face_gaps(b, "x", r.x1), layer)


HATCH_MATERIAL = {"A-WALL-PATT": "brick", "S-COLS-PATT": "rcc", "S-FNDN-PATT": "pcc", "A-FLOR-PATT": "screed"}


def _hatch_region(sheet: Sheet, outer: Rect, holes: list[Rect], spacing: float, layer: str) -> None:
    """45-degree hatch of `outer` minus `holes`, as plain lines (y = x + c); on a superhatch sheet the region is also
    filled with its material (brick, concrete, PCC, screed)."""
    sheet.native["hatches"].append((outer, list(holes), spacing, layer))
    if _SUPERHATCH["on"]:
        from archcad.native import hatch_rects
        for q in hatch_rects(outer, list(holes)):
            sheet.fill_rect(q.x0, q.y0, q.w, q.h, HATCH_MATERIAL.get(layer, "brick"))
    c = outer.y0 - outer.x1
    while c < outer.y1 - outer.x0:
        lo, hi = max(outer.x0, outer.y0 - c), min(outer.x1, outer.y1 - c)
        if hi > lo:
            spans = [(lo, hi)]
            for h in holes:
                a, e = max(h.x0, h.y0 - c), min(h.x1, h.y1 - c)
                if e <= a:
                    continue
                nxt = []
                for s, t in spans:
                    if e <= s or a >= t:
                        nxt.append((s, t)); continue
                    if a > s: nxt.append((s, a))
                    if e < t: nxt.append((e, t))
                spans = nxt
            for s, t in spans:
                if t - s > 1:
                    sheet.line(s, s + c, t, t + c, layer)
        c += spacing


def _rcc_hatch(sheet: Sheet, r: Rect, layer: str = "A-WALL-PATT") -> None:
    """Reinforced concrete in section, as the reference drawings show it: aggregate - small triangles and dots - spread
    over the cut (a fixed pseudo-random pattern, so the drawing is the same every run). Paper-size marks: a 1.2 mm
    triangle and a 0.4 mm dot on about a 4 mm grid."""
    s = sheet.scale
    sheet.fill_rect(r.x0, r.y0, r.w, r.h, "rcc")
    step = 4.0 * s
    tri = 0.6 * s
    k = 0
    y = r.y0 + step / 2
    while y < r.y1:
        x = r.x0 + step / 2 + (step / 2 if k % 2 else 0)
        j = 0
        while x < r.x1:
            h = (k * 7 + j * 13) % 10  # a fixed scatter
            px = min(max(x + (h - 5) * 0.08 * step, r.x0 + tri), r.x1 - tri)
            py = min(max(y + ((h * 3) % 10 - 5) * 0.06 * step, r.y0 + tri), r.y1 - tri)
            if r.y1 - r.y0 > 2 * tri and r.x1 - r.x0 > 2 * tri:
                if h % 3 == 0:
                    sheet.polyline([(px - tri, py - tri * 0.6), (px + tri, py - tri * 0.6), (px, py + tri * 0.9)], layer)
                else:
                    sheet.circle(px, py, 0.2 * s, layer)
            x += step
            j += 1
        y += step * 0.8
        k += 1


def _swing_zone(b: Building, o: Opening) -> Rect:
    """The square a door's leaf sweeps, on the side it opens to."""
    r, room = o.rect, b.room(o.room).rect
    inward = {"N": (0, -1), "S": (0, 1), "E": (-1, 0), "W": (1, 0)}[o.side]
    if o.swing == "out":
        inward = (-inward[0], -inward[1])
    w = o.width
    if o.side in ("N", "S"):
        face = (room.y1 if o.side == "N" else room.y0) if o.swing != "out" else (r.y1 if o.side == "N" else r.y0)
        return Rect(r.x0, min(face, face + inward[1] * w), r.x1, max(face, face + inward[1] * w))
    face = (room.x1 if o.side == "E" else room.x0) if o.swing != "out" else (r.x1 if o.side == "E" else r.x0)
    return Rect(min(face, face + inward[0] * w), r.y0, max(face, face + inward[0] * w), r.y1)


def _sliding(b: Building, o: Opening) -> bool:
    """A small store, utility or pooja door whose swing would cross another door's: drawn (and built) sliding."""
    rooms = {o.room} | {x.name for x in b.rooms if x.rect.x0 <= o.rect.x1 and o.rect.x0 <= x.rect.x1
                        and x.rect.y0 <= o.rect.y1 and o.rect.y0 <= x.rect.y1}
    if o.kind != "door" or o.width >= 1200 or not any(b.room(n).occupancy in ("store", "utility", "pooja") for n in rooms):
        return False
    z = _swing_zone(b, o)
    return any(p is not o and p.kind == "door" and _overlap(z, _swing_zone(b, p)) > 0 for p in b.openings)


def _door(sheet: Sheet, b: Building, o: Opening) -> None:
    r, room = o.rect, b.room(o.room).rect
    if _sliding(b, o):  # two leaves on the wall face, overlapping at the middle, the way they slide
        if o.side in ("N", "S"):
            y = r.cy
            sheet.rect(r.x0, y - 20, r.w * 0.55, 30, "A-DOOR"); sheet.rect(r.x0 + r.w * 0.45, y + 10, r.w * 0.55, 30, "A-DOOR")
        else:
            x = r.cx
            sheet.rect(x - 20, r.y0, 30, r.h * 0.55, "A-DOOR"); sheet.rect(x + 10, r.y0 + r.h * 0.45, 30, r.h * 0.55, "A-DOOR")
        return
    inward, leaves = _door_leaves(b, o)
    for h_, l_, w_ in leaves:
        leaf_end = (h_[0] + inward[0] * w_, h_[1] + inward[1] * w_)
        sheet.line(*h_, *leaf_end, "A-DOOR")
        ang_latch = math.degrees(math.atan2(l_[1] - h_[1], l_[0] - h_[0]))
        ang_leaf = math.degrees(math.atan2(inward[1], inward[0]))
        ux, uy = l_[0] - h_[0], l_[1] - h_[1]
        start, end = (ang_latch, ang_leaf) if ux * inward[1] - uy * inward[0] > 0 else (ang_leaf, ang_latch)
        sheet.arc(h_[0], h_[1], w_, start, end, "A-DOOR")


def _door_leaves(b: Building, o: Opening) -> tuple[tuple[int, int], list]:
    """The way a hinged door's leaves open (unit vector) and each leaf as (hinge point, latch point, width): one leaf
    below 1500, else a pair hung on the two jambs meeting in the middle. The leaf hangs on the face of the wall it
    opens from."""
    r, room = o.rect, b.room(o.room).rect
    inward = {"N": (0, -1), "S": (0, 1), "E": (-1, 0), "W": (1, 0)}[o.side]
    out = o.swing == "out"  # the leaf hangs on the wall's far face and opens away from the room
    if out:
        inward = (-inward[0], -inward[1])
    if o.side in ("N", "S"):
        face_y = (r.y1 if o.side == "N" else r.y0) if out else (room.y1 if o.side == "N" else room.y0)
        a, c = (r.x0, r.x1) if o.hinge == "start" else (r.x1, r.x0)
        hinge, latch = (a, face_y), (c, face_y)
    else:
        face_x = (r.x1 if o.side == "E" else r.x0) if out else (room.x1 if o.side == "E" else room.x0)
        a, c = (r.y0, r.y1) if o.hinge == "start" else (r.y1, r.y0)
        hinge, latch = (face_x, a), (face_x, c)
    leaves = [(hinge, latch, o.width)] if o.width < 1500 else [(hinge, latch, o.width / 2), (latch, hinge, o.width / 2)]
    return inward, leaves


def _jambs(sheet: Sheet, o: Opening, layer: str) -> None:
    r = o.rect
    if o.side in ("N", "S"):
        sheet.line(r.x0, r.y0, r.x0, r.y1, layer); sheet.line(r.x1, r.y0, r.x1, r.y1, layer)
    else:
        sheet.line(r.x0, r.y0, r.x1, r.y0, layer); sheet.line(r.x0, r.y1, r.x1, r.y1, layer)


def _window(sheet: Sheet, o: Opening) -> None:
    r = o.rect
    _jambs(sheet, o, "A-WALL")
    if o.side in ("N", "S"):
        for f in (0.4, 0.6):
            y = r.y0 + r.h * f
            sheet.line(r.x0, y, r.x1, y, "A-GLAZ")
        sheet.line(r.x0, r.y0, r.x1, r.y0, "A-GLAZ"); sheet.line(r.x0, r.y1, r.x1, r.y1, "A-GLAZ")
    else:
        for f in (0.4, 0.6):
            x = r.x0 + r.w * f
            sheet.line(x, r.y0, x, r.y1, "A-GLAZ")
        sheet.line(r.x0, r.y0, r.x0, r.y1, "A-GLAZ"); sheet.line(r.x1, r.y0, r.x1, r.y1, "A-GLAZ")


def _stair_symbol(sheet: Sheet, b: Building, room: Room) -> None:
    """Dog-leg flights, treads, landings and the UP/DN arrow, in the stair core."""
    st = design(b.storey_height)
    r, s = room.rect, sheet.scale
    door = next((o for o in b.openings if o.kind != "window" and (o.room == room.name or touch_across(r, o.rect))), None)
    along_y = r.h >= r.w
    lo, hi = (r.y0, r.y1) if along_y else (r.x0, r.x1)
    near_lo = door is None or ((door.rect.cy if along_y else door.rect.cx) - lo) <= (hi - (door.rect.cy if along_y else door.rect.cx))
    land = max(st.landing, (door.width + 150) if door is not None else 0)  # the door's leaf stays on the landing
    a0 = lo + land if near_lo else hi - land  # flights start after the near landing
    sign = 1 if near_lo else -1
    fw = max(st.flight_width, ((r.w if along_y else r.h) - 150) / 2)  # the flights fill the shaft, a narrow well between
    across = [(r.x0, r.x0 + fw), (r.x1 - fw, r.x1)] if along_y else [(r.y0, r.y0 + fw), (r.y1 - fw, r.y1)]
    for c0, c1 in across:
        for k in range(st.flights[0]):
            t = a0 + sign * k * st.tread
            if along_y:
                sheet.line(c0, t, c1, t, "A-ANNO")
            else:
                sheet.line(t, c0, t, c1, "A-ANNO")
    end = a0 + sign * st.run
    for (c0, c1), d in zip(across, (1, -1)):
        m = (c0 + c1) / 2
        p0, p1 = (a0, end) if d == 1 else (end, a0)
        if along_y:
            sheet.line(m, p0, m, p1, "A-ANNO")
            sheet.polyline([(m - 1.2 * s, p1 - sign * d * 2 * s), (m, p1), (m + 1.2 * s, p1 - sign * d * 2 * s)], "A-ANNO", closed=False)
        else:
            sheet.line(p0, m, p1, m, "A-ANNO")
            sheet.polyline([(p1 - sign * d * 2 * s, m - 1.2 * s), (p1, m), (p1 - sign * d * 2 * s, m + 1.2 * s)], "A-ANNO", closed=False)
    # the ground floor goes up, the top floor down, the floors between both ways
    label = ("UP" if b.elevation == 0 else "DN" if b.elevation >= _MULTI.get("top", 0) else "UP / DN") + f" {st.risers}R"
    x, y = ((across[1][0] + across[1][1]) / 2, end + sign * (1.0 if sign > 0 else 2.6) * s) if along_y else (end + sign * 5 * s, (across[1][0] + across[1][1]) / 2)
    sheet.text(x, y, label, 1.8, "A-ANNO", "center")


def _plan_base(sheet: Sheet, b: Building, *, hatch: bool = True, tags: bool = True, openings: bool = True) -> None:
    for room in b.rooms:
        if room.occupancy == "stair":
            _stair_symbol(sheet, b, room)
        elif room.occupancy == "lift":  # the car, counterweight and landing doors (symbols.lift), at the door side
            r = room.rect
            door = next((o for o in b.openings if o.kind != "window" and (o.room == room.name or _touches(o, r))), None)
            back = {"N": "S", "S": "N", "E": "W", "W": "E"}.get(door.side if door is not None and door.room == room.name
                                                                 else OPPOSITE.get(door.side, "") if door is not None else "", "N")
            _as_block(sheet, "LIFT", r.x0, r.y0, lambda r=r, b_=back: symbols.draw(sheet, "lift", r, b_))
    f = b.footprint
    _rect_faces(sheet, b, f, "A-WALL")
    for room in b.rooms:
        _rect_faces(sheet, b, room.rect, "A-WALL")
    cols = [r for _, r in frame(b).columns]
    if hatch:
        _hatch_region(sheet, f, [r.rect for r in b.rooms] + [o.rect for o in b.openings] + cols, 4.0 * sheet.scale / 2.5, "A-WALL-PATT")
    for c in cols:  # RCC columns: outline and a dense hatch
        sheet.rect(c.x0, c.y0, c.w, c.h, "S-COLS")
        if hatch:
            _rcc_hatch(sheet, c, "S-COLS-PATT")
    for o in b.openings:
        if o.kind == "window":
            _window(sheet, o)
        else:
            _jambs(sheet, o, "A-WALL")
            if o.kind == "door" and openings:
                _door(sheet, b, o)
    if tags:
        for room in b.rooms:
            r = room.rect
            nm_ = _fit_name(sheet, room.name, r.w - 300)
            if min(r.w, r.h) < 4.0 * sheet.scale or not nm_:
                continue  # too small on paper for a legible name (a bath at 1:300): left off, not cut short; the room
                # schedule lists it
            ax, ay = _tag_spot(sheet, b, room)
            sheet.fit_text(ax, ay + 1.0 * sheet.scale, room.name.upper() if nm_ == room.name.upper() else nm_, 3.0,
                           r.w - 300, "A-AREA-IDEN", "center")
            name_h = sheet.entities[-1].values[2] if sheet.entities[-1].kind == "TEXT" else 3.0 * sheet.scale
            size = f"{length(r.w)} x {length(r.h)}" if _DISPLAY["ft"] else f"{room.area_m2:.2f} m2"
            if r.h >= 8.0 * sheet.scale and len(size) * 0.95 * 2.0 * sheet.scale <= r.w - 200:
                sheet.text(ax, ay - 3.5 * sheet.scale, size, 2.0, "A-AREA-IDEN", "center")
            else:
                size = ""  # (the AutoCAD room tag carries what the sheet shows)
            sheet.native["room_tags"].append((ax, ay, room.name.upper(), size, name_h))


def _section_marks(sheet: Sheet, b: Building) -> None:
    s = sheet.scale
    for label, axis, at in section_cuts(b):
        if axis == "x":  # the bubbles stand beyond the dimension chains and the grid bubbles (not on them)
            ends = [(at, -40 * s, -1), (at, b.footprint.y1 + 32 * s, 1)]
            sheet.dashed(at, -36 * s, at, b.footprint.y1 + 28 * s, "A-SECT", 8, 2)
            for x, y, d in ends:
                sheet.circle(x, y, 3.5 * s, "A-SECT")
                sheet.text(x, y - 1.2 * s, label, 3.0, "A-SECT", "center")
                sheet.text(x, y - 7 * s, "{sheet:section-" + str(section_cuts(b).index((label, axis, at)) + 1) + "}", 1.8, "A-SECT", "center")
                # arrow points the viewing direction: west for a north-south cut, as the section draws it (south
                # on the left)
                sheet.polyline([(x - 3.5 * s, y), (x - 8 * s, y), (x - 6 * s, y + 1.5 * s)], "A-SECT", closed=False)
        else:
            sheet.dashed(-36 * s, at, b.footprint.x1 + 28 * s, at, "A-SECT", 8, 2)
            for x in (-40 * s, b.footprint.x1 + 32 * s):
                sheet.circle(x, at, 3.5 * s, "A-SECT")
                sheet.text(x, at - 1.2 * s, label, 3.0, "A-SECT", "center")
                sheet.text(x, at - 7 * s, "{sheet:section-" + str(section_cuts(b).index((label, axis, at)) + 1) + "}", 1.8, "A-SECT", "center")
                sheet.polyline([(x, at + 3.5 * s), (x, at + 8 * s), (x - 1.5 * s, at + 6 * s)], "A-SECT", closed=False)


def _north(sheet: Sheet, x: float, y: float) -> None:
    s = sheet.scale
    sheet.circle(x, y, 6 * s, "A-ANNO")
    sheet.polyline([(x, y + 6 * s), (x - 2.5 * s, y - 4 * s), (x, y - 2 * s), (x + 2.5 * s, y - 4 * s)], "A-ANNO")
    sheet.text(x, y + 7.5 * s, "N", 3.5, "A-ANNO", "center")


_DISPLAY = {"ft": False}  # set per sheet set by build_sheets from project.display_units
_SUPERHATCH = {"on": False}  # on while a sheet's superhatch (material-filled) version is built
_MULTI = {"levels": False}  # set by build_sheets: a multi-storey project names its floors


def length(mm: float) -> str:
    """A length as the drawing set shows it: millimetres, or feet and inches (12'-6")."""
    if not _DISPLAY["ft"]:
        return f"{mm:.0f}"
    inches = round(mm / 25.4)
    return f"{inches // 12}'-{inches % 12}\""


def area_text(m2: float) -> str:
    return f"{m2 * 10.7639:.0f} SQ.FT" if _DISPLAY["ft"] else f"{m2:.2f} m2"


def _dim_chain(sheet: Sheet, axis: str, points: list[float], at: float, ref: float, text_side: float = 1) -> None:
    """Chain dimension. axis 'x': horizontal chain at y=at; 'y': vertical at x=at.

    `ref` is the wall face the extension lines start from.
    """
    s = sheet.scale
    pts = sorted(set(round(p, 3) for p in points))
    gap = 1.5 * s
    tick = 1.2 * s
    for a, c in zip(pts, pts[1:]):
        sheet.native["dims"].append((axis, a, c, at, ref))
    for p in pts:
        if axis == "x":
            sheet.line(p, ref + math.copysign(gap, at - ref), p, at + math.copysign(2 * s, at - ref), "A-DIMS")
            sheet.line(p - tick, at - tick, p + tick, at + tick, "A-DIMS")
        else:
            sheet.line(ref + math.copysign(gap, at - ref), p, at + math.copysign(2 * s, at - ref), p, "A-DIMS")
            sheet.line(at - tick, p - tick, at + tick, p + tick, "A-DIMS")
    if axis == "x":
        sheet.line(pts[0] - 2 * s, at, pts[-1] + 2 * s, at, "A-DIMS")
    else:
        sheet.line(at, pts[0] - 2 * s, at, pts[-1] + 2 * s, "A-DIMS")
    # Text sits centred on its segment; segments too short for their text get
    # their labels spread along the chain so neighbours never overlap.
    mids = [(a + c) / 2 for a, c in zip(pts, pts[1:])]
    labels = [length(c - a) for a, c in zip(pts, pts[1:])]
    pitch = max((_text_width(t, 2.2 * s) for t in labels), default=0) + 1.5 * s
    if len(pts) > 2 and (pts[-1] - pts[0]) < pitch * len(labels):  # too crowded to spread: label only what fits
        keep = [i for i, (a, c) in enumerate(zip(pts, pts[1:])) if c - a >= 0.6 * pitch]
        mids = [(pts[i] + pts[i + 1]) / 2 for i in keep]
        labels = [labels[i] for i in keep]
        placed = mids
        for mid, label in zip(mids, labels):
            off = 0.8 * s if text_side > 0 else -3.2 * s
            if axis == "x":
                sheet.text(mid, at + off, label, 2.2, "A-DIMS", "center")
            else:
                sheet.text(at - off, mid, label, 2.2, "A-DIMS", "center", 90)
        return
    placed = _spread(mids, pitch)
    for mid, pos, label in zip(mids, placed, labels):
        off = 0.8 * s if text_side > 0 else -3.2 * s
        if axis == "x":
            sheet.text(pos, at + off, label, 2.2, "A-DIMS", "center")
            if abs(pos - mid) > 1:
                sheet.line(mid, at, pos, at + off, "A-DIMS")
        else:
            sheet.text(at - off, pos, label, 2.2, "A-DIMS", "center", 90)
            if abs(pos - mid) > 1:
                sheet.line(at, mid, at - off, pos, "A-DIMS")


def _exterior_dims(sheet: Sheet, b: Building, detailed: bool) -> None:
    s, f = sheet.scale, b.footprint
    south = [f.x0, f.x1] + [v for o in b.exterior_openings("S") for v in o.along()]
    west = [f.y0, f.y1] + [v for o in b.exterior_openings("W") for v in o.along()]
    _dim_chain(sheet, "x", [f.x0, f.x1], f.y0 - 22 * s, f.y0)
    _dim_chain(sheet, "x", south, f.y0 - 14 * s, f.y0)
    _dim_chain(sheet, "y", [f.y0, f.y1], f.x0 - 22 * s, f.x0)
    _dim_chain(sheet, "y", west, f.x0 - 14 * s, f.x0)
    if detailed:
        north_pts = [f.x0, f.x1] + [v for r in b.rooms if math.isclose(r.rect.y1, b.interior.y1) for v in (r.rect.x0, r.rect.x1)]
        east_pts = [f.y0, f.y1] + [v for r in b.rooms if math.isclose(r.rect.x1, b.interior.x1) for v in (r.rect.y0, r.rect.y1)]
        _dim_chain(sheet, "x", north_pts, f.y1 + 14 * s, f.y1, -1)
        _dim_chain(sheet, "y", east_pts, f.x1 + 14 * s, f.x1, -1)


# Section cuts: label, axis of the cut line, coordinate.
def section_cuts(b: Building) -> tuple[tuple[str, str, float], ...]:
    """Section A-A runs north-south at a third of the width, B-B east-west at
    0.717 of the depth (x=3000, y=8600 on the benchmark). A cut that would run
    inside a wall is moved to the middle of the nearest room, so a section never
    slices along a partition."""
    def settle(axis: str, at: float) -> float:
        rooms = [r.rect for r in b.rooms]
        lo_hi = [(r.x0, r.x1) if axis == "x" else (r.y0, r.y1) for r in rooms]
        if any(lo < at < hi for lo, hi in lo_hi):
            return at
        lo, hi = min(lo_hi, key=lambda s: min(abs(s[0] - at), abs(s[1] - at)))
        return round((lo + hi) / 2 / 50) * 50
    def crossed(axis: str, at: float) -> int:
        """Lived-in rooms and stairs the cut runs through (a section explains the rooms and the stair, not a shaft)."""
        lived = ("living", "sleeping", "dining", "kitchen", "bathroom", "toilet", "stair", "office", "work", "guest")
        return sum((r.rect.x0 < at < r.rect.x1 if axis == "x" else r.rect.y0 < at < r.rect.y1) * (2 if r.occupancy == "stair" else 1)
                   for r in b.rooms if r.occupancy in lived or r.occupancy.startswith(("guest", "office")))

    def best(axis: str, default: float) -> float:
        """The cut through the most lived-in rooms and the stair, then the most doors and windows (a section shows how
        openings sit in the walls), else the default."""
        cands = [settle(axis, default)] + [settle(axis, round((o.rect.cx if axis == "x" else o.rect.cy) / 50) * 50)
                                            for o in b.openings if o.side in (("N", "S") if axis == "x" else ("E", "W"))]
        return max(cands, key=lambda at: (crossed(axis, at), len(b.openings_cut(axis, at)), -abs(at - default)))
    cached = _MULTI.get("cuts")
    if cached and cached[0] == b.footprint:
        return cached[1]
    f = b.footprint
    # numbered (1-1, 2-2): the grid lines already use the letters
    return (("1", "x", best("x", round(f.w / 3 / 50) * 50)), ("2", "y", best("y", round(f.h * 0.717 / 50) * 50)))


# --------------------------------------------------------------------------
# sheets
# --------------------------------------------------------------------------

def _floor_plan(b: Building) -> Sheet:
    sheet = Sheet("floor-plan", "GROUND FLOOR PLAN" if b.elevation == 0 and _MULTI["levels"] else "FLOOR PLAN", 50)
    _plan_base(sheet, b)
    for o in b.openings:
        if o.kind != "opening" and sheet.scale < 200:  # (a key plan at 1:200 or coarser leaves them to the schedules)
            r = o.rect
            x, y = (r.cx, r.y1 + 2.5 * sheet.scale) if o.side in ("N", "S") else (r.x1 + 3.5 * sheet.scale, r.cy)
            if o.exterior:
                x, y = {"N": (r.cx, r.y1 + 3 * sheet.scale), "S": (r.cx, r.y0 - 5 * sheet.scale),
                        "E": (r.x1 + 5 * sheet.scale, r.cy), "W": (r.x0 - 5 * sheet.scale, r.cy)}[o.side]
            _text_clear(sheet, x, y, o.name, 2.0, "A-DOOR-IDEN" if o.kind == "door" else "A-GLAZ-IDEN")
    for room in b.rooms:  # lift shafts: a planning tag under the car
        if room.occupancy == "lift":
            r = room.rect
            sheet.fit_text(r.cx, r.y0 + 1.2 * sheet.scale, f"SHAFT {r.w:.0f}x{r.h:.0f}", 1.6, r.w - 200, "A-ANNO", "center")
    _entrance_steps(sheet, b)
    _exterior_dims(sheet, b, detailed=False)
    _section_marks(sheet, b)
    _grids(sheet, b)
    _room_numbers_and_levels(sheet, b)
    _elevation_markers(sheet, b)
    _north(sheet, b.footprint.x1 + 30 * sheet.scale, b.footprint.y1 - 10 * sheet.scale)
    return sheet


def _entrance_steps(sheet: Sheet, b: Building) -> None:
    """Three 300 mm treads outside each exterior door (plinth 450 = 3 risers of 150), with an UP arrow note."""
    s = sheet.scale
    for o in b.openings:
        if o.kind != "door" or not o.exterior:
            continue
        r = o.rect
        a, c = o.along()
        for i in range(1, 4):
            w = (c - a) + 300 * i
            m = (a + c) / 2
            if o.side == "S":
                sheet.rect(m - w / 2, r.y0 - 300 * i, w, 300, "A-ANNO")
            elif o.side == "N":
                sheet.rect(m - w / 2, r.y1 + 300 * (i - 1), w, 300, "A-ANNO")
            elif o.side == "W":
                sheet.rect(r.x0 - 300 * i, m - w / 2, 300, w, "A-ANNO")
            else:
                sheet.rect(r.x1 + 300 * (i - 1), m - w / 2, 300, w, "A-ANNO")
        tx, ty = {"S": (r.cx, r.y0 - 900 - 3 * s), "N": (r.cx, r.y1 + 900 + 1 * s),
                  "W": (r.x0 - 900 - 8 * s, r.cy), "E": (r.x1 + 900 + 1 * s, r.cy)}[o.side]
        sheet.text(tx, ty, "3 STEPS UP", 1.6, "A-ANNO", "center" if o.side in ("N", "S") else "left")


def grid_lines(b: Building) -> tuple[list[float], list[float]]:
    """The structural grid: the column lines of the preliminary RCC frame (archcad.structure),
    x positions (grids 1, 2, 3 ...) and y positions (grids A, B, C ...)."""
    fr = frame(b)
    if b.building_type == "residential":
        return fr.xs, fr.ys
    # a commercial floor labels its primary grid: lines with a column at both outer walls; columns of internal cores
    # and toilet partitions stand off-grid (dimensioned from it), as on a drafted framing plan
    cols = [(r.cx, r.cy) for _, r in fr.columns]
    if not cols:
        return fr.xs, fr.ys
    lo_x, hi_x = min(c[0] for c in cols), max(c[0] for c in cols)
    lo_y, hi_y = min(c[1] for c in cols), max(c[1] for c in cols)
    on = lambda a, b_: abs(a - b_) < 450  # noqa: E731
    xs = [x for x in fr.xs if any(on(cx, x) and on(cy, lo_y) for cx, cy in cols) and any(on(cx, x) and on(cy, hi_y) for cx, cy in cols)]
    ys = [y for y in fr.ys if any(on(cy, y) and on(cx, lo_x) for cx, cy in cols) and any(on(cy, y) and on(cx, hi_x) for cx, cy in cols)]

    def fill(main: list[float], every: list[float]) -> list[float]:
        """No two labelled lines more than 6 m apart: the column line nearest the middle of a wider gap joins the grid."""
        main = sorted(main)
        while True:
            gaps = [(b_ - a_, a_, b_) for a_, b_ in zip(main, main[1:]) if b_ - a_ > 6000]
            if not gaps:
                return main
            _, a_, b_ = max(gaps)
            inside = [v for v in every if a_ + 500 < v < b_ - 500]
            if not inside:
                return main
            main = sorted(main + [min(inside, key=lambda v: abs(v - (a_ + b_) / 2))])
    return (fill(xs, fr.xs) if len(xs) >= 2 else fr.xs), (fill(ys, fr.ys) if len(ys) >= 2 else fr.ys)


def _grids(sheet: Sheet, b: Building) -> None:
    s, fp = sheet.scale, b.footprint
    xs, ys = grid_lines(b)

    def stagger(vals: list[float]) -> list[float]:
        """How far (in bubble steps) each bubble steps out: a grid line closer than a bubble's width to the one
        before it takes its bubble one step further out, on a short leader, so no two bubbles touch."""
        out, last = [], {}
        for v in vals:
            k = 0
            while k in last and v - last[k] < 6.6 * s:
                k += 1
            last[k] = v
            out.append(k)
        return out
    for i, (x, k) in enumerate(zip(xs, stagger(xs))):
        sheet.dashed(x, fp.y0 - 28 * s, x, fp.y1 + 20 * s, "A-GRID", 6, 1.5)
        for y, d in ((fp.y0 - 31 * s, -1), (fp.y1 + 23 * s, 1)):
            y_ = y + d * k * 7 * s
            if k:
                sheet.line(x, y + d * 3 * s, x, y_ - d * 3 * s, "A-GRID")
            sheet.circle(x, y_, 3 * s, "A-GRID")
            sheet.text(x, y_ - 1.2 * s, str(i + 1), 2.5, "A-GRID", "center")
            sheet.native["grids"].append((x, y_, str(i + 1)))
    for j, (y, k) in enumerate(zip(ys, stagger(ys))):
        sheet.dashed(fp.x0 - 28 * s, y, fp.x1 + 20 * s, y, "A-GRID", 6, 1.5)
        for x, d in ((fp.x0 - 31 * s, -1), (fp.x1 + 23 * s, 1)):
            x_ = x + d * k * 7 * s
            if k:
                sheet.line(x + d * 3 * s, y, x_ - d * 3 * s, y, "A-GRID")
            sheet.circle(x_, y, 3 * s, "A-GRID")
            sheet.text(x_, y - 1.2 * s, grid_label(j), 2.5, "A-GRID", "center")
            sheet.native["grids"].append((x_, y, grid_label(j)))


def _room_numbers_and_levels(sheet: Sheet, b: Building) -> None:
    s = sheet.scale
    base = b.elevation / 1000
    for i, room in enumerate(b.rooms, 1):
        r = room.rect
        if min(r.w, r.h) < max(2400, 16 * s) or r.w < 24 * s:  # small rooms (or any room at a small scale) keep
            continue  # the name tag only: no clutter
        wet = room.occupancy in ("bathroom", "toilet")
        ax, ay = sheet.anchors.get(room.name, (r.cx, r.cy))  # with the room's name (placed clear of door swings)
        sheet.rect(ax - 3 * s, ay + 5 * s, 6 * s, 3.5 * s, "A-ROOM-NUMB")
        sheet.text(ax, ay + 5.8 * s, f"{i:02d}", 2.0, "A-ROOM-NUMB", "center")
        sheet.native["room_numbers"].append((ax, ay + 5 * s, f"{i:02d}"))
        level = base - (0.025 if wet else 0)  # dry area of a wet room 25 below the door (rule bath.floor_steps)
        lx, ly = ax, ay - 7.5 * s
        sheet.polyline([(lx - 1.2 * s, ly + 1.5 * s), (lx + 1.2 * s, ly + 1.5 * s), (lx, ly)], "A-ANNO-LEVL")
        sheet.text(lx + 2 * s, ly, f"FFL {level:+.3f}", 1.8, "A-ANNO-LEVL")
        fc_ = standards_data()["interiors"]["finishes"]["wet_false_ceiling_mm"]
        ceiling = min(b.ceiling, fc_) if wet or room.occupancy == "kitchen" else b.ceiling  # wet rooms and the kitchen
        # drop to their false ceiling (services above), as the reflected ceiling plan and the finish schedule show
        sheet.text(lx + 2 * s, ly - 2.6 * s, f"CH {ceiling:.0f}", 1.6, "A-ANNO-LEVL")


ELEV_LETTER = {"N": "A", "E": "B", "S": "C", "W": "D"}  # interior elevation letters, clockwise from north


def _elevation_markers(sheet: Sheet, b: Building) -> None:
    """Four-way interior elevation marker in each room that has an elevation sheet; the sheet number is filled in later."""
    s = sheet.scale
    for room in interior_rooms(b):
        r = room.rect
        if min(r.w, r.h) < 14 * s:  # the marker would fill the room on paper: the elevation sheets still name the room
            continue
        texts = [bx for bx in (_ent_box(e, s) for e in sheet.entities if e.kind == "TEXT") if bx]
        def crowd(p: tuple[float, float]) -> int:  # labels within the marker's reach (its arrows and letters)
            return sum(bx[0] < p[0] + 6 * s and bx[2] > p[0] - 6 * s and bx[1] < p[1] + 6 * s and bx[3] > p[1] - 6 * s for bx in texts)
        x, y = min(((r.x0 + fx * r.w, r.y0 + fy * r.h) for fx, fy in ((0.3, 0.3), (0.7, 0.3), (0.3, 0.7), (0.7, 0.7), (0.5, 0.25))),
                   key=crowd)  # the quarter of the room clear of its name, number and level tags
        sheet.circle(x, y, 2.5 * s, "A-SECT")
        for side, (dx, dy) in zip("NESW", ((0, 1), (1, 0), (0, -1), (-1, 0))):
            tip = (x + dx * 4 * s, y + dy * 4 * s)
            sheet.polyline([(x + dx * 2.5 * s - dy * 1.2 * s, y + dy * 2.5 * s - dx * 1.2 * s), tip,
                            (x + dx * 2.5 * s + dy * 1.2 * s, y + dy * 2.5 * s + dx * 1.2 * s)], "A-SECT")
            # the letter of the elevation this arrow looks at, as the interior sheet titles it
            sheet.text(tip[0] + dx * 1.8 * s, tip[1] + dy * 1.8 * s - 0.8 * s, ELEV_LETTER[side], 1.6, "A-SECT", "center")
        sheet.text(x, y - 1 * s, "{sheet:interior-elevations-" + _slug(room.name) + "}", 1.8, "A-SECT", "center")


def _dimension_plan(b: Building) -> Sheet:
    sheet = Sheet("dimension-plan", "DIMENSION PLAN", 50)
    _plan_base(sheet, b, tags=False, openings=False)
    _exterior_dims(sheet, b, detailed=True)
    s = sheet.scale
    for room in b.rooms:
        r = room.rect
        nm = _fit_name(sheet, room.name, r.w - 300, 2.5) or _fit_name(sheet, room.name, r.w - 300)
        size = f"{length(r.w)} x {length(r.h)}"  # the project's units, as the chains
        if nm and r.h >= 6 * s:
            sheet.fit_text(r.cx, r.cy + 1.5 * s, nm, 2.5, r.w - 300, "A-ROOM-TAG", "center")
        if r.h >= 6 * s and len(size) * 0.95 * MIN_TEXT_MM * s <= r.w - 300:
            sheet.fit_text(r.cx, r.cy - 2.5 * s, size, 2.2, r.w - 300, "A-ANNO", "center")
    return sheet


def _floor_finish(sheet: Sheet, b: Building) -> None:
    """Each room's floor finish drawn as the reference plans draw it, under the furniture: 600 x 600 vitrified tile in
    living, dining, kitchen and circulation; engineered wood planks (150 wide, staggered joints) in bedrooms; 300 x 300
    anti-skid tile in baths and wet areas. Lines stop short of furniture, fittings and room names (their boxes), so the
    drawing stays legible; a light layer (A-FLOR-PATT)."""
    s = sheet.scale
    keep = [bx for bx in (_ent_box(e, s) for e in sheet.entities
                          if e.layer in ("A-FURN", "A-FIXT", "A-ROOM-TAG", "A-AREA-IDEN", "P-SAN") or e.layer.startswith("A-FURN")) if bx]

    def run(x0: float, y0: float, x1: float, y1: float) -> None:  # an axis line, cut round the kept boxes
        horiz = abs(y1 - y0) < 1
        lo, hi = (x0, x1) if horiz else (y0, y1)
        spans = [(lo, hi)]
        for bx in keep:
            if horiz and not (bx[1] - 60 <= y0 <= bx[3] + 60) or not horiz and not (bx[0] - 60 <= x0 <= bx[2] + 60):
                continue
            a, e = (bx[0] - 60, bx[2] + 60) if horiz else (bx[1] - 60, bx[3] + 60)
            nxt = []
            for s_, t_ in spans:
                if e <= s_ or a >= t_:
                    nxt.append((s_, t_)); continue
                if a > s_: nxt.append((s_, a))
                if e < t_: nxt.append((e, t_))
            spans = nxt
        for s_, t_ in spans:
            if t_ - s_ > 40:
                sheet.line(s_, y0, t_, y1, "A-FLOR-PATT") if horiz else sheet.line(x0, s_, x1, t_, "A-FLOR-PATT")

    for room in b.rooms:
        r = room.rect
        occ = room.occupancy
        if occ in ("stair", "lift", "parking", "shaft", "duct") or r.w < 600 or r.h < 600:
            continue
        if occ in ("bathroom", "toilet", "utility", "wash"):
            g = 300.0
            for k in range(1, int(r.w / g) + 1):
                if r.x0 + k * g < r.x1 - 20:
                    run(r.x0 + k * g, r.y0, r.x0 + k * g, r.y1)
            for k in range(1, int(r.h / g) + 1):
                if r.y0 + k * g < r.y1 - 20:
                    run(r.x0, r.y0 + k * g, r.x1, r.y0 + k * g)
        elif occ in ("sleeping", "study", "dress", "guest"):  # planks along the room's long side, joints staggered
            along_x = r.w >= r.h
            n = int((r.h if along_x else r.w) / 150)
            for k in range(1, n + 1):
                c = (r.y0 if along_x else r.x0) + k * 150
                if along_x:
                    run(r.x0, c, r.x1, c)
                else:
                    run(c, r.y0, c, r.y1)
                off = 600 + (k % 3) * 400  # the butt joints, every 1.2 m, shifted row to row
                p_ = (r.x0 if along_x else r.y0) + off
                while p_ < (r.x1 if along_x else r.y1) - 100:
                    if along_x:
                        run(p_, c - 150, p_, c) if c - 150 >= r.y0 else None
                    else:
                        run(c - 150, p_, c, p_) if c - 150 >= r.x0 else None
                    p_ += 1200
        else:
            g = 600.0
            for k in range(1, int(r.w / g) + 1):
                if r.x0 + k * g < r.x1 - 20:
                    run(r.x0 + k * g, r.y0, r.x0 + k * g, r.y1)
            for k in range(1, int(r.h / g) + 1):
                if r.y0 + k * g < r.y1 - 20:
                    run(r.x0, r.y0 + k * g, r.x1, r.y0 + k * g)


def _furniture_plan(b: Building) -> Sheet:
    sheet = Sheet("furniture-plan", "FURNITURE LAYOUT PLAN", 50)
    _plan_base(sheet, b, tags=False)
    for room in b.rooms:
        _furnish(sheet, room, b)
    for room in b.rooms:
        r = room.rect
        name = re.sub(r"^(ENTRY|BATH) \d{3}$", lambda m: "ENT" if m.group(1) == "ENTRY" else "TOI", room.name.upper())
        short = " ".join(ROOM_ABBREV.get(w, w) for w in name.split(" "))
        per = 0.95 * MIN_TEXT_MM * sheet.scale  # one letter's width at the smallest lettering
        if len(short) * per > r.w - 300 or room.area_m2 < 4.0:  # a small room: the short drafting name, no flat letter
            bare = re.sub(r" [A-Z]$", "", name)
            bare = re.sub(r"^(ENTRY|BATH) \d{3}$", lambda m: m.group(1), bare)
            compact = SMALL_ROOM.get(bare, "ENT" if bare == "ENTRY" else bare)
            if len(compact) * per <= r.w - 200:
                x_, y, hits_ = _clear_spot(sheet, r, compact, MIN_TEXT_MM, with_hits=True)
                if hits_ == 0 or room.occupancy not in ("dress", "circulation"):  # a walk-in or wash lobby full of its
                    sheet.fit_text(x_ + len(compact) * 0.95 * MIN_TEXT_MM * sheet.scale / 2, y, compact, MIN_TEXT_MM,
                                   r.w - 200, "A-ROOM-TAG", "center")  # fittings reads without a name
                continue
        if room.occupancy != "stair" and r.h > r.w and len(short) * per > r.w - 300 and len(short) * per <= r.h - 300:
            # a narrow room (bath, walk-in): its name runs up the room rather than being cut short
            size = min(2.2, (r.h - 300) / (len(short) * 0.95 * sheet.scale))
            cols = [bx for bx in (_ent_box(e, sheet.scale) for e in sheet.entities if e.layer.startswith("S-COLS")) if bx
                    and bx[0] < r.x1 and bx[2] > r.x0 and bx[1] < r.y1 and bx[3] > r.y0]
            def crossed(xc):  # the columns a name running up the room at xc would cross
                return sum(1 for bx in cols if bx[0] < xc + size * sheet.scale and bx[2] > xc - size * sheet.scale)
            xc = min((r.cx, r.x0 + 0.3 * r.w, r.x1 - 0.3 * r.w), key=crossed)
            sheet.text(xc + 0.5 * size * sheet.scale, r.cy, short, size, "A-ROOM-TAG", "center", rotation=90)
            continue
        if room.occupancy == "lift":  # under the car
            sheet.fit_text(r.cx, r.y0 + 1.2 * sheet.scale, name, 2.2, r.w - 200, "A-ROOM-TAG", "center")
            continue
        if room.occupancy == "stair":  # on the landing beyond the flights, clear of the treads
            st_ = design(b.storey_height)
            door = next((o for o in b.openings if o.kind != "window" and (o.room == room.name or touch_across(r, o.rect))), None)
            if r.h >= r.w:
                near_lo = door is None or door.rect.cy - r.y0 <= r.y1 - door.rect.cy
                # against the far wall of the far landing, the UP/DN note being nearer the flights
                y = r.y0 + 150 + 1.0 * 2.2 * sheet.scale if not near_lo else r.y1 - 150 - 1.6 * 2.2 * sheet.scale
                sheet.fit_text(r.cx, y, name, 2.2, r.w - 300, "A-ROOM-TAG", "center")
                continue
        if room.name.startswith("Lift Lobby") and any(x_.name.startswith("Lift Lobby") and x_.rect.w * x_.rect.h > r.w * r.h
                                                       for x_ in b.rooms):
            continue  # one lift lobby: named once, in its largest part
        # place exactly the text that will print: the full name at 2.2 if it fits the room, else the short form
        text_ = (name if len(name) * 0.95 * 2.2 * sheet.scale <= r.w - 600 else short).replace("LIFT LOBBY", "LIFT LOBBY")
        text_ = re.sub(r"^LIFT LOBBY.*", "LIFT LOBBY", text_)
        size_ = max(MIN_TEXT_MM, min(2.2, (r.w - 600) / (len(text_) * 0.95 * sheet.scale)))
        if room.occupancy == "parking":
            from archcad.interiors import fixtures as _fx
            cars = sum(f_.kind == "car" and f_.room == room.name for f_ in _fx(b))
            text_ = f"{text_} ({cars} CARS)" if cars else text_
        # the full name where it finds clear floor; else the short name, then the room's short drafting name
        tries = []
        bare_ = re.sub(r" [A-Z]$", "", name)
        for t_ in dict.fromkeys([text_, short + text_[len(name):] if text_.startswith(name) else short, bare_,
                                 re.sub(r" [A-Z]$", "", short), SMALL_ROOM.get(bare_, "")]):
            if t_:
                sz = max(MIN_TEXT_MM, min(2.2, (r.w - 600) / (len(t_) * 0.95 * sheet.scale)))
                x, y, hits = _clear_spot(sheet, r, t_, sz, with_hits=True)
                tries.append((hits, t_, sz, x, y))
                if hits == 0:
                    break
        if room.occupancy in ("dress", "circulation") and room.area_m2 < 6.0 and all(t[0] for t in tries):
            continue  # a small lobby or walk-in full of its fittings: named by them, not overprinted
        _, text_, size_, x, y = min(tries, key=lambda t: t[0])
        if room.occupancy in ("stair", "lift") and min(t[0] for t in tries) >= 10:
            continue  # no clear spot off its UP/DN note: the treads name the stair here (the floor plan names it)
        sheet.fit_text(x, y, text_, size_, r.x1 - 300 - x, "A-ROOM-TAG")  # never into the next room
        if room.area_m2 >= 4.0 and room.occupancy not in ("stair", "lift"):  # its area and floor level, as the references tag rooms
            wet_ = room.occupancy in ("bathroom", "toilet")
            sheet.text(x, y - 1.6 * size_ * sheet.scale, f"{area_text(room.area_m2)}  FFL {'-15' if wet_ else '+-0'}", 1.8, "A-AREA-IDEN")
    _floor_finish(sheet, b)
    _exterior_dims(sheet, b, True)
    _north(sheet, b.footprint.x1 + 30 * sheet.scale, b.footprint.y1 - 10 * sheet.scale)
    return sheet


def _ent_box(e: Entity, scale: float) -> tuple[float, float, float, float] | None:
    """Bounding box of a drawn entity (model units), for keeping labels clear of furniture and door swings."""
    v = e.values
    if e.kind == "LINE":
        return min(v[0], v[2]), min(v[1], v[3]), max(v[0], v[2]), max(v[1], v[3])
    if e.kind in ("CIRCLE", "ARC"):
        return v[0] - v[2], v[1] - v[2], v[0] + v[2], v[1] + v[2]
    if e.kind == "TEXT" and not v[5]:
        w = len(str(v[3])) * 0.95 * v[2]
        x0 = v[0] - (w / 2 if v[4] == "center" else w if v[4] == "right" else 0)
        return x0, v[1], x0 + w, v[1] + v[2]
    if e.kind == "TEXT" and abs(v[5]) == 90:  # text running up the page (a tag along a tall item)
        w = len(str(v[3])) * 0.95 * v[2]
        return v[0] - v[2], v[1] - w / 2, v[0], v[1] + w / 2
    return None


def _clear_spot(sheet: Sheet, r: Rect, value: str, size_mm: float, with_hits: bool = False) -> tuple:
    """Where a room name (left-aligned) crosses the fewest drawn lines, furniture labels and door swings in the room:
    scanned from the top-left corner (the usual place) row by row; walls and structure do not count."""
    h = min(size_mm, (r.w - 600) / (max(len(value), 1) * 0.95 * sheet.scale)) * sheet.scale
    w = len(value) * 0.95 * h
    boxes = []
    for e in sheet.entities:
        if e.layer.startswith(("A-WALL", "A-GLAZ", "A-ROOM")) or (e.layer.startswith("S-") and not e.layer.startswith("S-COLS")):
            continue  # (columns are obstacles: a name never sits on one)
        bx = _ent_box(e, sheet.scale)
        if bx and bx[0] < r.x1 and bx[2] > r.x0 and bx[1] < r.y1 and bx[3] > r.y0:
            boxes.append((*bx, 10 if e.kind == "TEXT" else 1))  # printing over other text is far worse than over a line
    for *_, i0, i1 in sheet.native.get("blocks", []):  # a furniture block is solid: no name inside a bed's outline
        bb = [b_ for b_ in (_ent_box(e, sheet.scale) for e in sheet.entities[i0:i1]) if b_]
        if bb:
            bx = (min(q[0] for q in bb), min(q[1] for q in bb), max(q[2] for q in bb), max(q[3] for q in bb))
            if bx[0] < r.x1 and bx[2] > r.x0 and bx[1] < r.y1 and bx[3] > r.y0:
                boxes.append((*bx, 1))
    pad = 0.3 * h
    best, spot = math.inf, (r.x0 + 300, r.y1 - 600)
    y = r.y1 - 600
    while y >= r.y0 + 250:
        x = r.x0 + 300
        while x + w <= r.x1 - 250:
            hits = sum(wt for b0, b1, b2, b3, wt in boxes if b0 < x + w + pad and b2 > x - pad and b1 < y + h + pad and b3 > y - pad)
            if hits < best:
                best, spot = hits, (x, y)
                if hits == 0:
                    return (*spot, 0) if with_hits else spot
            x += 200
        y -= 200
    return (*spot, best) if with_hits else spot


def _overlap(a: Rect, c: Rect) -> float:
    return max(0.0, min(a.x1, c.x1) - max(a.x0, c.x0)) * max(0.0, min(a.y1, c.y1) - max(a.y0, c.y0))


def _door_swings(b: Building, room: Room) -> list[Rect]:
    return door_swings(b, room)


def iden(layer: str) -> str:
    """The label layer for a geometry layer (A-FURN -> A-FURN-IDEN), or the layer itself if it is already annotation."""
    items = standards_data()["layers"]["items"]
    return layer if items.get(layer, {}).get("annotation") else f"{layer}-IDEN" if f"{layer}-IDEN" in items else "A-ANNO"


def _rrect(sheet: Sheet, x: float, y: float, w: float, h: float, r: float, layer: str = "A-FURN") -> None:
    """Rectangle with rounded corners (upholstery, table tops, sanitary ware) as four lines and four arcs."""
    r = max(0.0, min(r, w / 2 - 1, h / 2 - 1))
    if r <= 0:
        sheet.rect(x, y, w, h, layer)
        return
    sheet.line(x + r, y, x + w - r, y, layer); sheet.line(x + r, y + h, x + w - r, y + h, layer)
    sheet.line(x, y + r, x, y + h - r, layer); sheet.line(x + w, y + r, x + w, y + h - r, layer)
    for cx, cy, a0 in ((x + w - r, y + r, 270), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        sheet.arc(cx, cy, r, a0, a0 + 90, layer)


def _symbol(sheet: Sheet, f: Fixture, layer: str) -> bool:
    """Detailed plan symbols (after the reviewed library blocks: upholstery with cushions, round cafe tables, double
    sinks, burners, shelving) for fixtures otherwise drawn as plain boxes. False when the kind has none."""
    q, k = f.rect, f.kind
    if k == "turn":  # the 1500 wheelchair turning circle, dashed
        n_ = 24
        for i in range(n_):
            if i % 2 == 0:
                a0, a1 = 2 * math.pi * i / n_, 2 * math.pi * (i + 1) / n_
                sheet.line(q.cx + 750 * math.cos(a0), q.cy + 750 * math.sin(a0), q.cx + 750 * math.cos(a1), q.cy + 750 * math.sin(a1), "A-ANNO")
        return True
    if k == "stub-wall":  # a 100 partition (the WC alcove's side): a wall, hatched
        sheet.rect(q.x0, q.y0, q.w, q.h, "A-WALL")
        step = 60
        L = q.h if q.h >= q.w else q.w
        for i in range(1, int(L / step)):
            if q.h >= q.w:
                sheet.line(q.x0, q.y0 + i * step, q.x1, min(q.y1, q.y0 + i * step + q.w), "A-WALL")
            else:
                sheet.line(q.x0 + i * step, q.y0, min(q.x1, q.x0 + i * step + q.h), q.y1, "A-WALL")
        return True
    if k == "linen":  # a linen cupboard: the carcass, shelves dashed, named
        sheet.rect(q.x0, q.y0, q.w, q.h, layer)
        sheet.line(q.x0, q.y0, q.x1, q.y1, layer)
        sheet.text(q.cx, q.cy, "LINEN", 1.8, "A-ANNO", "center")
        return True
    if k == "rail":  # a grab rail
        sheet.rect(q.x0, q.y0, q.w, q.h, layer)
        return True
    if k == "bike":  # a two-wheeler stand: the bay marked out, the bike's line along it
        sheet.rect(q.x0, q.y0, q.w, q.h, "A-ANNO")
        sheet.line(q.cx, q.y0 + 200, q.cx, q.y1 - 200, layer)
        sheet.circle(q.cx, q.y0 + 350, 150, layer); sheet.circle(q.cx, q.y1 - 350, 150, layer)
        sheet.text(q.cx + 0.9 * sheet.scale, q.cy, "2W", 1.8, "A-ANNO", "center", rotation=90)
        return True
    if k == "car":  # the 2.5 x 5.0 bay marked out, a car in it (nose to the back) and the bay's label
        sheet.rect(q.x0, q.y0, q.w, q.h, "A-ANNO")
        along_y = q.h >= q.w  # the car lies along the bay's length, its nose to the bay's back
        symbols.draw(sheet, "car", q, f.backs_onto if f.backs_onto in (("N", "S") if along_y else ("E", "W")) else
                     ("N" if along_y else "E"), layer)
        sheet.text(q.cx, q.cy - 0.9 * sheet.scale, f.label or "CAR", 1.8, "A-ANNO", "center")
        return True
    if k == "sofa":
        back = f.backs_onto or ("N" if q.w >= q.h else "W")
        symbols.draw(sheet, "sofa", q, back, seats=max(1, round((q.w if back in ("N", "S") else q.h) / 650)))
    elif k == "chair":
        if f.backs_onto:
            symbols.draw(sheet, "chair", q, f.backs_onto)
        else:  # no wall to face away from: a loose task or meeting chair, drawn the same whichever way it turns
            symbols.draw(sheet, "task-chair", q, "N")
    elif k == "table":  # a square top reads as a round table (cafe, banquet)
        symbols.draw(sheet, "table", q, "N", round_=max(q.w, q.h) <= 1800 and abs(q.w - q.h) < 150)
    elif k == "workstation":
        symbols.draw(sheet, "workstation", q, f.backs_onto or ("N" if q.w >= q.h else "W"))
    elif k == "cubicle":
        symbols.draw(sheet, "cubicle", q, f.backs_onto or ("N" if q.w <= q.h else "W"))
    elif k == "ahu":
        symbols.draw(sheet, "ahu", q, "N" if q.w >= q.h else "W")
    elif k == "screen":  # a toughened glass partition: two thin lines
        if q.w >= q.h:
            sheet.line(q.x0, q.y0, q.x1, q.y0, "A-GLAZ"); sheet.line(q.x0, q.y1, q.x1, q.y1, "A-GLAZ")
        else:
            sheet.line(q.x0, q.y0, q.x0, q.y1, "A-GLAZ"); sheet.line(q.x1, q.y0, q.x1, q.y1, "A-GLAZ")
    elif k in ("counter", "prep", "desk", "vanity"):
        _rrect(sheet, q.x0, q.y0, q.w, q.h, 25, "A-FURN")
        if min(q.w, q.h) >= 500:  # the worktop nosing
            sheet.rect(q.x0 + 40, q.y0 + 40, q.w - 80, q.h - 80, "A-FURN")
    elif k in ("sink", "range"):  # along the wall it backs onto (else along its length)
        symbols.draw(sheet, k, q, f.backs_onto or ("N" if q.w >= q.h else "W"), layer)
    elif k in ("rack", "shelf"):
        sheet.rect(q.x0, q.y0, q.w, q.h, "A-FURN")
        along_x = q.w >= q.h
        L = q.w if along_x else q.h
        n = max(1, round(L / 900))
        for j in range(1, n):
            if along_x:
                sheet.line(q.x0 + L * j / n, q.y0, q.x0 + L * j / n, q.y1, "A-FURN")
            else:
                sheet.line(q.x0, q.y0 + L * j / n, q.x1, q.y0 + L * j / n, "A-FURN")
        if min(q.w, q.h) >= 500:  # a double-sided gondola: the spine down the middle
            if along_x:
                sheet.line(q.x0, q.cy, q.x1, q.cy, "A-FURN")
            else:
                sheet.line(q.cx, q.y0, q.cx, q.y1, "A-FURN")
    else:
        return False
    if f.label and k not in ("chair", "sink", "range", "sofa", "desk", "vanity", "screen") and f.label.upper() != f.room.upper():  # the tag inside the item (along it if the item is tall), shortened or left off
        per = 0.95 * MIN_TEXT_MM * sheet.scale
        for lab in ([("COOK" if "COOK" in f.label else f.label[:4])] if k == "range" else
                    [f.label, re.sub(r"\s*\(.*\)", "", f.label), f.label.split(" / ")[0].split(" ")[0]]):
            if len(lab) * per <= q.w - 100 and q.h >= 2.4 * sheet.scale:
                sheet.text(q.cx, q.cy - 1.0 * sheet.scale, lab, 1.8, iden("A-FURN"), "center")
                break
            if len(lab) * per <= q.h - 100 and q.w >= 2.4 * sheet.scale:
                sheet.text(q.cx + 0.9 * sheet.scale, q.cy, lab, 1.8, iden("A-FURN"), "center", rotation=90)
                break
    return True


def _box(sheet: Sheet, x: float, y: float, w: float, h: float, layer: str = "A-FURN", label: str = "") -> None:
    sheet.rect(x, y, w, h, layer)
    # the tag only where it fits inside the item (never across a wall); a long thin item takes it along its length
    if label and len(label) * 0.95 * MIN_TEXT_MM * sheet.scale <= w - 100 and h >= 2.4 * sheet.scale:
        sheet.text(x + w / 2, y + h / 2 - 1.0 * sheet.scale, label, 1.8, iden(layer), "center")
    elif label and len(label) * 0.95 * MIN_TEXT_MM * sheet.scale <= h - 100 and w >= 3.2 * sheet.scale:
        sheet.text(x + w / 2 + 0.9 * sheet.scale, y + h / 2, label, 1.8, iden(layer), "center", rotation=90)




def _tag_spot(sheet: Sheet, b: Building, room: Room) -> tuple[float, float]:
    """Where a room's tag group (number, name, size, level) stands: the spot nearest the room's centre that keeps the
    group clear of door swings, other labels and the structural grid lines, as a drafter moves a tag off an arc."""
    s, r = sheet.scale, room.rect
    numbered = min(r.w, r.h) >= max(2400, 16 * s) and r.w >= 24 * s
    up, down = (9.0 * s, 10.5 * s) if numbered else (4.5 * s, 4.5 * s)
    half = min(r.w / 2 - 150, max(len(room.name) * 0.95 * 3.0 * s, 14 * s) / 2)
    swings = [_swing_zone(b, o) for o in b.openings if o.kind == "door"]
    arcs = [bx for bx in (_ent_box(e, s) for e in sheet.entities if e.kind in ("ARC", "TEXT")) if bx]
    xs, ys = grid_lines(b) if sheet.name.endswith("floor-plan") else ([], [])

    def cost(x: float, y: float) -> float:
        box = (x - half, y - down, x + half, y + up)
        hit = sum(_overlap(Rect(*box), q) for q in swings) / 1e4
        hit += 3 * sum(bx[0] < box[2] and bx[2] > box[0] and bx[1] < box[3] and bx[3] > box[1] for bx in arcs)
        hit += 2 * sum(box[0] < gx < box[2] for gx in xs) + 2 * sum(box[1] < gy < box[3] for gy in ys)
        hit += 4 * sum(q.x0 < box[2] and q.x1 > box[0] and q.y0 < box[3] and q.y1 > box[1] for q in sheet.keepout)
        inside = box[0] >= r.x0 + 100 and box[2] <= r.x1 - 100 and box[1] >= r.y0 + 100 and box[3] <= r.y1 - 100
        return hit + (0 if inside else 50) + math.dist((x, y), (r.cx, r.cy)) / (40 * s)
    cands = [(r.x0 + r.w * fx, r.y0 + r.h * fy) for fx in (0.5, 0.35, 0.65, 0.25, 0.75) for fy in (0.5, 0.35, 0.65, 0.25, 0.75)]
    spot = min(cands, key=lambda p: cost(*p))
    sheet.anchors[room.name] = spot
    return spot


def _fit_name(sheet: Sheet, name: str, width: float, size: float = MIN_TEXT_MM) -> str | None:
    """The fullest form of a room's name that fits `width` at `size`: the name, its drafting short form, the small-room
    name (with the flat's letter); None when none fits (left off, never cut short with "...")."""
    name = name.upper()
    bare = re.sub(r" [A-Z]$", "", name)
    tag = name[len(bare):]
    short = " ".join(ROOM_ABBREV.get(w, w) for w in name.split(" "))
    small = SMALL_ROOM.get(bare) or SMALL_ROOM.get(" ".join(ROOM_ABBREV.get(w, w) for w in bare.split(" ")), "")
    for c in (name, short, small + tag if small else "", small):
        if c and len(c) * 0.95 * size * sheet.scale <= width:
            return c
    return None


def _text_clear(sheet: Sheet, x: float, y: float, value: str, size: float, layer: str, align: str = "center") -> bool:
    """Place a tag unless it would print over another label (room names, areas, other tags): a tag left off is still
    in the schedules, two tags on top of each other are read as neither."""
    sheet.text(x, y, value, size, layer, align)
    new = _ent_box(sheet.entities[-1], sheet.scale)
    pad = 0.4 * sheet.scale
    for e in sheet.entities[:-1]:
        if e.kind != "TEXT":
            continue
        bx = _ent_box(e, sheet.scale)
        if bx and new and bx[0] < new[2] + pad and new[0] < bx[2] + pad and bx[1] < new[3] + pad and new[1] < bx[3] + pad:
            sheet.entities.pop()
            return False
    return True


def _wall_side(q: Rect) -> str:
    """With no wall recorded: the item's long side is taken as its back (N for a wide item, W for a tall one)."""
    return "N" if q.w >= q.h else "W"


def _tag(sheet: Sheet, q: Rect, label: str) -> None:
    """An item's name inside it where it fits (along it if the item is tall)."""
    if not label:
        return
    per = 0.95 * MIN_TEXT_MM * sheet.scale
    if len(label) * per <= q.w - 100 and q.h >= 2.4 * sheet.scale:
        sheet.text(q.cx, q.cy - 1.0 * sheet.scale, label, 1.8, iden("A-FURN"), "center")
    elif len(label) * per <= q.h - 100 and q.w >= 3.2 * sheet.scale:
        sheet.text(q.cx + 0.9 * sheet.scale, q.cy, label, 1.8, iden("A-FURN"), "center", rotation=90)


def block_members(sheet: Sheet, start: int, end: int) -> list[int]:
    """Indices of the geometry (not the text) a block group holds."""
    return [i for i in range(start, end) if sheet.entities[i].kind != "TEXT"]


def clip_segment(x0: float, y0: float, x1: float, y1: float, holes) -> list[tuple[float, float, float, float]]:
    """The parts of a segment outside every rectangle in `holes` (x0, y0, x1, y1): a floor pattern stops at the
    furniture standing on it (owner, 2026-11-22: 'the flooring can't be shown in the furniture')."""
    keep = [(0.0, 1.0)]
    dx, dy = x1 - x0, y1 - y0
    for hx0, hy0, hx1, hy1 in holes:
        lo, hi = 0.0, 1.0                                   # parameter range inside this rectangle (Liang-Barsky)
        for p, q in ((-dx, x0 - hx0), (dx, hx1 - x0), (-dy, y0 - hy0), (dy, hy1 - y0)):
            if p == 0:
                if q < 0:
                    lo, hi = 1.0, 0.0
                continue
            t = q / p
            if p < 0:
                lo = max(lo, t)
            else:
                hi = min(hi, t)
        if lo >= hi:
            continue
        keep = [part for a, b in keep for part in ((a, min(b, lo)), (max(a, hi), b)) if part[1] - part[0] > 1e-9]
    return [(x0 + dx * a, y0 + dy * a, x0 + dx * b, y0 + dy * b) for a, b in keep]


def _as_block(sheet: Sheet, kind: str, x: float, y: float, draw: Callable[[], None]) -> None:
    """Run `draw`, then record its geometry as one AutoCAD block reference (kind, base point); the labels stay text.
    Identical geometry shares one block definition (save_dxf names it from the shape)."""
    start = len(sheet.entities)
    draw()
    if block_members(sheet, start, len(sheet.entities)):
        sheet.native["blocks"].append((kind.upper().replace(" ", "-") or "ITEM", x, y, start, len(sheet.entities)))


def _draw_fixture(sheet: Sheet, f: Fixture, layer: str = "A-FIXT") -> None:
    _as_block(sheet, f.kind, f.rect.x0, f.rect.y0, lambda: _draw_fixture_geometry(sheet, f, layer))


def _draw_fixture_geometry(sheet: Sheet, f: Fixture, layer: str = "A-FIXT") -> None:
    """Plan symbol of a shared fixture object."""
    q = f.rect
    back = f.backs_onto or _wall_side(q)
    if f.kind in ("wc", "basin", "shower", "urinal", "hob", "fridge", "bathtub"):  # the library blocks (symbols.py)
        symbols.draw(sheet, f.kind, q, back, layer)
        if f.kind == "fridge" and f.label:
            _tag(sheet, q, f.label)
    elif f.kind == "wall-unit":
        # above the 1200 cut: the whole outline dashed, whichever wall the unit hangs on (SCRIBD_HARVEST_LOG.md)
        for a, c in (((q.x0, q.y0), (q.x1, q.y0)), ((q.x1, q.y0), (q.x1, q.y1)), ((q.x1, q.y1), (q.x0, q.y1)), ((q.x0, q.y1), (q.x0, q.y0))):
            sheet.dashed(*a, *c, layer, 2, 1)
    elif f.kind == "mirror":
        return
    elif f.kind == "bed":
        symbols.draw(sheet, "bed", q, f.backs_onto or "N")
    elif f.kind == "side-table":
        symbols.draw(sheet, "side-table", q, back)
    elif f.kind == "wardrobe":  # shutters about 600 wide, the hanging rail (dashed) and hangers
        symbols.draw(sheet, "wardrobe", q, back)
        _tag(sheet, q, f.label)
    elif f.kind == "desk":  # the desk and its chair on the room side
        symbols.draw(sheet, "desk", q, f.backs_onto or "N")  # (its chair and pedestal name it: no tag over them)
        if not f.backs_onto:  # a free-standing desk (a cabin): its chair is a fixture of its own
            return
        c_ = 560.0
        x_, y_, bk = {"N": (q.cx - c_ / 2, q.y0 - c_ - 60, "S"), "S": (q.cx - c_ / 2, q.y1 + 60, "N"),
                      "E": (q.x0 - c_ - 60, q.cy - c_ / 2, "W"), "W": (q.x1 + 60, q.cy - c_ / 2, "E")}.get(
            f.backs_onto, (q.cx - c_ / 2, q.y1 + 60, "N"))
        symbols.draw(sheet, "office-chair", Rect(x_, y_, x_ + c_, y_ + c_), bk)
    elif _symbol(sheet, f, layer):
        pass
    else:
        _box(sheet, q.x0, q.y0, q.w, q.h, "A-FURN" if f.kind in ("workstation", "chair", "table", "sofa", "desk") else layer,
             f.label if f.kind in ("sink", "fridge", "wardrobe", "desk", "table", "counter", "sofa", "range", "prep", "escalator") else "")


# Standard furniture, mm (the usual Indian trade sizes, which are in feet):
SOFA3 = (2135, 915)      # three-seater 7'0" x 3'0"
ARMCHAIR = (840, 840)    # single seater 2'9" square
COFFEE = (1220, 610)     # centre table 4'0" x 2'0"
TV_UNIT = (1830, 460)    # 6'0" x 1'6"
RUG = (2440, 1830)       # 8'0" x 6'0"
DINING = [(2135, 1065, 3, True), (1525, 915, 2, True), (1220, 915, 2, False)]  # 8, 6 and 4 seats: 7'x3'6", 5'x3', 4'x3'
DINING_CHAIR = 460       # 1'6" square
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}


def _living_group(b: Building | None, room: Room) -> list[tuple[str, Rect, str]]:
    """The seating group (label, footprint, the way it faces), set out on the TV's centre line:

    TV unit on a wall with no door, archway or window behind it; a three-seat sofa facing it, 2.4 to 3.3 m away
    (against the far wall when that wall is within reach); a centre table 400 in front of the sofa; a single seater
    at each end of the table (one in a narrow room); a rug under the table and the sofa's front legs. Every TV wall
    and position is tried; the group clear of door swings wins, and a TV never stands in front of a window."""
    r = room.rect
    swings = _door_swings(b, room) if b is not None else []
    gaps = {sd: [] for sd in "NSEW"}
    glass = {sd: [] for sd in "NSEW"}
    for o in (b.openings if b is not None else []):
        if not (o.room == room.name or touch_across(r, o.rect)):
            continue
        q = o.rect
        sd = min("NSEW", key=lambda k_: {"N": abs(q.cy - r.y1), "S": abs(q.cy - r.y0), "E": abs(q.cx - r.x1), "W": abs(q.cx - r.x0)}[k_])
        (glass if o.kind == "window" else gaps)[sd].append(o.along())
    (sw_, sd_), (cw, cd), (tw, td), (aw, _), (rw, rd) = SOFA3, COFFEE, TV_UNIT, ARMCHAIR, RUG
    # the TV wall off a stair, lift or service duct (noise, and a duct wall carries no wiring)
    from archcad.interiors import backs_onto
    noisy = {sd: b is not None and backs_onto(b, r, sd, lambda x: x.occupancy in ("stair", "lift") or x.name.startswith("Duct"))
             for sd in "NSEW"}
    best = None
    for sd in "NSEW":
        lo, hi = (r.x0, r.x1) if sd in "NS" else (r.y0, r.y1)
        D = r.h if sd in "NS" else r.w

        def box(u0: float, u1: float, v0: float, v1: float) -> Rect:
            return {"S": Rect(u0, r.y0 + v0, u1, r.y0 + v1), "N": Rect(u0, r.y1 - v1, u1, r.y1 - v0),
                    "W": Rect(r.x0 + v0, u0, r.x0 + v1, u1), "E": Rect(r.x1 - v1, u0, r.x1 - v0, u1)}[sd]
        if D < td + 1800 + sd_ or hi - lo < sw_ + 200:
            continue
        view = min(max(D - td - sd_ - 50, 1800), 3300)  # TV front to sofa front
        if D - (td + view + sd_) < 700:
            view = min(D - td - sd_ - 50, 3600)          # too little left behind the sofa to walk: back to the wall
        lo_side, hi_side = ("W", "E") if sd in "NS" else ("S", "N")  # compass direction of u decreasing / increasing
        c = lo + sw_ / 2 + 100
        while c <= hi - sw_ / 2 - 100:
            if not any(a_ - 100 < c + tw / 2 and c - tw / 2 < c_ + 100 for a_, c_ in gaps[sd]):
                sofa_v = td + view
                wide = hi - lo >= sw_ + 2 * aw + 500
                base = [("TV UNIT", box(c - tw / 2, c + tw / 2, 0, td), OPPOSITE[sd]),
                        ("SOFA", box(c - sw_ / 2, c + sw_ / 2, sofa_v, sofa_v + sd_), sd),
                        ("TABLE", box(c - cw / 2, c + cw / 2, sofa_v - 400 - cd, sofa_v - 400), "")]
                rug = ("", box(max(lo + 50, c - rw / 2), min(hi - 50, c + rw / 2), sofa_v - rd + 300, sofa_v + 300), "")
                tv_glass = any(a_ < c + tw / 2 and c - tw / 2 < c_ for a_, c_ in glass[sd])
                for sides in (((1, -1), ) if wide else ((1,), (-1,))):  # a single seater on either end; both in a wide room
                    items = list(base)
                    for side_ in sides:
                        u0 = c + side_ * (cw / 2 + 450) - (aw if side_ < 0 else 0)
                        if lo + 50 <= u0 and u0 + aw <= hi - 50:
                            items.append(("CHAIR", box(u0, u0 + aw, sofa_v - 400 - cd / 2 - aw / 2, sofa_v - 400 - cd / 2 + aw / 2),
                                          lo_side if side_ > 0 else hi_side))
                    items.append(rug)
                    hits = sum(_overlap(q, sw) for lb, q, _ in items if lb for sw in swings)
                    key = (round(hits / 1e4) + (50 if tv_glass else 0), bool(gaps[sd]), noisy[sd], -sum(lb == "CHAIR" for lb, _, _ in items),
                           abs(c - (lo + hi) / 2), sd, sides)
                    if best is None or key < best[0]:
                        best = (key, items)
            c += 150
    return best[1] if best else []






def _furnish(sheet: Sheet, room: Room, b: Building | None = None) -> None:
    r, kind = room.rect, room.occupancy
    shared = [f for f in fixtures(b) if f.room == room.name] if b is not None else []
    for f in shared:
        _draw_fixture(sheet, f)
    if kind == "living":
        for lb, q, facing in _living_group(b, room):
            back = OPPOSITE.get(facing, "N")  # a seat's back is away from the way it faces
            if lb == "SOFA":
                _as_block(sheet, lb, q.x0, q.y0, lambda q=q, b_=back: symbols.draw(sheet, "sofa", q, b_, seats=3))
            elif lb == "CHAIR":
                _as_block(sheet, "ARMCHAIR", q.x0, q.y0, lambda q=q, b_=back: symbols.draw(sheet, "armchair", q, b_))
            elif lb in ("TABLE", "TV UNIT"):
                kind_ = "coffee-table" if lb == "TABLE" else "tv-unit"
                b_ = back if lb == "TV UNIT" else ("N" if q.w >= q.h else "W")
                _as_block(sheet, kind_.upper(), q.x0, q.y0, lambda q=q, k_=kind_, b_=b_: symbols.draw(sheet, k_, q, b_))
            elif lb:
                _as_block(sheet, lb, q.x0, q.y0, lambda q=q, lb=lb: _box(sheet, q.x0, q.y0, q.w, q.h, label=lb))
            else:
                _as_block(sheet, "RUG", q.x0, q.y0, lambda q=q: symbols.draw(sheet, "rug", q, "N" if q.w >= q.h else "W"))
    elif kind == "dining":
        # the largest table that keeps 900 behind the chairs at the ends and 1050 (chair + passage) along the sides,
        # laid along the room's long axis: 8 seats 2100 x 1000, 6 seats 1600 x 900, 4 seats 1200 x 800
        # the largest table that fits with the standard clearances (813 table-to-wall at the ends, 914 along the
        # sides so someone can edge past); a 3BHK seats at least 6, a 4BHK and up 6 to 8 (the family size)
        L, S = max(r.w, r.h), min(r.w, r.h)
        dc = standards_data()["ergonomics"]["dining"]
        end_c, side_c = dc["table_to_wall_no_traffic_mm"], dc["table_to_wall_edge_past_mm"]
        tag = room.name.rsplit(" ", 1)[1] if re.search(r" [A-Z]$", room.name) else None  # one flat of an apartment floor
        beds = sum(x.occupancy == "sleeping" and (tag is None or x.name.endswith(" " + tag)) for x in b.rooms) if b is not None else 0
        seats = lambda t: 2 * t[2] + (2 if t[3] else 0)  # noqa: E731
        tables = list(DINING)  # 8, 6 and 4 seats
        minimum = 6 if beds >= 3 else 4
        most = {0: 4, 1: 4, 2: 4, 3: 6}.get(beds, 8)  # the table matches the household, not the room: 2BHK 4, 3BHK 6, 4BHK 6 to 8
        tables = [t for t in tables if seats(t) <= most]
        good = [t for t in tables if seats(t) >= minimum and t[0] + 2 * end_c <= L and t[1] + 2 * side_c <= S]
        # nothing fits with full clearances: the smallest table that still seats the family
        tl, td, per_side, ends = good[0] if good else next(t for t in reversed(tables) if seats(t) >= minimum)
        along_x = r.w >= r.h

        def put(u0: float, v0: float, du: float, dv: float, label: str = "") -> None:
            x, y, w, h = (r.cx + u0, r.cy + v0, du, dv) if along_x else (r.cx + v0, r.cy + u0, dv, du)
            _as_block(sheet, "DINING-TABLE" if label else "CHAIR", x, y, lambda: _box(sheet, x, y, w, h, label=label))
        # the table with its chairs slides off-centre, if it must, to stay clear of doors and archways
        swings = _door_swings(b, room) if b is not None else []
        fu, fv = tl / 2 + (550 if ends else 100), td / 2 + 550  # half footprint with chairs pulled in
        best_off = None
        ru, rv = (r.w, r.h) if along_x else (r.h, r.w)
        for du_ in range(-900, 901, 150):
            for dv_ in range(-900, 901, 150):
                if (du_ and abs(du_) + fu > ru / 2 - 450) or (dv_ and abs(dv_) + fv > rv / 2 - 450):
                    continue  # keep at least 450 to every wall
                fp_ = (Rect(r.cx + du_ - fu, r.cy + dv_ - fv, r.cx + du_ + fu, r.cy + dv_ + fv) if along_x
                       else Rect(r.cx + dv_ - fv, r.cy + du_ - fu, r.cx + dv_ + fv, r.cy + du_ + fu))
                cost = (round(sum(_overlap(fp_, sw) for sw in swings) / 1e4), abs(du_) + abs(dv_))
                if best_off is None or cost < best_off[0]:
                    best_off = (cost, (du_, dv_))
        ou, ov = best_off[1] if best_off else (0.0, 0.0)

        ch = DINING_CHAIR
        placed: list[Rect] = []

        def put(u0: float, v0: float, du: float, dv: float, label: str = "", back: str = "") -> None:  # noqa: F811
            x, y, w, h = (r.cx + ou + u0, r.cy + ov + v0, du, dv) if along_x else (r.cx + ov + v0, r.cy + ou + u0, dv, du)
            placed.append(Rect(x, y, x + w, y + h))
            if label:
                _as_block(sheet, "DINING-TABLE", x, y, lambda: (symbols.draw(sheet, "table", Rect(x, y, x + w, y + h)),
                                                                _tag(sheet, Rect(x, y, x + w, y + h), label)))
            else:  # back: which side of the chair, in table axes (u-, u+, v-, v+), carries the back rail
                side = {"v-": "S", "v+": "N", "u-": "W", "u+": "E"}[back] if along_x else {"v-": "W", "v+": "E", "u-": "S", "u+": "N"}[back]
                _as_block(sheet, "DINING-CHAIR", x, y, lambda: symbols.draw(sheet, "chair", Rect(x, y, x + w, y + h), side))
        put(-tl / 2, -td / 2, tl, td, f"DINING {2 * per_side + (2 if ends else 0)}")
        pitch = tl / per_side
        for i in range(per_side):
            u = -tl / 2 + pitch * i + (pitch - ch) / 2
            put(u, -td / 2 - ch + 50, ch, ch, back="v-")  # chairs tucked 50 under the table edge
            put(u, td / 2 - 50, ch, ch, back="v+")
        if ends:
            put(-tl / 2 - ch + 50, -ch / 2, ch, ch, back="u-")
            put(tl / 2 - 50, -ch / 2, ch, ch, back="u+")
        crock = _crockery_unit(b, room, placed) if b is not None else None
        if crock is not None:
            _as_block(sheet, "CROCKERY", crock.x0, crock.y0, lambda: _box(sheet, crock.x0, crock.y0, crock.w, crock.h, label="CROCKERY"))


def _sanitary(sheet: Sheet, b: Building, room: Room, layer: str = "A-FIXT") -> list[tuple[float, float]]:
    """Draw the room's sanitary fixtures; returns drain points for the plumbing plan."""
    drains = []
    for f in fixtures(b):
        if f.room != room.name:
            continue
        _draw_fixture(sheet, f, layer)
        if f.kind in ("wc", "basin", "shower"):
            drains.append((f.rect.cx, f.rect.cy))
    return drains


# -- MEP --------------------------------------------------------------------

def _perimeter_points(b: Building, room: Room, count: int, inset: float, avoid: list[Rect] | tuple = ()) -> list[tuple[float, float]]:
    """Points evenly around the room perimeter, skipping door and window spans (and any `avoid` zone, e.g. the floor a
    door leaf sweeps)."""
    r = room.rect
    sides = [("S", r.x0, r.x1, r.y0 + inset), ("E", r.y0, r.y1, r.x1 - inset), ("N", r.x1, r.x0, r.y1 - inset), ("W", r.y1, r.y0, r.x0 + inset)]
    perim = 2 * (r.w + r.h)
    pts, spare = [], []
    for i in range(count * 4):
        d = (i + 0.5) * perim / (count * 4)
        for side, a, c, fixed in sides:
            length = abs(c - a)
            if d <= length:
                along = a + math.copysign(d, c - a)
                blocked = any(o.side == side and lo - 300 <= along <= hi + 300 for o in b.openings
                              if o.room == room.name or _touches(o, r) for lo, hi in [o.along()])
                p_ = (along, fixed) if side in ("S", "N") else (fixed, along)
                if not blocked:
                    (spare if any(q.x0 <= p_[0] <= q.x1 and q.y0 <= p_[1] <= q.y1 for q in avoid) else pts).append(p_)
                break
            d -= length
        if len(pts) == count:
            break
    return pts + spare[:count - len(pts)]  # (only when the wall has no other room for them)


def _touches(o: Opening, r: Rect) -> bool:
    q = o.rect
    return q.x0 <= r.x1 and r.x0 <= q.x1 and q.y0 <= r.y1 and r.y0 <= q.y1


def _switch_point(b: Building, room: Room) -> tuple[float, float] | None:
    """Inside the room, beside the latch side of its entrance."""
    for o in b.openings:
        if o.kind == "window" or not (o.room == room.name or (_touches(o, room.rect) and not o.exterior)):
            continue
        lo, hi = o.along()
        latch = hi + 200 if o.hinge == "start" else lo - 200
        r = room.rect
        if o.side in ("N", "S"):
            y = r.y0 + 150 if math.isclose(o.rect.y1, r.y0) or (o.room == room.name and o.side == "S") else r.y1 - 150
            return (min(max(latch, r.x0 + 150), r.x1 - 150), y)
        x = r.x0 + 150 if math.isclose(o.rect.x1, r.x0) or (o.room == room.name and o.side == "W") else r.x1 - 150
        return (x, min(max(latch, r.y0 + 150), r.y1 - 150))
    return None




def _power_points(b: Building, room: Room) -> list[tuple[float, float, str]]:
    """The dedicated 16A points a power layout shows by use: AC high on the wall away from the door, the geyser over
    the shower, fridge and hob (chimney) in the kitchen, the washing machine in the utility, the TV behind its unit."""
    r, occ, out = room.rect, room.occupancy, []
    fx = [f for f in fixtures(b) if f.room == room.name]
    if occ == "open office":  # a floor box (power and data) under every workstation
        out += [(f.rect.cx, f.rect.cy, "FB") for f in fx if f.kind == "workstation"]
    if occ in AC_ROOMS:  # on the wall farthest from the room's door (offices are air-conditioned from their AHU)
        door = next(((q.cx, q.cy) for q in door_swings(b, room)), (r.cx, r.y0))
        side = max("NSEW", key=lambda sd: math.dist(door, {"N": (r.cx, r.y1), "S": (r.cx, r.y0), "E": (r.x1, r.cy),
                                                           "W": (r.x0, r.cy)}[sd]))
        out.append({"N": (r.cx + 600, r.y1 - 200), "S": (r.cx + 600, r.y0 + 200), "E": (r.x1 - 200, r.cy + 600),
                    "W": (r.x0 + 200, r.cy + 600)}[side] + ("AC",))
    for f in fx:
        q = f.rect
        if f.kind == "shower":
            out.append((q.x0 + 200, q.y1 - 200, "GY"))
        elif f.kind == "fridge":
            out.append((q.cx, q.cy, "FR"))
        elif f.kind == "hob":
            out.append((q.x1 + 250, q.cy, "CH"))
    if occ == "utility":
        out.append((r.cx, r.y0 + 250, "WM"))
    if occ == "living" and b is not None:
        tv = next((q for lb, q, _ in _living_group(b, room) if lb == "TV UNIT"), None)
        if tv:
            out.append((tv.cx + 400, tv.cy, "TV"))
    return [(x, y, t) for x, y, t in out if r.x0 < x < r.x1 and r.y0 < y < r.y1]


def _socket16(sheet: Sheet, x: float, y: float) -> None:
    """A dedicated 16A power point: the socket symbol with its lower half shaded (close hatch)."""
    s = sheet.scale
    _socket(sheet, x, y)
    for k in range(1, 4):
        dy = -1.8 * s * k / 4
        dx = math.sqrt(max(0.0, (1.8 * s) ** 2 - dy * dy))
        sheet.line(x - dx, y + dy, x + dx, y + dy, "E-POWR")


def _socket(sheet: Sheet, x: float, y: float) -> None:
    s = sheet.scale
    sheet.circle(x, y, 1.8 * s, "E-POWR")
    sheet.line(x - 1.8 * s, y, x + 1.8 * s, y, "E-POWR")
    sheet.line(x, y + 1.8 * s, x, y + 3.0 * s, "E-POWR")


def _wire(sheet: Sheet, a: tuple[float, float], c: tuple[float, float]) -> None:
    """A switching circuit as drafters draw it: a dashed curve (a shallow arc) from point to point, clear of the
    straight lines of the walls; it starts and stops at the edge of the symbols, not their centres."""
    d = math.dist(a, c)
    if d < 1:
        return
    ux, uy = (c[0] - a[0]) / d, (c[1] - a[1]) / d
    trim = min(2.2 * sheet.scale, d / 3)
    a2, c2 = (a[0] + ux * trim, a[1] + uy * trim), (c[0] - ux * trim, c[1] - uy * trim)
    mid = ((a2[0] + c2[0]) / 2 - uy * d * 0.15, (a2[1] + c2[1]) / 2 + ux * d * 0.15)  # the bulge, to one side
    n = max(6, int(d / (1.5 * sheet.scale)))
    pts = [((1 - t) ** 2 * a2[0] + 2 * (1 - t) * t * mid[0] + t * t * c2[0],
            (1 - t) ** 2 * a2[1] + 2 * (1 - t) * t * mid[1] + t * t * c2[1]) for t in (i / n for i in range(n + 1))]
    for i in range(0, n, 2):  # every other segment: a dashed line along the curve
        sheet.line(*pts[i], *pts[i + 1], "E-WIRE")


def _light(sheet: Sheet, x: float, y: float) -> None:
    s = sheet.scale
    sheet.circle(x, y, 2.2 * s, "E-LITE")
    d = 2.2 * s / math.sqrt(2)
    sheet.line(x - d, y - d, x + d, y + d, "E-LITE"); sheet.line(x - d, y + d, x + d, y - d, "E-LITE")




def _legend(sheet: Sheet, b: Building, rows: list[tuple[str, Any]]) -> None:
    """Legend beside the plan; each row is (label, draw(x, y)). A plan wider than it is deep takes the legend to its
    east, so the sheet stays landscape at the plan's scale; a deep plan takes it below the dimension strings."""
    s = sheet.scale
    if b.footprint.w >= b.footprint.h:
        x, y = b.footprint.x1 + 16 * s, b.footprint.y1 - 8 * s
    else:
        x, y = b.footprint.x0, b.footprint.y0 - 36 * s
    sheet.text(x, y + 6 * s, "LEGEND", 3.0, "A-LEGEND")
    for i, (label, draw) in enumerate(rows):
        yy = y - i * 9 * s
        draw(x + 3 * s, yy + 1.5 * s)
        sheet.text(x + 10 * s, yy, label, 2.2, "A-LEGEND")


def _electrical(b: Building) -> Sheet:
    sheet = Sheet("electrical-plan", "ELECTRICAL (POWER) LAYOUT", 50)
    _plan_base(sheet, b, hatch=False)
    s = sheet.scale
    for room in b.rooms:
        swings = [Rect(q.x0 - 150, q.y0 - 150, q.x1 + 150, q.y1 + 150) for q in door_swings(b, room)]
        n_ = SOCKETS.get(room.occupancy, 1)
        runs_ = [f.rect for f in fixtures(b) if f.room == room.name and f.kind == "base-unit"] if room.occupancy == "kitchen" else []
        if runs_:  # the kitchen's points over its counters (1050 above the floor), spread along every run
            total = sum(max(q.w, q.h) for q in runs_)
            pts_ = []
            for q in runs_:
                k_ = max(1, round(n_ * max(q.w, q.h) / total))
                for i in range(k_):
                    t = (i + 0.5) / k_
                    wall_ = min("NSEW", key=lambda sd: {"N": room.rect.y1 - q.y1, "S": q.y0 - room.rect.y0,
                                                        "E": room.rect.x1 - q.x1, "W": q.x0 - room.rect.x0}[sd])
                    pts_.append((q.x0 + q.w * t, q.y1 - 120) if wall_ == "N" else (q.x0 + q.w * t, q.y0 + 120) if wall_ == "S"
                                else (q.x1 - 120, q.y0 + q.h * t) if wall_ == "E" else (q.x0 + 120, q.y0 + q.h * t))
            pts_ = (pts_ + _perimeter_points(b, room, n_, 250, swings))[:n_]
        else:
            pts_ = _perimeter_points(b, room, n_, 250, swings)  # never behind a door leaf
        for x, y in pts_:
            _socket(sheet, x, y)
        for x, y, tag in _power_points(b, room):
            _socket16(sheet, x, y)
            sheet.text(x + 2.4 * s, y - 2.4 * s, tag, 1.8, "E-POWR")
    passage = max((r for r in b.rooms if r.occupancy == "circulation"), key=lambda r: r.area_m2, default=b.rooms[0]).rect
    _box(sheet, passage.x0 + 1500, passage.y1 - 250, 600, 200, "E-POWR")
    sheet.text(passage.x0 + 1800, passage.y1 - 250 - 3.2 * s, "DB", 2.5, "E-POWR", "center")  # under its box
    _legend(sheet, b, [("16A / 6A SOCKET OUTLET @ 300 AFF", lambda x, y: _socket(sheet, x, y)),
                       ("16A POINT: AC (2100 AFF), GY GEYSER, FR FRIDGE,", lambda x, y: _socket16(sheet, x, y)),
                       ("  CH CHIMNEY, WM WASHING MACHINE, TV, FB FLOOR BOX", lambda x, y: None),
                       ("DISTRIBUTION BOARD (DB)", lambda x, y: sheet.rect(x - 3 * s, y - 1 * s, 6 * s, 2 * s, "E-POWR"))])
    return sheet


def _lighting(b: Building) -> Sheet:
    sheet = Sheet("lighting-plan", "LIGHTING & SWITCH LAYOUT", 50)
    sheet.keepout = [Rect(x - 2.6 * sheet.scale, y - 2.6 * sheet.scale, x + 2.6 * sheet.scale, y + 2.6 * sheet.scale)
                     for room in b.rooms for x, y in light_points(room)]  # room names stand clear of the fittings
    _plan_base(sheet, b, hatch=False)
    s = sheet.scale
    boards = {row[1]: row[0] for row in switch_boards(b)}  # room -> SB number; the schedule is on the lighting calculation sheet
    for room in b.rooms:
        pts = light_points(room)
        for x, y in pts:
            _light(sheet, x, y)
        sw = _switch_point(b, room)
        if sw:
            sheet.circle(*sw, 1.2 * s, "E-LITE")
            tag, r_ = boards[room.name.upper()], room.rect
            tw = len(tag) * 0.95 * 2.0 * s
            for x_, y_ in ((sw[0] + 1.6 * s, sw[1] + 0.5 * s), (sw[0] - 1.6 * s - tw, sw[1] + 0.5 * s),
                           (sw[0] - tw / 2, sw[1] + 1.8 * s), (sw[0] - tw / 2, sw[1] - 3.6 * s)):
                inside = r_.x0 + 50 <= x_ and x_ + tw <= r_.x1 - 50 and r_.y0 + 50 <= y_ and y_ + 2.0 * s <= r_.y1 - 50
                if inside and _text_clear(sheet, x_, y_, tag, 2.0, "E-LITE", "left"):
                    break  # inside the room (not on its wall), clear of other text
            else:  # (a board is always tagged: the schedule refers to it)
                sheet.text(sw[0] + 1.6 * s, sw[1] + 0.5 * s, tag, 2.0, "E-LITE")
            prev, left = sw, list(pts)
            while left:  # switch to the nearest point, then point to point (a chain, never a fan of crossing lines)
                p = min(left, key=lambda q: math.dist(prev, q))
                left.remove(p)
                _wire(sheet, prev, p)
                prev = p
    _legend(sheet, b, [("CEILING LIGHT POINT", lambda x, y: _light(sheet, x, y)),
                       ("SWITCH @ 1200 AFF", lambda x, y: sheet.circle(x, y, 1.2 * s, "E-LITE")),
                       ("SWITCHING CIRCUIT", lambda x, y: _wire(sheet, (x - 6 * s, y), (x + 6 * s, y)))])
    return sheet


def _switch_schedule(b: Building) -> Sheet:
    """The switch board schedule on its own sheet: one row per board tagged on the lighting layout."""
    from archcad.rules import value
    sheet = Sheet("switch-board-schedule", "SWITCH BOARD SCHEDULE", 50)
    s = sheet.scale
    boards = switch_boards(b)
    if len(boards) > 30:
        boards = boards[:29] + [["", f"+ {len(boards) - 29} MORE BOARDS", "AS THE SAME ROOM TYPE ABOVE", "", ""]]
    bottom = _table(sheet, 0, 0, "SWITCH BOARD SCHEDULE (SB NUMBERS AS ON THE LIGHTING LAYOUT)",
                    [("SB", 12), ("ROOM", 40), ("SWITCHES / POINTS", 96), ("MODULES", 18), ("HEIGHT", 20)], boards)
    lo, hi = value("elec.switch_height")
    _notes(sheet, 0, bottom - 8 * s, [
        f"SWITCH BOARDS ON THE LATCH SIDE OF THE DOOR, {lo}-{hi} ABOVE FINISHED FLOOR TO THE BOARD CENTRE.",
        "MODULES COUNT 1 PER 6A SWITCH, 2 PER FAN REGULATOR, 2 PER 16A SWITCH AND 2 PER SOCKET; PLATE IS THE NEXT STANDARD SIZE UP.",
        "PLANNING SCHEDULE FROM COLLECTED WORKING-DRAWING PRACTICE; LOADS AND CIRCUITS BY THE ELECTRICAL ENGINEER.",
    ])
    return sheet


def switch_boards(b: Building) -> list[list[str]]:
    """Schedule rows for every room with a switch point, numbered in the order the lighting plan tags them."""
    rows: list[list[str]] = []
    for room in b.rooms:
        if _switch_point(b, room):
            rows.append(switch_board(b, room, len(rows) + 1))
    return rows


def switch_board(b: Building, room: Room, number: int) -> list[str]:
    """One switch board as a schedule row: every switch on it, the module plate and its height, as Indian working
    sets list them beside the board (rule elec.board_schedule)."""
    from archcad.rules import value
    n = len(light_points(room))
    fans = len(fan_points(room))
    items = [f"{n} x LIGHT"] + ([f"{fans} x FAN + REGULATOR" if fans > 1 else "FAN + REGULATOR"] if fans else [])
    items += ["16A AC"] if room.occupancy in AC_ROOMS else []
    items += ["EXHAUST FAN", "16A GEYSER"] if room.occupancy == "bathroom" else ["EXHAUST FAN"] if room.occupancy in ("toilet", "kitchen") else []
    items.append("6A SWITCH-SOCKET")
    modules = n + 2 * fans + 2 * sum(i.startswith("16A") for i in items) + ("EXHAUST FAN" in items) + 2
    plate = next(m for m in (2, 4, 6, 8, 12, 16, 18) if m >= modules or m == 18)
    return [f"SB{number}", room.name.upper(), ", ".join(items), f"{plate} M", f"{value('elec.switch_height')[1]} AFF"]


def ceiling_drop(b: Building, room: Room) -> int:
    """Gypsum drop below the slab soffit for a room, from the rule base (0 where the room keeps the plain ceiling)."""
    from archcad.rules import value
    drops = value("ceil.drop_by_room")
    key = "master" if room.occupancy == "sleeping" and "master" in room.name.lower() else room.occupancy
    return int(drops.get(key, 0))


def _rcp(b: Building) -> Sheet:
    sheet = Sheet("reflected-ceiling-plan", "REFLECTED CEILING PLAN", 50)
    _plan_base(sheet, b, hatch=False, tags=False, openings=False)
    s = sheet.scale
    sheet.keepout = [Rect(x - 2.4 * s, y - 2.4 * s, x + 2.4 * s, y + 2.4 * s) for room in b.rooms for x, y in light_points(room)]
    sheet.keepout += [Rect(x - 700, y - 700, x + 700, y + 700) for room in b.rooms
                      if room.occupancy not in ("bathroom", "toilet", "kitchen") for x, y in fan_points(room)]
    for room in b.rooms:
        r = room.rect
        wet = room.occupancy in ("bathroom", "toilet", "kitchen")
        if wet:  # 600 x 600 moisture-resistant tile grid
            x = r.x0 + 600
            while x < r.x1:
                sheet.line(x, r.y0, x, r.y1, "A-CEIL"); x += 600
            y = r.y0 + 600
            while y < r.y1:
                sheet.line(r.x0, y, r.x1, y, "A-CEIL"); y += 600
        else:  # gypsum board with a 300 mm cove band
            sheet.rect(r.x0 + 300, r.y0 + 300, r.w - 600, r.h - 600, "A-CEIL")
        for x, y in light_points(room):
            sheet.circle(x, y, 1.5 * s, "E-LITE")
        ch = 2400 if wet else b.ceiling
        drop = ceiling_drop(b, room)
        for fx_, fy_ in ([] if wet else fan_points(room)):  # fans on the room centre (or each half of a long room)
            sheet.circle(fx_, fy_, 1.2 * s, "E-LITE")
            for k_ in range(3):
                a_ = math.radians(90 + 120 * k_)
                sheet.line(fx_, fy_, fx_ + 600 * math.cos(a_), fy_ + 600 * math.sin(a_), "E-LITE")
        if room.occupancy == "dining":  # the chandelier hangs centred over the dining table
            tab = next((q for k_, q in _dining_pieces(b, room) if k_ == "DINING-TABLE"), None)
            if tab is not None:
                sheet.circle(tab.cx, tab.cy, 300, "E-LITE"); sheet.circle(tab.cx, tab.cy, 100, "E-LITE")
                sheet.line(tab.cx - 380, tab.cy, tab.cx + 380, tab.cy, "E-LITE"); sheet.line(tab.cx, tab.cy - 380, tab.cx, tab.cy + 380, "E-LITE")
                sheet.text(tab.cx, tab.cy - 500 - 2.0 * s, "CHANDELIER", 1.6, "E-LITE", "center")
        nm_ = _fit_name(sheet, room.name, r.w - 300)
        if nm_ and min(r.w, r.h) >= 4 * s:  # name and height clear of the fittings and fan blades
            ax, ay = _tag_spot(sheet, b, room)
            sheet.text(ax, ay + 1.0 * s, nm_, 2.2, "A-ROOM-TAG", "center")
            note = " (FALSE CEILING)" if wet else f" (GYP. DROP {drop} FROM SLAB)" if drop else " (GYP. BOARD)"
            sheet.fit_text(ax, ay - 3.5 * s, f"CH +{ch:.0f}" + note, 1.8, r.w - 2 * s, "A-CEIL", "center")
    _legend(sheet, b, [("RECESSED DOWNLIGHT", lambda x, y: sheet.circle(x, y, 1.5 * s, "E-LITE")),
                       ("CEILING FAN (ON ROOM CENTRE)", lambda x, y: (sheet.circle(x, y, 1.2 * s, "E-LITE"), sheet.line(x, y, x + 2.5 * s, y, "E-LITE"))),
                       ("600x600 MR CEILING TILE GRID", lambda x, y: sheet.rect(x - 2 * s, y - 2 * s, 4 * s, 4 * s, "A-CEIL"))])
    return sheet


def _hvac(b: Building) -> Sheet:
    sheet = Sheet("hvac-plan", "HVAC LAYOUT", 50)
    _plan_base(sheet, b, hatch=False)
    s = sheet.scale
    unit_w, unit_d = standards_data()["services"]["ac_outdoor_unit"]["unit_mm"]
    for u in outdoor_units(b, [r.name for r in b.rooms if r.occupancy in AC_ROOMS]):
        if u["ledge"] is None:
            continue
        r, L, side = b.room(u["room"]).rect, u["ledge"], u["side"]
        # indoor unit on the inside face of the same wall, outdoor unit on its ledge, short pipe run between
        if side in ("N", "S"):
            iy = r.y1 - 250 if side == "N" else r.y0
            _box(sheet, L.x0, iy, 900, 250, "M-HVAC")
            sheet.rect(L.x0, L.y0, L.w, L.h, "M-HVAC-EQPM")
            uy = L.y0 + (L.h - unit_d) / 2
            _box(sheet, L.x0 + (L.w - unit_w) / 2, uy, unit_w, unit_d, "M-HVAC-EQPM", "ODU")
            sheet.dashed(L.x0 + 150, iy + 125, L.x0 + 150, L.cy, "M-HVAC-PIPE", 2, 1)
        else:
            ix = r.x1 - 250 if side == "E" else r.x0
            _box(sheet, ix, L.y0, 250, 900, "M-HVAC")
            sheet.rect(L.x0, L.y0, L.w, L.h, "M-HVAC-EQPM")
            _box(sheet, L.x0 + (L.w - unit_d) / 2, L.y0 + (L.h - unit_w) / 2, unit_d, unit_w, "M-HVAC-EQPM", "ODU")
            sheet.dashed(ix + 125, L.y0 + 150, L.cx, L.y0 + 150, "M-HVAC-PIPE", 2, 1)
    for room in b.rooms:
        r = room.rect
        if room.occupancy in ("bathroom", "toilet", "kitchen"):
            sheet.circle(r.cx, r.cy, 3 * s, "M-HVAC")
            for a in range(0, 360, 90):
                sheet.line(r.cx, r.cy, r.cx + 3 * s * math.cos(math.radians(a + 30)), r.cy + 3 * s * math.sin(math.radians(a + 30)), "M-HVAC")
            sheet.text(r.cx, r.cy - 6 * s, "EXHAUST", 1.8, "M-HVAC", "center")
    _legend(sheet, b, [("SPLIT AC INDOOR UNIT (WALL)", lambda x, y: sheet.rect(x - 3 * s, y - 1 * s, 6 * s, 2 * s, "M-HVAC")),
                       ("OUTDOOR UNIT (ODU) ON 1000 x 600 LEDGE", lambda x, y: sheet.rect(x - 3 * s, y - 1.5 * s, 6 * s, 3 * s, "M-HVAC-EQPM")),
                       ("EXHAUST FAN", lambda x, y: sheet.circle(x, y, 2 * s, "M-HVAC")),
                       ("REFRIGERANT / DRAIN LINE", lambda x, y: sheet.dashed(x - 3 * s, y, x + 3 * s, y, "M-HVAC-PIPE", 2, 1))])
    return sheet


def _framing(b: Building) -> Sheet:
    """Preliminary RCC framing plan: grid, columns with marks, beams (hidden, over the walls) and the slab."""
    sheet = Sheet("structural-framing-plan", "STRUCTURAL FRAMING PLAN (PRELIMINARY)", 50)
    _plan_base(sheet, b, hatch=False, tags=False, openings=False)
    s = sheet.scale
    fr = frame(b)
    _grids(sheet, b)
    for mark, c in fr.columns:  # the mark at the first clear corner of the column
        _hatch_region(sheet, c, [], 1.2 * s / 2.5, "S-COLS-PATT")
        for x_, y_, al in ((c.x1 + 0.6 * s, c.y1 + 0.6 * s, "left"), (c.x0 - 0.6 * s, c.y1 + 0.6 * s, "right"),
                           (c.x1 + 0.6 * s, c.y0 - 2.4 * s, "left"), (c.x0 - 0.6 * s, c.y0 - 2.4 * s, "right")):
            if _text_clear(sheet, x_, y_, mark, 1.8, "S-COLS-IDEN", al):
                break
    for bm in fr.beams:  # the beam's mark beside it (its size is in the schedule), on whichever side is clear
        (ax, ay), (bx, by) = bm["a"], bm["b"]
        sheet.dashed(ax, ay, bx, by, "S-BEAM", 4, 1.5)
        mx, my = (ax + bx) / 2, (ay + by) / 2
        spots = ([(mx, my + 1.0 * s, "center"), (mx, my - 2.8 * s, "center")] if ay == by
                 else [(mx + 1.0 * s, my, "left"), (mx - 1.0 * s, my, "right")])
        for x_, y_, al in spots:
            if _text_clear(sheet, x_, y_, bm["mark"], 1.6, "S-BEAM-IDEN", al):
                break
    cw, cd = fr.column_mm
    # schedules beside the plan: columns by size, beams grouped by section with their marks and longest span
    groups: dict[tuple[float, float], list[dict]] = {}
    for bm in fr.beams:
        groups.setdefault((bm["width"], bm["depth"]), []).append(bm)
    def ranges(marks: list[str]) -> str:  # B1, B2, B3, B7 -> "B1-B3, B7": the marks as runs, never implying a gap is filled
        nums = sorted(int(m[1:]) for m in marks)
        out_, i = [], 0
        while i < len(nums):
            j = i
            while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                j += 1
            out_.append(f"B{nums[i]}" + (f"-B{nums[j]}" if j > i else ""))
            i = j + 1
        return ", ".join(out_)
    brows = [[f"{w:.0f} x {d:.0f}", f"{ranges([x['mark'] for x in bms])} ({len(bms)} NOS)", f"{max(x['span'] for x in bms):.0f}"]
             for (w, d), bms in sorted(groups.items())]
    tx = b.footprint.x1 + 40 * s
    bottom = _table(sheet, tx, b.footprint.y1, "COLUMN SCHEDULE", [("MARKS", 40), ("SIZE (MM)", 30), ("NOS", 14)],
                    [[f"C1-C{len(fr.columns)}", f"{cw:.0f} x {cd:.0f}", str(len(fr.columns))]])
    _table(sheet, tx, bottom - 8 * s, "BEAM SCHEDULE", [("SECTION (MM)", 30), ("MARKS", 60), ("MAX SPAN", 22)], brows)
    st = standards_data()["structure"]
    _notes(sheet, b.footprint.x0, b.footprint.y0 - 40 * s, [
        f"COLUMNS C1-C{len(fr.columns)}: {cw:.0f} x {cd:.0f} RCC (PRELIMINARY). BEAMS {cw:.0f} WIDE, DEPTH = SPAN / {st['beam_depth_span_ratio']} (MIN {st['beam_depth_min_mm']}).",
        f"SLAB: {fr.slab_mm:.0f} THICK (LONGEST SHORT SPAN). LONGEST BEAM SPAN {fr.max_span:.0f} mm.",
        "COLUMNS AT THE JUNCTIONS OF THE MAIN WALLS; BEAMS OVER THE WALLS (HIDDEN LINE: BEAM ABOVE).",
        "THUMB-RULE SIZES FOR COORDINATION ONLY. STRUCTURAL DESIGN TO IS 456 / IS 1893 BY A LICENSED ENGINEER.",
    ])
    return sheet


def _fire(b: Building) -> Sheet:
    """Detectors, extinguisher, fire blanket, exit sign and the longest escape route."""
    sheet = Sheet("fire-safety-plan", "FIRE & LIFE SAFETY PLAN", 50)
    _plan_base(sheet, b, hatch=False)
    s = sheet.scale
    det = standards_data()["fire"]["detection"]

    def smoke(x: float, y: float) -> None:
        sheet.circle(x, y, 2.5 * s, "F-FIRE"); sheet.text(x, y - 1 * s, "S", 2.0, "F-FIRE", "center")

    def heat(x: float, y: float) -> None:
        sheet.circle(x, y, 2.5 * s, "F-FIRE"); sheet.text(x, y - 1 * s, "H", 2.0, "F-FIRE", "center")

    def extinguisher(x: float, y: float) -> None:
        sheet.polyline([(x - 2 * s, y - 2 * s), (x + 2 * s, y - 2 * s), (x, y + 2.5 * s)], "F-FIRE"); sheet.text(x, y - 1.3 * s, "FE", 1.8, "F-FIRE", "center")

    def blanket(x: float, y: float) -> None:
        sheet.rect(x - 2.5 * s, y - 1.5 * s, 5 * s, 3 * s, "F-FIRE"); sheet.text(x, y - 1 * s, "FB", 1.8, "F-FIRE", "center")

    for room in b.rooms:
        r = room.rect
        if room.occupancy in det["smoke"]:
            smoke(r.cx + 600, r.cy + 600)
        elif room.occupancy in det["heat"]:
            heat(r.cx + 600, r.cy + 600)
            blanket(r.x0 + 4 * s, r.y1 - 4 * s)
    entrance = next((o for o in b.openings if o.kind == "door" and o.exterior), None)
    routes = escape_routes(b)
    if entrance:
        host = b.room(entrance.room).rect
        ex, ey = entrance.rect.cx, entrance.rect.cy
        # extinguisher on the inside wall beside the entrance; exit sign above it
        ix = min(max(ex + (1000 if ex + 1000 < host.x1 - 300 else -1000), host.x0 + 300), host.x1 - 300)
        iy = min(max(ey + (1000 if ey + 1000 < host.y1 - 300 else -1000), host.y0 + 300), host.y1 - 300)
        extinguisher(ix if entrance.side in ("N", "S") else ex + (400 if entrance.side == "W" else -400),
                     iy if entrance.side in ("E", "W") else ey + (400 if entrance.side == "S" else -400))
        sheet.text(ex, ey + (5 * s if entrance.side != "N" else -7 * s), "EXIT", 2.5, "F-FIRE", "center")
    if routes:
        worst = max(routes, key=lambda n: routes[n][0])
        pts = routes[worst][1]
        for a, c in zip(pts, pts[1:]):
            sheet.dashed(*a, *c, "F-EGRS", 3, 1.5)
        x, y = pts[0]
        sheet.text(x, y + 2 * s, f"LONGEST ROUTE {routes[worst][0] / 1000:.1f} m", 2.0, "F-EGRS")
    _legend(sheet, b, [("SMOKE DETECTOR", lambda x, y: smoke(x, y)), ("HEAT DETECTOR (KITCHEN)", lambda x, y: heat(x, y)),
                       ("ABC EXTINGUISHER, NEAR EXIT", lambda x, y: extinguisher(x, y)), ("FIRE BLANKET (KITCHEN)", lambda x, y: blanket(x, y)),
                       ("ESCAPE ROUTE (LONGEST)", lambda x, y: sheet.dashed(x - 3 * s, y, x + 3 * s, y, "F-EGRS", 2, 1))])
    rows = [[f["rule"].replace("fire: ", ""), f["subject"], str(f["measured"]), str(f["required"]), "OK" if f["status"] == "pass" else "REVIEW"]
            for f in check_fire(b)]
    fp = b.footprint
    # beside the legend, under the plan, so the sheet stays at 1:50 on A3
    _table(sheet, fp.x0 + 75 * s, fp.y0 - 30 * s, "FIRE CHECKS (NBC 2016 PART 4, SECONDARY SOURCES)", [("CHECK", 40), ("WHERE", 22), ("FOUND", 14), ("LIMIT", 12), ("", 14)], rows)
    return sheet


def _boq(b: Building) -> Sheet:
    """Area statement and measured bill of quantities (rates left for the estimator)."""
    sheet = Sheet("boq", "AREA STATEMENT & BILL OF QUANTITIES", 50)
    s = sheet.scale
    carpet = sum(r.rect.w * r.rect.h for r in b.rooms) / 1e6
    built = b.footprint.w * b.footprint.h / 1e6
    bottom = _table(sheet, 0, 0, "AREA STATEMENT", [("AREA", 70), ("m2", 20), ("BASIS", 90)], [
        ["CARPET AREA", f"{carpet:.2f}", "sum of clear room areas (inside finished walls)"],
        ["BUILT-UP AREA", f"{built:.2f}", "outside face of exterior walls"],
        ["WALL AREA IN PLAN", f"{built - carpet:.2f}", "built-up less carpet"],
        ["SUPER BUILT-UP AREA", "-", "built-up plus share of common areas: needs the building's loading factor"],
    ])
    rows = [[r["ref"], r["item"], r["unit"], f"{r['qty']:g}", "", "", r["basis"]] for r in boq(b)]
    bottom = _table(sheet, 0, bottom - 14 * s, "BILL OF QUANTITIES (MEASURED; RATES BY ESTIMATOR)",
                    [("REF", 10), ("ITEM", 82), ("UNIT", 12), ("QTY", 16), ("RATE", 16), ("AMOUNT", 18), ("BASIS", 86)], rows)
    _notes(sheet, 0, bottom - 8 * s, [
        "NET QUANTITIES FROM THE MODEL; OPENINGS DEDUCTED IN FULL (IS 1200 PERMITS IGNORING SMALL OPENINGS, SO FIGURES ARE CONSERVATIVE).",
        "WASTAGE: TILES, BOARDS AND STONE +5% (OFFICE DEFAULT). RATES VARY BY CITY AND DATE AND ARE NOT INCLUDED.",
        "ALSO WRITTEN AS boq.csv IN THE RUN FOLDER FOR SPREADSHEET PRICING.",
    ])
    return sheet


def _centres(length: float, max_gap: float) -> list[float]:
    """Equally spaced members across a span, no gap (including half-gaps at the edges) over max_gap."""
    n = max(1, math.ceil(length / max_gap))
    return [length * (i + 0.5) / n for i in range(n)]


def _ceiling_details(b: Building) -> Sheet:
    """GI framework plan of the largest dry room, an enlarged ceiling section, and the lighting calculation."""
    sheet = Sheet("false-ceiling-details", "FALSE CEILING FRAMEWORK & LIGHTING CALCULATION", 50)
    s = sheet.scale
    fc, L = standards_data()["false_ceiling"], standards_data()["lighting"]
    room = max((r for r in b.rooms if r.occupancy not in ("bathroom", "toilet", "circulation")), key=lambda r: r.area_m2)
    r = room.rect
    ox, oy = -r.x0, -r.y0  # draw the room at the sheet origin
    sheet.rect(0, 0, r.w, r.h, "A-WALL")
    sheet.rect(25, 25, r.w - 50, r.h - 50, "A-CEIL")  # perimeter channel
    prim = fc["primary_channel_centres_mm"]
    sec = fc["ceiling_section_max_centres_mm"]
    ys = _centres(r.h, prim)
    xs = _centres(r.w, sec)
    for y in ys:
        sheet.line(25, y, r.w - 25, y, "A-CEIL")  # primary (main) channels
    for x in xs:
        sheet.dashed(x, 25, x, r.h - 25, "A-CEIL", 2, 1)  # ceiling sections below them
    for y in ys:
        for x in _centres(r.w, fc["hanger_max_centres_mm"]):
            sheet.circle(x, y, 0.8 * s, "A-CEIL")  # hangers
    for x, y in light_points(room):
        sheet.circle(x + ox, y + oy, 1.6 * s, "E-LITE")
    sheet.text(0, r.h + 6 * s, f"GI FRAMEWORK PLAN - {room.name.upper()}", 2.5, "A-ANNO")
    _dim_chain(sheet, "y", [0] + ys + [r.h], -6 * s, 0)
    _dim_chain(sheet, "x", [0, r.w], -6 * s, 0)
    # enlarged section (drawn x5 so it reads at 1:10 on this 1:50 sheet)
    k, sx, sy = 5, r.w + 25 * s, r.h - 40 * s
    soffit, ceil = b.storey_height - b.slab, b.ceiling
    void = max(soffit - ceil, 100.0)
    width = 1300
    sheet.rect(sx, sy + void * k, width * k, b.slab / 2 * k, "A-SECT")  # slab (part)
    sheet.rect(sx, sy, width * k, fc["board_mm"] * k, "A-CEIL")  # board
    for x in (100, 100 + sec, 100 + 2 * sec):
        sheet.rect(sx + x * k, sy + fc["board_mm"] * k, 50 * k, 27 * k, "A-CEIL")  # ceiling sections
    sheet.rect(sx + 50 * k, sy + (fc["board_mm"] + 27) * k, (width - 100) * k, 30 * k, "A-CEIL")  # primary channel
    sheet.line(sx + 650 * k, sy + (fc["board_mm"] + 57) * k, sx + 650 * k, sy + void * k, "A-CEIL")  # hanger to soffit
    sheet.rect(sx - 30 * k, sy, 30 * k, void * k, "A-WALL")  # wall
    sheet.rect(sx, sy + fc["board_mm"] * k, 20 * k, 30 * k, "A-CEIL")  # perimeter channel
    notes = [f"SLAB SOFFIT +{soffit:.0f}", f"HANGER (SOFFIT CLEAT + ANGLE) AT {fc['hanger_max_centres_mm']} MAX",
             f"PRIMARY CHANNEL AT {prim} C/C", f"CEILING SECTION AT {sec} C/C MAX",
             f"{fc['board_mm']} MM GYPSUM BOARD, SCREWS AT {fc['board_screw_centres_mm']} C/C; FFL TO CEILING +{ceil:.0f}"]
    for i, t in enumerate(notes):
        sheet.text(sx + width * k + 4 * s, sy + void * k - i * 6 * s, t, 2.0, "A-ANNO")
    sheet.text(sx, sy + (void + b.slab / 2) * k + 6 * s, f"SECTION A - CEILING EDGE (ENLARGED, 1:{s // k})  VOID {void:.0f} MM", 2.5, "A-ANNO")
    rows = []
    for rm in b.rooms:
        lux = L["target_lux"].get(rm.occupancy, L["target_lux"]["other"])
        n = fittings_needed(rm)
        got = len(light_points(rm))
        rows.append([rm.name, f"{rm.area_m2:.1f}", str(lux), str(n), str(got), f"{got * L['fitting_lumens'] * L['utilisation_factor'] * L['maintenance_factor'] / rm.area_m2:.0f}"])
    # typical rooms (same size, target and fittings) share one row; a long list is cut with a count
    grouped: dict[tuple[str, ...], list[str]] = {}
    for row in rows:
        grouped.setdefault((str(round(float(row[1]))),) + tuple(row[2:5]), []).append(row[0])
    rows = [[names[0] + (f" (+{len(names) - 1} TYPICAL)" if len(names) > 1 else ""), next(r[1] for r in rows if r[0] == names[0]), *key[1:],
             next(r[5] for r in rows if r[0] == names[0])] for key, names in grouped.items()]
    if len(rows) > 24:
        rows = rows[:23] + [[f"+ {len(rows) - 23} MORE ROOM TYPES", "", "", "", "", "SEE MODEL"]]
    bottom = _table(sheet, 0, -22 * s, "LIGHTING CALCULATION (LUMEN METHOD)", [("ROOM", 36), ("AREA m2", 18), ("TARGET LUX", 22), ("NEEDED", 18), ("DRAWN", 16), ("ACHIEVED LUX", 26)], rows)
    _notes(sheet, 0, bottom - 8 * s, [
        f"FITTINGS = LUX x AREA / (LUMENS x UF x MF); {L['fitting_watts']} W LED DOWNLIGHT {L['fitting_lumens']} LM, UF {L['utilisation_factor']}, MF {L['maintenance_factor']} (ASSUMED).",
        "TARGET LUX: MID VALUES OF NBC 2016 PART 8 / IS 3646 SUMMARIES; KITCHEN COUNTERS NEED ADDED TASK LIGHTING.",
        "FRAMEWORK SPACINGS: BRITISH GYPSUM WHITE BOOK MF SYSTEM; CONFIRM WITH THE CHOSEN MANUFACTURER'S DATASHEET.",
    ])
    return sheet


def wardrobe_loft(b: Building) -> float:
    """Height of the loft over a wardrobe: the space up to the ceiling, kept within the rule's 350-500 band (0 if less)."""
    from archcad.rules import value
    lo, hi = value("furn.wardrobe_internals")["loft"]
    gap = b.ceiling - standards_data()["joinery"]["wardrobe"]["height_mm"]
    return float(min(gap, hi)) if gap >= lo else 0.0


def _joinery_shop(b: Building) -> Sheet:
    """Kitchen base-run elevation, carcass section, wardrobe elevation and cutting lists."""
    sheet = Sheet("joinery-shop-drawings", "JOINERY SHOP DRAWINGS - KITCHEN & WARDROBE", 20)
    s = sheet.scale
    j = standards_data()["joinery"]
    bj, wj = j["base"], j["wardrobe"]
    gap, t = j["shutter_gap_mm"], j["board_mm"]
    fx = fixtures(b)
    run = max((f for f in fx if f.kind == "base-unit"), key=lambda f: max(f.rect.w, f.rect.h), default=None)
    right = 0.0
    if run:
        length = max(run.rect.w, run.rect.h)
        mods = modules(length, j["max_shutter_width_mm"])
        p0, c0 = bj["plinth_mm"], bj["plinth_mm"] + bj["carcass_height_mm"]
        top = c0 + bj["countertop_mm"]
        sheet.rect(0, 0, length, p0, "A-FURN")  # plinth
        sheet.rect(0, c0, length, bj["countertop_mm"], "A-FURN")  # countertop
        x = 0.0
        for w in mods:
            n = shutters(w)
            sw = (w - gap * (n + 1)) / n
            for k in range(n):
                sx = x + gap + k * (sw + gap)
                sheet.rect(sx, p0 + gap / 2, sw, bj["carcass_height_mm"] - gap, "A-FURN")
                hx = sx + (25 if k == 0 else sw - 25)  # hinges on the outer edge
                h = hinges(bj["carcass_height_mm"])
                for i in range(h):
                    hy = p0 + j["hinge_inset_mm"] + i * (bj["carcass_height_mm"] - 2 * j["hinge_inset_mm"]) / max(1, h - 1)
                    sheet.circle(hx, hy, 17.5, "A-FURN")  # 35 mm hinge cup
                hx2 = sx + (sw - 40 if k == 0 else 40)
                sheet.line(hx2, c0 - 120, hx2, c0 - 40, "A-FURN")  # handle
            x += w
        _dim_chain(sheet, "x", [0] + [sum(mods[:i + 1]) for i in range(len(mods))], -6 * s, 0)
        _dim_chain(sheet, "y", [0, p0, c0, top], -6 * s, 0)
        sheet.text(0, top + 6 * s, f"KITCHEN BASE RUN - ELEVATION, {len(mods)} MODULES", 2.5, "A-ANNO")
        # carcass section to the right of the elevation
        cx = length + 30 * s
        d = bj["carcass_depth_mm"]
        sheet.rect(cx + 50, 0, d - 50, p0, "A-FURN")  # plinth set back 50
        sheet.rect(cx, p0, d, bj["carcass_height_mm"], "A-SECT")  # carcass side
        sheet.rect(cx, p0, d, t, "A-SECT")  # bottom
        sheet.rect(cx + 8, p0 + t, j["back_panel_mm"], bj["carcass_height_mm"] - 2 * t, "A-SECT")  # back in groove
        sheet.rect(cx + 20, p0 + bj["carcass_height_mm"] / 2, d - 20, t, "A-SECT")  # shelf
        sheet.rect(cx + d, p0 + gap / 2, j["shutter_mm"], bj["carcass_height_mm"] - gap, "A-SECT")  # shutter
        sheet.rect(cx, c0, d + j["shutter_mm"] + 22, bj["countertop_mm"], "A-SECT")  # top, 22 overhang
        labels = [(c0 + 15, f"{bj['countertop_mm']} MM TOP, 22 MM OVERHANG"), (p0 + bj["carcass_height_mm"] / 2, f"{t} MM CARCASS AND SHELF"),
                  (p0 + 60, f"{j['back_panel_mm']} MM BACK IN 8 MM GROOVE"), (p0 / 2, f"PLINTH {p0}, SET BACK 50")]
        lx = cx + d + j["shutter_mm"] + 30
        for y, txt in labels:
            sheet.line(cx + d / 2, y, lx, y, "A-ANNO")
            sheet.text(lx + 1 * s, y - 1 * s, txt, 1.8, "A-ANNO")
        sheet.text(cx, top + 6 * s, "SECTION - BASE CARCASS", 2.5, "A-ANNO")
        right = lx + 60 * s
    ward = next((f for f in fx if f.kind == "wardrobe"), None)
    if ward:
        wlen = max(ward.rect.w, ward.rect.h)
        loft = wardrobe_loft(b)
        oy = -(wj["height_mm"] + loft + 10 * s)
        mods = modules(wlen, j["max_shutter_width_mm"])
        x = 0.0
        for w in mods:
            sheet.rect(x, oy, w, wj["height_mm"], "A-FURN")
            sheet.dashed(x + t, oy + wj["rod_height_mm"], x + w - t, oy + wj["rod_height_mm"], "A-FURN", 2, 1)  # rod
            y = oy + wj["rod_height_mm"] + 100
            while y < oy + wj["height_mm"] - t:
                sheet.dashed(x + t, y, x + w - t, y, "A-FURN", 1, 1)  # shelves
                y += wj["shelf_pitch_mm"]
            for k in range(wj["drawers"]):
                sheet.rect(x + t, oy + 100 + k * wj["drawer_height_mm"], w - 2 * t, wj["drawer_height_mm"] - 6, "A-FURN")
            h = hinges(wj["height_mm"])
            for i in range(h):
                sheet.circle(x + 25, oy + j["hinge_inset_mm"] + i * (wj["height_mm"] - 2 * j["hinge_inset_mm"]) / max(1, h - 1), 17.5, "A-FURN")
            if loft:  # loft box over each bay, its lift-up shutter shown by dashed diagonals to the top hinge line
                top = oy + wj["height_mm"]
                sheet.rect(x, top, w, loft, "A-FURN")
                sheet.dashed(x, top, x + w / 2, top + loft, "A-FURN", 2, 1)
                sheet.dashed(x + w, top, x + w / 2, top + loft, "A-FURN", 2, 1)
            x += w
        zones = [("DRAWERS", oy + 100 + wj["drawers"] * wj["drawer_height_mm"] / 2), ("HANGING", oy + (100 + wj["drawers"] * wj["drawer_height_mm"] + wj["rod_height_mm"]) / 2),
                 ("SHELVES", oy + (wj["rod_height_mm"] + wj["height_mm"]) / 2)] + ([("LOFT", oy + wj["height_mm"] + loft / 2)] if loft else [])
        for label, zy in zones:  # zone names inside the first bay, as wardrobe detail sheets letter them
            sheet.fit_text(mods[0] / 2, zy - 1 * s, label, 2.0, mods[0] - 4 * t, "A-ANNO", "center")
        _dim_chain(sheet, "x", [0] + [sum(mods[:i + 1]) for i in range(len(mods))], oy - 6 * s, oy)
        _dim_chain(sheet, "y", [oy, oy + 100, oy + wj["rod_height_mm"], oy + wj["height_mm"]] + ([oy + wj["height_mm"] + loft] if loft else []), -6 * s, 0)
        sheet.text(0, oy - 11 * s, f"WARDROBE ({ward.room.upper()}) - SHUTTERS REMOVED: ROD, SHELVES, DRAWERS", 2.5, "A-ANNO")
        right = max(right, x + 20 * s)
    _notes(sheet, 0, -(wj["height_mm"] + wardrobe_loft(b) + 24 * s) if ward else -20 * s, [
        "MATERIAL: " + j["board_material"].upper() + ".",
        f"HINGES (CIRCLES): 35 MM CUP, {j['hinge_inset_mm']} MM FROM ENDS; COUNT BY DOOR HEIGHT (CONFIRM WITH THE HINGE MAKER).",
        "CUTTING LIST ON THE NEXT SHEET. FINISHED SIZES; FABRICATOR TO CHECK SITE DIMENSIONS BEFORE CUTTING.",
    ])
    return sheet


def _cutting_list(b: Building) -> Sheet:
    sheet = Sheet("joinery-cutting-list", "JOINERY CUTTING LIST", 50)
    s = sheet.scale
    bottom = _table(sheet, 0, 0, "CUTTING LIST (FINISHED SIZES, MM)",
                    [("UNIT", 30), ("PART", 40), ("QTY", 10), ("L", 16), ("W", 16), ("T", 10), ("MATERIAL", 40), ("EDGE BAND", 34)], cutting_list(fixtures(b)))
    _notes(sheet, 0, bottom - 6 * s, ["PARTS FOR THE LONGEST KITCHEN BASE RUN AND THE FIRST WARDROBE; REPEAT PER IDENTICAL UNIT."])
    return sheet


def _stair_detail(b: Building) -> Sheet:
    """Enlarged stair plan and section with the riser/tread calculation and NBC checks."""
    sheet = Sheet("stair-detail", "STAIR DETAIL - PLAN, SECTION & CALCULATION", 50)
    s = sheet.scale
    st = design(b.storey_height)
    room = next(r for r in b.rooms if r.occupancy == "stair")
    r = room.rect
    for q in b.rooms:  # the core and its walls only
        if q is room:
            sheet.rect(r.x0, r.y0, r.w, r.h, "A-WALL")
    _stair_symbol(sheet, b, room)
    # the stair as drawn: two flights across the core's short side with a 150 gap, the run along its long side
    fw = (min(r.w, r.h) - 150) / 2
    run = (max(st.flights) - 1) * st.tread
    land = (max(r.w, r.h) - run) / 2
    if r.w <= r.h:
        _dim_chain(sheet, "x", [r.x0, r.x0 + fw, r.x1 - fw, r.x1], r.y0 - 6 * s, r.y0)
        _dim_chain(sheet, "y", [r.y0, r.y0 + land, r.y1 - land, r.y1], r.x0 - 6 * s, r.x0)
    else:
        _dim_chain(sheet, "y", [r.y0, r.y0 + fw, r.y1 - fw, r.y1], r.x0 - 6 * s, r.x0)
        _dim_chain(sheet, "x", [r.x0, r.x0 + land, r.x1 - land, r.x1], r.y0 - 6 * s, r.y0)
    sheet.text(r.x0, r.y1 + 6 * s, "STAIR PLAN", 2.5, "A-ANNO")
    # section: flight 1 solid, half landing, flight 2 beyond (dashed)
    sx, sy = r.x1 + 30 * s, r.y0
    pts = [(sx, sy)]
    x, y = sx, sy
    for _ in range(st.flights[0]):
        y += st.riser
        pts.append((x, y))
        x += st.tread
        pts.append((x, y))
    sheet.polyline(pts[:-1], "A-SECT", closed=False)
    land_x = pts[-2][0]
    sheet.rect(land_x, y - 150, st.landing, 150, "A-SECT")  # half landing slab
    x2 = land_x
    for _ in range(st.flights[1]):
        sheet.dashed(x2, y, x2, y + st.riser, "A-SECT", 1.5, 1)
        y += st.riser
        sheet.dashed(x2, y, x2 - st.tread, y, "A-SECT", 1.5, 1)
        x2 -= st.tread
    sheet.line(sx - 300, sy, land_x + st.landing + 300, sy, "A-GRND")
    sheet.line(sx - 300, sy + b.storey_height, land_x + st.landing + 300, sy + b.storey_height, "A-GRND")
    sheet.line(sx, sy + 900, land_x, pts[-2][1] + 900, "A-SECT")  # handrail 900 above the nosings
    for x_ in (sx, land_x):
        sheet.line(x_, (sy if x_ == sx else pts[-2][1]), x_, (sy if x_ == sx else pts[-2][1]) + 900, "A-SECT")
    _dim_chain(sheet, "y", [sy, pts[-2][1], sy + b.storey_height], sx - 6 * s, sx)  # landing and floor levels
    sheet.text(land_x + st.landing + 2 * s, pts[-2][1] - 1 * s, f"LANDING +{pts[-2][1] - sy:.0f}", 1.8, "A-ANNO")
    sheet.text(sx + (land_x - sx) * 0.55 + 3 * s, sy + (pts[-2][1] - sy) * 0.35, f"{st.flights[0]} R @ {st.riser:.1f}, T {st.tread:.0f}", 1.8, "A-ANNO")
    sheet.text(sx + 2 * s, sy + 900 + 3 * s, "HANDRAIL +900", 1.6, "A-ANNO")
    sheet.text(sx, sy + b.storey_height + 4 * s, f"FFL +{b.storey_height:.0f} (NEXT FLOOR)", 2.0, "A-ANNO")
    sheet.text(sx, sy - 5 * s, "FFL +0", 2.0, "A-ANNO")
    sheet.text(sx, sy + b.storey_height + 10 * s, "STAIR SECTION", 2.5, "A-ANNO")
    rules = standards_data()["profiles"]["IN-NBC-2016"]["stairs"]
    width_min = standards_data()["fire"]["stair_min_width_mm"]["dwelling"]
    blondel = 2 * st.riser + st.tread
    rows = [["FLOOR TO FLOOR", f"{b.storey_height:.0f}", "", ""],
            ["RISERS", f"{st.risers} x {st.riser:.1f}", f"<= {rules['riser_max_mm']}", "OK" if st.riser <= rules["riser_max_mm"] else "REVIEW"],
            ["TREAD (GOING)", f"{st.tread:.0f}", f">= {rules['tread_min_mm']}", "OK" if st.tread >= rules["tread_min_mm"] else "REVIEW"],
            ["2R + T", f"{blondel:.0f}", "600-640 (COMFORT)", "OK" if 600 <= blondel <= 640 else "REVIEW"],
            ["FLIGHTS", f"{st.flights[0]} + {st.flights[1]} RISERS", "", ""],
            ["FLIGHT WIDTH (DRAWN)", f"{fw:.0f}", f">= {width_min} (DWELLING)", "OK" if fw >= width_min - 1 else "REVIEW"],
            ["LANDING DEPTH (DRAWN)", f"{land:.0f}", ">= FLIGHT WIDTH", "OK" if land >= fw - 1 else "REVIEW"],
            ["CORE (W x L)", f"{min(r.w, r.h):.0f} x {max(r.w, r.h):.0f}", f"2 x {fw:.0f} + 150 x {run:.0f} + 2 LANDINGS",
             "OK" if land >= fw - 1 and fw >= width_min - 1 else "REVIEW"]]
    bottom = _table(sheet, sx, sy - 14 * s, "STAIR CALCULATION", [("ITEM", 34), ("VALUE", 34), ("RULE", 40), ("", 14)], rows)
    _notes(sheet, sx, bottom - 6 * s, [
        "NBC 2016 PART 3: RISER MAX 190, TREAD MIN 250 (SECONDARY SOURCES). WIDTH 1000 FOR A DWELLING (PART 4 SUMMARIES).",
        "HEADROOM MIN 2200 CLEAR OVER EVERY TREAD (COMMON PRACTICE); HANDRAIL 850-900 ABOVE THE PITCH LINE.",
        "STRUCTURE (WAIST SLAB, REINFORCEMENT) BY A STRUCTURAL ENGINEER.",
    ])
    return sheet


ZONE_LAYER = {"public": "G-ZONE-PUBL", "semi_private": "G-ZONE-SEMI", "private": "G-ZONE-PRIV", "service": "G-ZONE-SERV"}


def _bubble_diagram(b: Building) -> Sheet:
    """Bubble diagram of the plan as built: one bubble per room (area to scale), rings by zone,
    links for every door, the entrance arrow, and the adjacency matrix the layout was scored on."""
    sheet = Sheet("bubble-diagram", "ZONING & BUBBLE DIAGRAM, ADJACENCY MATRIX", 100)
    s = sheet.scale
    occ = {r.name: r.occupancy for r in b.rooms}
    centre = {r.name: (r.rect.cx, r.rect.cy) for r in b.rooms}
    for a, far, o in door_links(b):
        if far:
            sheet.line(*centre[a], *centre[far], "G-ZONE-LINK")
    for r in b.rooms:
        zone = zone_of(r.occupancy)
        layer = ZONE_LAYER.get(zone, "G-ZONE-OTHR")
        rad = min(math.sqrt(r.area_m2 / math.pi) * 1000 * 0.75, min(r.rect.w, r.rect.h) / 2 - 50)
        rings = {"public": 1, "semi_private": 2, "service": 2, "private": 3}.get(zone, 1)
        for k in range(rings):  # more rings = more private
            if rad - k * 1.2 * s > 1:  # small rooms at coarse scales have room for fewer rings
                sheet.circle(*centre[r.name], rad - k * 1.2 * s, layer)
        sheet.fit_text(r.rect.cx, r.rect.cy + 0.5 * s, r.name.upper(), 2.0, 2 * rad - 2 * s, layer, "center")
        sheet.text(r.rect.cx, r.rect.cy - 3.5 * s, f"{r.area_m2:.1f} m2", 1.8, layer, "center")
    entrance = next((o for o in b.openings if o.kind == "door" and o.exterior), None)
    if entrance:
        ex, ey = entrance.rect.cx, entrance.rect.cy
        dx, dy = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[entrance.side]
        tail = (ex + dx * 15 * s, ey + dy * 15 * s)
        sheet.line(*tail, ex, ey, "G-ZONE-LINK")
        sheet.polyline([(ex + dx * 3 * s - dy * 1.5 * s, ey + dy * 3 * s - dx * 1.5 * s), (ex, ey),
                        (ex + dx * 3 * s + dy * 1.5 * s, ey + dy * 3 * s + dx * 1.5 * s)], "G-ZONE-LINK", closed=False)
        sheet.text(tail[0], tail[1] + 2 * s, "ENTRY", 2.2, "G-ZONE-LINK", "center")
    fp = b.footprint
    _legend(sheet, b, [("PUBLIC (1 RING)", lambda x, y: sheet.circle(x, y, 2 * s, "G-ZONE-PUBL")),
                       ("SEMI-PRIVATE (2 RINGS)", lambda x, y: [sheet.circle(x, y, r_ * s, "G-ZONE-SEMI") for r_ in (2, 1.2)]),
                       ("PRIVATE (3 RINGS)", lambda x, y: [sheet.circle(x, y, r_ * s, "G-ZONE-PRIV") for r_ in (2, 1.4, 0.8)]),
                       ("SERVICE (2 RINGS, MAGENTA)", lambda x, y: [sheet.circle(x, y, r_ * s, "G-ZONE-SERV") for r_ in (2, 1.2)]),
                       ("DOOR / OPENING LINK", lambda x, y: sheet.line(x - 3 * s, y, x + 3 * s, y, "G-ZONE-LINK"))])
    codes = {}
    for p_, q_, c in standards_data()["zoning"]["adjacency"]["pairs"]:
        codes[(p_, q_)] = codes[(q_, p_)] = c
    kinds = sorted({o for o in occ.values() if o != "circulation"})
    rows = [[k.upper()] + [{2: "2", 1: "1", 0: "", -1: "X"}[codes.get((k, m), 0)] if k != m else "-" for m in kinds] for k in kinds]
    bottom = _table(sheet, fp.x1 + 15 * s, fp.y1, "ADJACENCY MATRIX (2 ESSENTIAL, 1 DESIRABLE, X KEEP APART)",
                    [("", 26)] + [(k[:4].upper(), 11) for k in kinds], rows)
    fails = [f for f in check_zoning(b) if f["status"] == "fail"]
    _notes(sheet, fp.x1 + 15 * s, bottom - 8 * s, [
        "ZONING CHECK: " + ("ALL RULES MET." if not fails else f"{len(fails)} TO REVIEW - SEE design-check.json."),
        "INTIMACY GRADIENT: ENTRY > PUBLIC > SEMI-PRIVATE > PRIVATE (ALEXANDER, PATTERN 127).",
        "BUBBLE AREA TO SCALE (75% OF THE ROOM'S EQUAL-AREA CIRCLE).",
    ])
    return sheet


def _site_plan(b: Building, plot: dict[str, Any], built_up_m2: float, levels: int) -> Sheet:
    """Plot boundary, building footprint with its setbacks, road, and the area statement."""
    sheet = Sheet("site-plan", "SITE PLAN & AREA STATEMENT", 100)
    s = sheet.scale
    fp, sb = b.footprint, plot["setbacks_mm"]
    road = plot.get("road", "S")
    opposite = {"N": "S", "S": "N", "E": "W", "W": "E"}[road]
    margin = {side: sb["side"] for side in "NSEW"} | {road: sb["front"], opposite: sb["rear"]}
    if sb.get("sides", 2) == 1:  # small plot: one side setback only, the building on the other boundary
        margin[{"S": "W", "N": "E", "E": "S", "W": "N"}[road]] = 0
    pw, pd = plot["width_mm"], plot["depth_mm"]
    # any spare plot beyond footprint + setbacks goes to the rear and the east/north side
    spare_x = pw - fp.w - margin["W"] - margin["E"]
    spare_y = pd - fp.h - margin["S"] - margin["N"]
    x0 = fp.x0 - margin["W"] - (spare_x if opposite == "W" else 0)
    y0 = fp.y0 - margin["S"] - (spare_y if opposite == "S" else 0)
    poly = plot.get("polygon_mm")
    if poly:
        # an uneven plot: the true boundary, its setback line (dashed) and every side's length; the house stands
        # square to the road at the front of the largest rectangle inside the setbacks, centred across it
        from archcad.plot import to_world
        u0, v0, u1, v1 = plot["buildable_rect_mm"]
        fwl, fdl = (fp.w, fp.h) if road in ("S", "N") else (fp.h, fp.w)
        hu, hv = u0 + max(0.0, (u1 - u0 - fwl) / 2), v0
        x0, y0 = {"S": (fp.x0 - hu, fp.y0 - hv), "N": (fp.x0 - pw + hu + fwl, fp.y0 - pd + hv + fdl),
                  "W": (fp.x0 - hv, fp.y0 - pd + hu + fwl), "E": (fp.x1 - pw + hv, fp.y0 - hu)}[road]
        W_ = to_world(road, pw, pd, (x0, y0))
        pts = [W_(*q) for q in poly]
        cx_, cy_ = sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)
        for a_, c_ in zip(pts, pts[1:] + pts[:1]):
            sheet.line(*a_, *c_, "A-GRND")
            mx, my = (a_[0] + c_[0]) / 2, (a_[1] + c_[1]) / 2
            dx, dy = mx - cx_, my - cy_
            k_ = 5 * s / max(math.hypot(dx, dy), 1)
            sheet.text(mx + dx * k_, my + dy * k_, length(math.dist(a_, c_)), 2.0, "A-DIMS", "center")
        inner = [W_(*q) for q in plot["buildable_polygon_mm"]]
        for a_, c_ in zip(inner, inner[1:] + inner[:1]):
            sheet.dashed(*a_, *c_, "A-SITE", 3, 1.5)
        sx, sy = inner[0]
        sheet.text(sx + 2 * s, sy + 2 * s, "SETBACK LINE", 1.8, "A-ANNO")
    else:
        sheet.rect(x0, y0, pw, pd, "A-GRND")
    sheet.rect(fp.x0, fp.y0, fp.w, fp.h, "A-WALL")
    _hatch_region(sheet, fp, [Rect(fp.x0 + 230, fp.y0 + 230, fp.x1 - 230, fp.y1 - 230)], 2.0 * s / 2.5, "A-WALL-PATT")
    sheet.fit_text(fp.cx, fp.cy, f"BUILDING ({levels} FLOOR{'S' if levels > 1 else ''})", 2.5, fp.w - 4 * s, "A-ANNO", "center")
    # road strip on the road side
    rw = 6000
    rx, ry, rW, rH = {"S": (x0, y0 - rw, pw, rw), "N": (x0, y0 + pd, pw, rw), "W": (x0 - rw, y0, rw, pd), "E": (x0 + pw, y0, rw, pd)}[road]
    sheet.dashed(rx, ry, rx + rW, ry, "A-GRND", 4, 2); sheet.dashed(rx, ry + rH, rx + rW, ry + rH, "A-GRND", 4, 2)
    sheet.text(rx + rW / 2, ry + rH / 2 - 1.5 * s, f"ROAD ({rw / 1000:.1f} M, ASSUMED)", 2.5, "A-ANNO", "center",
               rotation=90 if road in ("E", "W") else 0)
    beyond = rw if road == "E" else 0.0  # the north point and the statement stand clear of the road strip
    _dim_chain(sheet, "x", [x0, fp.x0, fp.x1, x0 + pw], y0 - 8 * s, y0)
    _dim_chain(sheet, "y", [y0, fp.y0, fp.y1, y0 + pd], x0 - 8 * s, x0)
    _north(sheet, x0 + pw + beyond + 18 * s, y0 + pd - 10 * s)
    items = site_items(b, plot, (x0, y0), margin)
    bays = key = 0
    for it in items:
        q = it["rect"]
        if it["kind"] == "gate":  # two posts and two leaves swinging in, a paved path to the building
            along = q.w >= q.h
            ends = (q.x0, q.x1) if along else (q.y0, q.y1)
            leaf = (ends[1] - ends[0]) / 2
            inward = {"S": 1, "W": 1, "N": -1, "E": -1}[road]
            for p, k in ((ends[0], 1), (ends[1], -1)):
                hinge = (p, y0 if road == "S" else y0 + pd) if along else (x0 if road == "W" else x0 + pw, p)
                closed = (k, 0) if along else (0, k)
                opened = (0, inward) if along else (inward, 0)
                sheet.rect(hinge[0] - 150, hinge[1] - 150, 300, 300, "A-SITE")
                sheet.line(*hinge, hinge[0] + opened[0] * leaf, hinge[1] + opened[1] * leaf, "A-SITE")
                a_c, a_o = math.degrees(math.atan2(closed[1], closed[0])), math.degrees(math.atan2(opened[1], opened[0]))
                lo_, hi_ = (a_c, a_o) if (a_o - a_c) % 360 <= 180 else (a_o, a_c)
                sheet.arc(*hinge, leaf, lo_, hi_, "A-SITE")
            gate_rect = q
            lx, ly = (q.cx, q.cy - 3 * s * inward) if along else (q.cx + 3 * s * inward, q.cy)
            sheet.text(lx, ly, it["label"], 1.8, "A-ANNO", "center", rotation=0 if along else 90)
        elif it["kind"] == "bay":
            bays += 1
            sheet.rect(q.x0, q.y0, q.w, q.h, "A-SITE")
        else:
            (sheet.dashed if it.get("below") else lambda *a, **k: None)(q.x0, q.y0, q.x1, q.y1, "A-SITE", 3, 1.5)
            sheet.rect(q.x0, q.y0, q.w, q.h, "A-SITE")
            key += 1  # numbered key, explained in the site notes
            it["note"] = f"{key}  {it['note']}"
            sheet.circle(q.cx, q.cy, 2 * s, "A-ANNO")
            sheet.text(q.cx, q.cy - 0.8 * s, str(key), 1.8, "A-ANNO", "center")
    gate_rect = next((it["rect"] for it in items if it["kind"] == "gate"), None)
    gaps = []
    if gate_rect is not None:  # the paved path from the gate to the building's face
        g = gate_rect
        if road in ("S", "N"):
            a_, c_ = (y0, fp.y0) if road == "S" else (fp.y1, y0 + pd)
            sheet.rect(g.cx - 600, a_, 1200, c_ - a_, "A-SITE")
            gaps.append(("x", g.x0, g.x1))
        else:
            a_, c_ = (x0, fp.x0) if road == "W" else (fp.x1, x0 + pw)
            sheet.rect(a_, g.cy - 600, c_ - a_, 1200, "A-SITE")
            gaps.append(("y", g.y0, g.y1))
    if not poly:  # the 230 compound wall inside the plot line, open at the gate
        wt = 230.0
        for side in "NSEW":
            if side in ("S", "N"):
                yy = y0 + (wt if side == "S" else pd - wt)
                segs = [(x0, x0 + pw)]
                if side == road and gaps:
                    segs = [(x0, gaps[0][1]), (gaps[0][2], x0 + pw)]
                for a_, c_ in segs:
                    sheet.line(a_, yy, c_, yy, "A-SITE")
            else:
                xx = x0 + (wt if side == "W" else pw - wt)
                segs = [(y0, y0 + pd)]
                if side == road and gaps:
                    segs = [(y0, gaps[0][1]), (gaps[0][2], y0 + pd)]
                for a_, c_ in segs:
                    sheet.line(xx, a_, xx, c_, "A-SITE")
        # trees in the open setbacks, where a 3 m canopy fits clear of the building and the path
        taken = [Rect(fp.x0 - 300, fp.y0 - 300, fp.x1 + 300, fp.y1 + 300)] + [it["rect"] for it in items]
        if gate_rect is not None:
            taken.append(Rect(gate_rect.x0 - 1500, gate_rect.y0 - 1500, gate_rect.x1 + 1500, gate_rect.y1 + 1500))
        for rad in (1300.0, 900.0, 550.0):  # the largest canopy each open setback takes
            e = rad + 350  # clear of the compound wall
            spots = [(x0 + e, y0 + e), (x0 + pw - e, y0 + e), (x0 + e, y0 + pd - e), (x0 + pw - e, y0 + pd - e),
                     (x0 + pw / 2, y0 + e), (x0 + pw / 2, y0 + pd - e), (x0 + e, y0 + pd / 2), (x0 + pw - e, y0 + pd / 2)]
            for tx, ty in spots:
                t = Rect(tx - rad - 100, ty - rad - 100, tx + rad + 100, ty + rad + 100)
                if not any(_overlap(t, q) > 0 for q in taken):
                    symbols.tree_plan(sheet, tx, ty, rad)
                    taken.append(t)
    if bays:
        bay = next(it["rect"] for it in items if it["kind"] == "bay")
        sheet.text(bay.x0, bay.y1 + 1.5 * s, f"PARKING: {bays} BAYS 2.5 x 5.0 m", 1.8, "A-ANNO")
    plot_m2, cover_m2 = plot.get("area_m2") or pw * pd / 1e6, fp.w * fp.h / 1e6
    rows = [["PLOT AREA", f"{plot_m2:.2f} m2", f"UNEVEN, {len(poly)} SIDES" if poly else f"{pw / 1000:.2f} x {pd / 1000:.2f} m"],
            ["GROUND COVERAGE", f"{cover_m2:.2f} m2", f"{100 * cover_m2 / plot_m2:.1f} % OF PLOT"],
            ["TOTAL BUILT-UP AREA", f"{built_up_m2:.2f} m2", f"{levels} FLOOR(S)"],
            ["FAR / FSI", f"{built_up_m2 / plot_m2:.2f}", "BUILT-UP / PLOT"],
            ["SETBACKS (MIN, ASSUMED)", f"F{sb['front'] / 1000:g} R{sb['rear'] / 1000:g} S{sb['side'] / 1000:g}{'x1' if sb.get('sides', 2) == 1 else ''} M", f"ROAD ON {road} SIDE"]]
    if not poly:  # what the drawing shows: the spare plot goes to the rear and the sides
        drawn = {"S": fp.y0 - y0, "N": y0 + pd - fp.y1, "W": fp.x0 - x0, "E": x0 + pw - fp.x1}
        rows.append(["SETBACKS (AS DRAWN)", f"F{drawn[road] / 1000:.2f} R{drawn[opposite] / 1000:.2f} M",
                     "SIDES " + " / ".join(f"{drawn[k] / 1000:.2f}" for k in "NSEW" if k not in (road, opposite)) + " M"])
    if bays:
        rows.append(["PARKING (SURFACE)", f"{bays} BAYS", "2.5 x 5.0 m EACH"])
    site_notes = [it["note"] for it in items if it.get("note")]
    bottom = _table(sheet, x0 + pw + beyond + 40 * s, y0 + pd, "AREA STATEMENT", [("ITEM", 40), ("VALUE", 32), ("BASIS", 40)], rows)
    _notes(sheet, x0 + pw + beyond + 40 * s, bottom - 6 * s, [n.upper() for n in site_notes] + [
        "SITE ITEMS AND PLOT ARE PLANNING ASSUMPTIONS." if plot.get("assumed") else "SITE ITEMS ARE PLANNING POSITIONS.",
        "PERMISSIBLE FAR, GROUND COVERAGE AND SETBACKS ARE SET BY THE LOCAL",
        "DEVELOPMENT CONTROL REGULATIONS; CHECK BEFORE SUBMISSION.",
    ])
    return sheet


def site_items(b: Building, plot: dict[str, Any], origin: tuple[float, float], margin: dict[str, float]) -> list[dict[str, Any]]:
    """Gate, security cabin, parking and service yards in the setbacks, as the reviewed site plans draw them
    (docs/knowledge/drawing-reviews batches 06, 08, 09, 10, 12): a security cabin about 2.2 x 2.4 m at the gate,
    parking bays 2.5 x 5.0 m in a deep front setback, a transformer yard and DG set at the rear of offices and hotels,
    a service / garbage yard behind restaurants. Planning positions only; items that would hit the building are left out."""
    x0, y0 = origin
    pw, pd = plot["width_mm"], plot["depth_mm"]
    road = plot.get("road", "S")
    L, D = (pw, pd) if road in ("S", "N") else (pd, pw)
    F = margin[road]
    R = margin[{"N": "S", "S": "N", "E": "W", "W": "E"}[road]]

    def world(u0: float, v0: float, u1: float, v1: float) -> Rect:
        return {"S": Rect(x0 + u0, y0 + v0, x0 + u1, y0 + v1), "N": Rect(x0 + pw - u1, y0 + pd - v1, x0 + pw - u0, y0 + pd - v0),
                "W": Rect(x0 + v0, y0 + pd - u1, x0 + v1, y0 + pd - u0), "E": Rect(x0 + pw - v1, y0 + u0, x0 + pw - v0, y0 + u1)}[road]

    kind = b.building_type
    commercial = kind in ("office", "restaurant", "hotel")
    out: list[dict[str, Any]] = []
    gw = 6000.0 if commercial else 3600.0
    gate_u1 = (plot.get("front_span_mm") or [0, L])[1] - 1000  # on the road edge itself (an uneven plot may widen behind it)
    out.append({"kind": "gate", "label": f"GATE {gw / 1000:.1f} M", "rect": world(gate_u1 - gw, 0, gate_u1, 300)})
    if (commercial or plot.get("security_cabin")) and F >= 2700:
        out.append({"kind": "cabin", "label": "CABIN", "note": "SECURITY CABIN 2.4 x 2.2 m AT THE GATE", "rect": world(gate_u1 - gw - 2700, 300, gate_u1 - gw - 300, 2500)})
    if commercial and F >= 9000:  # bays along the front of the building, a 3.5 m+ drive between them and the road
        u = 1000.0
        stop = gate_u1 - gw - 2700 - 1000
        while u + 2500 <= stop:
            out.append({"kind": "bay", "label": "", "rect": world(u, F - 5500, u + 2500, F - 500)})
            u += 2500
    if kind in ("office", "hotel") and R >= 5000:
        out.append({"kind": "yard", "label": "TRANSF.", "note": "TRANSFORMER YARD 4.0 x 4.0 m (FENCED, ELECTRICITY BOARD ACCESS)", "rect": world(1000, D - R + 500, 5000, D - R + 4500)})
        out.append({"kind": "yard", "label": "DG", "note": "DG SET IN ACOUSTIC ENCLOSURE 4.0 x 2.5 m", "rect": world(5500, D - R + 500, 9500, D - R + 3000)})
    if kind == "hotel" and R >= 5000:
        out.append({"kind": "yard", "label": "STP/UGT", "note": "STP AND UNDERGROUND WATER TANK BELOW (DASHED) 6.0 x 4.0 m", "rect": world(L - 7000, D - R + 500, L - 1000, D - R + 4500), "below": True})
    if kind == "restaurant" and R >= 3500:
        out.append({"kind": "yard", "label": "YARD", "note": "SERVICE / GARBAGE YARD AT THE KITCHEN SERVICE DOOR", "rect": world(L - 5000, D - R + 300, L - 1000, D - 300)})
    fp = b.footprint
    return [it for it in out if not it["rect"].overlaps(fp)]


def _shaft(b: Building) -> Rect:
    """The main soil stack (the cluster serving most wet rooms), as a 300 x 300 box round its point."""
    main = max(stacks(b), key=lambda st: (not st.get("waste_only"), len(st["serves"])), default=None)
    x, y = main["point"] if main else (b.interior.x0, b.interior.y0)
    return Rect(x - 150, y - 150, x + 150, y + 150)


def _stack_for(b: Building, room: str) -> tuple[float, float]:
    """The nearest stack point (outer-wall stack or duct) serving this room."""
    for st in stacks(b):
        if room in st["serves"]:
            pts = ([st["point"]] if st["kind"] == "external" else []) + [(d["rect"].cx, d["rect"].cy) for d in st["ducts"]]
            r = b.room(room).rect
            return min(pts, key=lambda q: math.dist((r.cx, r.cy), q))
    sh = _shaft(b)
    return sh.cx, sh.cy


def _draw_stacks(sheet: Sheet, b: Building) -> None:
    s = sheet.scale
    for st in stacks(b):
        for d in st["ducts"]:
            r = d["rect"]
            sheet.rect(r.x0, r.y0, r.w, r.h, "P-SHFT")
            sheet.line(r.x0, r.y0, r.x1, r.y1, "P-SHFT"); sheet.line(r.x0, r.y1, r.x1, r.y0, "P-SHFT")
            if s < 200:  # (a key plan does not repeat the tag on every duct)
                _text_clear(sheet, r.cx, r.y0 - 2.5 * s, f"DUCT {r.w:.0f}x{r.h:.0f}", 1.6, "P-SHFT")
        if st["kind"] == "external":
            x, y = st["point"]
            sheet.circle(x, y, 1.5 * s, "P-SHFT")
            sheet.text(x, y + 2.5 * s, "WP 75" if st.get("waste_only") else "SVP 110", 1.6, "P-SHFT", "center")


def _drain_points(b: Building) -> list[tuple[str, str, float, float]]:
    """(room, fixture, x, y) for every drained fixture, in plumbing-schedule order."""
    kinds = {"sink": "Kitchen sink", "wc": "WC", "basin": "Basin", "shower": "Shower"}
    return [(f.room, kinds[f.kind], f.rect.cx, f.rect.cy) for f in fixtures(b) if f.kind in kinds]


def _plumbing_iso(b: Building) -> Sheet:
    """Isometric drainage and cold-water schematic: traps, graded branches, stack with vent, tank drops."""
    sheet = Sheet("plumbing-isometric", "PLUMBING ISOMETRIC (DRAINAGE & COLD WATER)", 50)
    s = sheet.scale
    c30, s30 = math.cos(math.radians(30)), 0.5

    def iso(x: float, y: float, z: float) -> tuple[float, float]:
        return (x - y) * c30, (x + y) * s30 + z

    def run(pts: list[tuple[float, float, float]], layer: str, dashed: bool = False) -> None:
        for a, c in zip(pts, pts[1:]):
            (ax, ay), (cx, cy) = iso(*a), iso(*c)
            if dashed:
                sheet.dashed(ax, ay, cx, cy, layer, 2, 1)
            else:
                sheet.line(ax, ay, cx, cy, layer)

    p = plumbing(b)
    sizes = {(f["room"], f["fixture"]): f for f in p["fixtures"]}
    sh = _shaft(b)
    below, top = -400.0, b.storey_height + 600
    lowest = below
    fp = b.footprint
    for room in b.rooms:  # the wet rooms' outlines at floor level, so every run reads against the plan
        if room.occupancy in ("bathroom", "toilet", "kitchen"):
            r_ = room.rect
            for (x1, y1), (x2, y2) in zip([(r_.x0, r_.y0), (r_.x1, r_.y0), (r_.x1, r_.y1), (r_.x0, r_.y1)],
                                          [(r_.x1, r_.y0), (r_.x1, r_.y1), (r_.x0, r_.y1), (r_.x0, r_.y0)]):
                run([(x1, y1, 0), (x2, y2, 0)], "A-ANNO")
    for f in fixtures(b):  # the fixtures themselves, as boxes at their real heights (top and the two near faces)
        if f.kind not in ("wc", "cistern", "basin", "shower", "sink", "urinal") or b.room(f.room).occupancy not in ("bathroom", "toilet", "kitchen"):
            continue
        q, z0, z1 = f.rect, (0.0 if f.kind == "shower" else f.z0), (60.0 if f.kind == "shower" else f.z1)
        pts_ = [(q.x0, q.y0), (q.x1, q.y0), (q.x1, q.y1), (q.x0, q.y1)]
        for (x1, y1), (x2, y2) in zip(pts_, pts_[1:] + pts_[:1]):
            run([(x1, y1, z1), (x2, y2, z1)], "P-FIXT")
        for (x1, y1), (x2, y2) in (((q.x0, q.y0), (q.x1, q.y0)), ((q.x0, q.y0), (q.x0, q.y1))):
            run([(x1, y1, z0), (x2, y2, z0)], "P-FIXT")
        for x_, y_ in ((q.x0, q.y0), (q.x1, q.y0), (q.x0, q.y1)):
            run([(x_, y_, z0), (x_, y_, z1)], "P-FIXT")
        if f.kind == "shower":  # the rose on its arm at 2000
            run([(q.cx, q.y1, 2100), (q.cx, q.y1 - 300, 2000)], "P-FIXT")
            cx_, cy_ = iso(q.cx, q.y1 - 300, 2000)
            sheet.circle(cx_, cy_, 90, "P-FIXT")
    stacks_: dict[tuple[float, float], float] = {}
    for room, kind, x, y in _drain_points(b):  # each wet room to its own stack (as on the plan), graded branches
        sx, sy = _stack_for(b, room)
        f = sizes.get((room, kind), {"branch_mm": 50, "trap_mm": 40})
        slope = 0.01 if f["branch_mm"] >= 100 else 0.02
        z1 = below - slope * abs(y - sy)
        z2 = z1 - slope * abs(x - sx)
        stacks_[(sx, sy)] = min(stacks_.get((sx, sy), below), z2)
        lowest = min(lowest, z2)
        run([(x, y, 0), (x, y, below), (x, sy, z1), (sx, sy, z2)], "P-SAN")
        tx, ty = iso(x, y, 0)
        _text_clear(sheet, tx + 1 * s, ty + 1 * s, f"{kind.upper()} {f['trap_mm']} TRAP / {f['branch_mm']}", 1.8, "P-SAN", "left")
        # cold water: from the riser at ceiling level, across, then down to the fixture
        run([(sx + 300, sy, 2700), (sx + 300, y, 2700), (x + 150, y, 2700), (x + 150, y, 600)], "P-CW", dashed=True)
        if kind in ("shower", "basin") and b.room(room).occupancy == "bathroom":  # hot water from the geyser
            run([(x + 300, y, 2000), (x + 300, y, 1000)], "P-HW", dashed=True)
    for k_, ((sx, sy), low_) in enumerate(stacks_.items()):  # soil and vent stacks, the tank down-take on the first
        run([(sx, sy, low_ - 300), (sx, sy, top)], "P-SAN")
        if k_:
            tx_, ty_ = iso(sx, sy, top)
            _text_clear(sheet, tx_ + 1 * s, ty_, f"SVP {k_ + 1}, VENT ABOVE ROOF", 1.8, "P-SAN", "left")
    sx, sy = next(iter(stacks_), (sh.cx, sh.cy))
    run([(sx + 300, sy, top), (sx + 300, sy, 2700)], "P-CW", dashed=True)
    tx, ty = iso(sx, sy, top)
    sheet.text(tx + 1 * s, ty, f"{p['stack_mm']} SVP, VENT 600 ABOVE ROOF", 2.0, "P-SAN")
    sheet.rect(*iso(sx + 300, sy, top)[:1], iso(sx + 300, sy, top)[1], 1500 * c30, 900, "P-CW")
    tx, ty = iso(sx + 300, sy, top)
    sheet.text(tx, ty + 1100, f"OHT {p['overhead_tank_l']} L", 2.0, "P-CW")
    bx, by = iso(sx, sy, lowest - 300)
    sheet.text(bx + 1 * s, by - 4 * s, "TO INSPECTION CHAMBER", 2.0, "P-SAN")
    bx_ = sheet.bounds()  # the notes just under the drawing
    _notes(sheet, bx_.x0, bx_.y0 - 8 * s, [
        "ISOMETRIC AT THE SHEET SCALE, FIXTURES AT THEIR SETTING HEIGHTS. SOLID: SOIL/WASTE. DASHED: COLD WATER. FINE DASHED: HOT WATER.",
        "GRADIENTS: " + "; ".join(f"{k} {v}" for k, v in p["slope"].items()).upper() + ".",
        "FINAL PIPE SIZING, VENTING AND TESTING BY A LICENSED PLUMBING ENGINEER.",
    ])
    return sheet


def floor_start(b: Building, room: Room) -> tuple[tuple[float, float], tuple[int, int]]:
    """Where the tiling of a room starts: the corner at the end of the room where its door is, on the door's wall and
    nearest the door, so full tiles meet the way in and the cut tiles end at the far walls. Returns the corner and the
    direction (+1 / -1 in x and y) the tiles run from it."""
    r = room.rect
    doors = [o for o in b.openings if o.kind != "window" and (o.room == room.name or touch_across(r, o.rect))]
    if not doors:
        return (r.x0, r.y0), (1, 1)
    o = max(doors, key=lambda d: d.kind == "door")  # a real door before an archway
    q = o.rect
    side = min("NSEW", key=lambda k_: {"N": abs(q.cy - r.y1), "S": abs(q.cy - r.y0), "E": abs(q.cx - r.x1), "W": abs(q.cx - r.x0)}[k_])
    if side in ("N", "S"):
        x = r.x0 if q.cx - r.x0 <= r.x1 - q.cx else r.x1
        y = r.y1 if side == "N" else r.y0
    else:
        x = r.x1 if side == "E" else r.x0
        y = r.y0 if q.cy - r.y0 <= r.y1 - q.cy else r.y1
    return (x, y), (1 if x == r.x0 else -1, 1 if y == r.y0 else -1)


def _flooring(b: Building) -> Sheet:
    """Tile layout per room, set out from a START POINT at the door end of the room (full tiles there, the cuts at the
    far walls); the start mark with its two laying directions; door thresholds; the floor trap and falls in wet
    rooms; finished floor levels; tile counts by type."""
    sheet = Sheet("flooring-layout", "FLOORING LAYOUT & TILE SETTING-OUT", 50)
    _plan_base(sheet, b, hatch=False, tags=False)
    s = sheet.scale
    counts: dict[str, int] = {}
    base = b.elevation / 1000
    for room in b.rooms:
        r = room.rect
        wet = room.occupancy in ("bathroom", "toilet")
        size = 300 if wet else 600
        label = f"{size} x {size} {'ANTI-SKID CERAMIC' if size == 300 else 'VITRIFIED'}"
        (sx, sy), (dx, dy) = floor_start(b, room)
        # joints run from the start corner: whole tiles first, the remainder is the cut at the far wall
        nx, ny = int(r.w // size), int(r.h // size)
        for i in range(1, nx + 1):
            x = sx + dx * i * size
            if r.x0 + 1 < x < r.x1 - 1:
                sheet.line(x, r.y0, x, r.y1, "A-FLOR-PATT")
        for j in range(1, ny + 1):
            y = sy + dy * j * size
            if r.y0 + 1 < y < r.y1 - 1:
                sheet.line(r.x0, y, r.x1, y, "A-FLOR-PATT")
        cut_x, cut_y = r.w - nx * size, r.h - ny * size
        counts[label] = counts.get(label, 0) + math.ceil(r.w / size) * math.ceil(r.h / size)
        # the start mark: a corner square, an arrow along each wall, the word START
        m = 1.5 * s
        sheet.rect(min(sx, sx + dx * m), min(sy, sy + dy * m), m, m, "A-FLOR")
        sheet.line(sx, sy, sx + dx * m, sy + dy * m, "A-FLOR")
        for ax, ay in ((dx, 0), (0, dy)):
            x1, y1 = sx + dx * 0.75 * m + ax * 7 * s, sy + dy * 0.75 * m + ay * 7 * s
            sheet.line(sx + dx * 0.75 * m, sy + dy * 0.75 * m, x1, y1, "A-FLOR")
            sheet.polyline([(x1 - ax * 1.6 * s - ay * 0.8 * s, y1 - ay * 1.6 * s - ax * 0.8 * s), (x1, y1),
                            (x1 - ax * 1.6 * s + ay * 0.8 * s, y1 - ay * 1.6 * s + ax * 0.8 * s)], "A-FLOR", closed=False)
        if min(r.w, r.h) >= 1500:
            sheet.text(sx + dx * 4.5 * s, sy + dy * 3.2 * s - 0.8 * s, "START", 1.8, "A-ANNO", "center")
        sheet.fit_text(r.cx, r.cy + 1 * s, room.name.upper(), 2.0, r.w - 2 * s, "A-ROOM-TAG", "center")
        cuts = " / ".join(f"{c:.0f}" for c in (cut_x, cut_y) if c > 1) or "NONE"
        sheet.fit_text(r.cx, r.cy - 3 * s, f"{size}x{size}, FAR-WALL CUT {cuts}", 1.8, r.w - 2 * s, "A-ANNO", "center")
        if any(1 < c < size / 4 for c in (cut_x, cut_y)):  # a sliver at the far wall: open with a half tile instead
            sheet.fit_text(r.cx, r.cy - 6.5 * s, "START WITH A HALF TILE (CUT < 1/4)", 1.8, r.w - 2 * s, "A-ANNO", "center")
        if wet or min(r.w, r.h) >= 1800:  # a wet room always states its dropped level
            sheet.fit_text(r.cx, r.cy + 5 * s, f"FFL {base - (0.025 if wet else 0):+.3f}", 1.8, r.w - 2 * s, "A-ANNO-LEVL", "center")
        if wet:  # floor trap and the fall towards it
            tx, ty = _floor_trap(b, room)
            sheet.circle(tx, ty, 60, "P-SAN")
            sheet.text(tx + 1.2 * s, ty - 0.8 * s, "FT", 1.8, "P-SAN-IDEN")
            for f_ in fixtures(b):  # the shower floor steps a further 25 down, behind a kerb line
                if f_.room == room.name and f_.kind == "shower":
                    q_ = f_.rect
                    sheet.dashed(q_.x0, q_.y0, q_.x1, q_.y0, "A-FLOR", 2, 1); sheet.dashed(q_.x1, q_.y0, q_.x1, q_.y1, "A-FLOR", 2, 1)
                    sheet.dashed(q_.x1, q_.y1, q_.x0, q_.y1, "A-FLOR", 2, 1); sheet.dashed(q_.x0, q_.y1, q_.x0, q_.y0, "A-FLOR", 2, 1)
                    sheet.fit_text(q_.cx, q_.cy + 2.5 * s, f"SH {base - 0.050:+.3f}", 1.8, q_.w - 1 * s, "A-ANNO-LEVL", "center")
            fx, fy = r.cx + (r.cx - tx) * 0.4, r.cy + (r.cy - ty) * 0.4
            if math.dist((fx, fy), (tx, ty)) > 400:
                ang = math.atan2(ty - fy, tx - fx)
                ex, ey = tx - 200 * math.cos(ang), ty - 200 * math.sin(ang)
                sheet.line(fx, fy, ex, ey, "P-SAN")
                for d_ in (0.45, -0.45):
                    sheet.line(ex, ey, ex - 1.8 * s * math.cos(ang + d_), ey - 1.8 * s * math.sin(ang + d_), "P-SAN")
    for o in b.openings:
        if o.kind == "window":
            continue
        q = o.rect
        sheet.rect(q.x0, q.y0, q.w, q.h, "A-FLOR")  # marble threshold strip in the door opening
    rows = [[k, str(v), "COUNT INCLUDES CUT TILES"] for k, v in sorted(counts.items())]
    _table(sheet, b.footprint.x0, b.footprint.y0 - 30 * s, "TILE SCHEDULE (BEFORE WASTAGE)", [("TILE", 70), ("NOS", 18), ("NOTE", 60)], rows)
    _notes(sheet, b.footprint.x0, b.footprint.y0 - (40 + 7 * len(rows)) * s, [
        "TILING STARTS AT THE START POINT (THE DOOR END OF EACH ROOM) AND RUNS BOTH WAYS FROM IT: FULL TILES AT THE",
        "WAY IN, CUT TILES AT THE FAR WALLS. 2 MM JOINTS; 20 MM MARBLE THRESHOLD AT EVERY DOOR; SKIRTING 100 HIGH.",
        "WET ROOMS FALL 1:100 TO THE FLOOR TRAP (FT): DRY AREA 25 BELOW THE DOOR THRESHOLD, SHOWER (SH, DASHED) 50 BELOW.",
    ])
    return sheet


def _floor_trap(b: Building, room: Room) -> tuple[float, float]:
    """The floor trap sits in the shower zone, which is where the floor falls to."""
    shower = next((f.rect for f in fixtures(b) if f.room == room.name and f.kind == "shower"), room.rect)
    return shower.cx, shower.cy


def _toilet_detail(b: Building, room: Room | None = None) -> Sheet:
    """Enlarged plan of a bath (the largest by default) with fixture setting-out, floor falls, and the wall/floor build-up."""
    room = room or max((r for r in b.rooms if r.occupancy in ("bathroom", "toilet")), key=lambda r: r.area_m2)
    sheet = Sheet("toilet-detail" if room is None else f"toilet-detail-{_slug(room.name)}", f"TOILET DETAIL - {(room or Room('', Rect(0, 0, 1, 1), '')).name.upper()}", 20)
    s = sheet.scale
    r = room.rect
    sheet.rect(r.x0, r.y0, r.w, r.h, "A-WALL")
    sheet.rect(r.x0 - b.partition, r.y0 - b.partition, r.w + 2 * b.partition, r.h + 2 * b.partition, "A-WALL")
    items = [f for f in fixtures(b) if f.room == room.name]
    for o in b.openings:  # the room's door and windows, as on the plan
        if o.room == room.name or (o.kind != "window" and _touches(o, r)):
            _jambs(sheet, o, "A-WALL")
            if o.kind == "door":
                _door(sheet, b, o)
            elif o.kind == "window":
                _window(sheet, o)
    solid = [Rect(f.rect.x0 - 60, f.rect.y0 - 60, f.rect.x1 + 60, f.rect.y1 + 60) for f in items if f.kind not in ("mirror",)]
    solid += door_swings(b, room)  # no fall arrow across a door's swing
    for f in items:
        _draw_fixture(sheet, f, "A-FIXT")
    vanity = next((x for x in items if x.kind == "vanity"), None)
    basin_ = next((x for x in items if x.kind == "basin"), None)
    for f in sorted(items, key=lambda x: x.kind == "screen"):  # the glass last: the fittings' names come first
        if f.kind in ("cistern", "mirror") or (f.kind == "basin" and vanity):  # named with the WC, basin or vanity
            continue
        lab = f"{f.label} +{f.z1:.0f}" + (" / MIRROR" if f.kind == "basin" and any(x.kind == "mirror" for x in items) else "")
        if f.kind == "vanity" and basin_:
            lab = f"VANITY +{f.z1:.0f}, BASIN +{basin_.z1:.0f} / MIRROR"
        if f.kind == "screen":
            lab = "GLASS PARTITION, 10 TOUGHENED"
        y_ = f.rect.y0 - 3 * s if f.rect.y0 - r.y0 > 5 * s else f.rect.y1 + 1.2 * s if r.y1 - f.rect.y1 > 5 * s else f.rect.cy
        for yy in (y_, f.rect.y1 + 1.2 * s, f.rect.y0 - 3 * s, f.rect.cy):  # the first place clear of the other names
            if _text_clear(sheet, f.rect.cx, yy, lab, 1.8, "A-ANNO"):
                break
    trap = _floor_trap(b, room)
    sheet.circle(*trap, 75, "P-SAN")
    sheet.text(trap[0] + 120, trap[1] - 1 * s, "FLOOR TRAP 100", 1.8, "P-SAN")
    for corner in ((r.x0 + 250, r.y0 + 250), (r.x1 - 250, r.y0 + 250), (r.x0 + 250, r.y1 - 250), (r.x1 - 250, r.y1 - 250)):
        if any(q.x0 <= corner[0] <= q.x1 and q.y0 <= corner[1] <= q.y1 for q in solid):
            continue  # the floor under a fixture: no fall arrow over it
        d = math.dist(corner, trap)
        if d < 400:
            continue
        ux, uy = (trap[0] - corner[0]) / d, (trap[1] - corner[1]) / d
        tip = (corner[0] + ux * min(500, d - 150), corner[1] + uy * min(500, d - 150))
        if any(q.x0 <= tip[0] <= q.x1 and q.y0 <= tip[1] <= q.y1 for q in solid):
            continue
        sheet.line(*corner, *tip, "A-ANNO")  # a fall arrow towards the trap, on clear floor
        sheet.polyline([(tip[0] - ux * 90 - uy * 45, tip[1] - uy * 90 + ux * 45), tip,
                        (tip[0] - ux * 90 + uy * 45, tip[1] - uy * 90 - ux * 45)], "A-ANNO", closed=False)
        sheet.text(corner[0] + 60, corner[1] + (60 if uy < 0 else -1.6 * s), "FALL 1:100", 1.6, "A-ANNO")
    xs = sorted({r.x0, r.x1} | {f.rect.cx for f in items if f.kind in ("wc", "basin", "shower")})
    ys = sorted({r.y0, r.y1} | {f.rect.cy for f in items if f.kind in ("wc", "basin", "shower")})
    _dim_chain(sheet, "x", xs, r.y0 - b.partition - 8 * s, r.y0)
    _dim_chain(sheet, "y", ys, r.x0 - b.partition - 8 * s, r.x0)
    layers = ["WALL: 10 GLAZED TILE ON ADHESIVE TO +2100, 12 PLASTER WITH WATERPROOF ADMIXTURE",
              "WATERPROOFING: 2 COATS POLYMER-CEMENT COATING, 300 UP THE WALLS, 1800 IN THE SHOWER",
              "FLOOR: 10 ANTI-SKID TILE, 20 BED, SCREED TO FALL 1:100, WATERPROOF COAT, RCC SLAB",
              "DOOR SILL 12 ABOVE BATH FLOOR; SHOWER ZONE CURB-LESS WITH LINEAR FALL TO TRAP",
              "TEST: 24 H PONDING TEST OF THE WATERPROOFING BEFORE TILING"]
    _notes(sheet, r.x1 + 25 * s, r.y1, ["BUILD-UP (MM):"] + layers)
    return sheet


def _plumbing(b: Building) -> Sheet:
    sheet = Sheet("plumbing-plan", "PLUMBING & DRAINAGE LAYOUT", 50)
    _plan_base(sheet, b, hatch=False)
    s = sheet.scale
    wet = [r for r in b.rooms if r.occupancy in ("bathroom", "toilet", "kitchen")]
    _draw_stacks(sheet, b)
    for room in wet:
        stack = _stack_for(b, room.name)
        r = room.rect
        own = [f for f in fixtures(b) if f.room == room.name]
        if room.occupancy == "kitchen":
            outlets = [f for f in own if f.kind == "sink"][:1]
            for f in outlets:
                _draw_fixture(sheet, f, "P-FIXT")
        else:
            _sanitary(sheet, b, room, "P-FIXT")
            outlets = [f for f in own if f.kind in ("wc", "basin", "shower")]
            trap = _floor_trap(b, room)
            sheet.circle(*trap, 75, "P-SAN")  # floor trap in the shower zone
        # every run as a plumber lays it: from the outlet back to its wall, along the walls inside the room (never
        # across a fixture or the floor), to the room's corner nearest the stack, then through the wall to the stack
        exit_ = _on_perimeter(r, 100, stack)
        for f in outlets:
            start = _outlet(f, r)
            path = [(f.rect.cx, f.rect.cy), start] + _perim_path(r, 100, start, exit_) + [stack]
            sheet.polyline(path, "P-SAN", closed=False)
        if outlets:  # cold water: one supply main along the walls, 150 inside the drain, to every outlet's wall
            cw_in = _on_perimeter(r, 250, stack)
            for f in outlets:
                s_pt = _outlet(f, r, 250)
                pts_ = [cw_in] + _perim_path(r, 250, cw_in, s_pt)[1:] + [s_pt]
                for a_, c_ in zip(pts_, pts_[1:]):
                    sheet.dashed(*a_, *c_, "P-CW", 2, 1)
        heater = next((f for f in own if f.kind == "shower"), None)
        if heater and room.occupancy == "bathroom":  # hot water from the geyser over the shower to the shower and basin
            gy = _outlet(heater, r, 400)
            for f in outlets:
                if f.kind in ("shower", "basin"):
                    t_pt = _outlet(f, r, 400)
                    pts_ = [gy] + _perim_path(r, 400, gy, t_pt)[1:] + [t_pt]
                    for a_, c_ in zip(pts_, pts_[1:]):
                        sheet.dashed(*a_, *c_, "P-HW", 1, 1)
    _legend(sheet, b, [("SVP / WASTE PIPE ON OUTER WALL", lambda x, y: sheet.circle(x, y, 1.5 * s, "P-SHFT")),
                       ("PIPE DUCT WITH ACCESS PANEL", lambda x, y: sheet.rect(x - 3 * s, y - 1.5 * s, 6 * s, 3 * s, "P-SHFT")),
                       ("SOIL / WASTE PIPE TO STACK", lambda x, y: sheet.line(x - 3 * s, y, x + 3 * s, y, "P-SAN")),
                       ("COLD WATER SUPPLY", lambda x, y: sheet.dashed(x - 3 * s, y, x + 3 * s, y, "P-CW", 2, 1)),
                       ("HOT WATER FROM GEYSER", lambda x, y: sheet.dashed(x - 3 * s, y, x + 3 * s, y, "P-HW", 1, 1)),
                       ("FLOOR TRAP", lambda x, y: sheet.circle(x, y, 1.5 * s, "P-SAN"))])
    # BIS SP 35 practice (docs/knowledge/SCRIBD_HARVEST_LOG.md), beside the legend
    _notes(sheet, b.footprint.x0 + 95 * s, b.footprint.y0 - 30 * s, PLUMBING_NOTES)
    return sheet


def _on_perimeter(r: Rect, inset: float, p: tuple[float, float]) -> tuple[float, float]:
    """The point on the room's walls (`inset` inside them) nearest to `p`."""
    q = Rect(r.x0 + inset, r.y0 + inset, r.x1 - inset, r.y1 - inset)
    x, y = min(max(p[0], q.x0), q.x1), min(max(p[1], q.y0), q.y1)
    d = {"W": x - q.x0, "E": q.x1 - x, "S": y - q.y0, "N": q.y1 - y}
    side = min(d, key=d.get)
    return {"W": (q.x0, y), "E": (q.x1, y), "S": (x, q.y0), "N": (x, q.y1)}[side]


def _outlet(f: Fixture, r: Rect, inset: float = 100) -> tuple[float, float]:
    """Where a fixture's pipe meets the wall it backs onto (`inset` inside the wall face)."""
    q = f.rect
    side = f.backs_onto or min("NSEW", key=lambda sd: {"N": r.y1 - q.y1, "S": q.y0 - r.y0, "E": r.x1 - q.x1, "W": q.x0 - r.x0}[sd])
    return {"N": (q.cx, r.y1 - inset), "S": (q.cx, r.y0 + inset), "E": (r.x1 - inset, q.cy), "W": (r.x0 + inset, q.cy)}[side]


def _perim_path(r: Rect, inset: float, a: tuple[float, float], c: tuple[float, float]) -> list[tuple[float, float]]:
    """The run along the room's walls (`inset` inside them) from a to c, both on that line, the shorter way round:
    a, the corners passed, c."""
    q = Rect(r.x0 + inset, r.y0 + inset, r.x1 - inset, r.y1 - inset)
    corners = [(q.x0, q.y0), (q.x1, q.y0), (q.x1, q.y1), (q.x0, q.y1)]
    per = 2 * (q.w + q.h)

    def pos(p: tuple[float, float]) -> float:  # distance along the loop from the south-west corner, anticlockwise
        x, y = _on_perimeter(r, inset, p)
        if abs(y - q.y0) < 1:
            return x - q.x0
        if abs(x - q.x1) < 1:
            return q.w + (y - q.y0)
        if abs(y - q.y1) < 1:
            return q.w + q.h + (q.x1 - x)
        return 2 * q.w + q.h + (q.y1 - y)
    ta, tc = pos(a), pos(c)
    fwd = (tc - ta) % per
    cum = [0.0, q.w, q.w + q.h, 2 * q.w + q.h]
    if fwd <= per - fwd:
        passed = [corners[i] for i in sorted(range(4), key=lambda i: (cum[i] - ta) % per) if 0 < (cum[i] - ta) % per < fwd]
    else:
        back = per - fwd
        passed = [corners[i] for i in sorted(range(4), key=lambda i: (ta - cum[i]) % per) if 0 < (ta - cum[i]) % per < back]
    return [_on_perimeter(r, inset, a)] + passed + [_on_perimeter(r, inset, c)]


PLUMBING_NOTES = [
    "PLUMBING NOTES (BIS SP 35 PRACTICE, TO BE CONFIRMED BY THE CONSULTANT)",
    "1. SOIL STACK 100 DIA; WASTE STACK MIN 75 DIA; STACK VENTED ABOVE ROOF.",
    "2. WC TRAP SEAL MIN 50; FLOOR TRAPS MIN 50 SEAL; TRAPS LOOP-VENTED.",
    "3. BRANCH VENTS: SOIL MIN 32 DIA, WASTE MIN 2/3 OF BRANCH DIA.",
    "4. LOWEST BRANCH MIN 450 ABOVE DRAIN INVERT (2 STOREYS), 750 ABOVE.",
    "5. DRAINS: 50-75 DIA AT 1:40; 100 DIA AND OVER AT MIN 1:100; WASTE 50 DIA.",
    "6. PIPES THROUGH WALLS IN SLEEVES, PACKED 150 AT EACH END.",
]


# -- sections & elevations -------------------------------------------------

def _levels(sheet: Sheet, u: float, levels: list[tuple[float, str]]) -> None:
    """Level markers; labels are spread apart where levels sit close together."""
    s = sheet.scale
    label_z = _spread([z + 0.8 * s for z, _ in levels], 3.2 * s)
    for (z, label), tz in zip(levels, label_z):
        sheet.line(u, z, u + 5 * s, z, "A-ANNO")
        sheet.polyline([(u + 3 * s, z), (u + 4.5 * s, z + 1.5 * s), (u + 1.5 * s, z + 1.5 * s)], "A-ANNO")
        sheet.line(u + 5 * s, z, u + 7 * s, tz - 0.8 * s, "A-ANNO")
        sheet.line(u + 7 * s, tz - 0.8 * s, u + 12 * s, tz - 0.8 * s, "A-ANNO")
        sheet.text(u + 13 * s, tz - 0.8 * s, f"{label} {'+' if z >= 0 else ''}{z / 1000:.3f}", 2.0, "A-ANNO")


def _leader(sheet: Sheet, x: float, y: float, tx: float, ty: float, text: str) -> None:
    """A material callout: a dot on the element, a leader to the label (left-aligned right of tx, else right-aligned)."""
    s = sheet.scale
    sheet.circle(x, y, 0.5 * s, "A-ANNO")
    sheet.line(x, y, tx, ty, "A-ANNO")
    right = tx >= x
    sheet.line(tx, ty, tx + (4 if right else -4) * s, ty, "A-ANNO")
    sheet.text(tx + (5 if right else -5) * s, ty - 0.8 * s, text, 1.8, "A-ANNO", "left" if right else "right")


def _stack(b: Building | list[Building]) -> list[Building]:
    return b if isinstance(b, list) else [b]


def _section(b: Building | list[Building], label: str, axis: str, at: float, number: int) -> Sheet:
    """A working section through every floor: earth, compacted fill and PCC under the ground slab, footings
    (indicative), plinth beam and DPC, each floor with its finish build-up, walls with the openings the cut passes
    through (RCC lintel, chajja over outer windows), skirting, beams, slabs, the stair flights and landing where the
    cut crosses the stair, the stair headroom (mumty) and the parapet with coping on the roof only; room names with
    clear heights, a level stack per floor, height and width chains, and material callouts. Sizes are planning
    allowances (the notes say so)."""
    bs = _stack(b)
    b0 = bs[0]
    sheet = Sheet(f"section-{number}", f"SECTION {label}-{label}", 50)
    s = sheet.scale
    H, slab = b0.storey_height, b0.slab
    lo, hi = (b0.footprint.y0, b0.footprint.y1) if axis == "x" else (b0.footprint.x0, b0.footprint.x1)
    st = standards_data()["structure"]
    PLINTH, FOUND, FOOT_W, FOOT_D, PCC, PARAPET, COPING, LINTEL, CHAJJA = 450, 1500, 900, 300, 100, 1000, 75, 150, 600
    PB, SCREED, TILE, SKIRT, MUMTY = 300, 40, 10, 100, 2400
    beam_d = max(st["beam_depth_min_mm"], 450)
    fc_spot: tuple[float, float] | None = None  # a false ceiling to call out
    patt = 3.0 * s / 2.5
    gl = -PLINTH
    sheet.line(lo - 15 * s, gl, hi + 15 * s, gl, "A-GRND")
    for i in range(int((hi - lo + 30 * s) // (4 * s))):
        x = lo - 15 * s + i * 4 * s
        sheet.line(x, gl, x - 2 * s, gl - 2 * s, "A-GRND")
    walls0 = b0.wall_intervals(axis, at, lo, hi)
    # under the ground floor: compacted fill on the ground, PCC bed, the ground slab
    for (_, a), (c, _) in zip(walls0, walls0[1:]):
        sheet.rect(a, -slab - PCC, c - a, PCC, "S-FNDN")
        _hatch_region(sheet, Rect(a, gl, c, -slab - PCC), [], 2.5 * patt, "S-FNDN-PATT")
    levels: list[tuple[float, str]] = [(gl, "GL")]
    heights = {gl, -slab - PCC}
    stair = None
    for li, bl in enumerate(bs):
        z = bl.elevation - b0.elevation
        top_floor = li == len(bs) - 1
        walls = bl.wall_intervals(axis, at, lo, hi)
        cuts = bl.openings_cut(axis, at)
        name = bl.name if len(bs) == 1 else (["GROUND", "FIRST", "SECOND", "THIRD"] + ["UPPER"] * 9)[li]
        levels += [(z, f"FFL {name if len(bs) > 1 else ''}".strip()), (z + bl.ceiling, "CEILING")] + ([(z + H, "TOS")] if top_floor else [])
        # open terraces on this floor: no roof slab or ceiling over them, a parapet on their outer walls
        open_spans = []
        for (_, a_), (c_, _) in zip(walls, walls[1:]):
            m_ = (a_ + c_) / 2
            q = (at, m_) if axis == "x" else (m_, at)
            rm = next((r for r in bl.rooms if r.rect.x0 <= q[0] <= r.rect.x1 and r.rect.y0 <= q[1] <= r.rect.y1), None)
            if rm is not None and rm.occupancy == "terrace":
                open_spans.append((a_, c_))
        heights |= {z, z + bl.ceiling, z + H - slab, z + H}
        for a, c in walls:
            holes: list[Rect] = []
            outer = math.isclose(a, lo) or math.isclose(c, hi)
            if li == 0:  # footing on its PCC bed, the wall below the plinth, the plinth beam and the DPC
                sheet.rect(a, gl - FOUND + FOOT_D + PCC, c - a, FOUND - FOOT_D - PCC + PLINTH - slab - PB, "S-FNDN")
                fx0 = (a + c) / 2 - FOOT_W / 2
                sheet.rect(fx0, gl - FOUND + PCC, FOOT_W, FOOT_D, "S-FNDN")
                sheet.rect(fx0 - 75, gl - FOUND, FOOT_W + 150, PCC, "S-FNDN")
                _hatch_region(sheet, Rect(fx0, gl - FOUND + PCC, fx0 + FOOT_W, gl - FOUND + PCC + FOOT_D), [], patt, "S-FNDN-PATT")
                sheet.rect(a, -slab - PB, c - a, PB, "S-BEAM")  # plinth beam
                sheet.line(a, -slab, c, -slab, "S-BEAM")         # DPC at the top of the plinth beam
            terrace_edge = any(math.isclose(c, oa) and math.isclose(a, lo) or math.isclose(a, oc) and math.isclose(c, hi)
                               for oa, oc in open_spans)
            if terrace_edge:  # a parapet around the open terrace, no beam or slab over it
                sheet.rect(a, z, c - a, PARAPET, "A-WALL")
                sheet.rect(a - 50, z + PARAPET, c - a + 100, COPING, "A-WALL")
                _hatch_region(sheet, Rect(a, z, c, z + PARAPET), [], patt, "A-WALL-PATT")
                continue
            sheet.rect(a, z, c - a, H - slab, "A-WALL")
            for op in cuts:
                r = op.rect
                ca, cc = (r.y0, r.y1) if axis == "x" else (r.x0, r.x1)
                if math.isclose(ca, a) and math.isclose(cc, c):
                    holes.append(Rect(a, z + op.sill, c, z + op.head + LINTEL))
                    sheet.rect(a, z + op.sill, c - a, op.height, "A-OPEN")
                    sheet.rect(a, z + op.head, c - a, LINTEL, "S-BEAM")  # RCC lintel
                    if op.kind == "window":
                        for f in (0.35, 0.65):
                            sheet.line(a + (c - a) * f, z + op.sill, a + (c - a) * f, z + op.head, "A-GLAZ")
                        sheet.rect(a - 25, z + op.sill - 40, c - a + 50, 40, "A-WALL")  # stone sill
                        sheet.text(c + 1 * s, z + op.sill + 1 * s, op.name, 1.8, "A-ANNO")
                        if outer:  # chajja over the window on the outside face
                            x0, x1 = (a - CHAJJA, a) if math.isclose(a, lo) else (c, c + CHAJJA)
                            sheet.polyline([(x0, z + op.head + LINTEL), (x1, z + op.head + LINTEL), (x1, z + op.head + LINTEL - 75),
                                            (x0, z + op.head + LINTEL - 50)], "S-BEAM", closed=True)
                    else:
                        sheet.text(c + 1 * s, z + 1 * s, op.name, 1.8, "A-ANNO")
                    heights |= {z + op.sill, z + op.head}
            _hatch_region(sheet, Rect(a, z, c, z + H - slab - beam_d), holes, patt, "A-WALL-PATT")
            sheet.rect(a, z + H - slab - beam_d, c - a, beam_d, "S-BEAM")  # beam under the slab, over the wall
            if top_floor and outer:  # parapet and coping on the roof only
                sheet.rect(a, z + H, c - a, PARAPET, "A-WALL")
                sheet.rect(a - 50, z + H + PARAPET, c - a + 100, COPING, "A-WALL")
                _hatch_region(sheet, Rect(a, z + H, c, z + H + PARAPET), [], patt, "A-WALL-PATT")
        # the floor slab under this floor and the slab over it, with the finish build-up on top of each floor
        # the roof / floor slab over this floor, broken over open terraces
        cover, x_ = [], lo
        for oa, oc in sorted(open_spans):
            if oa > x_:
                cover.append(Rect(x_, z + H - slab, oa, z + H))
            x_ = oc
        if hi - x_ > 2 * b0.exterior_wall:  # not a stub over the terrace's own parapet
            cover.append(Rect(x_, z + H - slab, hi, z + H))
        for slab_rect in ((Rect(lo, -slab, hi, 0),) if li == 0 else ()) + tuple(cover):
            sheet.rect(slab_rect.x0, slab_rect.y0, slab_rect.w, slab_rect.h, "A-WALL")
            _hatch_region(sheet, slab_rect, [], patt, "A-WALL-PATT")
        seen = _section_beyond(sheet, bl, axis, at, z)  # (u0, u1, top) of what stands beyond the cut
        for (_, a), (c, _) in zip(walls, walls[1:]):  # the spaces between consecutive walls
            mid = (a + c) / 2
            px, py = (at, mid) if axis == "x" else (mid, at)
            room = next((r for r in bl.rooms if r.rect.x0 <= px <= r.rect.x1 and r.rect.y0 <= py <= r.rect.y1), None)
            if room is None or room.occupancy != "lift":  # a lift shaft has no floor finish or ceiling
                sheet.line(a, z - SCREED - TILE, c, z - SCREED - TILE, "A-FLOR")  # top of the structural slab
                sheet.line(a, z - TILE, c, z - TILE, "A-FLOR")                     # screed / tile joint
                if (a, c) not in open_spans:
                    fc_room = room is not None and room.occupancy in ("bathroom", "toilet", "kitchen")
                    if fc_room:  # a false ceiling board on GI hangers from the slab (services above)
                        fc_ = min(bl.ceiling, standards_data()["interiors"]["finishes"]["wet_false_ceiling_mm"])
                        sheet.rect(a, z + fc_, c - a, 12, "A-CEIL")
                        for hx in (a + (c - a) / 3, a + 2 * (c - a) / 3):
                            sheet.line(hx, z + fc_ + 12, hx, z + H - slab, "A-CEIL")
                        fc_spot = fc_spot or ((a + c) / 2, z + fc_ + 6)
                    else:
                        sheet.dashed(a, z + bl.ceiling, c, z + bl.ceiling, "A-CEIL", 3, 1.5)
            if room and room.occupancy == "stair":
                stair = (a, c, li)
            elif not room or room.occupancy != "lift":
                for x in (a, c - 12):  # skirting both sides
                    sheet.rect(x, z, 12, SKIRT, "A-FLOR")
            nm_ = room.name.upper() if room else ""
            if nm_ and len(nm_) * 0.95 * MIN_TEXT_MM * s > c - a - 200:  # one line only: the drafting short form
                nm_ = " ".join(ROOM_ABBREV.get(w, w) for w in nm_.split(" "))
            # the name under the ceiling, above the windows and units seen beyond; its note under it only where clear
            top_ = max([t for u0, u1, t in seen if u0 < c and u1 > a] + [0.0])
            ceil_ = (min(bl.ceiling, standards_data()["interiors"]["finishes"]["wet_false_ceiling_mm"])
                     if room and room.occupancy in ("bathroom", "toilet", "kitchen") else bl.ceiling)  # under a false ceiling
            zn = min(max(ceil_ - 3.5 * s, top_ + 0.6 * s), ceil_ - 2.6 * s)  # never into the ceiling
            flight_ = room is not None and room.occupancy == "stair" and len(bs) > 1 and not top_floor  # its name would sit
            # on the flight: the top floor names the stair, the riser note on each floor says what it is
            if room and not flight_ and c - a > 900 and len(nm_) * 0.95 * MIN_TEXT_MM * s <= c - a - 200:
                sheet.fit_text(mid, z + zn, nm_, 2.2, c - a - 200, "A-ROOM-TAG", "center")
                note = {"terrace": "OPEN TO SKY", "lift": "SHAFT (NO FLOOR)", "stair": ""}.get(room.occupancy, f"CLR HT {length(ceil_)}")
                if note and zn - 3 * s >= top_ + 0.4 * s:
                    sheet.fit_text(mid, z + zn - 3 * s, note, 1.8, c - a - 200, "A-ANNO", "center")
        # a figure for scale on every floor, in the widest space the cut crosses (clear of its name in the middle)
        spans_ = [(c - a, a) for (_, a), (c, _) in zip(walls, walls[1:]) if c - a > 2400 and not (stair and stair[0] == a)]
        if spans_ and bl.ceiling > 2000:
            w_, a_ = max(spans_)
            free_ = [a_ + w_ * k / 20 for k in range(2, 19)
                     if not any(u0 - 400 < a_ + w_ * k / 20 < u1 + 400 for u0, u1, _ in seen)]  # clear of what is beyond
            px_ = min(free_, key=lambda u_: abs(u_ - (a_ + 0.2 * w_))) if free_ else a_ + 0.2 * w_
            _as_block(sheet, "PERSON", px_, z, lambda px_=px_, z=z: symbols.person(sheet, px_, z))
        if stair and stair[2] == li and len(bs) > 1 and not top_floor:  # a dog-leg cut along its length
            a, c, _ = stair
            ss = design(H)
            n = ss.risers // 2
            land = ss.landing if c - a > ss.run + ss.landing else (c - a) * 0.3
            x0 = c - land - n * ss.tread if c - a > ss.run + ss.landing else a
            pts = [(x0, z)]
            for k in range(n):
                xk = x0 + k * ss.tread
                pts += [(xk, z + (k + 1) * ss.riser), (xk + ss.tread, z + (k + 1) * ss.riser)]
            sheet.polyline(pts, "A-ANNO", closed=False)                              # flight 1 (cut)
            sheet.line(x0 + 150, z - 150, x0 + n * ss.tread + 150, z + n * ss.riser - 150, "A-ANNO")  # waist slab soffit
            sheet.rect(c - land, z + H / 2 - slab, land, slab, "S-BEAM")            # mid landing
            sheet.dashed(c - land, z + H / 2, x0, z + H, "A-ANNO", 3, 1.5)          # flight 2 beyond
            sheet.line(x0, z + 900, x0 + n * ss.tread, z + n * ss.riser + 900, "A-ANNO")  # handrail 900
            sheet.fit_text((a + c) / 2, z + min(H / 2 + 3 * s, bl.ceiling - 7.5 * s), f"{ss.risers} R @ {ss.riser:.0f}, T {ss.tread:.0f}", 1.8, c - a, "A-ANNO", "center")
    zt = bs[-1].elevation - b0.elevation
    tops = zt + H + PARAPET + COPING
    if stair and len(bs) > 1:  # stair headroom over the core
        a, c, _ = stair
        for x in (a - 230, c):
            sheet.rect(x, zt + H, 230, MUMTY, "A-WALL")
            _hatch_region(sheet, Rect(x, zt + H, x + 230, zt + H + MUMTY), [], patt, "A-WALL-PATT")
        sheet.rect(a - 230, zt + H + MUMTY, c - a + 460, slab, "A-WALL")
        sheet.fit_text((a + c) / 2, zt + H + MUMTY / 2, "MUMTY", 2.0, c - a, "A-ROOM-TAG", "center")
        tops = max(tops, zt + H + MUMTY + slab)
        heights.add(zt + H + MUMTY + slab)
    heights.add(zt + H + PARAPET + COPING)
    levels += [(zt + H + PARAPET + COPING, "PARAPET")]
    _levels(sheet, hi + 6 * s, levels)
    edges = [lo] + [v for w in walls0 for v in w] + [hi]
    centres = s >= 150  # at small scale the wall thicknesses crowd the chain: overall faces, then walls to centres
    if centres:
        edges = [lo] + [(a + c) / 2 for a, c in walls0 if a > lo + 1 and c < hi - 1] + [hi]
    _dim_chain(sheet, "x", edges, gl - 14 * s, gl)
    _dim_chain(sheet, "y", sorted(heights), lo - 12 * s, lo)
    # material callouts on the left, clear of the height chain
    wall0 = walls0[0]
    tx = lo - 26 * s
    calls = [((wall0[0] + wall0[1]) / 2, gl - FOUND + PCC + FOOT_D / 2, "RCC FOOTING ON 100 PCC 1:4:8"),
             ((wall0[0] + wall0[1]) / 2, -slab - PB / 2, "RCC PLINTH BEAM 230 x 300, DPC 40 OVER"),
             (wall0[1] + 600, (gl - slab - PCC) / 2, "COMPACTED SAND FILL, 100 PCC"),
             (wall0[1] + 1200, -TILE / 2, "10 TILE ON 40 MORTAR BED OVER 150 SLAB"),
             ((wall0[0] + wall0[1]) / 2, H / 2, "230 BRICK WALL, 12 / 20 PLASTER"),
             (wall0[1] + 900, H - slab / 2, "150 RCC SLAB, 450 BEAMS"),
             ((wall0[0] + wall0[1]) / 2, zt + H + PARAPET / 2, "1000 PARAPET, 75 RCC COPING")]
    if fc_spot:
        calls.append((fc_spot[0], fc_spot[1], "FALSE CEILING ON GI HANGERS (WET AREAS)"))
    ty = _spread([y for _, y, _ in calls], 5 * s)
    for (x, y, text), yy in zip(calls, ty):
        _leader(sheet, x, y, tx, yy, text)
    where = "NORTH-SOUTH AT X" if axis == "x" else "EAST-WEST AT Y"
    sheet.text(lo, tops + 8 * s, f"CUT {where} = {length(at)}, LOOKING {'WEST' if axis == 'x' else 'NORTH'}", 2.2, "A-ANNO")
    _notes(sheet, lo, min(gl - FOUND - 10 * s, gl - 20 * s), [
        *(["WIDTHS: OUTER FACES TO INNER WALL CENTRES."] if centres else []),
        f"PLINTH {PLINTH} ABOVE GROUND; FOOTING {FOOT_W} WIDE x {FOOT_D} RCC ON {PCC} PCC, {FOUND} BELOW GL (INDICATIVE).",
        f"RCC LINTEL {LINTEL} OVER OPENINGS; CHAJJA {CHAJJA} OVER OUTER WINDOWS; BEAMS {beam_d} DEEP UNDER THE SLAB.",
        f"FLOORS: {TILE} TILE ON {SCREED} CEMENT MORTAR BED; SKIRTING {SKIRT} HIGH. PARAPET {PARAPET} WITH {COPING} COPING.",
        "FOUNDATION AND MEMBER SIZES BY THE STRUCTURAL ENGINEER. NOT A CODE-COMPLIANCE CHECK.",
    ])
    from archcad import feature_walls as fw_
    fw_._legend(sheet, hi + 6 * s, gl - 12 * s, [("cross", "RCC (CUT)"), ("diag", "BRICKWORK (CUT)"), ("dots", "PCC / SAND FILL"),
                                                 ("grid", "FLOOR TILE"), ("band", "GYPSUM FALSE CEILING")])
    return sheet


FACADES = {"N": "NORTH", "S": "SOUTH", "E": "EAST", "W": "WEST"}


def _facade_u(b: Building, facade: str, o: Opening) -> tuple[float, float]:
    """Opening span along a facade as seen from outside (left to right)."""
    a, c = o.along()
    if facade == "S":
        return a, c
    if facade == "N":
        return b.footprint.x1 - c, b.footprint.x1 - a
    if facade == "E":
        return a, c
    return b.footprint.y1 - c, b.footprint.y1 - a


def _facade_span(b: Building, facade: str, r: Rect) -> tuple[float, float]:
    """A plan rectangle's extent along a facade as seen from outside (left to right)."""
    if facade == "S":
        return r.x0, r.x1
    if facade == "N":
        return b.footprint.x1 - r.x1, b.footprint.x1 - r.x0
    if facade == "E":
        return r.y0, r.y1
    return b.footprint.y1 - r.y1, b.footprint.y1 - r.y0


def _elevation(b: Building | list[Building], facade: str) -> Sheet:
    """A working elevation of every floor: ground, stone-clad plinth, wall, a slab band at each floor, parapet and
    coping on the roof, the stair headroom (mumty) behind; each opening with frame, glazing bars or door panels, sill,
    lintel and chajja; on the entrance facade a cladding feature over the entrance bay; level stack per floor, height
    and width chains, material callouts and the finishes. Construction sizes are planning allowances."""
    bs = _stack(b)
    b0 = bs[0]
    sheet = Sheet(f"elevation-{facade.lower()}", f"{FACADES[facade]} ELEVATION", 50)
    s = sheet.scale
    L = b0.footprint.w if facade in ("N", "S") else b0.footprint.h
    H, slab = b0.storey_height, b0.slab
    PLINTH, PARAPET, COPING, LINTEL, CHAJJA_T, MUMTY = 450, 1000, 75, 150, 100, 2400
    gl = -PLINTH
    zt = bs[-1].elevation - b0.elevation
    top = zt + H + PARAPET
    # open terraces of the top floor on this facade: the wall stops at the terrace parapet there
    fp, ext = bs[-1].footprint, bs[-1].exterior_wall
    on_face = {"S": lambda r: r.y0 <= fp.y0 + ext + 60, "N": lambda r: r.y1 >= fp.y1 - ext - 60,
               "W": lambda r: r.x0 <= fp.x0 + ext + 60, "E": lambda r: r.x1 >= fp.x1 - ext - 60}[facade]
    dips = []
    for r in bs[-1].rooms if len(bs) > 1 else []:
        if r.occupancy == "terrace" and on_face(r.rect):
            u0, u1 = _facade_span(bs[-1], facade, r.rect)
            dips.append((0.0 if u0 <= ext + 60 else u0 - ext / 2, L if u1 >= L - ext - 60 else u1 + ext / 2))
    dips.sort()
    low = zt + PARAPET
    prof, u = [(0.0, gl), (L, gl)], L
    segs, start = [], 0.0
    for d0, d1 in dips:
        if d0 > start:
            segs.append((start, d0, top))
        segs.append((d0, d1, low))
        start = d1
    if start < L:
        segs.append((start, L, top))
    for (u0, u1, h) in reversed(segs):
        prof += [(u1, h), (u0, h)]
    sheet.polyline(prof, "A-ELEV")                                               # wall outline, ground to parapet
    for u0, u1, h in segs:
        sheet.rect(u0 - (50 if u0 == 0 else 0), h, u1 - u0 + (50 if u0 == 0 else 0) + (50 if u1 == L else 0), COPING, "A-ELEV")  # coping
    sheet.line(0, 0, L, 0, "A-ELEV")                                             # top of the plinth (floor level)
    _hatch_region(sheet, Rect(0, gl, L, 0), [], 4.0 * s / 2.5, "A-ELEV-PATT")    # stone cladding on the plinth
    sheet.line(-20 * s, gl, L + 20 * s, gl, "A-GRND")
    for i in range(int((L + 40 * s) // (4 * s))):
        x = -20 * s + i * 4 * s
        sheet.line(x, gl, x - 2 * s, gl - 2 * s, "A-GRND")
    heights = {gl, 0.0, top + COPING}
    levels: list[tuple[float, str]] = [(gl, "GL")]
    entrance = None
    for li, bl in enumerate(bs):
        z = bl.elevation - b0.elevation
        name = "" if len(bs) == 1 else (["GROUND", "FIRST", "SECOND", "THIRD"] + ["UPPER"] * 9)[li]
        for u0, u1, h in (segs if li == len(bs) - 1 else [(0.0, L, top)]):
            if h == top:  # no roof band over an open terrace
                sheet.line(u0, z + H - slab, u1, z + H - slab, "A-ELEV")
                sheet.line(u0, z + H, u1, z + H, "A-ELEV")                       # slab band
        levels += [(z, f"FFL {name}".strip())] + ([(z + H, "TOS")] if li == len(bs) - 1 else [])
        heights |= {z, z + H - slab, z + H}
        if "stilt" in bl.storey_name.lower():  # open stilt parking: the columns on this face, open between them
            f_ = bl.footprint
            edge = {"S": lambda c: c.y0 <= f_.y0 + 600, "N": lambda c: c.y1 >= f_.y1 - 600,
                    "W": lambda c: c.x0 <= f_.x0 + 600, "E": lambda c: c.x1 >= f_.x1 - 600}[facade]
            beam = z + H - slab - 450
            for _, c in frame(bl).columns:
                if edge(c):
                    c0, c1 = _facade_span(bl, facade, c)
                    sheet.rect(c0, z, c1 - c0, beam - z, "A-ELEV")
            sheet.line(0, beam, L, beam, "A-ELEV")  # the beam soffit over the open floor
            sheet.text(L / 2, z + 0.35 * (beam - z), "OPEN STILT PARKING", 2.0, "A-ANNO", "center")
            continue
        for o in sorted(bl.exterior_openings(facade), key=lambda op: _facade_u(bl, facade, op)):
            u0, u1 = _facade_u(bl, facade, o)
            z0, z1 = z + o.sill, z + o.head
            heights |= {z0, z1}
            sheet.rect(u0, z0, u1 - u0, z1 - z0, "A-ELEV")                         # opening
            sheet.rect(u0 + 50, z0 + 50, u1 - u0 - 100, z1 - z0 - 100, "A-ELEV-GLAZ")  # frame
            if o.kind == "window":
                n = max(1, round((u1 - u0) / 600))                                   # shutters about 600 wide
                for k in range(1, n):
                    x = u0 + 50 + (u1 - u0 - 100) * k / n
                    sheet.line(x, z0 + 50, x, z1 - 50, "A-ELEV-GLAZ")
                sheet.rect(u0 - 50, z0 - 40, u1 - u0 + 100, 40, "A-ELEV")             # sill
                sheet.dashed(u0 + 50, z0 + 50, (u0 + u1) / 2, z1 - 50, "A-ELEV-GLAZ", 2, 1)
            else:  # door: two panels and a handle; steps from the ground up to the floor (plinth 450: 3 risers of 150)
                if li == 0 and o.sill <= 1:
                    entrance = entrance or (u0, u1)
                    for i in range(3):
                        sw = (u1 - u0) + 600 + i * 600
                        sheet.rect((u0 + u1) / 2 - sw / 2, -150 * (i + 1), sw, 150, "A-ELEV")
                mid = (z0 + z1) / 2
                sheet.rect(u0 + 150, z0 + 200, u1 - u0 - 300, mid - z0 - 300, "A-ELEV-GLAZ")
                sheet.rect(u0 + 150, mid + 100, u1 - u0 - 300, z1 - mid - 300, "A-ELEV-GLAZ")
                sheet.circle(u1 - 200, mid, 40, "A-ELEV-GLAZ")
            sheet.rect(u0 - 100, z1, u1 - u0 + 200, LINTEL, "A-ELEV")                # lintel
            sheet.rect(u0 - 300, z1 + LINTEL, u1 - u0 + 600, CHAJJA_T, "A-ELEV")      # chajja (600 projection)
            sheet.text((u0 + u1) / 2, z0 - 4 * s, o.name, 2.0, "A-ANNO", "center")
    bays: list[Rect] = []  # open sit-out bays: kept clear of the entrance louvres
    for li, bl in enumerate(bs):
        z = bl.elevation - b0.elevation
        if li == len(bs) - 1 and len(bs) > 1:
            continue  # the top floor's terraces are open to the sky (the outline steps down there)
        f_ = bl.footprint
        face_ok = {"S": lambda r: r.y0 <= f_.y0 + bl.exterior_wall + 60, "N": lambda r: r.y1 >= f_.y1 - bl.exterior_wall - 60,
                   "W": lambda r: r.x0 <= f_.x0 + bl.exterior_wall + 60, "E": lambda r: r.x1 >= f_.x1 - bl.exterior_wall - 60}[facade]
        for r in bl.rooms:
            if r.occupancy != "terrace" or not face_ok(r.rect):
                continue
            u0, u1 = _facade_span(bl, facade, r.rect)
            soffit = z + H - slab - 450
            bays.append(Rect(u0 - 230, z, u1 + 230, z + H))
            sheet.rect(u0, z, u1 - u0, soffit - z, "A-ELEV")                       # the open bay under the beam
            for cx_ in (u0 - 230, u1):
                if -1 <= cx_ <= L - 229:
                    sheet.rect(cx_, z, 230, soffit - z, "A-ELEV")                  # RCC column at the bay's end
            sheet.fit_text((u0 + u1) / 2, z + 1200, r.name.upper() + " (OPEN)", 2.0, u1 - u0 - 200, "A-ROOM-TAG", "center")
            sheet.line(u0, z + 900, u1, z + 900, "A-ELEV-GLAZ")                     # MS railing 900
            for k in range(int((u1 - u0) // 150) + 1):
                sheet.line(u0 + k * 150, z, u0 + k * 150, z + 900, "A-ELEV-GLAZ")
    # entrance facade: vertical HPL louvres over the entrance bay, from the plinth to the parapet, clear of openings
    if entrance:
        e0, e1 = max(0.0, entrance[0] - 600), min(L, entrance[1] + 600)
        voids = list(bays)
        for bl in bs:
            z = bl.elevation - b0.elevation
            for o in bl.exterior_openings(facade):
                u0, u1 = _facade_u(bl, facade, o)
                voids.append(Rect(u0 - 300, z + o.sill - 60, u1 + 300, z + o.head + LINTEL + CHAJJA_T))
        x = e0 + 75
        while x < e1:
            z = 0.0
            for v in sorted((v for v in voids if v.x0 < x < v.x1), key=lambda v: v.y0):
                if v.y0 > z:
                    sheet.line(x, z, x, v.y0, "A-ELEV-PATT")
                z = max(z, v.y1)
            if z < top:
                sheet.line(x, z, x, top, "A-ELEV-PATT")
            x += 150
        if (e0 + e1) / 2 < L / 2:  # to the nearer side, never across the facade
            _leader(sheet, e0, top - 600, -26 * s, top + 9 * s, "HPL LOUVRES OVER THE ENTRANCE BAY")
        else:
            _leader(sheet, e1, top - 600, L + 4 * s, top + 9 * s, "HPL LOUVRES OVER THE ENTRANCE BAY")  # above PARAPET
    # stair headroom (mumty) above the roof, where the stair sits on this facade's run
    stair = next((r for r in bs[-1].rooms if r.occupancy == "stair"), None) if len(bs) > 1 else None
    if stair:
        m0, m1 = _facade_span(bs[-1], facade, stair.rect)
        m0, m1 = max(0.0, m0 - 230), min(L, m1 + 230)
        mt = zt + H + MUMTY
        sheet.rect(m0, zt + H + PARAPET + COPING, m1 - m0, mt - (zt + H + PARAPET + COPING), "A-ELEV")
        sheet.rect(m0 - 150, mt, m1 - m0 + 300, slab, "A-ELEV")
        heights.add(mt + slab)
        levels.append((mt + slab, "MUMTY"))
    levels.append((top + COPING, "PARAPET"))
    _entourage(sheet, b0, facade, L, gl, top, entrance)
    _levels(sheet, L + 6 * s, levels)
    _dim_chain(sheet, "y", sorted(heights), -12 * s, 0)
    pts = [0, L] + [v for o in b0.exterior_openings(facade) for v in _facade_u(b0, facade, o)]
    _dim_chain(sheet, "x", pts, gl - 12 * s, gl)
    _leader(sheet, L * 0.15, gl / 2, -26 * s, gl - 2 * s, "STONE CLADDING TO PLINTH")
    _leader(sheet, L * 0.1, H * 0.5, -26 * s, H * 0.5, "TEXTURE PAINT, ACRYLIC EMULSION")
    _leader(sheet, L * 0.1, zt + H - slab / 2, -26 * s, zt + H + 2 * s, "SLAB BAND, GROOVED PLASTER")
    _notes(sheet, 0, gl - 24 * s, [
        "WALLS: CEMENT PLASTER 20 THK, EXTERIOR ACRYLIC EMULSION. PLINTH: STONE CLADDING (HATCHED).",
        f"PARAPET {PARAPET} WITH PRECAST COPING; CHAJJA 600 x {CHAJJA_T} OVER EVERY OPENING; RCC LINTEL {LINTEL}.",
        "WINDOWS: uPVC SLIDING OR CASEMENT, 5 MM GLASS, MS GRILL; DASHED LINES POINT TO THE HINGE SIDE.",
    ])
    return sheet


def _entourage(sheet: Sheet, b0: Building, facade: str, L: float, gl: float, top: float,
               entrance: tuple[float, float] | None) -> None:
    """Scale and setting for an elevation, drawn the way an office's entourage blocks are: a figure beside the
    entrance, a tree in front of the far end of the facade, shrubs along the plinth clear of the ground-floor openings,
    and a car in a stilt floor. Kept inside the facade's length, so the dimension chains and level marks stay clear."""
    low = [(_facade_u(b0, facade, o), o) for o in b0.exterior_openings(facade)]
    busy = [(u0 - 300, u1 + 300) for (u0, u1), o in low if o.sill < 1200] + ([(entrance[0] - 900, entrance[1] + 900)] if entrance else [])
    free = lambda a, c: all(c <= b_ or a >= d_ for b_, d_ in busy)  # noqa: E731
    if entrance:  # a figure beside the entrance steps, on the ground, in front of plain wall where there is some
        clear_ = lambda x_: all(x_ + 300 <= a_ or x_ - 300 >= c_ for (a_, c_), _ in low)  # noqa: E731
        opts = [x_ for x_ in (entrance[1] + 1300, entrance[0] - 1300, entrance[1] + 2200, entrance[0] - 2200) if 300 < x_ < L - 300]
        x = next((x_ for x_ in opts if clear_(x_)), opts[0] if opts else L * 0.3)
        _as_block(sheet, "PERSON", x, gl, lambda: symbols.person(sheet, x, gl))
        busy.append((x - 600, x + 600))  # no shrub over the figure
    elif L > 3000:
        _as_block(sheet, "PERSON", L * 0.3, gl, lambda: symbols.person(sheet, L * 0.3, gl))
    tw = min(3000.0, max(2000.0, L * 0.14))
    th = min(7500.0, max(3800.0, (top - gl) * 0.8))
    mid = sum(entrance) / 2 if entrance else L * 0.3  # the tree at the end away from the entrance, never over a window
    spans = [(u0 - 200, u1 + 200) for (u0, u1), _ in low]
    ends = [L - tw / 2 - 300, tw / 2 + 300] if mid < L / 2 else [tw / 2 + 300, L - tw / 2 - 300]
    tx = next((t for t in ends if all(t + tw / 2 <= a_ or t - tw / 2 >= c_ for a_, c_ in spans)
               and not (entrance and t - tw / 2 < entrance[1] + 1600 and t + tw / 2 > entrance[0] - 1600)), None)
    if tx is not None and L >= 3 * tw:
        _as_block(sheet, "TREE", tx, gl, lambda: symbols.tree(sheet, tx, gl, th, tw))
    u = 900.0
    busy.append((tx - tw / 2, tx + tw / 2) if tx is not None and L >= 3 * tw else (0.0, 0.0))
    while u + 1500 < L - 300:  # shrubs along the plinth where nothing low stands
        if free(u, u + 1500):
            _as_block(sheet, "SHRUB", u + 750, gl, lambda u=u: symbols.shrub(sheet, u + 750, gl, 1500, 800))
            u += 3600
        else:
            u += 600
    if "stilt" in b0.storey_name.lower() and L > 9000:  # a car parked in the stilt floor
        cx = L * 0.5 if not entrance or abs(L * 0.5 - sum(entrance) / 2) > 3500 else L * 0.25
        _as_block(sheet, "CAR-SIDE", cx, 0, lambda: symbols.car_side(sheet, cx, 0))


# -- isometric ---------------------------------------------------------------

def _iso(x: float, y: float, z: float) -> tuple[float, float]:
    """Isometric seen from the south-west; nearer points sit lower on the sheet."""
    c30 = math.cos(math.radians(30))
    return (x - y) * c30, (x + y) * 0.5 + z


def _iso_blocks(b: Building) -> list[tuple[list[tuple[float, float]], float, float, str]]:
    """The furniture and fittings of a floor as 3D blocks (convex plan outline, z0, z1, layer), modelled part by part
    with their real shapes: a bed's base, rounded mattress, headboard, soft pillows and turned-down duvet; a sofa's
    plinth, rounded arms and seat and back cushions; tables on round legs; chairs with seat, back and legs; an
    elongated WC bowl on its pedestal with the cistern behind; an oval basin on a round pedestal with its tap; a hob
    with round burners; a sink with its rounded bowl rim and tap; shuttered units and wardrobes with their handles. The
    pieces come from the furniture plan itself, so the two always agree."""
    out: list[tuple[list[tuple[float, float]], float, float, str]] = []

    def add(outline: list[tuple[float, float]], z0: float, z1: float, layer: str) -> None:
        if z1 - z0 > 5 and len(outline) >= 3:
            out.append((outline, z0, z1, layer))

    def box(x0, y0, x1, y1, z0, z1, layer="A-FURN"):
        if x1 - x0 > 5 and y1 - y0 > 5:
            add([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, layer)

    def rbox(x0, y0, x1, y1, z0, z1, r, layer="A-FURN"):  # a box with its plan corners rounded (radius r)
        r = min(r, (x1 - x0) / 2 - 1, (y1 - y0) / 2 - 1)
        if r < 10:
            box(x0, y0, x1, y1, z0, z1, layer)
            return
        pts = []
        for cx, cy, a in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            pts += [(cx + r * math.cos(math.radians(a + 30 * i)), cy + r * math.sin(math.radians(a + 30 * i))) for i in range(4)]
        add(pts, z0, z1, layer)

    def ell(cx, cy, rx, ry, z0, z1, layer="A-FIXT", n=16):  # an elliptic (or round) solid
        add([(cx + rx * math.cos(math.tau * i / n), cy + ry * math.sin(math.tau * i / n)) for i in range(n)], z0, z1, layer)

    def toward(q: Rect, back: str, depth: float) -> Rect:  # the strip of depth `depth` along the back side
        return {"N": Rect(q.x0, q.y1 - depth, q.x1, q.y1), "S": Rect(q.x0, q.y0, q.x1, q.y0 + depth),
                "E": Rect(q.x1 - depth, q.y0, q.x1, q.y1), "W": Rect(q.x0, q.y0, q.x0 + depth, q.y1)}[back if back in "NSEW" else "N"]

    def ends(q: Rect, back: str, w: float) -> list[Rect]:  # the two strips of width w at the ends (arms)
        if back in ("N", "S"):
            return [Rect(q.x0, q.y0, q.x0 + w, q.y1), Rect(q.x1 - w, q.y0, q.x1, q.y1)]
        return [Rect(q.x0, q.y0, q.x1, q.y0 + w), Rect(q.x0, q.y1 - w, q.x1, q.y1)]

    def handles(q: Rect, back: str, z: float, n: int, layer: str) -> None:  # bar handles proud of the front, one per shutter
        front = OPPOSITE.get(back, "S")
        along_x = front in ("N", "S")
        lo_, hi_ = (q.x0, q.x1) if along_x else (q.y0, q.y1)
        for i in range(n):
            u = lo_ + (hi_ - lo_) * (i + 0.5) / n + (hi_ - lo_) / n * 0.32 * (1 if i % 2 else -1)
            if front == "S":
                box(u - 12, q.y0 - 25, u + 12, q.y0, z - 120, z + 120, layer)
            elif front == "N":
                box(u - 12, q.y1, u + 12, q.y1 + 25, z - 120, z + 120, layer)
            elif front == "W":
                box(q.x0 - 25, u - 12, q.x0, u + 12, z - 120, z + 120, layer)
            else:
                box(q.x1, u - 12, q.x1 + 25, u + 12, z - 120, z + 120, layer)

    def seat(q: Rect, back: str, seat_h: float, back_h: float, arms: bool) -> None:
        if not arms:  # a chair: four round legs, the seat pad, the back
            for lx, ly in ((q.x0 + 50, q.y0 + 50), (q.x1 - 50, q.y0 + 50), (q.x0 + 50, q.y1 - 50), (q.x1 - 50, q.y1 - 50)):
                ell(lx, ly, 18, 18, 0, seat_h - 50, "A-FURN", 8)
            rbox(q.x0 + 10, q.y0 + 10, q.x1 - 10, q.y1 - 10, seat_h - 50, seat_h, 50)
            bk = toward(q, back, 50)
            rbox(bk.x0, bk.y0, bk.x1, bk.y1, seat_h, back_h, 20)
            return
        # an upholstered seat: the plinth, rounded arms, a seat and a back cushion per place between the arms
        aw = min(180.0, max(q.w, q.h) * 0.15)
        rbox(q.x0 + 20, q.y0 + 20, q.x1 - 20, q.y1 - 20, 0, seat_h - 120, 40)
        for a in ends(q, back, aw):
            rbox(a.x0, a.y0, a.x1, a.y1, 60, seat_h + 200, 70)
        bd = min(220.0, min(q.w, q.h) * 0.25)
        inner = Rect(q.x0 + aw, q.y0, q.x1 - aw, q.y1) if back in ("N", "S") else Rect(q.x0, q.y0 + aw, q.x1, q.y1 - aw)
        bk = toward(inner, back, bd)
        lo_, hi_ = (inner.x0, inner.x1) if back in ("N", "S") else (inner.y0, inner.y1)
        for a, c in _steps(lo_, hi_, 700.0):
            if back in ("N", "S"):
                rbox(a + 8, inner.y0 + 10, c - 8, inner.y1 - 10, seat_h - 120, seat_h, 60)
                rbox(a + 8, bk.y0, c - 8, bk.y1, seat_h, back_h, 60)
            else:
                rbox(inner.x0 + 10, a + 8, inner.x1 - 10, c - 8, seat_h - 120, seat_h, 60)
                rbox(bk.x0, a + 8, bk.x1, c - 8, seat_h, back_h, 60)

    def shutters(q: Rect, z0: float, z1: float, layer: str, back: str, hz: float) -> None:
        """A unit as 600 shutters side by side (their joints show), each with its bar handle at height hz."""
        n = 0
        if q.w >= q.h:
            for a, c in _steps(q.x0, q.x1, 600.0):
                box(a, q.y0, c, q.y1, z0, z1, layer)
                n += 1
        else:
            for a, c in _steps(q.y0, q.y1, 600.0):
                box(q.x0, a, q.x1, c, z0, z1, layer)
                n += 1
        handles(q, back, hz, n, layer)

    def table(q: Rect, h: float) -> None:  # a top with softened corners on four round legs
        rbox(q.x0, q.y0, q.x1, q.y1, h - 40, h, 40)
        for lx, ly in ((q.x0 + 70, q.y0 + 70), (q.x1 - 70, q.y0 + 70), (q.x0 + 70, q.y1 - 70), (q.x1 - 70, q.y1 - 70)):
            ell(lx, ly, 28, 28, 0, h - 40, "A-FURN", 10)

    for f in fixtures(b):
        q, k, bk = f.rect, f.kind, f.backs_onto or ("N" if f.rect.w >= f.rect.h else "W")
        if k == "bed":
            rbox(q.x0 + 30, q.y0 + 30, q.x1 - 30, q.y1 - 30, 60, 300, 30)  # the base on its plinth
            rbox(q.x0 + 20, q.y0 + 20, q.x1 - 20, q.y1 - 20, 300, 500, 90)  # the mattress
            hb = toward(q, bk, 80)
            rbox(hb.x0, hb.y0, hb.x1, hb.y1, 0, 1050, 30)
            ft = toward(q, OPPOSITE.get(bk, "S"), (q.h if bk in ("N", "S") else q.w) * 0.62)  # the duvet over the foot
            rbox(ft.x0 + 35, ft.y0 + 35, ft.x1 - 35, ft.y1 - 35, 500, 530, 80)
            pl = toward(Rect(q.x0 + 120, q.y0 + 120, q.x1 - 120, q.y1 - 120), bk, 420)
            if bk in ("N", "S"):
                mid = (pl.x0 + pl.x1) / 2
                for a, c in ((pl.x0, mid - 60), (mid + 60, pl.x1)):
                    rbox(a, pl.y0, c, pl.y1, 500, 640, 120, "A-FURN")
            else:
                mid = (pl.y0 + pl.y1) / 2
                for a, c in ((pl.y0, mid - 60), (mid + 60, pl.y1)):
                    rbox(pl.x0, a, pl.x1, c, 500, 640, 120, "A-FURN")
        elif k in ("base-unit", "counter", "prep"):
            ly = "A-FIXT" if k == "base-unit" else "A-FURN"
            ins = toward(q, bk, (q.h if bk in ("N", "S") else q.w) - 60)  # the plinth set back under the shutters
            box(ins.x0, ins.y0, ins.x1, ins.y1, 0, 100, ly)
            shutters(q, 100, f.z1 - 40, ly, bk, f.z1 - 160)
            box(q.x0, q.y0, q.x1, q.y1, f.z1 - 40, f.z1, ly)  # the worktop
        elif k == "wc":  # the pedestal, the elongated bowl and seat over it, reaching out from the wall
            lx, ly_ = (q.w / 2, q.h / 2)
            off = {"N": (0, -0.12 * q.h), "S": (0, 0.12 * q.h), "E": (-0.12 * q.w, 0), "W": (0.12 * q.w, 0)}.get(bk, (0, 0))
            ell(q.cx + off[0], q.cy + off[1], lx * 0.45, ly_ * 0.45, 0, 330, "A-FIXT", 14)
            ell(q.cx, q.cy, lx * 0.9, ly_ * 0.9, 330, 400, "A-FIXT", 18)
            ell(q.cx, q.cy, lx * 0.85, ly_ * 0.85, 400, 420, "A-FIXT", 18)  # the seat lid
        elif k == "cistern":
            rbox(q.x0, q.y0, q.x1, q.y1, 400, 800, 40, "A-FIXT")
        elif k == "shower":  # the tray and its round drain; the head on its arm at the wall
            rbox(q.x0 + 10, q.y0 + 10, q.x1 - 10, q.y1 - 10, 0, 50, 30, "A-FIXT")
            ell(q.cx, q.cy, 45, 45, 50, 55, "A-FIXT", 10)
        elif k == "basin":  # the oval bowl on its round pedestal, a pillar tap at the back
            ell(q.cx, q.cy, q.w / 2, q.h / 2, f.z1 - 160, f.z1, "A-FIXT", 18)
            ell(q.cx, q.cy, 85, 85, 0, f.z1 - 160, "A-FIXT", 12)
            tp = toward(q, bk, 70)
            ell(tp.cx, tp.cy, 22, 22, f.z1, f.z1 + 180, "A-FIXT", 8)
        elif k == "fridge":  # the main door, the freezer door above it, a handle on each
            rbox(q.x0, q.y0, q.x1, q.y1, 0, f.z1 * 0.68, 30, "A-FIXT")
            rbox(q.x0, q.y0, q.x1, q.y1, f.z1 * 0.68, f.z1, 30, "A-FIXT")
            handles(q, bk, f.z1 * 0.68 - 250, 1, "A-FIXT")
            handles(q, bk, f.z1 * 0.68 + 200, 1, "A-FIXT")
        elif k == "hob":  # the glass top on the worktop, four round burners
            rbox(q.x0 + 20, q.y0 + 20, q.x1 - 20, q.y1 - 20, f.z1, f.z1 + 12, 25, "A-FIXT")
            for i_ in (0.28, 0.72):
                for j_ in (0.28, 0.72):
                    ell(q.x0 + q.w * i_, q.y0 + q.h * j_, 65, 65, f.z1 + 12, f.z1 + 30, "A-FIXT", 14)
        elif k == "sink":  # the bowl's rounded rim on the worktop, the tap at the back
            rbox(q.x0 + 30, q.y0 + 30, q.x1 - 30, q.y1 - 30, f.z1, f.z1 + 10, 70, "A-FIXT")
            tp = toward(q, bk, 60)
            ell(tp.cx, tp.cy, 22, 22, f.z1, f.z1 + 300, "A-FIXT", 8)
        elif k == "sofa":
            seat(q, bk, 420, 850, True)
        elif k == "chair":
            seat(q, bk if f.backs_onto else "N", 450, 900 if f.backs_onto else 450, False)
        elif k in ("table", "desk", "workstation"):
            table(q, 750)
        elif k in ("mirror", "turn", "rail", "car", "bike"):
            continue
        elif k in ("wardrobe", "wall-unit", "tall-unit"):
            ly = "A-FURN" if f.joinery or k == "wardrobe" else "A-FIXT"
            shutters(q, f.z0, f.z1, ly, bk, f.z0 + 120 if k == "wall-unit" else min(f.z1 - 300, 1050))
        elif f.z1 - f.z0 > 20:  # side tables and the rest: their solid, corners softened
            rbox(q.x0, q.y0, q.x1, q.y1, f.z0, f.z1, 30, "A-FURN" if f.joinery or k in ("wardrobe", "side-table") else "A-FIXT")
    for room in b.rooms:  # the loose furniture the furniture plan places (living group, dining set)
        if room.occupancy == "living":
            for lb, q, facing in _living_group(b, room):
                back = OPPOSITE.get(facing, "N")
                if lb in ("SOFA", "CHAIR"):
                    seat(q, back, 420, 850, True)
                elif lb == "TABLE":
                    table(q, 420)
                elif lb == "TV UNIT":  # the low unit with its shutters, the screen above on the wall
                    shutters(q, 80, 500, "A-FURN", back, 380)
                    tv = toward(q, back, 50)
                    if back in ("N", "S"):
                        box(q.cx - 650, tv.y0, q.cx + 650, tv.y1, 750, 1500)
                    else:
                        box(tv.x0, q.cy - 650, tv.x1, q.cy + 650, 750, 1500)
        elif room.occupancy == "dining":
            pieces = _dining_pieces(b, room)
            tab = next((q for k_, q in pieces if k_ == "DINING-TABLE"), None)
            for k_, q in pieces:
                if k_ == "DINING-TABLE":
                    table(q, 750)
                elif k_ == "DINING-CHAIR" and tab is not None:
                    dx, dy = q.cx - tab.cx, q.cy - tab.cy  # the back away from the table
                    back = ("E" if dx > 0 else "W") if abs(dx) * tab.h > abs(dy) * tab.w else ("N" if dy > 0 else "S")
                    seat(q, back, 450, 900, False)
    return out


def _isometric(b: Building) -> Sheet:
    """A cutaway isometric, walls cut at 1.2 m as a plan cuts them, drawn as solids with hidden lines removed: the
    walls as prisms with their cut outline, the doorways as real gaps, the wall under each window to its sill, every
    room's floor, and the furniture and fittings as 3D blocks (bed, sofa, table and chairs, kitchen units, WC...).
    Surfaces nearer the viewer hide what is behind them, as a drafter draws a solid view. Room names on the floor."""
    sheet = Sheet("isometric", "CUTAWAY ISOMETRIC FROM SOUTH-WEST (WALLS CUT AT 1.2 M)", 50)
    f, C, T = b.footprint, 1200.0, 1200.0  # T: faces split into tiles no bigger, for the depth order

    def P(x: float, y: float, z: float) -> tuple[float, float]:
        return _iso(x, y, z)

    def depth(pts3) -> float:  # along the view: smaller is nearer (the viewer stands south-west, above)
        return sum(x + y - z for x, y, z in pts3) / len(pts3)

    faces: list[tuple[float, list[tuple[float, float]], tuple[float, float, float, float, float]]] = []
    # (nearest depth, convex quad on paper, its plane: depth = d0 + a(X - X0) + b(Y - Y0))
    lines: list[tuple[tuple[float, float], tuple[float, float], str, float, float]] = []  # (a, c, layer, depth a, c)

    def edge(a3, c3, layer: str):
        lines.append((P(*a3), P(*c3), layer, depth([a3]), depth([c3])))

    def quad(pts3, layer: str | None, edges=(0, 1, 2, 3)):  # any planar convex face (a quad, or a solid's top)
        q2 = [P(*p) for p in pts3]
        ds = [depth([p]) for p in pts3]
        (X0, Y0), (X1, Y1), (X3, Y3) = q2[0], q2[1], q2[-1]
        det = (X1 - X0) * (Y3 - Y0) - (Y1 - Y0) * (X3 - X0)
        if abs(det) > 1e-6:  # a face seen edge-on hides nothing
            a_ = ((ds[1] - ds[0]) * (Y3 - Y0) - (Y1 - Y0) * (ds[-1] - ds[0])) / det
            b_ = ((X1 - X0) * (ds[-1] - ds[0]) - (ds[1] - ds[0]) * (X3 - X0)) / det
            faces.append((min(ds), q2, (ds[0], a_, b_, X0, Y0)))
        if layer:
            for k in edges:
                edge(pts3[k], pts3[(k + 1) % len(pts3)], layer)

    def solid(outline, z0, z1, layer):
        """A vertical solid on a convex plan outline: its top, the sides that face the viewer, the outline along
        their foot, and the upright edges where the surface turns sharply or passes out of sight (its silhouette)."""
        n = len(outline)
        if sum(outline[i][0] * outline[(i + 1) % n][1] - outline[(i + 1) % n][0] * outline[i][1] for i in range(n)) < 0:
            outline = outline[::-1]
        quad([(x, y, z1) for x, y in outline], layer, range(n))
        facing, dirs = [], []
        for i in range(n):
            (px, py), (qx, qy) = outline[i], outline[(i + 1) % n]
            ex, ey = qx - px, qy - py
            fc = ey - ex < 0  # the outward normal (ey, -ex) points toward the viewer (south-west)
            facing.append(fc)
            dirs.append(math.atan2(ey, ex))
            if fc:
                quad([(px, py, z0), (qx, qy, z0), (qx, qy, z1), (px, py, z1)], layer, [0])
        for i in range(n):
            turn = abs((dirs[i] - dirs[i - 1] + math.pi) % math.tau - math.pi)
            if facing[i] != facing[i - 1] or (facing[i] and turn > math.radians(40)):
                x, y = outline[i]
                edge((x, y, z0), (x, y, z1), layer)

    def prism(x0, y0, x1, y1, z0, z1, layer):
        """A box: the three faces the viewer sees (top, south, west), split along their length."""
        xs_, ys_ = _steps(x0, x1, T), _steps(y0, y1, T)
        for xa0, xa1 in xs_:
            for ya0, ya1 in ys_:
                e = [k for k, on in enumerate((abs(ya0 - y0) < 1, abs(xa1 - x1) < 1, abs(ya1 - y1) < 1, abs(xa0 - x0) < 1)) if on]
                quad([(xa0, ya0, z1), (xa1, ya0, z1), (xa1, ya1, z1), (xa0, ya1, z1)], layer, e)
        for xa0, xa1 in xs_:
            e = [0] + ([1] if abs(xa1 - x1) < 1 else []) + ([3] if abs(xa0 - x0) < 1 else [])
            quad([(xa0, y0, z0), (xa1, y0, z0), (xa1, y0, z1), (xa0, y0, z1)], layer, e)
        for ya0, ya1 in ys_:
            e = [0] + ([1] if abs(ya1 - y1) < 1 else []) + ([3] if abs(ya0 - y0) < 1 else [])
            quad([(x0, ya0, z0), (x0, ya1, z0), (x0, ya1, z1), (x0, ya0, z1)], layer, e)

    # floors
    for room in b.rooms:
        r = room.rect
        for xa0, xa1 in _steps(r.x0, r.x1, T):
            for ya0, ya1 in _steps(r.y0, r.y1, T):
                e = [k for k, on in enumerate((abs(ya0 - r.y0) < 1, abs(xa1 - r.x1) < 1, abs(ya1 - r.y1) < 1, abs(xa0 - r.x0) < 1)) if on]
                quad([(xa0, ya0, 0.0), (xa1, ya0, 0.0), (xa1, ya1, 0.0), (xa0, ya1, 0.0)], "A-FLOR", e)
    # walls: the plan's wall area (footprint less rooms and doorways) on a grid of the plan's own coordinates
    holes = [r.rect for r in b.rooms] + [o.rect for o in b.openings if not (o.kind == "window" and o.sill >= C)]  # a
    # window whose sill stands above the cut is solid wall at the cut
    xs = sorted({f.x0, f.x1} | {v for q in holes for v in (q.x0, q.x1) if f.x0 <= v <= f.x1})
    ys = sorted({f.y0, f.y1} | {v for q in holes for v in (q.y0, q.y1) if f.y0 <= v <= f.y1})
    nx, ny = len(xs) - 1, len(ys) - 1

    def wall(i: int, j: int) -> bool:
        if not (0 <= i < nx and 0 <= j < ny):
            return False
        cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
        return not any(q.x0 < cx < q.x1 and q.y0 < cy < q.y1 for q in holes)
    cells = {(i, j) for i in range(nx) for j in range(ny) if wall(i, j)}
    for j in range(ny):  # runs of wall cells along x, each a prism top; outline faces where the run meets no wall
        i = 0
        while i < nx:
            if (i, j) not in cells:
                i += 1
                continue
            k = i
            while k + 1 < nx and (k + 1, j) in cells:
                k += 1
            x0, x1, y0, y1 = xs[i], xs[k + 1], ys[j], ys[j + 1]
            for xa0, xa1 in _steps(x0, x1, T):
                quad([(xa0, y0, C), (xa1, y0, C), (xa1, y1, C), (xa0, y1, C)], None)
            for ii in range(i, k + 1):  # south faces where the cell below is not wall
                if (ii, j - 1) not in cells:
                    for xa0, xa1 in _steps(xs[ii], xs[ii + 1], T):
                        quad([(xa0, y0, 0.0), (xa1, y0, 0.0), (xa1, y0, C), (xa0, y0, C)], "A-WALL", [0])
            if (i - 1, j) not in cells:  # the west face of the run
                quad([(x0, y0, 0.0), (x0, y1, 0.0), (x0, y1, C), (x0, y0, C)], "A-WALL", [0])
            i = k + 1
    # the cut outline (heaviest line) and the vertical edges at its outer corners
    for (i, j) in cells:
        x0, x1, y0, y1 = xs[i], xs[i + 1], ys[j], ys[j + 1]
        for (a, c), nb in ((((x0, y0), (x1, y0)), (i, j - 1)), (((x1, y0), (x1, y1)), (i + 1, j)),
                           (((x1, y1), (x0, y1)), (i, j + 1)), (((x0, y1), (x0, y0)), (i - 1, j))):
            if nb not in cells:
                edge((a[0], a[1], C), (c[0], c[1], C), "A-WALL")
    for (i, j) in cells:  # a corner where the outline turns: its vertical edge
        for (cx_, cy_), (di, dj) in (((xs[i], ys[j]), (-1, -1)), ((xs[i + 1], ys[j]), (1, -1)), ((xs[i], ys[j + 1]), (-1, 1))):
            side_x, side_y = (i + di, j) in cells, (i, j + dj) in cells
            if not side_x and not side_y:
                edge((cx_, cy_, 0.0), (cx_, cy_, C), "A-WALL")
    for o in b.openings:  # the wall under a window, to its sill, and the window's frame and sashes up to the cut
        q = o.rect
        if o.kind == "window" and 1 <= o.sill < C:
            prism(q.x0, q.y0, q.x1, q.y1, 0.0, min(o.sill, C), "A-WALL")
            along_x = o.side in ("N", "S")
            t0, t1 = ((q.cy - 30, q.cy + 30) if along_x else (q.cx - 30, q.cx + 30))
            a0, a1 = (q.x0, q.x1) if along_x else (q.y0, q.y1)
            for u0, u1 in _steps(a0, a1, max(400.0, (a1 - a0) / 2 + 1)):  # a sash per half, the mullion between
                prism(*((u0, t0, u1, t1) if along_x else (t0, u0, t1, u1)), o.sill, C, "A-GLAZ")
        elif o.kind == "door" and not _sliding(b, o):  # each leaf standing open at 90 degrees, cut with the walls
            inward, leaves = _door_leaves(b, o)
            for (hx, hy), (lx, ly), w_ in leaves:
                sx, sy = (1 if lx > hx else -1), (1 if ly > hy else -1)  # toward the latch: the leaf's thickness
                ex, ey = hx + inward[0] * w_, hy + inward[1] * w_
                if inward[0] == 0:
                    prism(min(hx, hx + sx * 40), min(hy, ey), max(hx, hx + sx * 40), max(hy, ey), 0.0, C, "A-DOOR")
                else:
                    prism(min(hx, ex), min(hy, hy + sy * 40), max(hx, ex), max(hy, hy + sy * 40), 0.0, C, "A-DOOR")
                ua, va = (lx - hx) / w_, (ly - hy) / w_  # unit vector toward the latch
                arc_ = [(hx + w_ * (math.cos(t_) * ua + math.sin(t_) * inward[0]), hy + w_ * (math.cos(t_) * va + math.sin(t_) * inward[1]), 0.0)
                        for t_ in (math.pi / 2 * i_ / 12 for i_ in range(13))]  # the leaf's sweep on the floor
                for p_, q_ in zip(arc_, arc_[1:]):
                    edge(p_, q_, "A-DOOR")
        elif o.kind == "door":  # a sliding door: its leaf along the wall
            prism(*((q.x0, q.cy - 20, q.x1, q.cy + 20) if o.side in ("N", "S") else (q.cx - 20, q.y0, q.cx + 20, q.y1)), 0.0, C, "A-DOOR")
    step_ = 0.6 * sheet.scale  # the cut wall tops poched with close hatching (level lines on the paper)
    for (i, j) in cells:
        x0, x1, y0, y1 = xs[i], xs[i + 1], ys[j], ys[j + 1]
        for k in range(math.ceil((x0 + y0) / step_), math.floor((x1 + y1) / step_) + 1):
            t = k * step_
            xa, xb = max(x0, t - y1), min(x1, t - y0)
            if xb - xa > 1:
                edge((xa, t - xa, C), (xb, t - xb, C), "A-WALL-PATT")
    blocks_ = _iso_blocks(b)
    for outline, z0, z1, layer in blocks_:
        solid(outline, z0, z1, layer)
    # hidden lines: each line is drawn where no surface lies in front of it (depths compared point by point)
    cell_ = 2000.0
    grid: dict[tuple[int, int], list[int]] = {}
    for n, (_, q2, _) in enumerate(faces):
        xs_q, ys_q = [p[0] for p in q2], [p[1] for p in q2]
        for gx in range(int(min(xs_q) // cell_), int(max(xs_q) // cell_) + 1):
            for gy in range(int(min(ys_q) // cell_), int(max(ys_q) // cell_) + 1):
                grid.setdefault((gx, gy), []).append(n)
    boxes_ = [(min(x for x, _ in o), min(y for _, y in o), max(x for x, _ in o), max(y for _, y in o)) for o, *_ in blocks_]

    def floor_seen(X: float, Y: float) -> bool:  # no surface in front of the floor at this point (floor depth = 2Y)
        d = 2 * Y
        for n in grid.get((int(X // cell_), int(Y // cell_)), ()):
            dmin, q2, (d0, pa, pb, X0, Y0) = faces[n]
            if dmin < d - 1 and _inside_convex(X, Y, q2) and d0 + pa * (X - X0) + pb * (Y - Y0) < d - 1:
                return False
        return True
    hosts = sorted((r_ for r_ in b.rooms if r_.occupancy not in ("stair", "lift", "shaft") and min(r_.rect.w, r_.rect.h) >= 2400),
                   key=lambda r_: (r_.occupancy != "living", -r_.area_m2))[:2]
    for room in hosts:  # scale figures, standing flat to the viewer, on clear visible floor in the living and one more room
        r = room.rect
        cands_ = [(r.x0 + 600 + (r.w - 1200) * i / 6, r.y0 + 600 + (r.h - 1200) * j / 6) for i in range(7) for j in range(7)]
        free = [(x, y) for x, y in cands_
                if all(x < x0 - 450 or x > x1 + 450 or y < y0 - 450 or y > y1 + 450 for x0, y0, x1, y1 in boxes_)
                and floor_seen(*_iso(x, y, 0))]
        if not free:
            continue
        x, y = min(free, key=lambda p_: math.hypot(p_[0] - r.cx, p_[1] - r.cy))
        X, Y = _iso(x, y, 0)
        d = x + y  # one depth over the figure's height
        tmp = Sheet("tmp", "", sheet.scale)
        symbols.person(tmp, X, Y, 1700.0)
        for e in tmp.entities:
            if e.kind == "LINE":
                lines.append(((e.values[0], e.values[1]), (e.values[2], e.values[3]), "A-ENTR", d - 1, d - 1))
            elif e.kind == "CIRCLE":
                cx_, cy_, rr_ = e.values
                pts_ = [(cx_ + rr_ * math.cos(math.tau * i / 16), cy_ + rr_ * math.sin(math.tau * i / 16)) for i in range(17)]
                lines.extend((p_, q_, "A-ENTR", d - 1, d - 1) for p_, q_ in zip(pts_, pts_[1:]))
        q2 = [(X - 200, Y), (X + 200, Y), (X + 200, Y + 1700), (X - 200, Y + 1700)]  # what the figure hides behind it
        faces.append((d, q2, (d, 0.0, 0.0, X, Y)))
        for gx in range(int((X - 200) // cell_), int((X + 200) // cell_) + 1):
            for gy in range(int(Y // cell_), int((Y + 1700) // cell_) + 1):
                grid.setdefault((gx, gy), []).append(len(faces) - 1)
    for a, c, layer, da, dc in lines:
        cands: set[int] = set()
        for gx in range(int(min(a[0], c[0]) // cell_), int(max(a[0], c[0]) // cell_) + 1):
            for gy in range(int(min(a[1], c[1]) // cell_), int(max(a[1], c[1]) // cell_) + 1):
                cands.update(grid.get((gx, gy), ()))
        hidden: list[tuple[float, float]] = []
        for n in cands:
            dmin, q2, (d0, pa, pb, X0, Y0) = faces[n]
            if dmin >= max(da, dc):
                continue
            iv = _clip_convex(a, c, q2)
            if iv:
                tm = (iv[0] + iv[1]) / 2
                X, Y = a[0] + (c[0] - a[0]) * tm, a[1] + (c[1] - a[1]) * tm
                if d0 + pa * (X - X0) + pb * (Y - Y0) < da + (dc - da) * tm - 1:  # the face is in front there
                    hidden.append(iv)
        ln_ = math.hypot(c[0] - a[0], c[1] - a[1])
        for t0, t1 in (_visible(hidden, min(60.0 / ln_, 0.3)) if hidden and ln_ else [(0.0, 1.0)]):  # seam specks dropped
            sheet.line(a[0] + (c[0] - a[0]) * t0, a[1] + (c[1] - a[1]) * t0, a[0] + (c[0] - a[0]) * t1, a[1] + (c[1] - a[1]) * t1, layer)
    segs = [e.values for e in sheet.entities if e.kind == "LINE"]

    def hidden_at(X: float, Y: float, d: float) -> bool:  # a surface in front of this floor point
        for n in grid.get((int(X // cell_), int(Y // cell_)), ()):
            dmin, q2, (d0, pa, pb, X0, Y0) = faces[n]
            if dmin < d - 1 and _inside_convex(X, Y, q2) and d0 + pa * (X - X0) + pb * (Y - Y0) < d - 1:
                return True
        return False

    def spot(r: Rect, text: str) -> tuple[float, float] | None:
        """Where on the room's visible floor `text` stands clear (of walls in front, and of most lines), or None."""
        hw, hh = len(text) * 1.1 * 1.8 * sheet.scale / 2 + 0.6 * sheet.scale, 1.8 * sheet.scale

        def hits(x: float, y: float) -> int:  # drawn lines crossing the text's box
            box_ = [(x - hw, y - 0.3 * hh), (x + hw, y - 0.3 * hh), (x + hw, y + 1.3 * hh), (x - hw, y + 1.3 * hh)]
            return sum(1 for x1, y1, x2, y2 in segs if _clip_convex((x1, y1), (x2, y2), box_))

        def shown(X: float, Y: float) -> int:  # how much of the box falls on floor the viewer sees (floor depth = 2Y)
            return sum(not hidden_at(X + dx * hw, Y + dy * hh, 2 * (Y + dy * hh))
                       for dx, dy in ((-1, -0.6), (1, -0.6), (-1, 1.3), (1, 1.3), (0, 0.5), (-0.5, 0.5), (0.5, 0.5)))
        m = min(300.0, min(r.w, r.h) / 4)
        pts = [_iso(r.x0 + m + (r.w - 2 * m) * i / 8, r.y0 + m + (r.h - 2 * m) * j / 8, 0) for i in range(9) for j in range(9)]
        cx, cy = _iso(r.cx, r.cy, 0)
        x, y = min(pts, key=lambda p_: (-shown(*p_), hits(*p_), math.hypot(p_[0] - cx, p_[1] - cy)))
        return (x, y) if shown(x, y) >= 6 and hits(x, y) <= 4 else None
    key: list[str] = []
    for room in sorted(b.rooms, key=lambda r_: -r_.area_m2):  # names on the floor, the big rooms first; where a name
        # finds no clear floor, a number keyed below the drawing (a name half under a wall reads as the wall's)
        if min(room.rect.w, room.rect.h) < 900:
            continue
        nm = _fit_name(sheet, room.name, room.rect.w * 0.9) if min(room.rect.w, room.rect.h) >= 1500 else None
        at_ = spot(room.rect, nm) if nm else None
        if at_ and _text_clear(sheet, *at_, nm, 1.8, "A-ROOM-TAG"):
            continue
        tag = str(len(key) + 1)
        at_ = spot(room.rect, tag)
        if at_ and _text_clear(sheet, *at_, tag, 1.8, "A-ROOM-TAG"):
            key.append(f"{tag} = {room.name.upper()}")
    if key:  # the key under the drawing, a few names to a line
        ys_ = [v for e in sheet.entities if e.kind == "LINE" for v in (e.values[1], e.values[3])]
        xs_ = [v for e in sheet.entities if e.kind == "LINE" for v in (e.values[0], e.values[2])]
        y_ = min(ys_) - 6 * sheet.scale
        for k in range(0, len(key), 6):
            sheet.text(min(xs_), y_, ",  ".join(key[k:k + 6]), 2.0, "A-ANNO")
            y_ -= 4 * sheet.scale
    return sheet


def _crockery_unit(b: Building, room: Room, solids: list[Rect]) -> Rect | None:
    """The dining room's crockery unit: 450 deep, 1200-1800 long, against a wall with no window, clear of door
    approaches (900) and of the table set, with 900 clear in front (LIVING_REFERENCES: dining wall). The longest unit
    on the wall with the most free length wins; None when no wall can take one."""
    r = room.rect
    doors = _door_openings(b, room, 900)
    wins = {s_: [o.along() for o in b.openings if o.kind == "window" and o.room == room.name and o.side == s_] for s_ in "NSEW"}
    best = None
    for side in "NSEW":
        lo, hi = _wall_span(r, side)
        for ln in (1800, 1500, 1200):
            for a in sorted({lo + 100, (lo + hi - ln) / 2, hi - 100 - ln}):
                if a < lo or a + ln > hi:
                    continue
                q = _against(r, side, a, ln, 450)
                zone = _front(q, side, 900)
                if (any(x0 < a + ln and a < x1 for x0, x1 in wins[side])
                        or any(_overlap(q, d) > 0 or _overlap(zone, d) > 0 for d in doors)
                        or any(_overlap(zone, t) > 0 or _overlap(q, t) > 0 for t in solids)):
                    continue
                key = (-ln, abs(a + ln / 2 - (lo + hi) / 2))
                if best is None or key < best[0]:
                    best = (key, q)
    return best[1] if best else None


def _dining_pieces(b: Building, room: Room) -> list[tuple[str, Rect]]:
    """The dining set as the furniture plan places it: (block name, footprint) of the table and each chair."""
    tmp = Sheet("tmp", "", 50)
    _furnish(tmp, room, b)
    pieces = []
    for kind, _, _, i0, i1 in tmp.native.get("blocks", []):
        bb = [x for x in (_ent_box(e, 50) for e in tmp.entities[i0:i1] if e.kind != "TEXT") if x]
        if bb:
            pieces.append((kind, Rect(min(x[0] for x in bb), min(x[1] for x in bb), max(x[2] for x in bb), max(x[3] for x in bb))))
    return pieces


def _steps(a: float, c: float, t: float) -> list[tuple[float, float]]:
    """[a, c] cut into pieces no longer than t."""
    n = max(1, math.ceil((c - a) / t - 1e-9))
    return [(a + (c - a) * i / n, a + (c - a) * (i + 1) / n) for i in range(n)]


def _clip_convex(a: tuple[float, float], c: tuple[float, float], poly: list[tuple[float, float]]) -> tuple[float, float] | None:
    """The part of segment a-c strictly inside a convex polygon, as (t0, t1) along it (Cyrus-Beck), or None. A hair
    is kept off the polygon's edges, so a surface never hides a line lying on its own outline."""
    area = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
    if abs(area) < 1:
        return None
    sgn = 1.0 if area > 0 else -1.0
    t0, t1 = 0.0, 1.0
    dx, dy = c[0] - a[0], c[1] - a[1]
    for i in range(len(poly)):
        p, q = poly[i], poly[(i + 1) % len(poly)]
        ex, ey = q[0] - p[0], q[1] - p[1]
        ln = math.hypot(ex, ey) or 1.0
        nxi, nyi = -ey * sgn / ln, ex * sgn / ln  # inward normal
        num = (a[0] - p[0]) * nxi + (a[1] - p[1]) * nyi - 2.0  # 2 units inside the edge
        den = dx * nxi + dy * nyi
        if abs(den) < 1e-12:
            if num < 0:
                return None
            continue
        t = -num / den
        if den > 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 >= t1:
            return None
    return (t0, t1) if t1 - t0 > 1e-6 else None


def _inside_convex(X: float, Y: float, poly: list[tuple[float, float]]) -> bool:
    """A point strictly inside a convex polygon (either winding)."""
    sg = 0
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        c = (x2 - x1) * (Y - y1) - (y2 - y1) * (X - x1)
        if abs(c) < 1e-9:
            return False
        if sg == 0:
            sg = 1 if c > 0 else -1
        elif (c > 0) != (sg > 0):
            return False
    return True


def _visible(hidden: list[tuple[float, float]], gap: float = 0.0) -> list[tuple[float, float]]:
    """The parts of [0, 1] not covered by the hidden intervals; a gap between them shorter than `gap` (the seam where
    two tiles of one surface meet) counts as covered, and so does a visible piece shorter than it."""
    out, t = [], 0.0
    for h0, h1 in sorted(hidden):
        if h0 > t + max(gap, 1e-6) or (t == 0.0 and h0 > 1e-6):
            out.append((t, h0))
        t = max(t, h1)
    if t < 1 - 1e-6:
        out.append((t, 1.0))
    return [(p, q) for p, q in out if q - p >= gap]


# -- detail, schedule ----------------------------------------------------------

def _detail(b: Building) -> Sheet:
    """1:20 wall section through a window, and a door-jamb plan detail."""
    sheet = Sheet("construction-detail", "TYPICAL DETAILS - WALL SECTION & DOOR JAMB", 20)
    s = sheet.scale
    w = next((o for o in b.openings if o.kind == "window" and o.exterior), None)
    sill, head = (w.sill, w.head) if w else (900.0, 2100.0)
    t, plaster, H, slab = b.exterior_wall, 12.0, b.storey_height, b.slab
    # wall with window void
    for z0, z1 in ((0, sill), (head, H - slab)):
        sheet.rect(0, z0, t, z1 - z0, "A-DETL")
        _hatch_region(sheet, Rect(0, z0, t, z1), [], 1.5 * s, "A-DETL-PATT")
    for x in (-plaster, t + plaster):
        sheet.line(x, 0, x, sill, "A-DETL"); sheet.line(x, head, x, H - slab, "A-DETL")
    # RCC lintel and slab
    sheet.rect(0, head, t, 200, "A-DETL")
    sheet.rect(-600, H - slab, t + 1200, slab, "A-DETL")
    _hatch_region(sheet, Rect(-600, H - slab, t + 600, H), [], 1.0 * s, "A-DETL-PATT")
    sheet.rect(-600, -slab, t + 1200, slab, "A-DETL")
    sheet.rect(-600 + t + 12, 0, 588, 50, "A-DETL")      # screed + tile on the room side
    # window frame, glass and sloped external sill
    sheet.rect(t / 2 - 30, sill, 60, head - sill, "A-DETL")
    sheet.line(t / 2, sill + 30, t / 2, head - 30, "A-GLAZ")
    sheet.polyline([(-plaster - 40, sill - 50), (t / 2 - 30, sill), (t / 2 - 30, sill - 50)], "A-DETL")
    sheet.polyline([(-plaster - 150, head + 200), (-plaster - 150, head + 120), (0, head + 120)], "A-DETL", closed=False)  # chajja drip
    notes = [
        (H - slab / 2, "150 THK RCC SLAB"),
        (head + 100, "200 DEEP RCC LINTEL OVER OPENING"),
        ((sill + head) / 2, "ALUMINIUM WINDOW FRAME, 6 MM GLASS"),
        (sill - 25, "SLOPED SILL WITH DRIP, 1:10 FALL OUTWARD"),
        (sill / 2, f"{t:.0f} THK MASONRY WALL, 12 MM PLASTER BOTH SIDES"),
        (25, "50 SCREED + 10 VITRIFIED TILE"),
        (-slab / 2, "150 THK GROUND SLAB ON PCC"),
    ]
    for z, label in notes:
        sheet.line(t + plaster, z, t + 900, z, "A-ANNO")
        sheet.circle(t + plaster, z, 0.6 * s, "A-ANNO")
        sheet.text(t + 950, z - 1 * s, label, 2.5, "A-ANNO")
    sheet.text(-600, H + 15 * s, "DETAIL 1 - WALL SECTION AT WINDOW  1:20", 3.5, "A-ANNO")
    # door jamb plan detail
    ox, oy = 3800.0, 600.0
    p = b.partition
    sheet.rect(ox - 600, oy, 600, p, "A-DETL")
    _hatch_region(sheet, Rect(ox - 600, oy, ox, oy + p), [], 1.0 * s, "A-DETL-PATT")
    sheet.rect(ox, oy - 10, 60, p + 20, "A-DETL")          # 100 x 60 frame
    sheet.rect(ox + 60, oy + p - 35, 900, 35, "A-DETL")    # leaf, closed
    sheet.rect(ox - 15, oy + p, 90, 15, "A-DETL"); sheet.rect(ox - 15, oy - 15, 90, 15, "A-DETL")  # architraves
    jamb_notes = [(ox - 300, oy + p / 2, f"{p:.0f} PARTITION, 12 MM PLASTER"), (ox + 30, oy - 15, "WOOD FRAME 100x60 WITH ARCHITRAVE"),
                  (ox + 500, oy + p - 18, "35 MM FLUSH SHUTTER")]
    label_y = _spread([z for _, z, _ in jamb_notes], 5 * s)
    for (px, z, label), ly in zip(jamb_notes, label_y):
        sheet.line(px, z, ox + 1300, ly, "A-ANNO")
        sheet.circle(px, z, 0.6 * s, "A-ANNO")
        sheet.text(ox + 1350, ly - 1 * s, label, 2.5, "A-ANNO")
    sheet.text(ox - 600, oy + 1200, "DETAIL 2 - DOOR JAMB (PLAN)  1:20", 3.5, "A-ANNO")
    return sheet


def _table(sheet: Sheet, x: float, y: float, title: str, cols: list[tuple[str, float]], rows: list[list[str]], layer: str = "A-SCHED") -> float:
    """Ruled table; column widths in paper mm. Returns the bottom y. Long tables use tighter rows so they fit A3."""
    s = sheet.scale
    row_h = (7 if len(rows) <= 18 else 5.5) * s
    width = sum(w for _, w in cols) * s
    sheet.text(x, y + 3 * s, title, 3.5, layer)
    lines = [[c for c, _ in cols]] + rows
    for i, row in enumerate(lines):
        yy = y - (i + 1) * row_h
        sheet.line(x, yy, x + width, yy, layer)
        cx = x
        for (head, w), cell in zip(cols, row):
            sheet.fit_text(cx + 1.5 * s, yy + 2.2 * s, str(cell), 2.2 if i else 2.4, (w - 2.5) * s, layer)
            cx += w * s
    bottom = y - len(lines) * row_h
    sheet.line(x, y, x + width, y, layer)
    cx = x
    for _, w in cols + [("", 0)]:
        sheet.line(cx, y, cx, bottom, layer)
        cx += w * s
    return bottom


def _notes(sheet: Sheet, x: float, y: float, lines: list[str], layer: str = "A-ANNO") -> float:
    s = sheet.scale
    for i, line in enumerate(lines):
        sheet.text(x, y - i * 5 * s, line, 2.2, layer)
    return y - len(lines) * 5 * s


PAGE_ROWS = 32  # table rows per A3 sheet; longer schedules continue on further sheets


def _schedule_tables(b: Building) -> list[tuple[str, list[tuple[str, float]], list[list[str]]]]:
    finishes = {"bathroom": "ANTI-SKID TILE", "toilet": "ANTI-SKID TILE", "kitchen": "VITRIFIED TILE", "toilet block": "ANTI-SKID TILE"}
    rooms = [[str(i + 1), r.name.upper(), f"{r.area_m2:.2f}", f"{2 * (r.rect.w + r.rect.h) / 1000:.2f}",
              finishes.get(r.occupancy, "VITRIFIED TILE"), f"{2400 if r.occupancy in finishes else b.ceiling:.0f}"]
             for i, r in enumerate(b.rooms)]
    total = sum(r.area_m2 for r in b.rooms)
    rooms.append(["", "TOTAL CARPET AREA", f"{total:.2f}", "", "", ""])
    doors = [[o.name, o.kind.upper(), f"{o.width:.0f}", f"{o.height:.0f}", f"{o.sill:.0f}", o.room.upper(), "EXTERIOR" if o.exterior else "INTERIOR"]
             for o in b.openings]
    return [("ROOM SCHEDULE", [("NO", 12), ("ROOM", 48), ("AREA m2", 26), ("PERIM m", 26), ("FLOOR FINISH", 44), ("CH mm", 22)], rooms),
            ("DOOR, OPENING & WINDOW SCHEDULE", [("MARK", 18), ("TYPE", 26), ("W mm", 18), ("H mm", 18), ("SILL", 18), ("ROOM", 40), ("LOCATION", 30)], doors)]


def _pages(tables: list[tuple[str, list[tuple[str, float]], list[list[str]]]], per_page: int = PAGE_ROWS) -> list[list[tuple[str, Any, list[list[str]]]]]:
    """Tables split into sheets of at most per_page rows; a table that continues is titled (CONT.)."""
    pages: list[list[tuple[str, Any, list[list[str]]]]] = [[]]
    used = 0
    for title, cols, rows in tables:
        i = 0
        while i < len(rows):
            room = per_page - used - (3 if pages[-1] else 0)
            if room < 4:
                pages.append([])
                used = 0
                continue
            chunk = rows[i:i + room]
            pages[-1].append((title + (" (CONT.)" if i else ""), cols, chunk))
            used += len(chunk) + (3 if len(pages[-1]) > 1 else 0)
            i += len(chunk)
    return pages


def _paged_sheet(name: str, title: str, tables: list, page: int, notes: list[str] | None = None,
                 per_page: int = PAGE_ROWS) -> tuple[Sheet, float, int]:
    """One sheet of a schedule that may run over several sheets; notes go on the last. Returns (sheet, bottom, pages)."""
    pages = _pages(tables, per_page)
    sheet = Sheet(name if page == 0 else f"{name}-{page + 1}", title + (f" ({page + 1}/{len(pages)})" if len(pages) > 1 else ""), 50)
    s = sheet.scale
    y = 0.0
    for t, cols, rows in pages[page]:
        y = _table(sheet, 0, y, t, cols, rows) - 15 * s
    if notes and page == len(pages) - 1:
        y = _notes(sheet, 0, y + 5 * s, notes)
    return sheet, y, len(pages)


def _schedule(b: Building, page: int = 0) -> Sheet:
    pages = _pages(_schedule_tables(b))
    name = "room-schedule" if page == 0 else f"room-schedule-{page + 1}"
    sheet = Sheet(name, "ROOM, DOOR & WINDOW SCHEDULES" + (f" ({page + 1}/{len(pages)})" if len(pages) > 1 else ""), 50)
    s = sheet.scale
    y = 0.0
    for title, cols, rows in pages[page]:
        y = _table(sheet, 0, y, title, cols, rows) - 18 * s
    return sheet


def _electrical_rows(b: Building) -> list[list[str]]:
    e = electrical(b)
    rows = [[c["id"], c["description"], str(c["points"]), str(c["load_w"]), f"{c['mcb_a']}A SP", f"{c['cable_mm2']:g}",
             "YES" if c["rccb_30ma"] else "-", f"{c['length_m']:g}", f"{c['vd_pct']:.1f}/{c['vd_limit_pct']}"] for c in e["circuits"]]
    return rows + [["", "TOTAL CONNECTED LOAD", "", str(e["connected_w"]), "", "", "", "", ""]]


DB_COLS = [("CKT", 12), ("DESCRIPTION", 80), ("PTS", 10), ("LOAD W", 16), ("MCB", 16), ("mm2", 12), ("RCCB", 12), ("RUN m", 14), ("VD %", 16)]


def _electrical_schedule(b: Building, page: int = 0) -> Sheet:
    """Distribution-board schedule and single-line diagram (the diagram on the first sheet; a long schedule continues)."""
    pages = _pages([("DISTRIBUTION BOARD (DB-1) SCHEDULE", DB_COLS, _electrical_rows(b))], 26)
    name = "electrical-schedule" if page == 0 else f"electrical-schedule-{page + 1}"
    sheet = Sheet(name, "ELECTRICAL LOAD SCHEDULE & SINGLE-LINE DIAGRAM" + (f" ({page + 1}/{len(pages)})" if len(pages) > 1 else ""), 50)
    s = sheet.scale
    e = electrical(b)
    title, cols, rows = pages[page][0]
    bottom = _table(sheet, 0, 0, title, cols, rows)
    ids = {r[0] for r in rows}
    circuits = [c for c in e["circuits"] if c["id"] in ids]  # each sheet draws the diagram of its own circuits
    x0, y0 = 205 * s, -10 * s
    sheet.text(x0, y0 + 8 * s, "SINGLE-LINE DIAGRAM", 3.5, "E-POWR")
    sheet.line(x0, y0, x0, y0 - 18 * s, "E-POWR")
    sheet.text(x0 + 2 * s, y0 - 4 * s, "INCOMER " + e["supply"].upper(), 2.2, "E-POWR")
    sheet.rect(x0 - 3 * s, y0 - 26 * s, 6 * s, 8 * s, "E-POWR")
    sheet.text(x0 + 5 * s, y0 - 23 * s, f"MAIN MCB {e['main_mcb_a']}A DP", 2.2, "E-POWR")
    sheet.line(x0, y0 - 26 * s, x0, y0 - 34 * s, "E-POWR")
    bus = y0 - 34 * s
    pitch, per_row, row_gap = 9 * s, 8, 32 * s  # busbar wraps onto further rows so the sheet stays on A3
    groups = [circuits[i:i + per_row] for i in range(0, len(circuits), per_row)]
    for g, group in enumerate(groups):
        y = bus - g * row_gap
        if g:
            sheet.line(x0 - 4 * s, y + row_gap, x0 - 4 * s, y, "E-POWR")  # bus continuation
            sheet.line(x0 - 4 * s, y, x0, y, "E-POWR")
        sheet.line(x0, y, x0 + (len(group) - 1) * pitch, y, "E-POWR")
        sheet.line(x0, y - 0.8 * s, x0 + (len(group) - 1) * pitch, y - 0.8 * s, "E-POWR")
        for i, c in enumerate(group):
            x = x0 + i * pitch
            sheet.line(x, y, x, y - 6 * s, "E-POWR")
            sheet.rect(x - 1.5 * s, y - 10 * s, 3 * s, 4 * s, "E-POWR")
            sheet.line(x, y - 10 * s, x, y - 22 * s, "E-POWR")
            sheet.text(x + 1 * s, y - 21 * s, f"{c['id']} {c['mcb_a']}A {c['cable_mm2']:g}mm2", 1.8, "E-POWR", rotation=90)
    if len(groups) > 1:
        sheet.line(x0 - 4 * s, bus, x0, bus, "E-POWR")
    if page:
        return sheet
    _notes(sheet, 0, bottom - 10 * s, [
        f"DEMAND {e['demand_w']} W (DEMAND FACTOR {e['demand_factor']}) = {e['demand_current_a']} A AT 230 V; MAIN {e['main_mcb_a']} A.",
        e["rccb"].upper() + ".",
        "LIGHTING CIRCUITS MAX 10 POINTS / 800 W (CPWD SPEC CITING IS 732); POWER WIRING MIN 4 MM2 CU.",
        "VOLTAGE DROP: mV/A/m x I x RUN (ESTIMATED FROM ROOM POSITIONS, DB AT ENTRANCE); LIMIT 3 % LIGHTING, 5 % OTHER; CABLE UPSIZED IF EXCEEDED.",
        "POINT LOADS AND DEMAND FACTOR ARE DESIGN ASSUMPTIONS. FINAL DESIGN BY A LICENSED ELECTRICAL ENGINEER.",
    ] + [note.upper() for note in e["notes"]])
    return sheet


def _plumbing_schedule(b: Building, page: int = 0) -> Sheet:
    """Fixture schedule, water demand and a schematic drainage riser."""
    sheet = Sheet("plumbing-schedule", "PLUMBING FIXTURE SCHEDULE & RISER DIAGRAM", 50)
    s = sheet.scale
    p = plumbing(b)
    rows = [[f["room"], f["fixture"], str(f["dfu"]), str(f["trap_mm"]), str(f["branch_mm"])] for f in p["fixtures"]]
    rows.append(["", "TOTAL DRAINAGE FIXTURE UNITS", str(p["total_dfu"]), "", ""])
    pages = _pages([("FIXTURE SCHEDULE", [("ROOM", 44), ("FIXTURE", 52), ("DFU", 14), ("TRAP mm", 20), ("BRANCH mm", 22)], rows)], 30)
    if page:
        sheet.name, sheet.title = f"plumbing-schedule-{page + 1}", f"{sheet.title} ({page + 1}/{len(pages)})"
        t, cols, chunk = pages[page][0]
        _table(sheet, 0, 0, t, cols, chunk)
        return sheet
    if len(pages) > 1:
        sheet.title += f" (1/{len(pages)})"
    t, cols, chunk = pages[0][0]
    bottom = _table(sheet, 0, 0, t, cols, chunk)
    x0 = 175 * s
    sheet.text(x0, 8 * s, "DRAINAGE RISER (SCHEMATIC)", 3.5, "P-SAN")
    riser_bottom = -(25 + 14 * min(9, len({f["room"] for f in p["fixtures"]}))) * s
    sheet.line(x0, 0, x0, riser_bottom, "P-SAN")
    sheet.text(x0 + 2 * s, -2 * s, f"VENT TO ROOF {p['stack_mm']} mm", 2.0, "P-SAN")
    rooms = list(dict.fromkeys(f["room"] for f in p["fixtures"]))
    more = len(rooms) - 8
    rooms = rooms[:8]  # a long riser is typical floor by floor: the first rooms, then a count
    if more > 0:
        sheet.text(x0 + 42 * s, -15 * s - 8 * 14 * s + 3 * s, f"+ {more} MORE ROOMS (TYPICAL BRANCHES)", 2.0, "P-SAN")
    for i, room in enumerate(rooms):
        y = -15 * s - i * 14 * s
        sheet.line(x0, y, x0 + 40 * s, y + 4 * s, "P-SAN")
        dfu = sum(f["dfu"] for f in p["fixtures"] if f["room"] == room)
        size = max(f["branch_mm"] for f in p["fixtures"] if f["room"] == room)
        sheet.text(x0 + 42 * s, y + 3 * s, f"{room.upper()}  {dfu} DFU  {size} mm", 2.0, "P-SAN")
    sheet.text(x0 + 2 * s, riser_bottom - 3 * s, f"SVP {p['stack_mm']} mm TO INSPECTION CHAMBER", 2.0, "P-SAN")
    slopes = "; ".join(f"{k} {v}" for k, v in p["slope"].items())
    _notes(sheet, 0, min(bottom, riser_bottom) - 12 * s, [
        f"SLOPES: {slopes}.",
        f"WATER DEMAND: {p['occupants']} OCCUPANTS x {p['lpcd']} L/DAY = {p['daily_demand_l']} L/DAY (OF WHICH FLUSHING {p['flushing_l']} L).",
        f"OVERHEAD TANK: {p['overhead_tank_l']} L (1 DAY STORAGE, ASSUMED).",
        "DFU VALUES AFTER IPC TABLE 709.1; DEMAND AFTER NBC 2016 PART 9 (135 L REDUCED FIGURE; 150-200 L GENERAL).",
        "OCCUPANCY AND STORAGE ARE ASSUMPTIONS. FINAL DESIGN BY A LICENSED PLUMBING ENGINEER.",
    ])
    return sheet


def _hvac_tables(b: Building) -> tuple[list, list[str]]:
    h = hvac(b)
    rows = [[u["tag"], u["room"], str(u["area_m2"]), str(u["area_sqft"]), f"{u['base_tr']:g}", f"{u['calc_w']}", f"{u['calc_tr']:g}",
             f"{u['selected_tr']:g}" + (" (CHECK)" if u["calc_tr"] > u["selected_tr"] else ""), u["type"]] for u in h["units"]]
    rows.append(["", "TOTAL", "", "", "", "", f"{sum(u['calc_tr'] for u in h['units']):.2f}", f"{h['total_tr']:g}", ""])
    rows2 = [[x["room"], x["fan"]] for x in h["exhaust"]]
    tables = [("SPLIT AC SCHEDULE", [("TAG", 14), ("ROOM", 36), ("AREA m2", 18), ("SQ FT", 14), ("CHART TR", 18), ("LOAD W", 18),
                                     ("CALC TR", 18), ("SEL. TR", 24), ("TYPE", 40)], rows),
              ("EXHAUST SCHEDULE", [("ROOM", 50), ("EQUIPMENT", 80)], rows2)]
    return tables, [
        "CAPACITY FROM MANUFACTURER ROOM-SIZE CHARTS (<=120 SQ FT 1 TR, <=180 1.5 TR, <=260 2 TR).",
        "SELECTED = BASE + 0.5 TR FOR ROOF-EXPOSED (TOP FLOOR) ROOMS." if h["top_floor_adjustment"] else "NO TOP-FLOOR ADJUSTMENT.",
        "CALC TR: SIMPLIFIED PEAK LOAD (WALLS, GLASS + SUN BY FACADE, ROOF, PEOPLE, LIGHTS, EQUIPMENT, FRESH AIR, +10 %);",
        "40 C OUT / 24 C IN, ASSUMED U-VALUES (SEE standards.json mep.hvac_IN.heat_load). (CHECK) = CALC EXCEEDS SELECTION.",
        "A FULL HEAT-LOAD CALCULATION (ISHRAE / ASHRAE METHOD) WITH REAL CONSTRUCTIONS MUST GOVERN FINAL SELECTION.",
    ]


def _hvac_schedule(b: Building, page: int = 0) -> Sheet:
    tables, notes = _hvac_tables(b)
    return _paged_sheet("hvac-schedule", "HVAC EQUIPMENT SCHEDULE", tables, page, notes)[0]


def _wall_view(r: Rect, side: str) -> tuple[float, "Callable[[float, float], float]"]:
    """Length of a room wall and the map from plan (x, y) to the elevation's
    horizontal axis, as seen from inside the room (viewer's left = 0)."""
    if side == "N":
        return r.w, lambda x, y: x - r.x0
    if side == "S":
        return r.w, lambda x, y: r.x1 - x
    if side == "E":
        return r.h, lambda x, y: r.y1 - y
    return r.h, lambda x, y: y - r.y0


def _face_openings(b: Building, r: Rect, side: str) -> list[Opening]:
    face = {"N": r.y1, "S": r.y0, "E": r.x1, "W": r.x0}[side]
    out = []
    for o in b.openings:
        q = o.rect
        if side in ("N", "S") and o.side in ("N", "S") and (math.isclose(q.y0, face) or math.isclose(q.y1, face)) and r.x0 <= q.cx <= r.x1:
            out.append(o)
        if side in ("E", "W") and o.side in ("E", "W") and (math.isclose(q.x0, face) or math.isclose(q.x1, face)) and r.y0 <= q.cy <= r.y1:
            out.append(o)
    return out


def _slug(name: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-")


def _bath_section_rcp(b: Building, room: Room) -> Sheet:
    """A bath's section and reflected ceiling plan, as the owner's reference sheets draw them (docs/knowledge/
    BATH_REFERENCES.md). The section A-A looks at the plumbing wall (the wall with the most fittings): the cut walls,
    the sunken slab and its fill, the waterproofing turned up the walls (300; 1800 in the shower), the screed to fall
    and the floor trap with its drain, the fittings at their heights, the false ceiling with the exhaust fan and the
    geyser above it. The RCP shows the false ceiling, its LED cove, the downlights, the ceiling shower and the fan."""
    from archcad import feature_walls as fw_
    wet = room.occupancy in ("bathroom", "toilet")  # a kitchen gets the same sheet, without the sunken wet floor
    kind_ = "bath" if wet else "kitchen"
    sheet = Sheet(f"{kind_}-section-{_slug(room.name)}", f"{kind_.upper()} SECTION & CEILING - {room.name.upper()}", 20)
    s = sheet.scale
    fin = standards_data()["interiors"]["finishes"]
    ch = fin["wet_false_ceiling_mm"]
    soffit = b.storey_height - b.slab
    r = room.rect
    items = [f for f in fixtures(b) if f.room == room.name]
    weight = {"wc": 2, "shower": 2, "bathtub": 2, "basin": 1, "vanity": 1, "sink": 2, "hob": 2, "base-unit": 1}  # the wet wall
    side = max("NESW", key=lambda sd: sum(weight.get(f.kind, 0) for f in items if (f.backs_onto or sd) == sd))
    length, u = _wall_view(r, side)
    fw_._shell(sheet, length, soffit, ch, cove=0.0, ox=0.0, oy=0.0, skirting=not wet, floor=not wet)
    calls: list = []
    holes: list = []
    tu = length / 2
    for x0 in ((-fw_.WALL_T, length) if wet else ()):  # the walls carried down to the sunken slab
        sheet.rect(x0, -300, fw_.WALL_T, 150, "A-WALL")
        _hatch_region(sheet, Rect(x0, -300, x0 + fw_.WALL_T, -150), [], 1.2 * s, "A-WALL-PATT")
    # the sunken floor under the bath: tile and bed, screed to fall, waterproofing, brick-bat fill, the sunken slab
    if wet:
        sheet.rect(0, -30, length, 30, "A-FLOR")
        sheet.line(0, -80, length, -80, "A-FLOR")
        sheet.dashed(0, -95, length, -95, "A-ANNO", 2, 1)
        sheet.rect(-fw_.WALL_T, -450, length + 2 * fw_.WALL_T, 150, "A-WALL")
        _hatch_region(sheet, Rect(-fw_.WALL_T, -450, length + fw_.WALL_T, -300), [], 1.2 * s, "A-WALL-PATT")
        for k in range(1, int(length / 250)):  # the brick-bat fill, a loose pattern
            sheet.circle(k * 250, -190 - 40 * (k % 3), 35, "A-FLOR-PATT")
    shower = next((f for f in items if f.kind == "shower" and (f.backs_onto or side) == side), None)
    for x_ in ((0.0, length) if wet else ()):  # the waterproofing up each end wall: 300, or 1800 where the shower meets it
        up = 300.0
        if shower is not None:
            q = shower.rect
            pts = sorted((u(q.x0, 0), u(q.x1, 0)) if side in ("N", "S") else (u(0, q.y0), u(0, q.y1)))
            if abs(pts[0] - x_) < 50 or abs(pts[1] - x_) < 50:
                up = 1800.0
        sheet.dashed(x_ + (12 if x_ == 0 else -12), -95, x_ + (12 if x_ == 0 else -12), up, "A-ANNO", 2, 1)
    if wet:
        trap = _floor_trap(b, room)
        tu = u(trap[0], trap[1]) if side in ("N", "S") else u(trap[0], trap[1])
        tu = min(max(tu if isinstance(tu, (int, float)) else length / 2, 150.0), length - 150)
        sheet.rect(tu - 60, -80, 120, 50, "P-SAN")  # the floor trap and its 100 drain down through the sunk
        sheet.line(tu - 50, -80, tu - 50, -300, "P-SAN"); sheet.line(tu + 50, -80, tu + 50, -300, "P-SAN")
        sheet.polyline([(tu + 50, -250), (length + fw_.WALL_T, -270)], "P-SAN", closed=False)
        sheet.polyline([(tu + 50, -300), (length + fw_.WALL_T, -320)], "P-SAN", closed=False)
    for o in _face_openings(b, r, side):  # the wall's window or door, as on its elevation
        a_, c_ = o.along()
        e_ = sorted((u(a_, r.cy), u(c_, r.cy)) if side in ("N", "S") else (u(r.cx, a_), u(r.cx, c_)))
        top_ = min(o.head, ch)
        sheet.rect(e_[0], o.sill, e_[1] - e_[0], top_ - o.sill, "A-ELEV")
        if o.kind == "window":
            sheet.rect(e_[0] + 40, o.sill + 40, e_[1] - e_[0] - 80, top_ - o.sill - 80, "A-ELEV-GLAZ")
        holes.append((e_[0] - 60, e_[1] + 60, o.sill - 60, top_ + 60))
    for f in items:  # a stub wall or glass partition met end-on: its edge, full height
        if f.kind in ("stub-wall", "screen"):
            q = f.rect
            pts = sorted((u(q.x0, 0), u(q.x1, 0)) if side in ("N", "S") else (u(0, q.y0), u(0, q.y1)))
            if pts[1] - pts[0] < 150 and 0 < pts[0] < length:
                sheet.rect(pts[0], 0, max(pts[1] - pts[0], 10), 2100 if f.kind == "stub-wall" else 2000,
                           "A-WALL" if f.kind == "stub-wall" else "A-GLAZ")
    # the fittings on the plumbing wall, as on its elevation
    for f in items:
        if (f.backs_onto or side) != side or not on_wall(f, r, side) or f.kind in ("screen", "cistern", "linen", "stub-wall"):
            continue
        q = f.rect
        pts = sorted((u(q.x0, 0), u(q.x1, 0)) if side in ("N", "S") else (u(0, q.y0), u(0, q.y1)))
        w = pts[1] - pts[0]
        if w < 120:
            continue
        if f.kind == "mirror":
            n_ = max(1, sum(1 for x_ in items if x_.kind == "basin" and (x_.backs_onto or side) == side))
            for i_ in range(n_):
                _oval(sheet, pts[0] + w * (i_ + 0.5) / n_, 1650, min(600.0, w / n_ - 100), 1100, "A-FIXT")
            continue
        vanity_here = f.kind == "basin" and any(v.kind == "vanity" for v in items)
        if wet and f.kind in ("wc", "shower", "vanity", "basin", "bathtub"):
            _bath_item(sheet, f.kind, pts[0], 0.0, w, f, vanity_here, "A-FIXT") if f.kind != "bathtub" else sheet.rect(pts[0], 0, w, 550, "A-FIXT")
        else:
            _elev_item(sheet, f.kind, pts[0], f.z0, w, f.z1 - f.z0, "A-FIXT", 0.0)
        if wet:
            _bath_wall_details(sheet, f, 0.0, 0.0, pts[0], w, ch, calls, holes)
        else:
            holes.append((pts[0], pts[1], -1.0 if f.kind in ("base-unit", "tall-unit", "fridge") else f.z0, f.z1))
    # above the false ceiling: the geyser on its brackets and the exhaust fan's duct to outside
    gx = length - 900
    if wet:
        sheet.rect(gx, ch + 100, 600, 380, "P-SAN")
        sheet.text(gx + 300, ch + 260, "GEYSER 25 L", 1.8, "A-ANNO", "center")
    fx = 400.0
    sheet.rect(fx, ch - 10, 250, 120, "M-HVAC-EQPM")
    sheet.line(fx + 125, ch + 110, fx + 125, soffit - 300, "M-HVAC-EQPM")
    calls += [] if not wet else [(length - 200, -15, ["10 ANTI-SKID TILE ON 20 BED"]), (length - 250, -55, ["SCREED TO FALL 1:100"]),
              (length - 300, -95, ["2 COATS POLYMER WATERPROOFING,", "UP 300 (1800 AT SHOWER)"]),
              (length - 350, -200, ["BRICK-BAT FILL IN SUNKEN SLAB"]), (length - 200, -380, ["RCC SUNKEN SLAB 150"]),
              (tu + 60, -280, ["FLOOR TRAP 100, DRAIN TO SHAFT"]), (gx + 600, ch + 300, ["GEYSER ABOVE FALSE CEILING,", "ACCESS PANEL BELOW"]),
              (length - 150, ch - 500, ["STONE-LOOK TILE 1200 x 600", "FLOOR TO FALSE CEILING"])]
    calls += [(fx + 250, ch + 60, ["EXHAUST FAN 150, DUCT TO OUTSIDE"]),
              (length - 300, ch + 6, ["FALSE CEILING +%d: 12.5 %sGYPSUM BOARD" % (ch, "MR " if wet else ""),
                                       "45x15 GI CHANNEL @1200, CEILING SECTION @450,", "HANGERS @1200 (450 FROM WALLS)"])]
    if wet:
        fw_.tile_grid(sheet, 0.0, 0.0, length, 0.0, ch, 600.0, 1200.0, holes)
    else:  # the backsplash between the counter and the wall units, the floor below
        fw_.tile_grid(sheet, 0.0, 0.0, length, 850.0, 1450.0, 300.0, 300.0, [h_ for h_ in holes if not (h_[3] <= 851 or h_[2] >= 1449)])
        calls += [(length - 200, 1150, ["CERAMIC BACKSPLASH 300 x 300"]), (length - 120, 0.0, ["VITRIFIED FLOOR TILE 600 x 600"])]
    seen_: set = set()
    calls = [c for c in calls if not (tuple(c[2]) in seen_ or seen_.add(tuple(c[2])))]  # each callout once
    fw_._callouts(sheet, length + fw_.WALL_T + 10 * s, calls, floor=-150)
    bot = -450.0 if wet else -150.0
    _dim_chain(sheet, "y", ([-450.0] if wet else []) + [0.0, ch, soffit], -fw_.WALL_T - 6 * s, -fw_.WALL_T)
    _dim_chain(sheet, "x", [0.0, length], bot - 6 * s, bot)
    fw_._title(sheet, length / 2, bot - 16 * s, f"SECTION A-A - {room.name.upper()} - LOOKING AT THE {FACADES[side]} WALL", f"SCALE 1:{sheet.scale}")
    # the reflected ceiling plan, to the right of the section's callouts
    ox = length + fw_.WALL_T + 75 * s
    oy = soffit - r.h
    T = lambda x, y: (ox + x - r.x0, oy + y - r.y0)  # noqa: E731
    sheet.rect(ox - b.partition, oy - b.partition, r.w + 2 * b.partition, r.h + 2 * b.partition, "A-WALL")
    sheet.rect(ox, oy, r.w, r.h, "A-WALL")
    sheet.rect(ox + 150, oy + 150, r.w - 300, r.h - 300, "A-CEIL")  # the cove's edge, the LED behind it
    sheet.dashed(ox + 100, oy + 100, ox + r.w - 100, oy + 100, "E-LITE", 1, 0.7)
    sheet.dashed(ox + 100, oy + r.h - 100, ox + r.w - 100, oy + r.h - 100, "E-LITE", 1, 0.7)
    sheet.dashed(ox + 100, oy + 100, ox + 100, oy + r.h - 100, "E-LITE", 1, 0.7)
    sheet.dashed(ox + r.w - 100, oy + 100, ox + r.w - 100, oy + r.h - 100, "E-LITE", 1, 0.7)
    lights = []
    for f in items:
        if f.kind == "shower" and wet:  # the ceiling-mounted rain shower and a wet-rated downlight over the wet zone
            cx, cy = T(f.rect.cx, f.rect.cy)
            sheet.circle(cx, cy, 125, "P-SAN"); sheet.circle(cx, cy, 40, "P-SAN")
            lights.append(T(f.rect.cx, f.rect.cy + (250 if f.rect.h > 900 else 0) - 0))
        elif f.kind in ("wc", "vanity", "bathtub", "sink", "hob") or (f.kind == "basin" and not any(v.kind == "vanity" for v in items)):
            lights.append(T(f.rect.cx, f.rect.cy))
    lights.append(T(r.cx, r.cy))
    for i_, (lx, ly) in enumerate(lights):
        sheet.circle(lx + (0 if i_ else 0), ly + (300 if i_ == 0 and any(f.kind == "shower" for f in items) else 0), 60, "E-LITE")
        sheet.line(lx - 80, ly, lx + 80, ly, "E-LITE") if False else None
    fxy = T(r.x0 + 350, r.y1 - 350)
    sheet.rect(fxy[0] - 125, fxy[1] - 125, 250, 250, "M-HVAC-EQPM"); sheet.line(fxy[0] - 125, fxy[1] - 125, fxy[0] + 125, fxy[1] + 125, "M-HVAC-EQPM")
    sheet.line(fxy[0] - 125, fxy[1] + 125, fxy[0] + 125, fxy[1] - 125, "M-HVAC-EQPM")
    _dim_chain(sheet, "x", [ox, ox + r.w], oy - b.partition - 6 * s, oy - b.partition)
    _dim_chain(sheet, "y", [oy, oy + r.h], ox - b.partition - 6 * s, ox - b.partition)
    fw_._title(sheet, ox + r.w / 2, oy - b.partition - 16 * s, f"REFLECTED CEILING PLAN - {room.name.upper()}", f"SCALE 1:{sheet.scale}")
    _notes(sheet, ox + r.w + 20 * s, oy + r.h, ["CEILING LEGEND:", "O  LED DOWNLIGHT 7 W" + (", IP44" if wet else "")]
           + (["(O) CEILING RAIN SHOWER 250"] if wet else []) + ["[X] EXHAUST FAN 150 MM", "- - LED COVE STRIP 3000 K",
                                                                 f"FALSE CEILING +{ch}, " + ("MR BOARD" if wet else "GYPSUM BOARD")]
           + (["GEYSER ABOVE, ACCESS PANEL 600 x 600"] if wet else ["CHIMNEY DUCT THROUGH THE FALSE CEILING"]))
    sheet.key = (b, room)
    return sheet


def interior_rooms(b: Building) -> list[Room]:
    """Kitchens and wet rooms to elevate; repeated identical rooms (hotel baths) are drawn once as the typical one."""
    out: list[Room] = []
    seen: set[tuple[str, int, int]] = set()
    for r in [r for r in b.rooms if r.occupancy == "kitchen"] + [r for r in b.rooms if r.occupancy in ("bathroom", "toilet")]:
        key = (r.occupancy, round(min(r.rect.w, r.rect.h) / 50), round(max(r.rect.w, r.rect.h) / 50))
        if key in seen and b.building_type != "residential":
            continue
        seen.add(key)
        out.append(r)
    return out


def _bath_wall_details(sheet: Sheet, f: Fixture, ox: float, oy: float, u0: float, w: float, ch: float,
                       calls: list, holes: list) -> None:
    """The fittings around a bath fixture on its wall, at the heights of the owner's reference elevations
    (docs/knowledge/BATH_REFERENCES.md): a WC's flush plate (+1000), hygiene shower (+650) and paper holder (+750), the
    tall cabinet over it and its lit niche; a shower's rain head (+2200), mixer (+1050), hand shower, wall niche and
    linear drain; a basin's wall mixer and back-lit mirror (bottom +1100)."""
    L = "A-FIXT"
    mid = ox + u0 + w / 2
    if f.kind == "wc":
        sheet.rect(mid - 120, oy + 1000, 240, 150, L)  # the flush plate
        sheet.circle(mid - 50, oy + 1075, 40, L); sheet.circle(mid + 50, oy + 1075, 40, L)
        hx = mid + w / 2 + 150  # the hygiene (health) shower on its hook, the hose down to the angle valve
        sheet.rect(hx - 20, oy + 600, 40, 120, L)
        sheet.polyline([(hx, oy + 600), (hx + 40, oy + 450), (hx, oy + 300)], L, closed=False)
        px = mid - w / 2 - 300  # the paper holder
        sheet.rect(px, oy + 700, 140, 100, L)
        # the tall cabinet over the WC (fluted shutters) above a 300 lit niche
        cw = max(750.0, w + 300)
        cz0, nz0 = 1500.0, 1200.0
        if ch - cz0 > 500:
            sheet.rect(mid - cw / 2, oy + cz0, cw, ch - cz0 - 50, "A-FURN")
            sheet.line(mid, oy + cz0, mid, oy + ch - 50, "A-FURN")
            x_ = mid - cw / 2 + 40
            while x_ < mid + cw / 2 - 20:
                sheet.line(x_, oy + cz0 + 20, x_, oy + ch - 70, "A-FURN")
                x_ += 40
            sheet.rect(mid - cw / 2, oy + nz0, cw, cz0 - nz0, "A-FURN")  # the niche, an LED strip under the cabinet
            sheet.dashed(mid - cw / 2 + 30, oy + cz0 - 25, mid + cw / 2 - 30, oy + cz0 - 25, "A-ANNO", 2, 1)
            holes.append((mid - cw / 2 - ox, mid + cw / 2 - ox, nz0, ch))
            calls.append((mid - ox + cw / 2 - 40, cz0 + 400, ["FLUTED TALL CABINET", "OVER WC (PLY + VENEER)"]))
            calls.append((mid - ox + cw / 2 - 40, nz0 + 150, ["LIT NICHE 300 H,", "LED STRIP 3000 K"]))
        calls.append((mid - ox + 120, 1075, ["FLUSH PLATE +1000,", "CONCEALED CISTERN"]))
        calls.append((hx - ox, 650, ["HEALTH FAUCET +650"]))
    elif f.kind == "shower":
        sx = mid
        sheet.line(ox + u0 + 40, oy + 2250, sx, oy + 2250, L)  # the rain head on its wall arm
        sheet.rect(sx - 150, oy + 2180, 300, 40, L)
        sheet.rect(sx - 90, oy + 1000, 180, 120, L)  # the thermostatic mixer and diverter
        sheet.circle(sx, oy + 1060, 35, L)
        rx = sx + 260  # the hand shower on its rail
        sheet.line(rx, oy + 1100, rx, oy + 1900, L)
        sheet.rect(rx - 25, oy + 1600, 50, 220, L)
        sheet.polyline([(rx, oy + 1600), (rx - 60, oy + 1300), (sx + 60, oy + 1000)], L, closed=False)
        nx0 = ox + u0 + max(150.0, w - 450)  # the wall niche, 300 x 600, lit
        if nx0 + 300 < ox + u0 + w:
            sheet.rect(nx0, oy + 1050, 300, 600, L)
            sheet.line(nx0, oy + 1350, nx0 + 300, oy + 1350, L)
            holes.append((nx0 - ox, nx0 - ox + 300, 1050, 1650))
            calls.append((nx0 - ox + 300, 1500, ["SHOWER NICHE 300 x 600", "STONE SILL, LED"]))
        sheet.rect(ox + u0 + 100, oy, w - 200, 25, "A-ANNO")  # the linear drain
        calls.append((sx - ox + 150, 2200, ["RAIN SHOWER +2200"]))
        calls.append((sx - ox + 90, 1060, ["THERMOSTATIC MIXER +1050", "HAND SHOWER ON RAIL"]))
        calls.append((u0 + w - 120, 15, ["LINEAR DRAIN, NO STEP"]))
    elif f.kind == "basin":
        sheet.rect(mid - 60, oy + f.z1 + 250, 120, 30, L)  # the wall-mounted mixer, its spout over the bowl
        sheet.line(mid, oy + f.z1 + 265, mid, oy + f.z1 + 170, L)
        calls.append((mid - ox + 260, f.z1 + 60, ["VESSEL BASIN ON STONE TOP +850,", "WALL MIXER"]))


def _kitchen_joinery(sheet: Sheet, kind: str, x: float, floor: float, z0: float, w: float, h: float, ch: float,
                     hob: list, sink: list) -> list[float]:
    """A kitchen run drawn as the owner's reference working drawings do (docs/knowledge/KITCHEN_REFERENCES.md): base
    units on a 100 plinth, split into 450-600 modules; each shutter with its opening V (dashed, apex at the hinge side),
    the module under the hob a drawer stack (cutlery 150, cup and saucer 200, thali basket), the one under the sink its
    sink shutters; wall units with lift-up / shutter fronts, the loft above them to the false ceiling, an LED profile
    under them. Every module is labelled. Returns the module edges (for the width chain)."""
    L = "A-FURN"
    n = max(1, round(w / 600))
    edges = [x + w * i / n for i in range(n + 1)]
    lab = lambda cx, cy, t: sheet.text(cx, cy, t, 1.8, "A-ANNO", "center")  # noqa: E731

    def shutter(a: float, b: float, lo: float, hi: float, hinge_left: bool) -> None:
        sheet.rect(a + 3, lo + 3, b - a - 6, hi - lo - 6, L)
        hx = a + 3 if hinge_left else b - 3
        ox_ = b - 3 if hinge_left else a + 3
        sheet.dashed(ox_, lo + 3, hx, (lo + hi) / 2, "A-ANNO", 2, 1)
        sheet.dashed(hx, (lo + hi) / 2, ox_, hi - 3, "A-ANNO", 2, 1)

    if kind == "base-unit":
        top = z0 + h
        sheet.rect(x, floor, w, 100, L)  # the plinth (skirting)
        sheet.rect(x, top - 30, w, 30, L)  # the 20-30 stone top
        for i in range(n):
            a, b = edges[i], edges[i + 1]
            mid = (a + b) / 2
            if any(h0 < mid < h1 for h0, h1 in hob):  # tandem drawers under the hob
                ys = [floor + 100, floor + 100 + (top - 130 - floor - 100) * 0.45, floor + 100 + (top - 130 - floor - 100) * 0.75, top - 30]
                names = ["THALI BASKET", "CUP & SAUCER", "CUTLERY"]
                for k in range(3):
                    sheet.rect(a + 3, ys[k] + 3, b - a - 6, ys[k + 1] - ys[k] - 6, L)
                    sheet.line(mid - 60, ys[k + 1] - 40, mid + 60, ys[k + 1] - 40, L)  # the profile handle
                    lab(mid, (ys[k] + ys[k + 1]) / 2 - 20, names[k])
            elif any(s0 < mid < s1 for s0, s1 in sink):
                shutter(a, mid, floor + 100, top - 30, True)
                shutter(mid, b, floor + 100, top - 30, False)
                lab(mid, floor + 380, "SINK SHUTTER")
            else:
                shutter(a, b, floor + 100, top - 30, i % 2 == 0)
                lab(mid, floor + 380, "SHUTTER")
    elif kind == "wall-unit":
        for i in range(n):
            a, b = edges[i], edges[i + 1]
            lift = (b - a) >= 700
            if lift:  # a lift-up flap: its opening drawn upward
                sheet.rect(a + 3, z0 + 3, b - a - 6, h - 6, L)
                sheet.dashed(a + 3, z0 + 3, (a + b) / 2, z0 + h - 3, "A-ANNO", 2, 1)
                sheet.dashed((a + b) / 2, z0 + h - 3, b - 3, z0 + 3, "A-ANNO", 2, 1)
            else:
                shutter(a, b, z0, z0 + h, i % 2 == 0)
            lab((a + b) / 2, z0 + h / 2 - 20, "LIFT-UP" if lift else "SHUTTER")
        sheet.dashed(x + 20, z0 - 15, x + w - 20, z0 - 15, "E-LITE", 1, 0.7)  # LED profile under the units
        if ch - (z0 + h) >= 250:  # the loft (overhead box) to the false ceiling
            lz = z0 + h
            for i in range(n):
                shutter(edges[i], edges[i + 1], lz, ch, i % 2 == 1)
                lab((edges[i] + edges[i + 1]) / 2, (lz + ch) / 2 - 20, "LOFT")
    else:  # a tall unit: oven and microwave in the middle, grain trolley below, shutters above
        sheet.rect(x, floor, w, 100, L)
        bands = [(floor + 100, floor + 800, "GRAIN TROLLEY"), (floor + 800, floor + 1400, "OVEN"), (floor + 1400, floor + 1800, "MICROWAVE"),
                 (floor + 1800, z0 + h, "SHUTTER")]
        for lo, hi, t in bands:
            if hi - lo < 150:
                continue
            if t in ("OVEN", "MICROWAVE"):
                sheet.rect(x + 40, lo + 40, w - 80, hi - lo - 80, "A-FIXT")
                sheet.rect(x + 80, lo + 80, w - 160, hi - lo - 200, "A-FIXT")
            else:
                shutter(x, x + w, lo, hi, True)
            lab(x + w / 2, (lo + hi) / 2 - 20, t)
    return edges


def _bath_item(sheet: Sheet, kind: str, x: float, floor: float, w: float, f: Fixture, on_vanity: bool, layer: str) -> None:
    """Bath fittings in elevation as the owner's references draw them: a wall-hung WC (rim +400, the cistern
    concealed in the wall), a floating vanity (fluted front, stone top at +850, an LED toe-kick line 250 above the
    floor), a vessel basin with its wall mixer on the counter, or a wall-hung basin; the shower is fittings only."""
    if kind in ("cistern", "shower"):
        return
    if kind == "wc":  # the wall-hung pan, front view: the seat at +400, the bowl tapering to its wall bracket
        cx, wd = x + w / 2, min(380.0, w)
        sheet.rect(cx - wd / 2, floor + 380, wd, 40, layer)  # seat and lid
        sheet.polyline([(cx - wd / 2, floor + 380), (cx - wd / 2 + 30, floor + 300), (cx - wd * 0.3, floor + 230), (cx + wd * 0.3, floor + 230),
                        (cx + wd / 2 - 30, floor + 300), (cx + wd / 2, floor + 380)], layer, closed=False)
        return
    if kind == "vanity":  # floating: the stone top, the fluted carcass, open below with an LED line
        top = f.z1
        sheet.rect(x, floor + top - 20, w, 20, layer)
        sheet.rect(x + 10, floor + 250, w - 20, top - 20 - 250, "A-FURN")
        x_ = x + 50
        while x_ < x + w - 30:
            sheet.line(x_, floor + 270, x_, floor + top - 40, "A-FURN")
            x_ += 40
        sheet.dashed(x + 40, floor + 240, x + w - 40, floor + 240, "A-ANNO", 2, 1)
        return
    if kind == "basin":
        if on_vanity:  # a vessel basin on the counter
            bw = min(500.0, w)
            sheet.rect(x + (w - bw) / 2, floor + f.z1, bw, 130, layer)
            sheet.line(x + (w - bw) / 2 + 30, floor + f.z1 + 100, x + (w + bw) / 2 - 30, floor + f.z1 + 100, layer)
        else:  # a wall-hung basin, its bottle trap below
            sheet.rect(x, floor + f.z1 - 160, w, 160, layer)
            sheet.line(x + w / 2, floor + f.z1 - 160, x + w / 2, floor + f.z1 - 420, layer)
            sheet.line(x + w / 2, floor + f.z1 - 420, x, floor + f.z1 - 420, layer)


def _oval(sheet: Sheet, cx: float, cy: float, w: float, h: float, layer: str) -> None:
    """A stadium (pill) outline: the back-lit mirrors of the references."""
    r_ = w / 2
    pts = [(cx + r_ * math.cos(math.pi * i / 16), cy + h / 2 - r_ + r_ * math.sin(math.pi * i / 16)) for i in range(17)]
    pts += [(cx + r_ * math.cos(math.pi + math.pi * i / 16), cy - h / 2 + r_ + r_ * math.sin(math.pi + math.pi * i / 16)) for i in range(17)]
    sheet.polyline(pts, layer, closed=True)


def _interior_elevations(b: Building, room: Room) -> Sheet:
    """The four walls of one kitchen or wet room, seen from inside, in a 2 x 2 grid."""
    sheet = Sheet(f"interior-elevations-{_slug(room.name)}", f"INTERIOR ELEVATIONS - {room.name.upper()}", 20)
    s = sheet.scale
    codes_used: set[str] = set()
    fin = standards_data()["interiors"]["finishes"]
    k = standards_data()["interiors"]["kitchen"]
    ch = fin["wet_false_ceiling_mm"]
    all_fixtures = fixtures(b)
    r = room.rect
    from archcad import feature_walls as fw_  # the construction around each wall, tile grids, callouts, legend
    wet_room = room.occupancy in ("bathroom", "toilet")
    soffit = b.storey_height - b.slab
    col_w = max(r.w, r.h) + 2 * fw_.WALL_T + 62 * s
    row_h = soffit + fw_.SLAB_T + 30 * s
    for i, side in enumerate("NESW"):
            ox, oy = (i % 2) * col_w, -(i // 2) * row_h
            length, u = _wall_view(r, side)
            fw_._shell(sheet, length, soffit, ch, cove=0.0, ox=ox, oy=oy, skirting=not wet_room)
            heights = {0.0, ch}
            holes: list[tuple[float, float, float, float]] = []  # (u0, u1, z0, z1) the tiles stop at
            calls: list[tuple[float, float, list[str]]] = []
            for o in _face_openings(b, r, side):
                a, c = o.along()
                ends = sorted((u(a, r.cy), u(c, r.cy)) if side in ("N", "S") else (u(r.cx, a), u(r.cx, c)))
                top = min(o.head, ch)
                sheet.rect(ox + ends[0], oy + o.sill, ends[1] - ends[0], top - o.sill, "A-ELEV")
                holes.append((ends[0] - 60, ends[1] + 60, o.sill - 60, top + 60))
                if o.kind == "window":  # frame, glazed sashes, sill
                    sheet.rect(ox + ends[0] + 40, oy + o.sill + 40, ends[1] - ends[0] - 80, top - o.sill - 80, "A-ELEV-GLAZ")
                    sheet.line(ox + (ends[0] + ends[1]) / 2, oy + o.sill + 40, ox + (ends[0] + ends[1]) / 2, oy + top - 40, "A-ELEV-GLAZ")
                    sheet.rect(ox + ends[0] - 40, oy + o.sill - 30, ends[1] - ends[0] + 80, 30, "A-ELEV")
                else:  # the door's architrave and shutter, a lever handle
                    sheet.rect(ox + ends[0] - 50, oy, ends[1] - ends[0] + 100, top + 50, "A-ELEV")
                    sheet.rect(ox + ends[0] + 40, oy + 40, ends[1] - ends[0] - 80, top - 80, "A-ELEV")
                    hx = ox + ends[1] - 110
                    sheet.line(hx, oy + 1050, hx - 130, oy + 1050, "A-ELEV")
                    sheet.rect(hx - 12, oy + 980, 24, 140, "A-ELEV")
                heights |= {o.sill, top}
                sheet.fit_text(ox + (ends[0] + ends[1]) / 2, oy + top + 1 * s, o.name, 2.0, ends[1] - ends[0], "A-ANNO", "center")
            on = [f for f in all_fixtures if f.room == room.name and f.kind != "screen" and on_wall(f, r, side)]
            if wet_room:  # each fitting on the wall it backs onto only: a corner WC is not drawn again on the next wall
                on = [f for f in on if (f.backs_onto or side) == side]
            if wet_room:  # a glass partition meeting this wall, seen edge-on: its 10 mm line and black frame to +2000
                for g in (f for f in all_fixtures if f.room == room.name and f.kind == "screen"):
                    gs = sorted((u(g.rect.x0, 0), u(g.rect.x1, 0)) if side in ("N", "S") else (u(0, g.rect.y0), u(0, g.rect.y1)))
                    if gs[1] - gs[0] < 60 and 0 < gs[0] < length:
                        sheet.rect(ox + gs[0] - 15, oy, 30, 2000, "A-GLAZ")
                    elif gs[1] - gs[0] >= 60 and on_wall(g, r, side) is False:
                        sheet.rect(ox + gs[0], oy, gs[1] - gs[0], 2000, "A-GLAZ")
                        sheet.rect(ox + gs[0] + 20, oy + 20, gs[1] - gs[0] - 40, 1960, "A-GLAZ")
            spans: list[tuple[float, float, float, float]] = []  # (u0, u1, z0, z1) of what stands on this wall
            unit_edges: list[float] = []  # the joinery modules' edges, for the width chain
            for f in on:
                q = f.rect
                pts = sorted((u(q.x0, 0), u(q.x1, 0)) if side in ("N", "S") else (u(0, q.y0), u(0, q.y1)))
                w = pts[1] - pts[0]
                spans.append((pts[0], pts[1], f.z0, f.z1))
                holes.append((pts[0], pts[1], -1.0 if f.kind in ("base-unit", "fridge", "tall-unit") else f.z0, f.z1))
                layer = "A-FURN" if f.joinery else "A-FIXT"
                vanity_here = f.kind == "basin" and any(v.kind == "vanity" and v.room == f.room for v in on)
                if wet_room and f.kind == "mirror":  # back-lit oval mirrors, 600 wide, from +1100
                    n_ = max(1, sum(1 for x_ in on if x_.kind == "basin"))
                    for i_ in range(n_):
                        cx_ = ox + pts[0] + w * (i_ + 0.5) / n_
                        _oval(sheet, cx_, oy + 1650, min(600.0, w / n_ - 100), 1100, layer)
                        _oval(sheet, cx_, oy + 1650, min(600.0, w / n_ - 100) - 60, 1040, "A-ANNO")
                    holes.append((pts[0], pts[1], 1100, 2200))
                    calls.append((pts[0] + w / 2 + 300, 1900, ["BACK-LIT MIRROR 600 x 1100", "BOTTOM +1100"]))
                    heights |= {1100.0}
                    continue
                if wet_room and w < 120:  # seen edge-on from the next wall: left to its own elevation
                    continue
                if wet_room and f.kind in ("wc", "cistern", "shower", "vanity", "basin"):
                    _bath_item(sheet, f.kind, ox + pts[0], oy, w, f, vanity_here, layer)
                elif not wet_room and f.kind in ("base-unit", "wall-unit", "tall-unit") and (f.backs_onto or side) != side:
                    # a run on the next wall, met end-on in the corner: its end panel, crossed, as the references draw it
                    sheet.rect(ox + pts[0], oy + f.z0, w, f.z1 - f.z0, "A-FURN")
                    sheet.line(ox + pts[0], oy + f.z0, ox + pts[1], oy + f.z1, "A-FURN")
                    sheet.line(ox + pts[0], oy + f.z1, ox + pts[1], oy + f.z0, "A-FURN")
                    if f.kind == "base-unit":
                        sheet.text(ox + pts[0] + w / 2, oy + f.z1 - 250, "CORNER", 1.8, "A-ANNO", "center")
                elif not wet_room and f.kind in ("base-unit", "wall-unit", "tall-unit"):
                    span_of = lambda kk: [(ox + sorted((u(g.rect.x0, 0), u(g.rect.x1, 0)) if side in ("N", "S") else (u(0, g.rect.y0), u(0, g.rect.y1)))[0],  # noqa: E731
                                           ox + sorted((u(g.rect.x0, 0), u(g.rect.x1, 0)) if side in ("N", "S") else (u(0, g.rect.y0), u(0, g.rect.y1)))[1])
                                          for g in on if g.kind == kk]
                    unit_edges += _kitchen_joinery(sheet, f.kind, ox + pts[0], oy, oy + f.z0, w, f.z1 - f.z0, ch, span_of("hob"), span_of("sink"))
                    if f.kind == "wall-unit" and ch - f.z1 >= 250:
                        holes.append((pts[0], pts[1], f.z1, ch))
                        heights.add(f.z1)
                else:
                    _elev_item(sheet, "counter-basin" if vanity_here else f.kind, ox + pts[0], oy + f.z0, w, f.z1 - f.z0, layer, oy)
                if wet_room:
                    _bath_wall_details(sheet, f, ox, oy, pts[0], w, ch, calls, holes)
                if f.kind == "hob":  # the chimney over the hob, its duct up through the false ceiling
                    hz = f.z1 + 650
                    hw = max(600.0, w)
                    hx = ox + pts[0] + w / 2 - hw / 2
                    if not cadlib.place(sheet, "RANGE_HOOD_-_30_IN_FRONT", hx, oy + hz, hw, 150.0, "A-FIXT", keep=False):
                        sheet.rect(hx, oy + hz, hw, 150, "A-FIXT")
                    sheet.polyline([(hx + hw * 0.2, oy + hz + 150), (hx + hw * 0.35, oy + hz + 450), (hx + hw * 0.65, oy + hz + 450),
                                    (hx + hw * 0.8, oy + hz + 150)], "A-FIXT", closed=False)
                    sheet.rect(hx + hw * 0.35, oy + hz + 450, hw * 0.3, ch - hz - 450, "A-FIXT")
                    holes.append((pts[0] + w / 2 - hw / 2, pts[0] + w / 2 + hw / 2, hz, ch))
                    calls.append((pts[0] + w / 2 + hw * 0.15, hz + 600, ["CHIMNEY 900 MM", "WITH DUCT TO OUTSIDE"]))
                heights |= {f.z0, f.z1}
            dado = fin["wet_tile_dado_mm"]
            if wet_room:  # large-format stone-look tile (1200 x 600) floor to false ceiling, as the references
                fw_.tile_grid(sheet, ox, oy, length, 0.0, ch, 600.0, 1200.0, holes)
                calls += [(length - 200, ch - 400, ["STONE-LOOK TILE 1200 x 600", "FLOOR TO FALSE CEILING"]),
                          (length - 120, 0.0, ["ANTI-SKID FLOOR TILE", "WITH 1:100 FALL TO DRAIN"])]
                sheet.dashed(ox + 50, oy + ch - 40, ox + length - 50, oy + ch - 40, "A-ANNO", 2, 1)  # the LED cove line
                calls.append((length - 400, ch - 40, ["LED COVE, 3000 K"]))
            elif any(f.kind == "base-unit" for f in on):  # backsplash tiles between the counter and the wall units
                top, bottom = k["counter_height_mm"] + k["wall_unit_gap_mm"], k["counter_height_mm"]
                fw_.tile_grid(sheet, ox, oy, length, bottom, top, 300.0, 300.0,
                              [h_ for h_ in holes if not (h_[3] <= bottom + 1 or h_[2] >= top - 1)] or [])
                free_u = next((u_ for u_ in [length * f_ for f_ in (0.85, 0.6, 0.35, 0.15)]
                               if not any(a_ < u_ < c_ and z0_ < (top + bottom) / 2 < z1_ for a_, c_, z0_, z1_ in spans)), length / 2)
                calls += [(free_u, (top + bottom) / 2, ["CERAMIC BACKSPLASH TILE", "300 x 300 (AS SELECTED)"]),
                          (next((p1 - 150 for p0, p1, z0_, z1_ in spans if z1_ <= bottom + 40 and z1_ > bottom - 60), length / 2), bottom - 10,
                           ["QUARTZ / GRANITE COUNTER", "20 MM, BULL-NOSED EDGE"])]
            for f in on:  # a callout for each kind of fitting on the wall, once
                q = f.rect
                pts = sorted((u(q.x0, 0), u(q.x1, 0)) if side in ("N", "S") else (u(0, q.y0), u(0, q.y1)))
                text = {"base-unit": ["BASE UNITS", "18 MM PLY CARCASS + LAMINATE"], "wall-unit": ["WALL UNITS", "18 MM PLY + LAMINATE, LIFT-UP"],
                        "fridge": ["REFRIGERATOR", "(AS SELECTED)"], "wc": ["WALL-HUNG WC, RIM +400", "(AS SELECTED)"],
                        "basin": None if wet_room else ["WASH BASIN", "WITH PILLAR TAP"], "shower": None if wet_room else ["SHOWER MIXER", "& OVERHEAD SHOWER"],
                        "vanity": ["FLOATING VANITY, FLUTED", "FRONT, LED TOE-KICK"],
                        "sink": ["SS SINK WITH", "SWAN-NECK TAP"], "hob": ["BUILT-IN HOB", "(AS SELECTED)"]}.get(f.kind)
                if text and not any(c_[2] == text for c_ in calls):
                    calls.append((pts[1] - 60, f.z0 + (f.z1 - f.z0) * 0.6, text))
            calls.append((length - 300, ch + 6, ["FALSE CEILING", "(GRID / CALCIUM SILICATE)"]))
            calls.append((fw_.BEAM_W / 2 + length - fw_.BEAM_W, soffit - fw_.BEAM_D / 2, ["RCC BEAM (AS/STRUCT.)"]))
            fw_._callouts(sheet, ox + length + fw_.WALL_T + 10 * s, [(ox + x_, oy + z_, t_) for x_, z_, t_ in calls], floor=oy - 150)
            levels = [0.0]
            for h in sorted(heights - {0.0, ch}):  # skip levels too close to label legibly
                if h - levels[-1] >= 5 * s and ch - h >= 5 * s:
                    levels.append(h)
            levels.append(ch)
            _dim_chain(sheet, "y", [oy + h for h in levels], ox - fw_.WALL_T - 6 * s, ox - fw_.WALL_T)
            if unit_edges:  # every module's width, as the reference working drawings chain them
                pts_ = []
                for v_ in sorted({round(v_) for v_ in unit_edges} | {round(ox), round(ox + length)}):
                    if not pts_ or v_ - pts_[-1] >= 120:  # module edges closer than 120 are one joint
                        pts_.append(v_)
                _dim_chain(sheet, "x", pts_, oy - 150 - 3 * s, oy - 150)
                _dim_chain(sheet, "x", [ox, ox + length], oy - 150 - 9 * s, oy - 150)
                calls.append((length - 300, 50, ["PLINTH 100, LAMINATE"]))
                calls.append((length - 200, 1450 - 15, ["LED PROFILE UNDER WALL UNITS"]))
            else:
                _dim_chain(sheet, "x", [ox, ox + length], oy - 150 - 6 * s, oy - 150)
            fw_._title(sheet, ox + length / 2, oy - 150 - 16 * s, f"ELEVATION {ELEV_LETTER[side]} - {room.name.upper()} - {FACADES[side]} WALL", f"SCALE 1:{sheet.scale}")
    # the legend and notes in a third column, so the four views keep a working scale
    xn = 2 * col_w - 10 * s
    fw_._legend(sheet, xn, soffit, [("grid", "WALL / FLOOR TILE"), ("band", "PLY + LAMINATE JOINERY"), ("diag", "BRICK WALL (CUT)"),
                                    ("cross", "RCC SLAB / BEAM (CUT)")])
    names = {"BU": "BASE UNIT", "WU": "WALL UNIT", "FR": "REFRIGERATOR", "WB": "WASH BASIN", "TU": "TALL UNIT"}
    _notes(sheet, xn, soffit - 36 * s, ["NOTES:", "1. VIEWED FROM INSIDE THE ROOM.", "2. HEIGHTS FROM FINISHED FLOOR;",
                                         f"   FALSE CEILING +{ch}.", "3. DIMENSIONS IN MM, FINISHED SIZES.",
                                         "4. TILES START FROM THE FLOOR;", "   CUT TILES AT THE TOP.",
                                         "5. FITTINGS, TILES, LAMINATES AS", "   PER THE FINISH SCHEDULE.",
                                         "6. READ WITH PLUMBING AND", "   ELECTRICAL LAYOUTS.", "7. NOT FOR CONSTRUCTION."]
           + ([f"{c} = {names.get(c, c)}" for c in sorted(codes_used)] if codes_used else []))
    sheet.key = (b, room)
    return sheet


ELEV_CODE = {"base-unit": "BU", "wall-unit": "WU", "fridge": "FR", "basin": "WB", "tall-unit": "TU"}


def _elev_item(sheet: Sheet, kind: str, x: float, z: float, w: float, h: float, layer: str, floor: float | None = None) -> None:
    """A fitting seen on its wall, drawn as an elevation block: base units on a plinth with shutters and handles, wall
    units with shutters and handles at the bottom, a fridge with its freezer door and handles, a sink with its tap,
    a hob with knobs, a basin with its pillar tap, a WC with its cistern; other items as their outline. Where the
    AutoCAD install carries the DesignCenter blocks, those real blocks are used (WC, pedestal basin and its faucet,
    refrigerator, base and wall cabinets, the kitchen faucet). `floor` is the finished floor under the item."""
    fl = z if floor is None else floor
    if kind == "wc" and (cadlib.place_library(sheet, "wc-front", x - 60, fl, w + 120, 780.0, layer)
                         or cadlib.place(sheet, "TOILET_-_FRONT", x - 60, fl, w + 120, 780.0, layer)):
        return  # the block carries its cistern
    if kind == "cistern" and (cadlib.library_geometry("wc-front")[0] is not None or cadlib.available("TOILET_-_FRONT")):
        return
    if kind == "counter-basin":  # a bowl set in a vanity top: its rim on the counter, the pillar tap behind
        sheet.line(x, z + h, x + w, z + h, layer)
        sheet.arc(x + w / 2, z + h, w * 0.42, 180, 360, layer)
        if not cadlib.place(sheet, "FAUCET_-_BATHROOM_FRONT", x + w / 2 - 120, z + h, 240, 110, layer):
            sheet.line(x + w / 2, z + h, x + w / 2, z + h + 200, layer)
        return
    if kind == "basin" and cadlib.place(sheet, "SINK_-_PEDESTAL_ELEVATION", x, fl, w, z + h - fl, layer, keep=False):
        cadlib.place(sheet, "FAUCET_-_BATHROOM_FRONT", x + w / 2 - 120, z + h, 240, 110, layer)
        return
    if kind == "fridge" and cadlib.place(sheet, "REFRIGERATOR-2_DOOR_-_36_I", x, z, w, h, layer, keep=False):
        return
    if kind in ("base-unit", "wall-unit") and cadlib.available("BASE_CABINET_1_DOOR_-_24_I"):
        name, pitch = ("BASE_CABINET_1_DOOR_-_24_I", 600.0) if kind == "base-unit" else ("WALL_CABINET_-_18_X_36_IN_", 900.0)
        n = max(1, round(w / pitch))
        for i in range(n):
            cadlib.place(sheet, name, x + w * i / n, z, w / n, h, layer, keep=False)
        return
    if kind == "sink" and cadlib.available("FAUCET_-_KIT_SINK_FRONT"):
        sheet.rect(x, z, w, h, layer)
        sheet.line(x + 60, z + h - 30, x + w - 60, z + h - 30, layer)
        cadlib.place(sheet, "FAUCET_-_KIT_SINK_FRONT", x + w / 2 - 170, z + h, 340, 170, layer)
        return
    sheet.rect(x, z, w, h, layer)
    if kind in ("base-unit", "wall-unit", "tall-unit", "vanity"):
        n = max(1, round(w / 600))
        top = z + h
        if kind in ("base-unit", "vanity"):  # 100 plinth, then the shutters
            sheet.line(x, z + 100, x + w, z + 100, layer)
            z0 = z + 100
        else:
            z0 = z
        for i in range(1, n):
            sheet.line(x + w * i / n, z0, x + w * i / n, top, layer)
        for i in range(n):  # a short bar handle on each shutter
            cx = x + w * (i + 0.5) / n + (w / n) * 0.3 * (1 if i % 2 else -1)
            hy = top - 120 if kind in ("base-unit", "vanity") else z0 + 120
            sheet.line(cx, hy - 60, cx, hy + 60, layer)
    elif kind == "fridge":
        sheet.line(x, z + h * 0.68, x + w, z + h * 0.68, layer)  # freezer door above
        for zz in (z + h * 0.68 + 100, z + h * 0.68 - 400):
            sheet.line(x + w - 80, zz, x + w - 80, zz + 250, layer)
        sheet.line(x + 60, z + 60, x + w - 60, z + 60, layer)  # grille
    elif kind == "sink":
        sheet.line(x + 60, z + h - 30, x + w - 60, z + h - 30, layer)  # the bowl's rim under the worktop edge
        tx = x + w / 2
        sheet.line(tx, z + h, tx, z + h + 280, layer)  # the tap
        sheet.line(tx, z + h + 280, tx + 180, z + h + 240, layer)
    elif kind == "hob":
        for k in range(4):
            sheet.circle(x + w * (k + 0.5) / 4, z + h / 2, min(h * 0.3, 25), layer)
    elif kind == "basin":
        sheet.arc(x + w / 2, z + h, w * 0.42, 180, 360, layer)  # the bowl under the rim
        sheet.line(x + w / 2, z + h, x + w / 2, z + h + 200, layer)
    elif kind == "wc":
        sheet.arc(x + w / 2, z + h * 0.6, w * 0.45, 180, 360, layer)
    elif kind == "mirror":
        sheet.rect(x + 40, z + 40, w - 80, h - 80, layer)
    elif kind == "bed":  # base, mattress with rounded ends, a pillow, the headboard at one end
        sheet.line(x, z + 250, x + w, z + 250, layer)
        sheet.line(x + 60, z + h - 40, x + w - 60, z + h - 40, layer)
        sheet.rect(x, z, 60, 1000, layer)
        sheet.rect(x + 100, z + h, min(500.0, w * 0.25), 140, layer)
    elif kind == "wardrobe":  # tall shutters with handles and the loft line
        n = max(1, round(w / 600))
        for i in range(1, n):
            sheet.line(x + w * i / n, z, x + w * i / n, z + h, layer)
        sheet.line(x, z + h - 400, x + w, z + h - 400, layer)
        for i in range(n):
            cx = x + w * (i + 0.5) / n + (w / n) * 0.35 * (1 if i % 2 else -1)
            sheet.line(cx, z + 900, cx, z + 1200, layer)
    elif kind in ("sofa", "armchair"):  # seat cushion line, back cushions, the arms at the ends
        sheet.line(x + 150, z + 420, x + w - 150, z + 420, layer)
        sheet.rect(x, z, 150, 620, layer)
        sheet.rect(x + w - 150, z, 150, 620, layer)
        n = max(1, round((w - 300) / 650))
        for i in range(1, n):
            sheet.line(x + 150 + (w - 300) * i / n, z + 420, x + 150 + (w - 300) * i / n, z + h, layer)
    elif kind == "chair":  # seat at 450, the back rising at one end, legs
        sheet.line(x, z + 450, x + w, z + 450, layer)
        sheet.rect(x + w - 50, z + 450, 50, h - 450, layer)
        for lx in (x + 20, x + w - 60):
            sheet.line(lx, z, lx, z + 450, layer)
    elif kind in ("table", "coffee-table", "desk", "side-table"):  # the top and its legs
        sheet.line(x, z + h - 40, x + w, z + h - 40, layer)
        for lx in (x + 50, x + w - 110):
            sheet.rect(lx, z, 60, h - 40, layer)
    elif kind == "tv-unit":  # the low unit and the screen above it
        n = max(2, round(w / 600))
        for i in range(1, n):
            sheet.line(x + w * i / n, z, x + w * i / n, z + h, layer)
        sw_ = min(1450.0, w * 0.8)
        sheet.rect(x + (w - sw_) / 2, z + h + 250, sw_, 820, layer)
        sheet.rect(x + (w - sw_) / 2 + 30, z + h + 280, sw_ - 60, 760, layer)


def _section_beyond(sheet: Sheet, bl: Building, axis: str, at: float, z: float) -> list[tuple[float, float, float]]:
    """What a section sees beyond its cut, room by room: the far wall's doors (frame, panels, handle) and windows
    (frame, sashes, sill), and the furniture and fittings standing between the cut and that wall, as elevation
    blocks. Looking west for a north-south cut (south on the left, as the section is laid out), north for an east-west
    cut (west on the left)."""
    far = "W" if axis == "x" else "N"
    seen: list[tuple[float, float, float]] = []  # (u0, u1, top above the floor) of each thing drawn
    span = (lambda q: (q.y0, q.y1)) if axis == "x" else (lambda q: (q.x0, q.x1))  # noqa: E731
    beyond = (lambda q, r: r.x0 - 1 <= q.x0 and q.cx < at) if axis == "x" else (lambda q, r: q.y1 <= r.y1 + 1 and q.cy > at)  # noqa: E731
    for room in bl.rooms:
        r = room.rect
        if not ((r.x0 < at < r.x1) if axis == "x" else (r.y0 < at < r.y1)) or room.occupancy in ("lift", "stair"):
            continue
        for o in bl.openings:  # the far wall's openings
            if o.side != far or not (o.room == room.name or _touches(o, r)):
                continue
            q = o.rect
            if (axis == "x" and not (abs(q.x1 - r.x0) < 300 or abs(q.x0 - r.x0) < 300)) or \
               (axis == "y" and not (abs(q.y0 - r.y1) < 300 or abs(q.y1 - r.y1) < 300)):
                continue
            u0, u1 = span(q)
            seen.append((u0, u1, o.sill + o.height if o.kind == "window" else o.height))
            if o.kind == "window":
                sheet.rect(u0, z + o.sill, u1 - u0, o.height, "A-ELEV")
                sheet.rect(u0 + 50, z + o.sill + 50, u1 - u0 - 100, o.height - 100, "A-ELEV-GLAZ")
                n = max(1, round((u1 - u0) / 600))
                for k in range(1, n):
                    sheet.line(u0 + (u1 - u0) * k / n, z + o.sill + 50, u0 + (u1 - u0) * k / n, z + o.sill + o.height - 50, "A-ELEV-GLAZ")
                sheet.line(u0 - 50, z + o.sill - 30, u1 + 50, z + o.sill - 30, "A-ELEV")  # sill
            else:
                sheet.rect(u0, z, u1 - u0, o.height, "A-ELEV")  # frame
                if o.kind == "door" and cadlib.place(sheet, "DOOR_-_PLAIN_36_IN_", u0 + 50, z, u1 - u0 - 100, o.height - 50, "A-ELEV", keep=False):
                    pass  # the DesignCenter door leaf in its frame
                elif o.kind == "door":
                    sheet.rect(u0 + 60, z, u1 - u0 - 120, o.height - 60, "A-ELEV")  # shutter
                    for z0_, z1_ in ((z + 200, z + o.height * 0.45), (z + o.height * 0.5, z + o.height - 260)):
                        sheet.rect(u0 + 180, z0_, u1 - u0 - 360, z1_ - z0_, "A-ELEV")  # panels
                    sheet.circle(u1 - 200, z + 1000, 30, "A-ELEV")  # handle
        items = [(f.kind, f.rect, f.z0, f.z1, "A-FURN" if f.joinery or f.kind in ("bed", "wardrobe", "desk", "side-table") else "A-FIXT")
                 for f in fixtures(bl) if f.room == room.name and f.kind not in ("mirror", "turn", "rail", "cistern", "car", "bike", "screen")]
        if room.occupancy == "living":
            heights = {"SOFA": ("sofa", 850), "CHAIR": ("armchair", 850), "TABLE": ("coffee-table", 450), "TV UNIT": ("tv-unit", 500)}
            items += [(heights[lb][0], q, 0.0, heights[lb][1], "A-FURN") for lb, q, _ in _living_group(bl, room) if lb in heights]
        if room.occupancy == "dining":  # the table, and the chairs on its far side (those nearer are cut away)
            items += [("table", q, 0.0, 750.0, "A-FURN") if k_ == "DINING-TABLE" else ("chair", q, 0.0, 900.0, "A-FURN")
                      for k_, q in _dining_pieces(bl, room) if k_ in ("DINING-TABLE", "DINING-CHAIR")]
        for kind, q, z0, z1, layer in items:
            if not beyond(q, r) or z1 - z0 < 50:
                continue
            u0, u1 = span(q)
            if u1 - u0 < 150:
                continue
            _elev_item(sheet, kind, u0, z + z0, u1 - u0, z1 - z0, layer, z)
            seen.append((u0, u1, z1 + (1070 if kind == "tv-unit" else 280 if kind in ("sink", "basin") else 0)))
        for f in fixtures(bl):  # parked cars seen from the side where they stand along the view
            if f.kind == "car" and f.room == room.name and beyond(f.rect, r):
                u0, u1 = span(f.rect)
                if u1 - u0 > 3000:
                    cu = (u0 + u1) / 2
                    _as_block(sheet, "CAR-SIDE", cu, z, lambda cu=cu: symbols.car_side(sheet, cu, z, min(4400.0, u1 - u0 - 400)))
                    seen.append((u0, u1, 1450.0))
    return seen


KEY_PLAN_MM = 44.0  # paper width kept for the key plan at the right of the title strip's first column


def _key_plan(sheet: Sheet, b: Building, room: Room, x0: float, y0: float, w: float, h: float) -> None:
    """A small plan of the whole floor with this sheet's room marked, drawn in the title strip as every room sheet in
    the reviewed interior sets carries it (docs/knowledge/PLAN_TYPE_STUDY.md, section 8)."""
    s, fp = sheet.scale, b.footprint
    label = 3.5 * s
    k = min(w / fp.w, (h - label) / fp.h)
    ox, oy = x0 + (w - fp.w * k) / 2, y0 + label
    P = lambda x, y: (ox + (x - fp.x0) * k, oy + (y - fp.y0) * k)
    sheet.rect(*P(fp.x0, fp.y0), fp.w * k, fp.h * k, "A-TITLE")
    for r_ in b.rooms:
        sheet.rect(*P(r_.rect.x0, r_.rect.y0), r_.rect.w * k, r_.rect.h * k, "A-TITLE")
    q = room.rect
    (ax, ay), (cx, cy) = P(q.x0, q.y0), P(q.x1, q.y1)
    side = getattr(sheet, "key_side", None)  # an elevation sheet: the wall it views is marked, with the viewing arrow
    if side in ("N", "S", "E", "W"):
        mx, my = (ax + cx) / 2, (ay + cy) / 2
        dx, dy = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[side]
        wx, wy = (mx, cy if side == "N" else ay) if dx == 0 else (cx if side == "E" else ax, my)
        for off in (-0.35 * s, 0.0, 0.35 * s):  # the viewed wall drawn heavy: three parallel lines
            sheet.line(*((ax, wy + off, cx, wy + off) if dx == 0 else (wx + off, ay, wx + off, cy)), "A-TITLE")
        sheet.line(mx, my, wx - dx * 0.8 * s, wy - dy * 0.8 * s, "A-TITLE")
        nx, ny = -dy, dx
        sheet.polyline([(wx - dx * 0.8 * s, wy - dy * 0.8 * s), (wx - dx * 3.2 * s + nx * 1.1 * s, wy - dy * 3.2 * s + ny * 1.1 * s),
                        (wx - dx * 3.2 * s - nx * 1.1 * s, wy - dy * 3.2 * s - ny * 1.1 * s)], "A-TITLE")
    else:
        sheet.line(ax, ay, cx, cy, "A-TITLE")  # the room crossed through, the usual key-plan mark
        sheet.line(ax, cy, cx, ay, "A-TITLE")
    sheet.fit_text(x0 + w / 2, y0, f"KEY PLAN - {room.name.upper()}", 1.8, w, "A-TITLE", "center")


DEITY = {"N": "KUBERA", "NE": "ISHANYA (WATER)", "E": "INDRA", "SE": "AGNI (FIRE)", "S": "YAMA",
         "SW": "NAIRUTYA (EARTH)", "W": "VARUNA", "NW": "VAYU (AIR)", "C": "BRAHMASTHAN (SPACE)"}


def _vastu(b: Building, north_deg: float) -> Sheet:
    """Vastu Purusha Mandala (3 x 3) over the plan, with the room-by-zone findings."""
    sheet = Sheet("vastu-analysis", "VASTU ANALYSIS (TRADITIONAL GUIDANCE)", 100)
    s = sheet.scale
    m = Mandala(b.footprint, north_deg)
    for r in b.rooms:
        sheet.rect(r.rect.x0, r.rect.y0, r.rect.w, r.rect.h, "A-WALL")
        sheet.fit_text(r.rect.cx, r.rect.cy + 1 * s, r.name.upper(), 2.0, r.rect.w - 2 * s, "A-ANNO", "center")
    fp = b.footprint
    sheet.rect(fp.x0, fp.y0, fp.w, fp.h, "A-WALL")
    he, hn = m.half_e, m.half_n
    for k in (-1, 1):  # grid lines at one third of each true axis
        sheet.dashed(*m.plan(k * he / 3, -hn), *m.plan(k * he / 3, hn), "A-ANNO", 3, 1.5)
        sheet.dashed(*m.plan(-he, k * hn / 3), *m.plan(he, k * hn / 3), "A-ANNO", 3, 1.5)
    for (col, row), zone in CELLS.items():
        x, y = m.plan(col * he * 2 / 3, row * hn * 2 / 3 + hn / 3 - 9 * s)  # near the cell's north edge, clear of room names
        sheet.text(x, y + 2 * s, zone, 3.5, "A-SECT", "center")
        sheet.fit_text(x, y - 1.5 * s, DEITY[zone], 1.8, he * 2 / 3 - 2 * s, "A-SECT", "center")
    # true-north arrow
    ax, ay = fp.x0 - 15 * s, fp.y1 - 10 * s
    nx, ny = m.north
    sheet.circle(ax, ay, 6 * s, "A-ANNO")
    sheet.line(ax - nx * 6 * s, ay - ny * 6 * s, ax + nx * 6 * s, ay + ny * 6 * s, "A-ANNO")
    sheet.text(ax + nx * 8.5 * s, ay + ny * 8.5 * s - 1.5 * s, "N", 3.5, "A-ANNO", "center")
    sheet.text(ax, ay - 10 * s, f"TRUE N {north_deg:g} DEG", 2.0, "A-ANNO", "center")
    rows = [[f["subject"], f["rule"].replace("vastu: ", ""), str(f["measured"]), "OK" if f["status"] == "pass" else "REVIEW"]
            for f in check_vastu(b, north_deg)]
    bottom = _table(sheet, fp.x1 + 12 * s, fp.y1, "VASTU FINDINGS", [("ITEM", 26), ("RULE", 62), ("FOUND", 36), ("STATUS", 16)], rows)
    _notes(sheet, fp.x1 + 12 * s, bottom - 8 * s, [
        "VASTU SHASTRA IS TRADITIONAL GUIDANCE, NOT A BUILDING CODE OR ENGINEERING RULE.",
        "ZONES: 3 x 3 VASTU PURUSHA MANDALA ON THE FOOTPRINT; ROOM ZONE = ZONE OF ITS CENTROID.",
        "RULES AND SOURCES: data/standards.json (vastu). SOURCES DISAGREE ON TOILETS AND ENTRANCES.",
    ])
    return sheet


def _finish_tables(b: Building) -> tuple[list, list[str]]:
    """Room finishes and joinery quantities from the shared fixture model."""
    fin = standards_data()["interiors"]["finishes"]
    rows = []
    for r in b.rooms:
        if r.occupancy in ("bathroom", "toilet"):
            rows.append([r.name, "ANTI-SKID CERAMIC", f"GLAZED TILE TO +{fin['wet_tile_dado_mm']}", "PAINT ABOVE DADO", f"MR FALSE CEILING +{fin['wet_false_ceiling_mm']}"])
        elif r.occupancy == "kitchen":
            rows.append([r.name, "VITRIFIED TILE", f"SKIRTING {fin['skirting_mm']}; BACKSPLASH TILE", "WASHABLE EMULSION", f"FALSE CEILING +{fin['wet_false_ceiling_mm']}"])
        else:
            rows.append([r.name, "VITRIFIED TILE", f"SKIRTING {fin['skirting_mm']}", "ACRYLIC EMULSION", f"GYPSUM BOARD +{b.ceiling:.0f}"])
    joinery = [f for f in fixtures(b) if f.joinery]
    jrows = []
    for i, f in enumerate(joinery, 1):
        length, depth = max(f.rect.w, f.rect.h), min(f.rect.w, f.rect.h)
        jrows.append([f"J{i:02d}", f.room, f.label, f"{length:.0f}", f"{depth:.0f}", f"{f.z1 - f.z0:.0f}", f"+{f.z0:.0f}"])
    total = sum(max(f.rect.w, f.rect.h) for f in joinery) / 1000
    jrows.append(["", "", "TOTAL RUNNING LENGTH", f"{total:.2f} m", "", "", ""])
    tables = [("ROOM FINISH SCHEDULE", [("ROOM", 40), ("FLOOR", 40), ("SKIRTING / DADO", 56), ("WALLS", 40), ("CEILING", 46)], rows),
              ("JOINERY SCHEDULE", [("MARK", 14), ("ROOM", 36), ("ITEM", 50), ("LENGTH", 20), ("DEPTH", 18), ("HEIGHT", 18), ("FROM FFL", 20)], jrows)]
    return tables, [
        "KITCHEN AND SANITARY HEIGHTS FROM data/standards.json (interiors); DADO, SKIRTING AND FALSE-CEILING LEVELS ARE OFFICE DEFAULTS.",
        "SHUTTERS DRAWN AT 600 MM MODULES; CONFIRM APPLIANCE AND SANITARYWARE SIZES AGAINST MANUFACTURER CUT-SHEETS.",
    ]


def _finish_schedule(b: Building, page: int = 0) -> Sheet:
    tables, notes = _finish_tables(b)
    return _paged_sheet("finish-schedule", "FINISH & JOINERY SCHEDULE", tables, page, notes)[0]


# --------------------------------------------------------------------------
# sheet set, frames and writers
# --------------------------------------------------------------------------

UNITS_NOTE = "UNITS mm"  # title-block units line; a generator that labels in feet-inches overrides it
DRAWN_LINE = "DRAWN: ARCHCAD (GENERATED)   CHECKED: -   APPROVED: -"   # a project may set its own sign-off line
SCALE_BAR_UNIT = "m"  # "ft" for a set dimensioned in feet-inches (bar in feet)


def _frame(sheet: Sheet, project: str, number: str, total: int, subtitle: str = "LEVEL 01 - SYNTHETIC BENCHMARK") -> None:
    """A3 frame and title block around the content at the sheet's scale."""
    s = sheet.scale
    content = sheet.bounds()
    landscape = content.w >= content.h * (FRAME_LANDSCAPE[0] - 20) / (FRAME_LANDSCAPE[1] - TITLE_STRIP - 20)
    fits = lambda w, h: content.w <= (w - 16) * s and content.h <= (h - TITLE_STRIP - 16) * s
    if not fits(*(FRAME_LANDSCAPE if landscape else FRAME_LANDSCAPE[::-1])) and fits(*(FRAME_LANDSCAPE[::-1] if landscape else FRAME_LANDSCAPE)):
        landscape = not landscape  # the aspect guess picked the orientation that does not fit
    elif fits(*FRAME_LANDSCAPE) and fits(*FRAME_LANDSCAPE[::-1]):  # both fit: the one the drawing fills best
        fill = lambda w, h: min((w - 16) * s / max(content.w, 1), (h - TITLE_STRIP - 16) * s / max(content.h, 1))  # noqa: E731
        landscape = fill(*FRAME_LANDSCAPE) >= fill(*FRAME_LANDSCAPE[::-1])
    fw, fh = FRAME_LANDSCAPE if landscape else FRAME_LANDSCAPE[::-1]
    fw, fh = fw * s, fh * s
    area_h = fh - TITLE_STRIP * s
    if content.w > fw - 16 * s or content.h > area_h - 16 * s:
        raise SheetFitError(f"{sheet.name}: content {content.w:.0f}x{content.h:.0f} does not fit A3 at 1:{s}")
    x0 = round(content.cx - fw / 2)  # whole mm: line endpoints are stored rounded, the frame must match
    y0 = round(content.cy - (area_h / 2 + TITLE_STRIP * s))
    sheet.frame = Rect(x0, y0, x0 + fw, y0 + fh)
    sheet.rect(x0, y0, fw, fh, "A-TITLE")
    ty = y0 + TITLE_STRIP * s
    sheet.line(x0, ty, x0 + fw, ty, "A-TITLE")
    cols = [x0 + fw * 0.42, x0 + fw * 0.78, x0 + fw * 0.89]
    for cx in cols:
        sheet.line(cx, y0, cx, ty, "A-TITLE")
    pad = 3 * s
    edges = [x0] + cols + [x0 + fw]
    width = [edges[i + 1] - edges[i] - 2 * pad for i in range(4)]
    if sheet.key:  # a room sheet: the key plan takes the right end of the first column
        key_w = KEY_PLAN_MM * s
        sheet.line(cols[0] - key_w - pad, y0, cols[0] - key_w - pad, ty, "A-TITLE")
        _key_plan(sheet, *sheet.key, cols[0] - key_w, y0 + 2 * s, key_w - pad, (TITLE_STRIP - 4) * s)
        width[0] -= key_w + pad
    sheet.fit_text(x0 + pad, ty - 9 * s, project.upper(), 4.0, width[0], "A-TITLE")
    sheet.fit_text(x0 + pad, ty - 16 * s, subtitle, 2.5, width[0], "A-TITLE")
    sheet.fit_text(x0 + pad, y0 + 4 * s, DISCLAIMER, 2.0, width[0], "A-DISCLAIMER")
    sheet.fit_text(cols[0] + pad, ty - 9 * s, sheet.title, 4.0, width[1], "A-TITLE")
    sheet.fit_text(cols[0] + pad, y0 + 4 * s, f"REV {REVISION}   {ISSUE_STATUS}   DATE {date.today().isoformat()}   {UNITS_NOTE}".rstrip(), 2.2, width[1], "A-TITLE")
    sheet.fit_text(cols[0] + pad, y0 + 10 * s, DRAWN_LINE, 2.0, width[1], "A-TITLE")
    # scale bar: two segments of a round length, at most about 30 mm on paper
    bar_unit = getattr(sheet, "bar_unit", SCALE_BAR_UNIT)    # a detail sheet in mm overrides the set's unit
    unit = {"ft": 304.8, "mm": 1.0}.get(bar_unit, 1000.0)    # model mm per bar unit
    steps = {1.0: (10, 20, 50, 100, 200, 250, 500), 304.8: (1, 2, 4, 5, 10, 20, 50)}.get(unit, (0.1, 0.2, 0.25, 0.5, 1, 2, 5, 10, 20))
    seg = max((v for v in steps if 2 * v * unit / s <= 22), default=steps[0])   # bar + unit clear of the cell divider
    bx, by = cols[1] + pad, y0 + 4 * s
    nts = getattr(sheet, "nts", False)              # schematic (riser diagram): no scale bar, scale reads NTS
    nobar = nts or getattr(sheet, "no_bar", False)  # "AS SHOWN" sheets carry a bar per view instead
    for k in range(0 if nobar else 2):
        sheet.rect(bx + k * seg * unit, by, seg * unit, 1.2 * s, "A-TITLE")
        if k == 0:
            sheet.line(bx, by + 0.6 * s, bx + seg * unit, by + 0.6 * s, "A-TITLE")
    for k in range(0 if nobar else 3):
        sheet.text(bx + k * seg * unit, by + 2 * s, f"{k * seg:g}", 1.8, "A-TITLE", "center")
    if not nobar:
        sheet.text(bx + 2 * seg * unit + 1.5 * s, by, bar_unit, 1.8, "A-TITLE")
    sheet.fit_text(cols[1] + pad, ty - 9 * s, "SCALE", 2.0, width[2], "A-TITLE")
    sheet.fit_text(cols[1] + pad, ty - 18 * s, "NTS" if nts else getattr(sheet, "scale_text", f"1:{s} @ A3"), 3.5, width[2], "A-TITLE")
    sheet.fit_text(cols[2] + pad, ty - 9 * s, "SHEET", 2.0, width[3], "A-TITLE")
    sheet.fit_text(cols[2] + pad, ty - 18 * s, f"{number}/{total:02d}", 3.5, width[3], "A-TITLE")


# Standard drawing scales tried in order when content does not fit A3.
STANDARD_SCALES = (20, 25, 50, 75, 100, 125, 200, 250, 300, 500)
_SCALE_FLOOR: dict[str, int] = {}


GENERAL_NOTES = [
    "1. ALL DIMENSIONS ARE IN THE UNITS SHOWN ON EACH SHEET. DO NOT SCALE THE DRAWINGS; WRITTEN DIMENSIONS GOVERN.",
    "2. DIMENSIONS ARE TO STRUCTURAL (UNFINISHED) FACES UNLESS NOTED. LEVELS ARE IN METRES FROM FFL +0.000.",
    "3. READ WITH THE STRUCTURAL, ELECTRICAL, PLUMBING AND HVAC SHEETS OF THIS SET; REPORT ANY DISCREPANCY BEFORE WORK.",
    "4. WALLS: 230 EXTERNAL AND 115 INTERNAL BRICKWORK UNLESS NOTED; 12 INTERNAL AND 20 EXTERNAL CEMENT PLASTER.",
    "5. WET AREAS: FLOOR SUNK AND WATERPROOFED, LAID TO FALL 1:100 TO THE FLOOR TRAP; DADO TILE TO THE HEIGHT SHOWN.",
    "6. LINTEL LEVEL +2.100 AND SILL LEVELS AS PER THE DOOR AND WINDOW SHEET; CHAJJA 600 OVER EVERY OUTER OPENING.",
    "7. STRUCTURAL MEMBER SIZES, FOUNDATIONS AND REINFORCEMENT ARE BY THE STRUCTURAL ENGINEER.",
    "8. GENERATED COORDINATION SET: NOT FOR CONSTRUCTION, NOT CHECKED FOR CODE COMPLIANCE.",
]
ABBREVIATIONS = [("GF / FF", "GROUND / FIRST FLOOR"), ("FFL", "FINISHED FLOOR LEVEL"), ("GL", "GROUND LEVEL"), ("TOS", "TOP OF SLAB"), ("CH", "CEILING HEIGHT"),
                 ("CLR HT", "CLEAR HEIGHT"), ("RCC", "REINFORCED CEMENT CONCRETE"), ("PCC", "PLAIN CEMENT CONCRETE"),
                 ("DPC", "DAMP-PROOF COURSE"), ("RWP", "RAINWATER PIPE"), ("OHT", "OVERHEAD TANK"), ("D / W", "DOOR / WINDOW MARK"),
                 ("NOS", "NUMBERS"), ("THK", "THICK"), ("DIA", "DIAMETER"), ("MS", "MILD STEEL"), ("uPVC", "UNPLASTICISED PVC")]


def _list_sheets(sheets: list[Sheet]) -> list[Sheet]:
    """Drawing-list continuation sheets for the rows the cover sheet has no room for (more than 102 drawings)."""
    short = {"GROUND FLOOR - ": "GF - ", "FIRST FLOOR - ": "FF - ", "SECOND FLOOR - ": "SF - "}
    rows = [[sh.number, next((v + sh.title[len(k):] for k, v in short.items() if sh.title.startswith(k)), sh.title), f"1:{sh.scale}"]
            for sh in sheets][3 * 34:]
    out = []
    for n, start in enumerate(range(0, len(rows), 3 * 34)):
        sheet = Sheet(f"drawing-list-{n + 2}", f"DRAWING LIST (CONTINUED, PART {n + 2})", 100)
        x = 0.0
        for k in range(3):
            chunk = rows[start + k * 34:start + (k + 1) * 34]
            if chunk:
                _table(sheet, x, 0, "DRAWING LIST (CONTINUED)", [("NO", 14), ("TITLE", 50), ("SCALE", 14)], chunk)
                x += 84 * sheet.scale
        out.append(sheet)
    return out


def _cover_sheet(sheets: list[Sheet]) -> Sheet:
    """Cover sheet: the drawing list (number, title, scale), general notes, the symbols used and abbreviations."""
    sheet = Sheet("cover-sheet", "COVER SHEET - DRAWING LIST, GENERAL NOTES & LEGEND", 100)
    s = sheet.scale
    short = {"GROUND FLOOR - ": "GF - ", "FIRST FLOOR - ": "FF - ", "SECOND FLOOR - ": "SF - "}  # room for the full title
    rows = [[sh.number, next((v + sh.title[len(k):] for k, v in short.items() if sh.title.startswith(k)), sh.title), f"1:{sh.scale}"]
            for sh in sheets]
    per = 34
    chunks = [rows[i:i + per] for i in range(0, len(rows), per)]
    tw = 120 if len(chunks) <= 2 else 78
    x = 0.0
    for k, chunk in enumerate(chunks[:3]):  # a long set continues on drawing-list sheets (_list_sheets)
        _table(sheet, x, 0, "DRAWING LIST" if k == 0 else "DRAWING LIST (CONTINUED)", [("NO", 14), ("TITLE", tw - 28), ("SCALE", 14)], chunk)
        x += (tw + 6) * s
    if len(chunks) > 3:
        sheet.text(0, -(per + 4) * 5 * s, "DRAWING LIST CONTINUES ON THE FOLLOWING LIST SHEETS", 2.5, "A-ANNO")
    # general notes
    sheet.text(x, 3 * s, "GENERAL NOTES", 3.5, "A-SCHED")
    y = -4 * s
    for line in GENERAL_NOTES:
        words, cur = line.split(), ""
        for w in words:  # wrap at about 62 characters
            if len(cur) + len(w) + 1 > 62:
                sheet.text(x, y, cur, 1.8, "A-ANNO")
                y -= 3.6 * s
                cur = "   " + w
            else:
                cur = (cur + " " + w).strip() if cur.strip() else cur + w
        sheet.text(x, y, cur, 1.8, "A-ANNO")
        y -= 4.6 * s
    # legend of symbols
    y -= 4 * s
    sheet.text(x, y, "SYMBOLS", 3.5, "A-SCHED")
    y -= 8 * s
    lx = x + 6 * s
    sheet.circle(lx, y, 3 * s, "A-GRID"); sheet.text(lx, y - 1.2 * s, "A", 2.5, "A-GRID", "center")
    sheet.text(x + 16 * s, y - 1 * s, "STRUCTURAL GRID LINE", 1.8, "A-ANNO")
    y -= 8 * s
    sheet.circle(lx, y, 3 * s, "A-SECT"); sheet.line(lx - 3 * s, y, lx + 3 * s, y, "A-SECT")
    sheet.text(lx, y + 0.5 * s, "A", 1.8, "A-SECT", "center"); sheet.text(lx, y - 2.4 * s, "A-05", 1.8, "A-SECT", "center")
    sheet.text(x + 16 * s, y - 1 * s, "SECTION MARK: LETTER OVER THE SHEET IT IS DRAWN ON", 1.8, "A-ANNO")
    y -= 8 * s
    sheet.polyline([(lx - 1.5 * s, y + 1.5 * s), (lx + 1.5 * s, y + 1.5 * s), (lx, y)], "A-ANNO-LEVL")
    sheet.line(lx - 4 * s, y, lx + 4 * s, y, "A-ANNO-LEVL")
    sheet.text(x + 16 * s, y - 1 * s, "LEVEL MARK (METRES FROM FFL +0.000)", 1.8, "A-ANNO")
    y -= 8 * s
    sheet.rect(lx - 3 * s, y - 1.5 * s, 6 * s, 3.5 * s, "A-ROOM-NUMB"); sheet.text(lx, y - 0.7 * s, "01", 2.0, "A-ROOM-NUMB", "center")
    sheet.text(x + 16 * s, y - 1 * s, "ROOM NUMBER (SEE THE ROOM SCHEDULE)", 1.8, "A-ANNO")
    y -= 8 * s
    sheet.text(lx, y - 1 * s, "D01  W01", 2.0, "A-DOOR-IDEN", "center")
    sheet.text(x + 16 * s, y - 1 * s, "DOOR / WINDOW MARK (SEE THE DOOR AND WINDOW SHEET)", 1.8, "A-ANNO")
    y -= 8 * s
    _hatch_region(sheet, Rect(lx - 4 * s, y - 2 * s, lx + 4 * s, y + 2 * s), [], 1.6 * s, "A-WALL-PATT")
    sheet.rect(lx - 4 * s, y - 2 * s, 8 * s, 4 * s, "A-WALL")
    sheet.text(x + 16 * s, y - 1 * s, "BRICK WALL IN SECTION / CUT IN PLAN", 1.8, "A-ANNO")
    # abbreviations
    y -= 10 * s
    sheet.text(x, y, "ABBREVIATIONS", 3.5, "A-SCHED")
    y -= 6 * s
    half = (len(ABBREVIATIONS) + 1) // 2
    for i, (a, b) in enumerate(ABBREVIATIONS):
        cx_, yy = x + (i // half) * 56 * s, y - (i % half) * 3.8 * s
        sheet.text(cx_, yy, a, 1.8, "A-ANNO")
        sheet.text(cx_ + 14 * s, yy, b, 1.8, "A-ANNO")
    return sheet


def build_sheets(spec: dict[str, Any]) -> list[Sheet]:
    """Create the coordinated sheet set from one validated model.

    Each sheet is drawn at its preferred scale; if it does not fit A3 it is
    rebuilt at the next standard scale (as a drafter would switch 1:50 to 1:75).
    """
    first = (spec.get("levels") or [spec])[0]
    _DISPLAY["ft"] = (first.get("project") or spec.get("project") or {}).get("display_units") == "ft-in"
    _MULTI["levels"] = bool(spec.get("levels"))
    _MULTI["top"] = max((float(lv["storeys"][0].get("elevation_mm", 0)) for lv in (spec.get("levels") or [spec])), default=0.0)
    _MULTI["cuts"] = None
    if spec.get("levels"):  # one pair of cuts for every floor's plan and the sections: chosen on a typical floor
        typical = load_building(spec["levels"][min(1, len(spec["levels"]) - 1)])
        _MULTI["cuts"] = (typical.footprint, section_cuts(typical))
    if spec.get("levels"):
        groups = []
        for i, level in enumerate(spec["levels"]):
            b, builders = _level_builders(level, envelope=False)
            label = level["storeys"][0]["name"].upper()
            groups += [(b, f, f"l{i}-", f"{label} - ") for f in builders]
        stack = [load_building(lv) for lv in spec["levels"]]
        groups += [(stack[0], f, "", "") for f in _envelope_builders(stack)]  # one section / elevation set, all floors
        b0 = load_building(spec["levels"][0])
        if any(r.occupancy == "stair" for r in b0.rooms):
            groups.append((b0, lambda: _stair_detail(b0), "", ""))
        top = load_building(spec["levels"][-1])
        groups.append((top, lambda: _terrace_plan(top), "", ""))
    else:
        b, builders = _level_builders(spec)
        groups = [(b, f, "", "") for f in builders]
        groups.append((b, lambda: _terrace_plan(b), "", ""))
    levels = spec.get("levels") or [spec]
    plot = (spec.get("site") or levels[0].get("site") or {}).get("plot")
    if plot:
        bs = groups[0][0]
        built = sum(lv["footprint"]["width_mm"] * lv["footprint"]["depth_mm"] for lv in levels) / 1e6
        groups.insert(0, (bs, lambda: _site_plan(bs, plot, built, len(levels)), "", ""))
    sheets = []
    try:
        for i, (b, build, prefix, title_prefix) in enumerate(groups, 1):
            while True:
                sheet = build()
                own = sheet.name
                sheet.name, sheet.title = prefix + own, title_prefix + sheet.title
                sheet.number = f"A-{i:02d}"
                try:
                    _frame(sheet, b.name, sheet.number, len(groups), *([title_prefix.rstrip(" -") + " - GENERATED PROJECT"] if title_prefix
                                                                       else [f"{b.storey_name.upper()} - GENERATED PROJECT"] if b.storey_name else []))
                    break
                except SheetFitError:
                    coarser = [x for x in STANDARD_SCALES if x > sheet.scale]
                    if not coarser:
                        raise
                    _SCALE_FLOOR[own] = coarser[0]
            sheet.native["display_ft"] = _DISPLAY["ft"]
            sheets.append(sheet)
        cover = _cover_sheet(sheets)  # the drawing list is the set's first sheet
        cover.number = "A-00"
        _frame(cover, groups[0][0].name, cover.number, len(groups), "GENERAL")
        cover.native["display_ft"] = _DISPLAY["ft"]
        lists = _list_sheets(sheets)
        for k, extra in enumerate(lists):  # A-00A, A-00B ... follow the cover
            extra.number = f"A-00{chr(65 + k)}"
            _frame(extra, groups[0][0].name, extra.number, len(groups), "GENERAL")
            extra.native["display_ft"] = _DISPLAY["ft"]
        sheets[:0] = [cover] + lists
    finally:
        _SCALE_FLOOR.clear()
    _fill_sheet_refs(sheets)
    return sheets


def _fill_sheet_refs(sheets: list[Sheet]) -> None:
    """Replace {sheet:<name>} placeholders with the target's sheet number (same level first)."""
    numbers = {sh.name: sh.number for sh in sheets}
    for sh in sheets:
        prefix = sh.name[: sh.name.index("-") + 1] if sh.name[:1] == "l" and sh.name[1:2].isdigit() else ""
        for i, e in enumerate(sh.entities):
            if e.kind == "TEXT" and str(e.values[3]).startswith("{sheet:"):
                name = str(e.values[3])[7:-1]
                v = list(e.values)
                v[3] = numbers.get(prefix + name) or numbers.get(name) or "-"
                sh.entities[i] = Entity(e.kind, tuple(v), e.layer)


def _terrace_plan(b: Building) -> Sheet:
    """Terrace (roof) plan of the top floor: parapet, falls to the rainwater outlets, the overhead tank on the wet core,
    the stair headroom (mumty) when there is a stair. Indicative: falls and outlets to be set by the consultant."""
    sheet = Sheet("terrace-plan", "TERRACE PLAN - PARAPET, FALLS, OUTLETS & TANK", 100)
    s, W, D, t = sheet.scale, b.footprint.x1, b.footprint.y1, b.exterior_wall  # the footprint starts at 0, 0
    sheet.rect(0, 0, W, D, "A-WALL")
    sheet.rect(t, t, W - 2 * t, D - 2 * t, "A-WALL")  # parapet inner face
    # one outlet per 40 m2 of roof (at least two), at the corners first; falls run from the middle to each outlet
    n = max(2, math.ceil(W * D / 1e6 / 40))
    corners = [(t + 250, t + 250), (W - t - 250, D - t - 250), (W - t - 250, t + 250), (t + 250, D - t - 250)]
    mids = [(W / 2, t + 250), (W / 2, D - t - 250)]
    cx, cy = W / 2, D / 2
    for k, (x, y) in enumerate((corners + mids)[:n], 1):
        sheet.circle(x, y, 75, "P-SAN")
        sheet.text(x + (1 if x < cx else -1) * 2 * s, y + (1 if y < cy else -1) * 2 * s, f"RWP-{k} 110 DIA",
                   1.8, "P-SAN-IDEN", "left" if x < cx else "right")
        ax, ay = cx + (x - cx) * 0.35, cy + (y - cy) * 0.35
        bx, by = cx + (x - cx) * 0.8, cy + (y - cy) * 0.8
        sheet.line(ax, ay, bx, by, "A-ANNO")
        ang = math.atan2(by - ay, bx - ax)
        for d in (0.45, -0.45):
            sheet.line(bx, by, bx - 2.5 * s * math.cos(ang + d), by - 2.5 * s * math.sin(ang + d), "A-ANNO")
    sheet.text(cx, cy + 2 * s, "FALL 1:100 TO OUTLETS", 2.0, "A-ANNO", "center")
    stair = next((r for r in b.rooms if r.occupancy == "stair"), None)
    if stair:  # stair headroom cabin over the stair core
        r = stair.rect
        ox0, oy0, ox1, oy1 = max(0.0, r.x0 - t), max(0.0, r.y0 - t), min(W, r.x1 + t), min(D, r.y1 + t)  # inside the parapet line
        sheet.rect(ox0, oy0, ox1 - ox0, oy1 - oy0, "A-WALL")
        sheet.rect(r.x0, r.y0, r.w, r.h, "A-WALL")
        sheet.fit_text(r.cx, r.cy + 1 * s, "MUMTY", 2.0, r.w - 2 * s, "A-ANNO", "center")
        sheet.fit_text(r.cx, r.cy - 3 * s, "STAIR HEADROOM", 1.8, r.w - 2 * s, "A-ANNO", "center")
    wet = [r for r in b.rooms if r.occupancy in ("bathroom", "toilet", "kitchen") and (stair is None or _overlap(r.rect, stair.rect) == 0)]
    if wet:  # overhead tank over the largest wet room
        r = max(wet, key=lambda q: q.area_m2)
        x0, y0 = r.rect.cx - 750, r.rect.cy - 750
        # slide towards the middle of the roof until clear of the outlets, the mumty and the parapet
        def clash(ax: float, ay: float) -> bool:
            box = Rect(ax - 1200, ay - 1200, ax + 2700, ay + 2700)
            return any(box.x0 < ox < box.x1 and box.y0 < oy < box.y1 for ox, oy in (corners + mids)[:n]) or (
                stair is not None and _overlap(Rect(ax - 300, ay - 300, ax + 1800, ay + 1800), stair.rect) > 0) or (
                ax < t + 300 or ay < t + 300 or ax + 1800 > W - t or ay + 1800 > D - t)
        for k in range(21):
            if not clash(x0, y0):
                break
            x0, y0 = x0 + (cx - 750 - x0) * 0.15, y0 + (cy - 750 - y0) * 0.15
        sheet.rect(x0, y0, 1500, 1500, "P-CW")
        sheet.line(x0, y0, x0 + 1500, y0 + 1500, "P-CW")
        sheet.line(x0, y0 + 1500, x0 + 1500, y0, "P-CW")
        sheet.text(x0 + 750, y0 + 1500 + 1.5 * s, "OHT 2000 L ON RCC PEDESTAL", 1.8, "P-CW-IDEN", "center")
    _dim_chain(sheet, "x", [0, W], -8 * s, 0)
    _dim_chain(sheet, "y", [0, D], -8 * s, 0)
    notes = ["NOTES", "1. PARAPET 230 THK, 1000 HIGH ABOVE FINISHED TERRACE, RCC COPING WITH DRIP.",
             "2. SCREED TO FALL 1:100; APP MEMBRANE TURNED UP 300 AT PARAPET; PROTECTIVE TILE.",
             "3. RWP 110 DIA uPVC TO THE RAINWATER HARVESTING PIT; 1 OUTLET PER 40 m2 (INDICATIVE).",
             "4. TANK SIZE AND PEDESTAL BY THE CONSULTANTS. NOT A CODE-COMPLIANCE CHECK."]
    for k, line in enumerate(notes):
        sheet.text(W + 12 * s, D - k * 5 * s, line, 2.0 if k == 0 else 1.8, "A-ANNO")
    return sheet


def _door_window_types(b: Building) -> Sheet:
    """Door and window types in elevation: one drawing per distinct size, with its mark, count and rooms."""
    sheet = Sheet("door-window-details", "DOOR & WINDOW TYPES - ELEVATIONS & SCHEDULE", 50)
    s = sheet.scale
    groups: dict[tuple[str, float, float, float, bool], list[Opening]] = {}
    for o in b.openings:
        if o.kind in ("door", "window") and o.width >= 400:
            groups.setdefault((o.kind, o.width, o.height, o.sill, o.exterior), []).append(o)
    x, Y, nd, nw = 0.0, 0.0, 0, 0
    row_w, row_h = 14000.0, 2600 + 30 * s  # wrap into rows so the sheet stays at 1:50
    for (kind, w, h, sill, outer), ops in sorted(groups.items(), key=lambda kv: (kv[0][0], -kv[0][1], kv[0][4])):
        if kind == "door":
            nd += 1
            mark = f"D{nd}"
        else:
            nw += 1
            mark = f"W{nw}"
        if x and x + w > row_w:
            x, Y = 0.0, Y - row_h
        z0 = Y + (sill if kind == "window" else 0)
        sheet.line(x - 300, Y, x + w + 300, Y, "A-GRND")  # finished floor
        sheet.rect(x, z0, w, h, "A-ELEV")  # frame
        if kind == "door":
            leaves = 2 if w >= 1200 else 1
            lw = (w - 100) / leaves
            for k in range(leaves):
                lx = x + 50 + k * lw
                sheet.rect(lx, Y, lw, h - 50, "A-ELEV")
                sheet.rect(lx + 120, Y + 300, lw - 240, h - 700, "A-ELEV-PATT")  # panel
                hx = lx + (lw - 120 if k == 0 else 120)
                sheet.line(hx, Y + 950, hx, Y + 1150, "A-ELEV")  # handle
        else:
            panes = max(1, round(w / 600))
            for k in range(1, panes):
                sheet.line(x + k * w / panes, z0 + 50, x + k * w / panes, z0 + h - 50, "A-ELEV")
            for k in range(panes):  # glazing: one diagonal per pane
                px = x + k * w / panes
                sheet.line(px + 130, z0 + 130, px + w / panes - 130, z0 + h - 130, "A-ELEV-GLAZ")
            sheet.line(x - 50, z0 - 50, x + w + 50, z0 - 50, "A-ELEV")  # sill
        _dim_chain(sheet, "x", [x, x + w], Y - 6 * s, Y)
        _dim_chain(sheet, "y", [Y, z0, z0 + h] if z0 > Y else [Y, Y + h], x - 6 * s, x)
        desc = (("TEAK FRAME, SOLID-CORE SHUTTER" if outer else "HARDWOOD FRAME, FLUSH SHUTTER") if kind == "door"
                else "LOUVRED GLASS VENTILATOR, EXHAUST CUT-OUT" if w <= 700 else "uPVC SLIDING, 5 mm GLASS, MS GRILL")
        lines = [f"{mark}  {length(w)} x {length(h)}" + (f", SILL {length(sill)}" if kind == "window" else ""),
                 f"{len(ops)} NOS - {desc}", "PLAN MARKS: " + ", ".join(sorted(o.name for o in ops)),
                 ", ".join(sorted({o.room.upper() for o in ops}))]  # (each plan mark belongs to exactly one type)
        for k, line in enumerate(lines):
            sheet.fit_text(x, Y - 14 * s - k * 4.5 * s, line, 1.8, max(w, 1500) + 2100, "A-ANNO")
        x += max(w, 1500) + 2400
    return sheet


def _superhatch(build: Callable[[], Sheet]) -> Callable[[], Sheet]:
    """The superhatch twin of a sheet builder: the same detailed drawing with every material filled (brick, RCC,
    wood, stone, fabric, glass, tile ...), as the owner's reference sheets render them. Named superhatch-<name>."""
    def run() -> Sheet:
        _SUPERHATCH["on"] = True
        try:
            sheet = build()
        finally:
            _SUPERHATCH["on"] = False
        sheet.name, sheet.title = "superhatch-" + sheet.name, sheet.title + " - SUPERHATCH"
        return sheet
    return run


def _both(builds: list[Callable[[], Sheet]]) -> list[Callable[[], Sheet]]:
    """Each builder followed by its superhatch twin: version 1 detailed CAD lines, version 2 with material fills."""
    return [f for build in builds for f in (build, _superhatch(build))]


def _envelope_builders(bs: list[Building]) -> list[Callable[[], Sheet]]:
    """Sections and elevations of the whole building (every floor stacked), cut where the ground floor's cuts fall."""
    out = _both([lambda l=label, a=axis, t=at, n=i + 1: _section(bs, l, a, t, n) for i, (label, axis, at) in enumerate(section_cuts(bs[0]))])
    return out + [lambda f=facade: _elevation(bs, f) for facade in "NSEW"]


def _level_builders(spec: dict[str, Any], envelope: bool = True) -> tuple[Building, list[Callable[[], Sheet]]]:
    """The sheet builders for one level (one storey's model); envelope=False leaves the sections and elevations to
    the whole-building set of a multi-storey project."""
    if "footprint" not in spec or not spec.get("rooms") or not spec.get("storeys"):
        raise ValueError("Benchmark spec requires footprint, rooms, and at least one storey")
    b = load_building(spec)
    builders = [lambda: _floor_plan(b)] + _both([lambda: _furniture_plan(b)]) + [lambda: _dimension_plan(b)]
    if envelope:
        builders += _envelope_builders([b])
    builders += [lambda fn=fn: fn(b) for fn in (_isometric, _framing, _electrical, _lighting, _rcp, _hvac, _plumbing, _detail)]
    builders += [lambda k=k: _schedule(b, k) for k in range(len(_pages(_schedule_tables(b))))]
    builders += [lambda k=k: _electrical_schedule(b, k) for k in range(len(_pages([("", DB_COLS, _electrical_rows(b))], 26)))]
    fixture_rows = len(plumbing(b)["fixtures"]) + 1
    builders += [lambda k=k: _plumbing_schedule(b, k) for k in range(len(_pages([("", [], [[]] * fixture_rows)], 30)))]
    builders += [lambda k=k: _hvac_schedule(b, k) for k in range(len(_pages(_hvac_tables(b)[0])))]
    builders += [lambda k=k: _finish_schedule(b, k) for k in range(len(_pages(_finish_tables(b)[0])))]
    builders += [lambda fn=fn: fn(b) for fn in (
                                                 _fire, _boq, _ceiling_details, _switch_schedule, _joinery_shop, _cutting_list, _bubble_diagram, _plumbing_iso, _flooring)]
    builders += _both([lambda r=r: _interior_elevations(b, r) for r in interior_rooms(b)])
    from archcad import feature_walls  # every wall of each bedroom and living room, and the wardrobe's joinery detail
    builders += _both([lambda r=r, k=k, sd=sd: feature_walls.wall_elevation(b, r, k, sd)
                       for r, k in feature_walls.feature_rooms(b) for sd in "NESW"])
    if any(f.kind == "wardrobe" for f in fixtures(b)):
        builders += _both([lambda k=k: feature_walls.wardrobe_detail(b, k) for k in (1, 2)])
    builders += _both([lambda r=r: feature_walls.room_ceiling(b, r) for r, _k in feature_walls.feature_rooms(b)])  # false ceiling: RCP + sections
    for r in interior_rooms(b):  # every bath (each distinct one): its detailed plan; every bath and kitchen: section + ceiling
        if r.occupancy in ("bathroom", "toilet"):
            builders += _both([lambda r=r: _toilet_detail(b, r)])
        builders += _both([lambda r=r: _bath_section_rcp(b, r)])
    builders.append(lambda: _door_window_types(b))
    site = spec.get("site") or {}
    if site.get("vastu"):
        builders.append(lambda: _vastu(b, float(site.get("north_deg", 0))))
    return b, builders


def save_dxf(sheet: Sheet, path: Path) -> None:
    """Write an ASCII DXF R12 file: editable lines, arcs, circles and text."""
    layers = sorted({entity.layer for entity in sheet.entities} | {"0"})
    out = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$INSUNITS", "70", "4",
           "9", "$TEXTSTYLE", "7", TEXT_STYLE, "0", "ENDSEC",
           "0", "SECTION", "2", "TABLES",
           "0", "TABLE", "2", "STYLE", "70", "1",
           "0", "STYLE", "2", TEXT_STYLE, "70", "0", "40", "0", "41", "0.9", "50", "0", "71", "0", "42", "2.5", "3", "romans.shx", "4", "",
           "0", "ENDTAB",
           "0", "TABLE", "2", "LAYER", "70", str(len(layers))]
    for layer in layers:
        out += ["0", "LAYER", "2", layer, "70", "0", "62", str(LAYER_COLORS.get(layer, 7)), "6", "CONTINUOUS"]
    out += ["0", "ENDTAB", "0", "ENDSEC"]
    # furniture and fixtures as blocks: one definition per distinct shape, an INSERT where each item stands
    member_of: dict[int, int] = {}
    defs: dict[tuple, str] = {}
    inserts: list[tuple[str, float, float, str]] = []
    block_out: list[str] = []
    for k, (kind, bx, by, start, end) in enumerate(sheet.native.get("blocks", [])):
        idx = block_members(sheet, start, end)
        geom = tuple((sheet.entities[i].kind, sheet.entities[i].layer, _shifted(sheet.entities[i].values, sheet.entities[i].kind, -bx, -by))
                     for i in idx)
        name = defs.get(geom)
        if name is None:
            name = f"{kind}-{len(defs) + 1:03d}"
            defs[geom] = name
            block_out += ["0", "BLOCK", "8", "0", "2", name, "70", "0", "10", "0", "20", "0", "30", "0", "3", name]
            for kind_, layer_, vals in geom:
                block_out += _dxf_entity(kind_, layer_, vals)
            block_out += ["0", "ENDBLK", "8", "0"]
        for i in idx:
            member_of[i] = k
        inserts.append((name, bx, by, sheet.entities[idx[0]].layer))
    out += ["0", "SECTION", "2", "BLOCKS"] + block_out + ["0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
    done: set[int] = set()
    order = sorted(range(len(sheet.entities)), key=lambda i: sheet.entities[i].kind != "SOLID")  # fills under the lines
    for i in order:
        ent = sheet.entities[i]
        if i in member_of:
            k = member_of[i]
            if k not in done:
                done.add(k)
                name, bx, by, layer = inserts[k]
                out += ["0", "INSERT", "8", layer, "2", name, "10", str(bx), "20", str(by), "30", "0"]
            continue
        out += _dxf_entity(ent.kind, ent.layer, ent.values)
    out += ["0", "ENDSEC", "0", "EOF"]
    path.write_text("\n".join(out) + "\n", encoding="ascii", errors="replace")


def _shifted(values: tuple, kind: str, dx: float, dy: float) -> tuple:
    v = list(values)
    v[0], v[1] = round(v[0] + dx, 3), round(v[1] + dy, 3)
    if kind == "LINE":
        v[2], v[3] = round(v[2] + dx, 3), round(v[3] + dy, 3)
    return tuple(v)


def _dxf_entity(kind: str, layer: str, x: tuple) -> list[str]:
    """One DXF R12 entity."""
    out = ["0", kind, "8", layer]
    if kind == "SOLID":  # R12 corner order 1, 2, 4, 3 (a triangle repeats its last corner)
        p = list(x) + [x[-1]] * (4 - len(x))
        for code, (px, py) in zip((10, 11, 12, 13), (p[0], p[1], p[3], p[2])):
            out += [str(code), str(px), str(code + 10), str(py), str(code + 20), "0"]
    elif kind == "LINE":
        out += ["10", str(x[0]), "20", str(x[1]), "30", "0", "11", str(x[2]), "21", str(x[3]), "31", "0"]
    elif kind == "CIRCLE":
        out += ["10", str(x[0]), "20", str(x[1]), "30", "0", "40", str(x[2])]
    elif kind == "ARC":
        out += ["10", str(x[0]), "20", str(x[1]), "30", "0", "40", str(x[2]), "50", str(x[3]), "51", str(x[4])]
    elif kind == "TEXT":
        value, align, rotation = str(x[3]).replace("\n", " "), x[4], x[5]
        # R12 text is ASCII: write AutoCAD's own codes, never '?' (cadkit audit: '?8 GI ROD')
        value = value.replace("Ø", "%%c").replace("⌀", "%%c").replace("°", "%%d").replace("±", "%%p")
        out += ["10", str(x[0]), "20", str(x[1]), "30", "0", "40", str(x[2]), "1", value, "7", TEXT_STYLE]
        if rotation:
            out += ["50", str(rotation)]
        if align != "left":
            out += ["72", "1" if align == "center" else "2", "11", str(x[0]), "21", str(x[1]), "31", "0"]
    return out


SVG_COLORS = {1: "#c0392b", 2: "#b7950b", 3: "#1e8449", 4: "#117a8b", 5: "#2c3e9e", 6: "#8e44ad", 7: "#111", 8: "#888"}


def save_svg(sheet: Sheet, path: Path) -> None:
    box = sheet.frame or sheet.bounds()
    sw = 0.25 * sheet.scale
    ty = lambda y: box.y1 - y  # SVG y grows downward
    shapes = []
    used: set[str] = set()
    for e in sheet.entities:  # superhatch fills first, under every line
        if e.kind == "SOLID":
            mat = e.layer[len("A-MATL-"):].lower()
            used.add(mat)
            pts = " ".join(f"{x - box.x0},{ty(y)}" for x, y in e.values)
            base = SUPERHATCH_MATERIALS.get(mat, ("#dddddd", ""))[0]  # a stroke of the base colour closes the seams between adjacent fill pieces
            seam = "" if mat in ("glass", "mirror") else f' stroke="{base}" stroke-width="{box.w / 2400 * 1.0:.3f}" stroke-linejoin="round"'
            shapes.append(f'<polygon points="{pts}" fill="url(#m-{mat})"{seam} shape-rendering="crispEdges"/>')
    for e in sheet.entities:
        v = e.values
        if e.kind == "SOLID":
            continue
        col = SVG_COLORS.get(LAYER_COLORS.get(e.layer, 7), "#111")
        width = sw * (0.5 if e.layer.endswith("PATT") else 2 if e.layer == "A-WALL" else 1)
        if e.kind == "LINE":
            shapes.append(f'<line x1="{v[0] - box.x0}" y1="{ty(v[1])}" x2="{v[2] - box.x0}" y2="{ty(v[3])}" stroke="{col}" stroke-width="{width}"/>')
        elif e.kind == "CIRCLE":
            shapes.append(f'<circle cx="{v[0] - box.x0}" cy="{ty(v[1])}" r="{v[2]}" fill="none" stroke="{col}" stroke-width="{width}"/>')
        elif e.kind == "ARC":
            a0, a1 = math.radians(v[3]), math.radians(v[4])
            sweep = (v[4] - v[3]) % 360
            x0, y0 = v[0] + v[2] * math.cos(a0), v[1] + v[2] * math.sin(a0)
            x1, y1 = v[0] + v[2] * math.cos(a1), v[1] + v[2] * math.sin(a1)
            shapes.append(f'<path d="M {x0 - box.x0} {ty(y0)} A {v[2]} {v[2]} 0 {1 if sweep > 180 else 0} 0 {x1 - box.x0} {ty(y1)}" fill="none" stroke="{col}" stroke-width="{width}"/>')
        elif e.kind == "TEXT":
            anchor = {"left": "start", "center": "middle", "right": "end"}[v[4]]
            rot = f' transform="rotate({-v[5]} {v[0] - box.x0} {ty(v[1])})"' if v[5] else ""
            shapes.append(f'<text x="{v[0] - box.x0}" y="{ty(v[1])}" font-family="Arial,sans-serif" font-size="{v[2]}" text-anchor="{anchor}" fill="{col}"{rot}>{html.escape(str(v[3]))}</text>')
    body = "\n".join(shapes)
    defs = "<defs>" + "".join(_svg_material(m) for m in sorted(used)) + "</defs>" if used else ""
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {box.w} {box.h}">{defs}<rect width="100%" height="100%" fill="white"/>{body}</svg>\n', encoding="utf-8")


# superhatch materials: base colour, then the texture drawn over it in one tile (model mm, real size)
SUPERHATCH_MATERIALS: dict[str, tuple[str, str]] = {
    "brick": ("#c97b5f", "brick"), "rcc": ("#b4b2ab", "speck"), "pcc": ("#c9c2b2", "speck"), "screed": ("#d8d1c2", "speck"),
    "paint": ("#f2ede4", ""), "texture": ("#e4d9c7", "speck"), "wood": ("#a8774f", "grain"), "veneer": ("#b98a5e", "grain"),
    "laminate": ("#e7ddcc", ""), "fluted": ("#9b6c45", "flute"), "fabric": ("#cfc2ad", "weave"), "linen": ("#f3efe7", ""),
    "marble": ("#ecebe6", "vein"), "stone": ("#d9d2c4", "vein"), "tile": ("#e1dbd0", ""), "granite": ("#55524d", "speck"),
    "glass": ("#cfe2e8", "glint"), "mirror": ("#dfe9ec", "glint"), "black": ("#2b2b2b", ""), "metal": ("#a9a9a6", ""),
    "gypsum": ("#f7f6f2", ""), "floor": ("#cdb594", "grain"), "rug": ("#bcae98", "weave"), "plant": ("#7d9a6a", ""),
    "water": ("#2f7f95", ""), "deck": ("#8a5a3b", "grain"),
}


def _svg_material(mat: str) -> str:
    """One SVG pattern: the material's colour and its texture, in real millimetres (so a 1:25 sheet shows real grain)."""
    base, tex = SUPERHATCH_MATERIALS.get(mat, ("#dddddd", ""))
    t = {"brick": (230, 75, '<path d="M0 0H230M0 37.5H230M115 0V37.5M0 37.5V75" stroke="#f2e2d6" stroke-width="6" fill="none"/>'),
         "speck": (60, 60, '<circle cx="12" cy="15" r="3" fill="#7a776f"/><circle cx="42" cy="38" r="2" fill="#8a867c"/>'
                           '<path d="M30 8l6 9h-12z" fill="#8f8a80"/><circle cx="20" cy="48" r="1.6" fill="#6f6c66"/>'),
         "grain": (120, 300, '<path d="M10 0C25 80 0 160 18 300M55 0C70 90 45 200 62 300M95 0C108 70 88 170 104 300" '
                             'stroke="#7c5536" stroke-width="3" fill="none" opacity="0.55"/>'),
         "flute": (45, 100, '<rect x="0" y="0" width="6" height="100" fill="#6e4a2e" opacity="0.6"/>'),
         "weave": (24, 24, '<circle cx="6" cy="6" r="2.2" fill="#a99a83"/><circle cx="18" cy="18" r="2.2" fill="#a99a83"/>'),
         "vein": (900, 900, '<path d="M60 0C200 220 120 420 330 600S520 820 560 900M700 0C640 180 760 330 690 520" '
                            'stroke="#a9a59c" stroke-width="5" fill="none" opacity="0.7"/>'),
         "glint": (400, 400, '<path d="M40 360L360 40M110 380L380 110" stroke="#ffffff" stroke-width="18" opacity="0.7"/>'),
         }.get(tex, (100, 100, ""))
    w, h, art = t
    alpha = ' fill-opacity="0.75"' if mat in ("glass", "mirror") else ""
    return (f'<pattern id="m-{mat}" patternUnits="userSpaceOnUse" width="{w}" height="{h}">'
            f'<rect width="{w}" height="{h}" fill="{base}"{alpha}/>{art}</pattern>')
