"""Drawing surface for the climate sheets. One list of primitives in paper millimetres (y down), written as SVG and as an AutoCAD DXF
(R12 ASCII, layers with colour and lineweight, text, polylines, solid poche). The same primitives serve the rendered, the AutoCAD-style
and the custom version: a Style decides colours, line weights, fills versus hatching and what is shown."""

import math
from xml.sax.saxutils import escape

from shapely import affinity
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Polygon, box
from shapely.ops import unary_union

PAPERS = {"A0": (1189, 841), "A1": (841, 594), "A2": (594, 420), "A3": (420, 297), "A4": (297, 210)}
FONT = "Segoe UI, Arial, Helvetica, sans-serif"
FONT_CAD = "Arial Narrow, Arial, Helvetica, sans-serif"


# ------------------------------------------------------------------ style
CAD_LAYERS = {  # name: (AutoCAD colour index, lineweight mm, line type)
    "A-WALL": (7, 0.70, "CONTINUOUS"), "A-WALL-HATCH": (8, 0.13, "CONTINUOUS"), "A-GLAZ": (5, 0.13, "CONTINUOUS"), "A-DOOR": (3, 0.25, "CONTINUOUS"),
    "A-AREA": (8, 0.13, "CONTINUOUS"), "A-ANNO-TEXT": (7, 0.18, "CONTINUOUS"), "A-ANNO-DIMS": (7, 0.13, "CONTINUOUS"), "A-ANNO-SYMB": (7, 0.25, "CONTINUOUS"),
    "A-ANNO-NPLT": (7, 0.25, "CONTINUOUS"), "A-ANNO-TTLB": (7, 0.50, "CONTINUOUS"), "A-ANNO-GRID": (9, 0.09, "DASHED"),
    "C-SUN": (2, 0.25, "CONTINUOUS"), "C-SUN-PATH": (2, 0.35, "CONTINUOUS"), "C-SUN-HATCH": (2, 0.09, "CONTINUOUS"), "C-SHADOW": (8, 0.09, "CONTINUOUS"),
    "C-SHADOW-OUT": (8, 0.18, "DASHED"), "C-SITE": (9, 0.13, "CONTINUOUS"), "C-NEIGH": (8, 0.35, "CONTINUOUS"), "C-AIR": (5, 0.35, "CONTINUOUS"),
    "C-AIR-WIND": (5, 0.25, "CONTINUOUS"), "C-AIR-STAG": (1, 0.09, "CONTINUOUS"), "C-DAYL": (3, 0.18, "CONTINUOUS"), "C-DAYL-HATCH": (3, 0.09, "CONTINUOUS"),
    "C-CHART": (7, 0.25, "CONTINUOUS"), "C-CHART-DATA": (1, 0.35, "CONTINUOUS"), "C-CHART-GRID": (9, 0.09, "CONTINUOUS"), "C-SECT-CUT": (7, 0.90, "CONTINUOUS"),
    "C-SECT-RAY": (2, 0.25, "DASHDOT"), "C-AXON": (7, 0.25, "CONTINUOUS"), "C-AXON-HATCH": (8, 0.09, "CONTINUOUS"), "0": (7, 0.25, "CONTINUOUS"),
}

RENDERED = {
    "paper": "#f4f1ea", "panel": "#ffffff", "ink": "#23262b", "ink2": "#6a7078", "ink3": "#a5aab1", "rule": "#d9d4c8", "accent": "#e8832a",
    "wall": "#2f3338", "wallfill": "#3b4046", "room": "#f6efe2", "room_alt": "#eadfc9", "glass": "#7fc4e4", "door": "#8a6a43", "neigh": "#c9c3b4", "neigh_edge": "#8f897a",
    "ground": "#dfe6d3", "sun": "#f2a30f", "sun_fill": "#ffd35a", "shadow": "#3d4a63", "air": "#1f7fd1", "air_out": "#d1561f", "air_in": "#1f7fd1", "stag": "#c43b3b",
    "df0": "#2e3a6e", "df1": "#2f7fb5", "df2": "#4fb893", "df3": "#c2d94e", "df4": "#f7d23c", "df5": "#f08a2c",
    "hot": "#d1561f", "cold": "#2f7fb5", "rain": "#2a6fb0", "comfort": "#6bbf8a", "green": "#6aa66a",
}
CAD = {
    "paper": "#ffffff", "panel": "#ffffff", "ink": "#000000", "ink2": "#444444", "ink3": "#8c8c8c", "rule": "#bfbfbf", "accent": "#000000",
    "wall": "#000000", "wallfill": "#000000", "room": "#ffffff", "room_alt": "#ffffff", "glass": "#000000", "door": "#000000", "neigh": "#ffffff", "neigh_edge": "#000000",
    "ground": "#ffffff", "sun": "#000000", "sun_fill": "#000000", "shadow": "#000000", "air": "#000000", "air_out": "#000000", "air_in": "#000000", "stag": "#000000",
    "df0": "#000000", "df1": "#000000", "df2": "#000000", "df3": "#000000", "df4": "#000000", "df5": "#000000",
    "hot": "#000000", "cold": "#000000", "rain": "#000000", "comfort": "#000000", "green": "#000000",
}
# zone fills: colour+opacity when rendered, hatching (angle deg, spacing mm, line weight) when drawn as a CAD sheet
ZONES = {
    "shadow": {"fill": ("shadow", 0.30), "hatch": (45, 1.1, 0.09)}, "shadow_dense": {"fill": ("shadow", 0.42), "hatch": (45, 0.7, 0.09)},
    "sun": {"fill": ("sun_fill", 0.75), "hatch": (135, 1.3, 0.13)}, "neigh": {"fill": ("neigh", 1.0), "hatch": (0, 2.2, 0.09)},
    "stag": {"fill": ("stag", 0.10), "hatch": (90, 1.6, 0.09)}, "glass": {"fill": ("glass", 0.55), "hatch": None},
    "room": {"fill": ("room", 1.0), "hatch": None}, "ground": {"fill": ("ground", 1.0), "hatch": None},
}
DEFAULT_SPEC = {
    "base": "cad", "paper": None, "orientation": "landscape", "scale": None, "line_weight": 1.0, "text_scale": 1.0, "labels": True, "colors": {},
    "dates": ["03-21", "06-21", "12-21"], "hours": [9, 12, 15], "wind_seasons": ["Jun-Sep", "Mar-May", "Dec-Feb"], "show": {},
    "airflow": {"color": None, "width": 1.0, "arrow": "filled", "show_stagnant": True, "show_pressure": True},
    "title_block": {"project": None, "client": "", "drawn_by": "ARCHITECT AI", "checked_by": "", "date": None, "revision": "A", "sheet_prefix": "CL", "location": None},
    "storey": None, "room": None, "overhang_mm": 600, "axon": {"yaw": 35, "pitch": 28}, "df_levels": [1, 2, 3, 5],
}


def merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


class Style:
    """Look of one sheet version. version: rendered | cad | custom (custom starts from spec['base'])."""

    def __init__(self, version, spec=None):
        self.version = version
        self.spec = merge(DEFAULT_SPEC, spec or {})
        base = "rendered" if version == "rendered" else "cad" if version == "cad" else (self.spec.get("base") if self.spec.get("base") in ("rendered", "cad") else "cad")
        self.mode = base
        self.fancy = base == "rendered"
        self.colors = dict(RENDERED if self.fancy else CAD)
        for k, v in (self.spec.get("colors") or {}).items():
            if isinstance(v, str) and v.startswith("#"):
                self.colors[k] = v
        af = self.spec.get("airflow") or {}
        if af.get("color"):
            for k in ("air", "air_in"):
                self.colors[k] = af["color"]
        self.lwm = float(self.spec.get("line_weight") or 1.0)
        self.tsm = float(self.spec.get("text_scale") or 1.0) * 1.45
        self.labels = self.spec.get("labels") is not False
        self.font = FONT if self.fancy else FONT_CAD

    def c(self, tok, default=None):
        return self.colors.get(tok, tok if (isinstance(tok, str) and tok.startswith("#")) else (default or "#000"))

    def lw(self, layer, mult=1.0):
        return max(0.05, CAD_LAYERS.get(layer, CAD_LAYERS["0"])[1] * self.lwm * mult * (1.0 if not self.fancy else 1.15))

    def show(self, key, default=True):
        v = (self.spec.get("show") or {}).get(key)
        return default if v is None else bool(v)


# ------------------------------------------------------------------ transforms
class Tf:
    """Model millimetres (y up) -> paper millimetres (y down): scale 1:`scale`, model point `centre` at paper point `at`, optional turn
    (degrees counter-clockwise, e.g. the north angle to put true north up)."""

    def __init__(self, scale, centre, at, rot=0.0):
        self.s = 1.0 / scale
        self.scale = scale
        self.cx, self.cy = centre
        self.ox, self.oy = at
        self.rot = rot

    def pt(self, p):
        x, y = p[0] - self.cx, p[1] - self.cy
        if self.rot:
            a = math.radians(self.rot)
            x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        return (self.ox + x * self.s, self.oy - y * self.s)

    def pts(self, ps):
        return [self.pt(p) for p in ps]

    def geom(self, g):
        if g is None or g.is_empty:
            return g
        if self.rot:
            g = affinity.rotate(g, self.rot, origin=(self.cx, self.cy))
        return affinity.affine_transform(g, [self.s, 0, 0, -self.s, self.ox - self.cx * self.s, self.oy + self.cy * self.s])

    def vec(self, v):
        x, y = v
        if self.rot:
            a = math.radians(self.rot)
            x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        return (x, -y)


def fit_scale(w_mm, h_mm, box_w, box_h, standard=(20, 25, 30, 40, 50, 60, 75, 80, 100, 125, 150, 200, 250, 300, 400, 500, 750, 1000, 1500, 2000)):
    for s in standard:
        if w_mm / s <= box_w and h_mm / s <= box_h:
            return s
    return standard[-1]


def hatch_lines(geom, angle_deg, spacing):
    """Parallel lines (shapely, paper mm) clipped to a polygon, angle measured counter-clockwise from the x axis."""
    if geom is None or geom.is_empty:
        return []
    minx, miny, maxx, maxy = geom.bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    r = math.hypot(maxx - minx, maxy - miny) / 2 + spacing
    a = math.radians(angle_deg)
    d = (math.cos(a), math.sin(a))
    n = (-d[1], d[0])
    out = []
    k = -int(r / spacing) - 1
    while k * spacing <= r + spacing:
        off = k * spacing
        p0 = (cx + n[0] * off - d[0] * r, cy + n[1] * off - d[1] * r)
        p1 = (cx + n[0] * off + d[0] * r, cy + n[1] * off + d[1] * r)
        seg = LineString([p0, p1]).intersection(geom)
        if not seg.is_empty:
            for g in (seg.geoms if hasattr(seg, "geoms") else [seg]):
                if g.geom_type == "LineString" and g.length > 0.05:
                    out.append(g)
        k += 1
    return out


def _polys(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    if hasattr(g, "geoms"):
        return [p for x in g.geoms for p in _polys(x)]
    return []


# ------------------------------------------------------------------ canvas
class Canvas:
    def __init__(self, w, h, style, title=""):
        self.w, self.h, self.st, self.title = float(w), float(h), style, title
        self.items = []
        self.defs = []
        self.notes = []

    # -- primitives
    def line(self, p, q, layer, lw=None, color=None, dash=None, op=1.0, cap="butt"):
        self.items.append({"k": "line", "p": p, "q": q, "layer": layer, "lw": lw or self.st.lw(layer), "color": color or self.st.c("ink"), "dash": dash, "op": op, "cap": cap})

    def pline(self, pts, layer, lw=None, color=None, closed=False, fill=None, fop=1.0, dash=None, op=1.0, cap="round", marker=None):
        pts = [(float(a), float(b)) for a, b in pts]
        if len(pts) < 2:
            return
        self.items.append({"k": "pl", "pts": pts, "layer": layer, "lw": lw or self.st.lw(layer), "color": color or self.st.c("ink"), "closed": closed, "fill": fill, "fop": fop,
                           "dash": dash, "op": op, "cap": cap, "marker": marker})

    def poly(self, geom, layer, fill=None, fop=1.0, stroke=None, lw=None, dash=None, solid_dxf=True, op=1.0):
        """A shapely (multi)polygon with holes. fill = colour or None; stroke = colour or None."""
        for p in _polys(geom):
            if p.area < 1e-6:
                continue
            self.items.append({"k": "poly", "poly": p, "layer": layer, "fill": fill, "fop": fop, "stroke": stroke, "lw": lw or self.st.lw(layer), "dash": dash, "solid": solid_dxf, "op": op})

    def circle(self, c, r, layer, fill=None, stroke=None, lw=None, fop=1.0):
        self.items.append({"k": "circ", "c": c, "r": r, "layer": layer, "fill": fill, "fop": fop, "stroke": stroke if (stroke or not fill) else None, "lw": lw or self.st.lw(layer)})

    def text(self, p, s, size, layer="A-ANNO-TEXT", anchor="start", bold=False, color=None, rot=0.0, italic=False, halo=None, op=1.0, base="alphabetic"):
        s = str(s)
        if not s:
            return
        # nothing on the sheet is smaller than 2.5 mm on A1 paper (scaled with the sheet for A2 / A3)
        size = max(size * self.st.tsm, 2.5 * max((self.w / 841.0) ** 0.5, 1.0))
        self.items.append({"k": "txt", "p": p, "s": s, "size": size, "layer": layer, "anchor": anchor, "bold": bold, "color": color or self.st.c("ink"), "rot": rot,
                           "italic": italic, "halo": halo, "op": op, "base": base})

    def image(self, href, x, y, w, h, op=1.0):
        self.items.append({"k": "img", "href": href, "x": x, "y": y, "w": w, "h": h, "op": op})

    def rect(self, x, y, w, h, layer, fill=None, stroke=None, lw=None, fop=1.0, r=0.0, shadow=False, dash=None):
        self.items.append({"k": "rect", "x": x, "y": y, "w": w, "h": h, "layer": layer, "fill": fill, "fop": fop, "stroke": stroke, "lw": lw or self.st.lw(layer), "r": r, "shadow": shadow, "dash": dash})

    def raw(self, svg, dxf_points=None):
        self.items.append({"k": "raw", "svg": svg})

    def group(self, name, items_fn, filter_id=None):
        self.items.append({"k": "g", "open": True, "id": name, "filter": filter_id})
        items_fn()
        self.items.append({"k": "g", "open": False})

    # -- helpers
    def zone(self, geom, kind, layer, lw_hatch=None):
        """Fill a shapely geometry (paper mm) as a zone: tint when rendered, hatch lines when CAD."""
        z = ZONES[kind]
        if geom is None or geom.is_empty:
            return
        if self.st.fancy or z["hatch"] is None:
            tok, op = z["fill"]
            self.poly(geom, layer, fill=self.st.c(tok), fop=op, stroke=None)
        else:
            ang, sp, w = z["hatch"]
            for p in _polys(geom):
                for ln in hatch_lines(p, ang, sp):
                    self.line(ln.coords[0], ln.coords[-1], layer, lw=w * self.st.lwm)

    def arrow(self, p, q, layer, lw=None, color=None, head=2.2, style="filled", dash=None, op=1.0):
        """A line from p to q with an arrow head at q."""
        color = color or self.st.c("ink")
        lw = lw or self.st.lw(layer)
        dx, dy = q[0] - p[0], q[1] - p[1]
        ln = math.hypot(dx, dy) or 1.0
        ux, uy = dx / ln, dy / ln
        hd = min(head, ln * 0.6)
        base = (q[0] - ux * hd, q[1] - uy * hd)
        self.line(p, base if style == "filled" else q, layer, lw=lw, color=color, dash=dash, op=op)
        w = hd * 0.38
        if style == "filled":
            self.pline([q, (base[0] - uy * w, base[1] + ux * w), (base[0] + uy * w, base[1] - ux * w)], layer, lw=lw * 0.5, color=color, closed=True, fill=color, op=op)
        else:
            self.pline([(q[0] - ux * hd - uy * w, q[1] - uy * hd + ux * w), q, (q[0] - ux * hd + uy * w, q[1] - uy * hd - ux * w)], layer, lw=lw, color=color, op=op)

    def ribbon(self, pts, layer, w0, w1, color, fop=0.8, head=None, outline=None, lw=0.18, smooth=3):
        """A flowing arrow: the centre line smoothed (Chaikin), drawn as a band whose width tapers from w0 to w1 (paper mm), ending
        in an arrowhead `head` wide. Rendered sheets fill it; CAD sheets draw its outline only (fill None)."""
        pts = [tuple(p) for p in pts]
        for _ in range(smooth):
            if len(pts) < 3:
                break
            out = [pts[0]]
            for a, b in zip(pts, pts[1:]):
                out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
            out.append(pts[-1])
            pts = out
        seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
        tot = sum(seg) or 1.0
        hl = min((head or w1 * 2.6) * 1.1, tot * 0.35)
        # cut the shaft where the head starts
        acc, shaft = 0.0, [pts[0]]
        for (a, b), s in zip(zip(pts, pts[1:]), seg):
            if acc + s >= tot - hl:
                f = (tot - hl - acc) / s if s else 0
                shaft.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
                break
            shaft.append(b)
            acc += s
        left, right = [], []
        acc = 0.0
        for i, p in enumerate(shaft):
            a = shaft[max(i - 1, 0)]
            b = shaft[min(i + 1, len(shaft) - 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln, dx / ln
            if i:
                acc += math.hypot(p[0] - shaft[i - 1][0], p[1] - shaft[i - 1][1])
            w = (w0 + (w1 - w0) * min(acc / max(tot - hl, 1e-6), 1.0)) / 2
            left.append((p[0] + nx * w, p[1] + ny * w))
            right.append((p[0] - nx * w, p[1] - ny * w))
        tip = pts[-1]
        e = shaft[-1]
        dx, dy = tip[0] - e[0], tip[1] - e[1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        hw = (head or w1 * 2.6) / 2
        poly = left + [(e[0] + nx * hw, e[1] + ny * hw), tip, (e[0] - nx * hw, e[1] - ny * hw)] + right[::-1]
        self.pline(poly, layer, closed=True, fill=color if self.st.fancy else None, fop=fop, color=outline or (color if self.st.fancy else self.st.c("ink")),
                   lw=lw if self.st.fancy else self.st.lw(layer, 0.6))

    def curve_arrow(self, pts, layer, lw, color, head=2.4, op=1.0, style="filled", dash=None):
        if len(pts) < 2:
            return
        body = pts[:-1] if style == "filled" else pts
        self.pline(body + [pts[-1]] if style != "filled" else pts[:-1], layer, lw=lw, color=color, op=op, dash=dash)
        # head from the last stretch of the curve (at least `head` long)
        q = pts[-1]
        j = len(pts) - 2
        while j > 0 and math.hypot(q[0] - pts[j][0], q[1] - pts[j][1]) < head * 0.7:
            j -= 1
        p = pts[j]
        self.arrow(p, q, layer, lw=lw, color=color, head=head, style=style, op=op)

    def dim(self, a, b, off, layer="A-ANNO-DIMS", text=None, size=2.0, side=1):
        """Aligned dimension between paper points a and b, the line offset `off` mm to the left of a->b (negative: right)."""
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        a2, b2 = (a[0] + nx * off, a[1] + ny * off), (b[0] + nx * off, b[1] + ny * off)
        e = 1.2 * (1 if off >= 0 else -1)
        self.line(a, (a2[0] + nx * e, a2[1] + ny * e), layer, lw=self.st.lw(layer))
        self.line(b, (b2[0] + nx * e, b2[1] + ny * e), layer, lw=self.st.lw(layer))
        self.line(a2, b2, layer, lw=self.st.lw(layer))
        for q in (a2, b2):  # architectural ticks
            ux, uy = dx / ln, dy / ln
            self.line((q[0] - (ux + nx) * 0.9, q[1] - (uy + ny) * 0.9), (q[0] + (ux + nx) * 0.9, q[1] + (uy + ny) * 0.9), layer, lw=self.st.lw(layer, 2.0))
        mid = ((a2[0] + b2[0]) / 2, (a2[1] + b2[1]) / 2)
        ang = math.degrees(math.atan2(dy, dx))
        if ang > 90 or ang < -90:
            ang += 180
        sgn = 1 if off >= 0 else -1
        self.text((mid[0] + nx * 0.8 * sgn, mid[1] + ny * 0.8 * sgn), text if text is not None else f"{ln:.0f}", size, layer, anchor="middle", rot=-ang)

    # -- output
    def svg(self):
        st = self.st
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{self.w:g}mm" height="{self.h:g}mm" viewBox="0 0 {self.w:g} {self.h:g}" '
                 f'font-family="{FONT if st.fancy else FONT_CAD}">']
        parts.append("<defs>" + "".join(self.defs) + self._std_defs() + "</defs>")
        parts.append(f'<rect width="{self.w:g}" height="{self.h:g}" fill="{st.c("paper")}"/>')
        for it in self.items:
            parts.append(self._svg_item(it))
        parts.append("</svg>")
        return "\n".join(parts)

    def _std_defs(self):
        if not self.st.fancy:
            return ""
        return ('<filter id="soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="0.4"/></filter>'
                '<filter id="softer" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2.2"/></filter>'
                '<filter id="card" x="-5%" y="-5%" width="110%" height="115%"><feDropShadow dx="0" dy="0.8" stdDeviation="1.3" flood-color="#40382a" flood-opacity="0.18"/></filter>'
                '<linearGradient id="skyg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f7d9a0"/><stop offset="1" stop-color="#f4f1ea"/></linearGradient>'
                '<linearGradient id="bandg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#23262b"/><stop offset="1" stop-color="#3b4046"/></linearGradient>'
                '<linearGradient id="glassg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#bfe6f5"/><stop offset="1" stop-color="#6ab5da"/></linearGradient>'
                '<radialGradient id="sung" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#fff2b8"/><stop offset="1" stop-color="#f2a30f"/></radialGradient>')

    def _dash(self, d):
        return f' stroke-dasharray="{d}"' if d else ""

    def _svg_item(self, it):
        k = it["k"]
        f = lambda v: f"{v:.3f}".rstrip("0").rstrip(".")  # noqa: E731
        if k == "line":
            sop = "" if it["op"] == 1 else f' stroke-opacity="{it["op"]}"'
            return (f'<line x1="{f(it["p"][0])}" y1="{f(it["p"][1])}" x2="{f(it["q"][0])}" y2="{f(it["q"][1])}" stroke="{it["color"]}" stroke-width="{f(it["lw"])}" '
                    f'stroke-linecap="{it["cap"]}"{self._dash(it["dash"])}{sop}/>')
        if k == "pl":
            pts = " ".join(f"{f(x)},{f(y)}" for x, y in it["pts"])
            tag = "polygon" if it["closed"] else "polyline"
            fill = it["fill"] or "none"
            extra = f' fill-opacity="{it["fop"]}"' if it["fill"] and it["fop"] != 1 else ""
            extra += f' stroke-opacity="{it["op"]}"' if it["op"] != 1 else ""
            return (f'<{tag} points="{pts}" fill="{fill}"{extra} stroke="{it["color"]}" stroke-width="{f(it["lw"])}" stroke-linecap="{it["cap"]}" stroke-linejoin="round"{self._dash(it["dash"])}/>')
        if k == "poly":
            p = it["poly"]
            d = ""
            for ring in [p.exterior] + list(p.interiors):
                c = list(ring.coords)
                d += "M" + " L".join(f"{f(x)},{f(y)}" for x, y in c[:-1]) + " Z "
            fill = it["fill"] or "none"
            stroke = it["stroke"]
            s = f' stroke="{stroke}" stroke-width="{f(it["lw"])}" stroke-linejoin="round"{self._dash(it["dash"])}' if stroke else ' stroke="none"'
            fo = f' fill-opacity="{it["fop"]}"' if it["fop"] != 1 else ""
            return f'<path d="{d.strip()}" fill="{fill}" fill-rule="evenodd"{fo}{s}/>'
        if k == "circ":
            fill = it["fill"] or "none"
            s = f' stroke="{it["stroke"]}" stroke-width="{f(it["lw"])}"' if it["stroke"] else ""
            fo = f' fill-opacity="{it["fop"]}"' if it["fop"] != 1 else ""
            return f'<circle cx="{f(it["c"][0])}" cy="{f(it["c"][1])}" r="{f(it["r"])}" fill="{fill}"{fo}{s}/>'
        if k == "rect":
            fill = it["fill"] or "none"
            s = f' stroke="{it["stroke"]}" stroke-width="{f(it["lw"])}"{self._dash(it["dash"])}' if it["stroke"] else ""
            fo = f' fill-opacity="{it["fop"]}"' if it["fop"] != 1 else ""
            flt = ' filter="url(#card)"' if it["shadow"] and self.st.fancy else ""
            return f'<rect x="{f(it["x"])}" y="{f(it["y"])}" width="{f(it["w"])}" height="{f(it["h"])}" rx="{f(it["r"])}" fill="{fill}"{fo}{s}{flt}/>'
        if k == "txt":
            x, y = it["p"]
            tr = f' transform="rotate({f(-it["rot"])} {f(x)} {f(y)})"' if it["rot"] else ""
            wt = ' font-weight="700"' if it["bold"] else ""
            st_ = ' font-style="italic"' if it["italic"] else ""
            halo = ""
            if it["halo"]:
                halo = f' stroke="{it["halo"]}" stroke-width="{f(it["size"] * 0.28)}" paint-order="stroke" stroke-linejoin="round"'
            op = f' fill-opacity="{it["op"]}"' if it["op"] != 1 else ""
            db = ' dominant-baseline="middle"' if it["base"] == "middle" else ""
            lines = it["s"].split("\n")
            if len(lines) == 1:
                return (f'<text x="{f(x)}" y="{f(y)}" font-size="{f(it["size"])}" text-anchor="{it["anchor"]}" fill="{it["color"]}"{op}{wt}{st_}{halo}{db}{tr}>{escape(it["s"])}</text>')
            tsp = "".join(f'<tspan x="{f(x)}" dy="{f(it["size"] * 1.25) if i else 0}">{escape(t)}</tspan>' for i, t in enumerate(lines))
            return f'<text x="{f(x)}" y="{f(y)}" font-size="{f(it["size"])}" text-anchor="{it["anchor"]}" fill="{it["color"]}"{op}{wt}{st_}{halo}{tr}>{tsp}</text>'
        if k == "img":
            return f'<image x="{f(it["x"])}" y="{f(it["y"])}" width="{f(it["w"])}" height="{f(it["h"])}" href="{it["href"]}" preserveAspectRatio="xMidYMid slice" opacity="{it["op"]}"/>'
        if k == "raw":
            return it["svg"]
        if k == "g":
            if it["open"]:
                flt = f' filter="url(#{it["filter"]})"' if it.get("filter") and self.st.fancy else ""
                return f'<g id="{it["id"]}"{flt}>'
            return "</g>"
        return ""

    # -- DXF (R12): layers, LINE, POLYLINE, CIRCLE, TEXT, SOLID. Paper millimetres, y up (flipped from the sheet)
    def dxf(self):
        H = self.h
        used = {"0"}
        ents = []

        def y(v):
            return H - v

        def num(v):
            return f"{v:.4f}"

        def lay(layer):
            used.add(layer)
            return layer

        for it in self.items:
            k = it["k"]
            if k == "line":
                if it["lw"] <= 0:
                    continue
                ents.append(f"0\nLINE\n8\n{lay(it['layer'])}\n10\n{num(it['p'][0])}\n20\n{num(y(it['p'][1]))}\n30\n0.0\n11\n{num(it['q'][0])}\n21\n{num(y(it['q'][1]))}\n31\n0.0\n")
            elif k == "pl":
                ents.append(self._dxf_pline(it["pts"], it["closed"], lay(it["layer"]), y, num))
            elif k == "poly":
                p = it["poly"]
                if it["fill"] and it["solid"]:
                    ents += self._dxf_solid(p, lay(it["layer"]), y, num)
                if it["stroke"] or not it["fill"]:
                    for ring in [p.exterior] + list(p.interiors):
                        ents.append(self._dxf_pline(list(ring.coords)[:-1], True, lay(it["layer"]), y, num))
            elif k == "circ":
                ents.append(f"0\nCIRCLE\n8\n{lay(it['layer'])}\n10\n{num(it['c'][0])}\n20\n{num(y(it['c'][1]))}\n30\n0.0\n40\n{num(it['r'])}\n")
            elif k == "rect":
                if it["stroke"] or it["fill"]:
                    x0, y0, w, h = it["x"], it["y"], it["w"], it["h"]
                    ents.append(self._dxf_pline([(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)], True, lay(it["layer"]), y, num))
            elif k == "txt":
                for i, ln in enumerate(it["s"].split("\n")):
                    ent = f"0\nTEXT\n8\n{lay(it['layer'])}\n10\n{num(it['p'][0])}\n20\n{num(y(it['p'][1]) - i * it['size'] * 1.25)}\n30\n0.0\n40\n{num(it['size'] * 0.72)}\n1\n{self._dxf_text(ln)}\n"
                    if it["rot"]:
                        ent += f"50\n{num(it['rot'])}\n"
                    if it["anchor"] != "start":
                        ent += f"72\n{1 if it['anchor'] == 'middle' else 2}\n11\n{num(it['p'][0])}\n21\n{num(y(it['p'][1]) - i * it['size'] * 1.25)}\n31\n0.0\n"
                    ents.append(ent)
        layers = ""
        for name in sorted(used):
            aci, lw, lt = CAD_LAYERS.get(name, CAD_LAYERS["0"])
            layers += f"0\nLAYER\n2\n{name}\n70\n0\n62\n{aci}\n6\n{'CONTINUOUS' if lt not in ('DASHED', 'DASHDOT') else lt}\n370\n{int(round(lw * 100))}\n"
        header = ("0\nSECTION\n2\nHEADER\n9\n$ACADVER\n1\nAC1009\n9\n$INSUNITS\n70\n4\n9\n$EXTMIN\n10\n0.0\n20\n0.0\n9\n$EXTMAX\n10\n"
                  f"{self.w:g}\n20\n{self.h:g}\n0\nENDSEC\n")
        tables = ("0\nSECTION\n2\nTABLES\n0\nTABLE\n2\nLTYPE\n70\n3\n"
                  "0\nLTYPE\n2\nCONTINUOUS\n70\n0\n3\nSolid line\n72\n65\n73\n0\n40\n0.0\n"
                  "0\nLTYPE\n2\nDASHED\n70\n0\n3\nDashed\n72\n65\n73\n2\n40\n6.0\n49\n4.0\n49\n-2.0\n"
                  "0\nLTYPE\n2\nDASHDOT\n70\n0\n3\nDash dot\n72\n65\n73\n4\n40\n9.0\n49\n4.0\n49\n-1.5\n49\n0.0\n49\n-1.5\n0\nENDTAB\n"
                  f"0\nTABLE\n2\nLAYER\n70\n{len(used)}\n{layers}0\nENDTAB\n0\nENDSEC\n")
        return header + tables + "0\nSECTION\n2\nENTITIES\n" + "".join(ents) + "0\nENDSEC\n0\nEOF\n"

    @staticmethod
    def _dxf_text(s):
        return "".join(ch if ord(ch) < 128 else {"°": "%%d", "²": "2", "³": "3", "–": "-", "—": "-", "×": "x", "·": ".", "±": "%%p", "≥": ">=", "≤": "<=", "µ": "u"}.get(ch, "?") for ch in s)

    @staticmethod
    def _dxf_pline(pts, closed, layer, y, num):
        s = f"0\nPOLYLINE\n8\n{layer}\n66\n1\n70\n{1 if closed else 0}\n"
        for x, yy in pts:
            s += f"0\nVERTEX\n8\n{layer}\n10\n{num(x)}\n20\n{num(y(yy))}\n30\n0.0\n"
        return s + f"0\nSEQEND\n8\n{layer}\n"

    @staticmethod
    def _dxf_solid(poly, layer, y, num):
        try:
            import shapely
            tris = shapely.constrained_delaunay_triangles(poly)
            tl = list(tris.geoms)
        except Exception:  # noqa: BLE001
            from shapely.ops import triangulate
            tl = [t for t in triangulate(poly) if poly.contains(t.representative_point())]
        out = []
        for t in tl:
            c = list(t.exterior.coords)[:3]
            # SOLID vertex order is 1,2,4,3: a triangle repeats the last point
            order = [c[0], c[1], c[2], c[2]]
            s = f"0\nSOLID\n8\n{layer}\n"
            for i, (px, py) in enumerate((order[0], order[1], order[3], order[2])):
                s += f"{10 + i}\n{num(px)}\n{20 + i}\n{num(y(py))}\n{30 + i}\n0.0\n"
            out.append(s)
        return out
