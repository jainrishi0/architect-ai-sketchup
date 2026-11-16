"""Page furniture and the drawing helpers of the climate sheets: page layout and title block, the plan base (walls, openings, rooms),
north arrow, scale bar, legends, tables, small charts. The seven sheets are in climate_sheet_set.py."""

import datetime as dt
import math

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

try:
    from . import climate_canvas as K
    from . import climate_geom as G
except ImportError:
    import climate_canvas as K
    import climate_geom as G


class Ctx:
    """Everything one sheet needs."""

    def __init__(self, plan, det, sd, st, spec, scene, paper, meta):
        self.plan, self.det, self.sd, self.st, self.spec, self.scene, self.paper, self.meta = plan, det, sd, st, spec, scene, paper, meta
        self.w, self.h = paper
        self.k = (self.w / 841.0) ** 0.5
        self.lat, self.lon, self.off, self.year = meta["lat"], meta["lon"], meta["off"], meta["year"]
        self.obs = (sd or {}).get("obstruction")
        self.neigh = G.neighbours(sd, plan.north, plan.centre, plan.envelope) if sd else []
        self.sheet_no = ""
        self.north = plan.north

    def sz(self, v):
        return v * self.k


# ------------------------------------------------------------------ page
def page(ctx, title, subtitle, code):
    """Draws the sheet frame and title block (or the presentation header) and returns (canvas, content rect (x0, y0, x1, y1))."""
    cv = K.Canvas(ctx.w, ctx.h, ctx.st, title)
    st, k, w, h = ctx.st, ctx.k, ctx.w, ctx.h
    meta = ctx.meta
    if meta.get("storey_label"):
        title = f"{title}  -  {meta['storey_label']}"
    tb = (ctx.spec.get("title_block") or {})
    project = tb.get("project") or meta.get("name") or "House"
    place = tb.get("location") or meta.get("place") or ""
    today = tb.get("date") or dt.date.today().strftime("%d %b %Y")
    sheet = f"{tb.get('sheet_prefix') or 'CL'}-{code}"
    ctx.sheet_no = sheet
    if st.fancy:
        m = 10 * k
        band = 30 * k
        cv.rect(0, 0, w, band + 4 * k, "A-ANNO-TTLB", fill="url(#bandg)")
        cv.rect(0, band + 4 * k, w, 1.6 * k, "A-ANNO-TTLB", fill=st.c("accent"))
        cv.text((m + 14 * k, 14 * k), title.upper(), 8.5 * k, "A-ANNO-TTLB", bold=True, color="#ffffff")
        cv.text((m + 14 * k, 23 * k), subtitle, 3.6 * k, "A-ANNO-TTLB", color="#e9dcc0")
        sun_icon(cv, m + 5 * k, 15 * k, 5.4 * k, "#f2a30f", glow=True)
        cv.text((w - m, 12 * k), project, 4.6 * k, "A-ANNO-TTLB", anchor="end", bold=True, color="#ffffff")
        cv.text((w - m, 18.5 * k), place, 3.2 * k, "A-ANNO-TTLB", anchor="end", color="#e9dcc0")
        cv.text((w - m, 25 * k), f"{sheet}   {today}", 2.8 * k, "A-ANNO-TTLB", anchor="end", color="#cfc4a8")
        cv.text((m, h - 4.5 * k), "ARCHITECT AI  -  climate and environmental analysis  -  indicative planning study from weather-reanalysis data (Open-Meteo, ERA5) "
                "and OpenStreetMap, not a code-compliance certificate", 2.1 * k, "A-ANNO-TEXT", color=st.c("ink2"))
        return cv, (m, band + 10 * k, w - m, h - 9 * k)
    # CAD frame + title block
    m = 10 * k
    cv.rect(m, m, w - 2 * m, h - 2 * m, "A-ANNO-TTLB", stroke=st.c("ink"), lw=st.lw("A-ANNO-TTLB", 1.4))
    cv.rect(m + 2.5 * k, m + 2.5 * k, w - 2 * m - 5 * k, h - 2 * m - 5 * k, "A-ANNO-TTLB", stroke=st.c("ink"), lw=st.lw("A-ANNO-TTLB", 0.5))
    ix0, iy1 = m + 2.5 * k, h - m - 2.5 * k
    ix1 = w - m - 2.5 * k
    bh = 44 * k
    bw = 205 * k
    x0, y0 = ix1 - bw, iy1 - bh
    cv.rect(x0, y0, bw, bh, "A-ANNO-TTLB", stroke=st.c("ink"), lw=st.lw("A-ANNO-TTLB", 1.0))
    # rows
    cv.line((x0, y0 + 14 * k), (ix1, y0 + 14 * k), "A-ANNO-TTLB", lw=st.lw("A-ANNO-TTLB", 0.6))
    cv.line((x0, y0 + 27 * k), (ix1, y0 + 27 * k), "A-ANNO-TTLB", lw=st.lw("A-ANNO-TTLB", 0.6))
    cv.line((x0 + 120 * k, y0 + 14 * k), (x0 + 120 * k, iy1), "A-ANNO-TTLB", lw=st.lw("A-ANNO-TTLB", 0.6))
    cv.line((x0 + 160 * k, y0 + 27 * k), (x0 + 160 * k, iy1), "A-ANNO-TTLB", lw=st.lw("A-ANNO-TTLB", 0.6))
    cv.text((x0 + 2 * k, y0 + 4.5 * k), "PROJECT", 1.8 * k, "A-ANNO-TTLB", color=st.c("ink2"))
    cv.text((x0 + 2 * k, y0 + 11 * k), f"{project}" + (f"  -  {place}" if place else ""), 4.2 * k, "A-ANNO-TTLB", bold=True)
    cv.text((x0 + 2 * k, y0 + 18 * k), "DRAWING", 1.8 * k, "A-ANNO-TTLB", color=st.c("ink2"))
    cv.text((x0 + 2 * k, y0 + 24.5 * k), title.upper(), 4.4 * k, "A-ANNO-TTLB", bold=True)
    cv.text((x0 + 2 * k, y0 + 31 * k), "CLIENT / NOTE", 1.8 * k, "A-ANNO-TTLB", color=st.c("ink2"))
    cv.text((x0 + 2 * k, y0 + 36 * k), tb.get("client") or subtitle[:70], 2.6 * k, "A-ANNO-TTLB")
    cv.text((x0 + 124 * k, y0 + 18 * k), "SHEET NO.", 1.8 * k, "A-ANNO-TTLB", color=st.c("ink2"))
    cv.text((x0 + 124 * k, y0 + 25 * k), sheet, 5 * k, "A-ANNO-TTLB", bold=True)
    cv.text((x0 + 124 * k, y0 + 31 * k), "DATE", 1.8 * k, "A-ANNO-TTLB", color=st.c("ink2"))
    cv.text((x0 + 124 * k, y0 + 37 * k), today, 2.8 * k, "A-ANNO-TTLB")
    cv.text((x0 + 164 * k, y0 + 31 * k), "REV / DRAWN", 1.8 * k, "A-ANNO-TTLB", color=st.c("ink2"))
    cv.text((x0 + 164 * k, y0 + 37 * k), f"{tb.get('revision') or 'A'} / {tb.get('drawn_by') or 'ARCHITECT AI'}"[:24], 2.6 * k, "A-ANNO-TTLB")
    ctx.title_block_scale_slot = (x0 + 124 * k, y0 + 3 * k)
    cv.text((x0 + 124 * k, y0 + 5.5 * k), "ARCHITECT AI", 3.2 * k, "A-ANNO-TTLB", bold=True)
    cv.text((x0 + 124 * k, y0 + 10.5 * k), "climate and environment", 2.0 * k, "A-ANNO-TTLB")
    cv.text((x0 + 164 * k, y0 + 18 * k), "CHECKED", 1.8 * k, "A-ANNO-TTLB", color=st.c("ink2"))
    cv.text((x0 + 164 * k, y0 + 24 * k), tb.get("checked_by") or "", 2.6 * k, "A-ANNO-TTLB")
    return cv, (ix0 + 5 * k, m + 8 * k, ix1 - 5 * k, iy1 - bh - 4 * k)


def panel(ctx, cv, x, y, w, h, title, sub=None):
    """A framed area with a title; returns the inner rect (x0, y0, x1, y1)."""
    st, k = ctx.st, ctx.k
    pad = 3 * k
    th = 9 * k
    if st.fancy:
        cv.rect(x, y, w, h, "A-ANNO-SYMB", fill=st.c("panel"), r=2.4 * k, shadow=True)
        cv.rect(x, y, 1.6 * k, h, "A-ANNO-SYMB", fill=st.c("accent"), r=0.8 * k)
        cv.text((x + 5 * k, y + 6.2 * k), title.upper(), 3.5 * k, "A-ANNO-TEXT", bold=True, color=st.c("ink"))
        if sub:
            cv.text((x + w - 3 * k, y + 6.2 * k), sub, 2.1 * k, "A-ANNO-TEXT", anchor="end", color=st.c("ink2"))
    else:
        cv.rect(x, y, w, h, "A-ANNO-SYMB", stroke=st.c("ink"), lw=st.lw("A-ANNO-SYMB", 0.7))
        cv.line((x, y + th), (x + w, y + th), "A-ANNO-SYMB", lw=st.lw("A-ANNO-SYMB", 0.7))
        cv.text((x + 2 * k, y + 6.6 * k), title.upper(), 3.5 * k, "A-ANNO-TEXT", bold=True)
        if sub:
            cv.text((x + w - 2 * k, y + 6.6 * k), sub, 2.1 * k, "A-ANNO-TEXT", anchor="end", color=st.c("ink2"))
    return (x + pad, y + th + pad * 0.6, x + w - pad, y + h - pad)


def icon(cv, kind, x, y, r, color):
    """Small presentation icons (rendered version only)."""
    if not cv.st.fancy:
        return
    if kind == "sun":
        sun_icon(cv, x, y, r, color)
    elif kind == "wind":
        for i, dy in enumerate((-0.45, 0.0, 0.45)):
            cv.pline([(x - r, y + dy * r), (x + r * (0.7 - i * 0.2), y + dy * r), (x + r * (0.7 - i * 0.2) + r * 0.2, y + dy * r - r * 0.25)], "A-ANNO-SYMB", lw=0.5 * cv.st.lwm, color=color)
    elif kind == "drop":
        cv.pline([(x, y - r), (x + r * 0.6, y + r * 0.25), (x, y + r), (x - r * 0.6, y + r * 0.25)], "A-ANNO-SYMB", lw=0.4, color=color, closed=True, fill=color, fop=0.8)
    elif kind == "thermo":
        cv.rect(x - r * 0.18, y - r, r * 0.36, r * 1.5, "A-ANNO-SYMB", fill=color, r=r * 0.18)
        cv.circle((x, y + r * 0.62), r * 0.42, "A-ANNO-SYMB", fill=color)


def sun_icon(cv, x, y, r, color, glow=False):
    if glow and cv.st.fancy:
        cv.circle((x, y), r * 1.5, "A-ANNO-SYMB", fill=color, fop=0.18)
    cv.circle((x, y), r * 0.55, "A-ANNO-SYMB", fill=("url(#sung)" if cv.st.fancy else color), stroke=None if cv.st.fancy else color)
    for i in range(12):
        a = math.radians(i * 30)
        cv.line((x + math.cos(a) * r * 0.72, y + math.sin(a) * r * 0.72), (x + math.cos(a) * r * (1.05 if i % 2 else 0.92), y + math.sin(a) * r * (1.05 if i % 2 else 0.92)), "A-ANNO-SYMB",
                lw=max(0.25, r * 0.07), color=color)


# ------------------------------------------------------------------ north arrow, scale bar, notes, legend
def north_arrow(cv, ctx, x, y, r, rot_ccw=0.0, label=True):
    """Compass with the arrow turned so it points to true north on the paper. rot_ccw: how far model +y is turned counter-clockwise on the sheet (0: plan as modelled)."""
    st = ctx.st
    a = math.radians(-ctx.north + rot_ccw)  # screen angle of north from straight up, clockwise positive in y-down paper
    # north direction on paper: model azimuth `north` clockwise from +y => paper angle from up = north (clockwise); plan turned ccw by rot_ccw
    ang = math.radians(ctx.north - rot_ccw)
    ux, uy = math.sin(ang), -math.cos(ang)
    px, py = -uy, ux
    cv.circle((x, y), r, "A-ANNO-NPLT", stroke=st.c("ink"), lw=st.lw("A-ANNO-NPLT", 0.7))
    tip = (x + ux * r * 1.12, y + uy * r * 1.12)
    cv.pline([tip, (x - ux * r * 0.55 + px * r * 0.34, y - uy * r * 0.55 + py * r * 0.34), (x - ux * r * 0.2, y - uy * r * 0.2)], "A-ANNO-NPLT", closed=True,
             fill=st.c("ink"), color=st.c("ink"), lw=0.2)
    cv.pline([tip, (x - ux * r * 0.55 - px * r * 0.34, y - uy * r * 0.55 - py * r * 0.34), (x - ux * r * 0.2, y - uy * r * 0.2)], "A-ANNO-NPLT", closed=True,
             fill=st.c("paper"), color=st.c("ink"), lw=0.25)
    if label:
        cv.text((x + ux * r * 1.55 - 0.0, y + uy * r * 1.55 + 1.0 * ctx.k), "N", 3.4 * ctx.k, "A-ANNO-NPLT", anchor="middle", bold=True)
    for d, t in ((90, "E"), (180, "S"), (270, "W")):
        aa = ang + math.radians(d)
        cv.text((x + math.sin(aa) * r * 1.4, y - math.cos(aa) * r * 1.4 + 0.8 * ctx.k), t, 1.9 * ctx.k, "A-ANNO-NPLT", anchor="middle", color=st.c("ink2"))


def scale_bar(cv, ctx, x, y, scale, metres=(0, 1, 2, 3, 4, 5)):
    """A 0-5 m scale bar for a drawing at 1:scale; x,y = left end."""
    st, k = ctx.st, ctx.k
    unit = 1000.0 / scale  # paper mm per metre
    h = 1.3 * k
    for i, (a, b) in enumerate(zip(metres, metres[1:])):
        fill = st.c("ink") if i % 2 == 0 else st.c("paper")
        cv.rect(x + a * unit, y, (b - a) * unit, h, "A-ANNO-SYMB", fill=fill, stroke=st.c("ink"), lw=st.lw("A-ANNO-SYMB", 0.6))
    for m in metres:
        cv.text((x + m * unit, y - 0.8 * k), f"{m}", 1.9 * k, "A-ANNO-SYMB", anchor="middle")
    cv.text((x + metres[-1] * unit + 1.5 * k, y + h), "m", 1.9 * k, "A-ANNO-SYMB")
    cv.text((x, y + h + 3.4 * k), f"SCALE 1:{scale}", 2.3 * k, "A-ANNO-TEXT", bold=True)


def legend(cv, ctx, x, y, rows, title="LEGEND", w=60):
    """rows: [(kind, label)] kinds: sun, shadow, glass, neigh, stag, line:<colour>, arrow, swatch:<colour>, hatch:<zone>. Returns the bottom y."""
    st, k = ctx.st, ctx.k
    cv.text((x, y), title, 2.6 * k, "A-ANNO-TEXT", bold=True)
    y += 3.2 * k
    sw = 9 * k
    for kind, label in rows:
        cy = y + 1.6 * k
        if kind in ZONE_KINDS:
            cv.zone(box(x, y, x + sw, y + 3.2 * k), kind, "A-ANNO-SYMB")
            cv.rect(x, y, sw, 3.2 * k, "A-ANNO-SYMB", stroke=st.c("ink"), lw=st.lw("A-ANNO-SYMB", 0.5))
        elif kind.startswith("swatch:"):
            col = st.c(kind[7:])
            cv.rect(x, y, sw, 3.2 * k, "A-ANNO-SYMB", fill=col if st.fancy else None, stroke=st.c("ink"), lw=st.lw("A-ANNO-SYMB", 0.5))
            if not st.fancy and kind[7:] in DF_TOK:
                for ln in K.hatch_lines(box(x, y, x + sw, y + 3.2 * k), 45, 3.0 / (1 + DF_TOK.index(kind[7:]) * 1.2)):
                    cv.line(ln.coords[0], ln.coords[-1], "A-ANNO-SYMB", lw=0.09)
        elif kind == "arrow":
            cv.arrow((x, cy), (x + sw, cy), "C-AIR", lw=st.lw("C-AIR") * 1.2, color=st.c("air"), head=2.4 * k)
        elif kind == "wall":
            cv.rect(x, y, sw, 3.2 * k, "A-WALL", fill=st.c("wallfill"), stroke=st.c("ink"), lw=st.lw("A-WALL", 0.5))
        elif kind == "dash":
            cv.line((x, cy), (x + sw, cy), "C-SHADOW-OUT", lw=st.lw("C-SHADOW-OUT", 1.2), dash="1.2 0.8")
        elif kind == "line":
            cv.line((x, cy), (x + sw, cy), "C-SUN-PATH", lw=st.lw("C-SUN-PATH", 1.2))
        cv.text((x + sw + 2 * k, y + 2.8 * k), label, 2.1 * k, "A-ANNO-TEXT")
        y += 5.4 * k
    return y


ZONE_KINDS = set(K.ZONES)
DF_TOK = ["df0", "df1", "df2", "df3", "df4", "df5"]


def notes(cv, ctx, x, y, lines, w=None, title="NOTES", size=2.1):
    k = ctx.k
    th = max(size * k * cv.st.tsm, 2.5 * k)  # the height the text really gets on paper
    if title:
        cv.text((x, y), title, 2.6 * k, "A-ANNO-TEXT", bold=True)
        y += th * 1.8
    for i, ln in enumerate(lines, 1):
        for j, part in enumerate(wrap(ln, int((w or 90 * k) / (th * 0.52)))):
            cv.text((x, y), (f"{i}. " if j == 0 else "    ") + part, size * k, "A-ANNO-TEXT")
            y += th * 1.45
        y += th * 0.25
    return y


def wrap(text, width):
    words, out, cur = str(text).split(), [], ""
    for w_ in words:
        if len(cur) + len(w_) + 1 > width and cur:
            out.append(cur)
            cur = w_
        else:
            cur = f"{cur} {w_}".strip()
    if cur:
        out.append(cur)
    return out or [""]


def table(cv, ctx, x, y, cols, rows, size=2.1, row_h=4.2, head=True, widths=None, aligns=None, zebra=True):
    """cols: header labels; rows: lists of strings. widths: mm per column. Returns the y below the table."""
    st, k = ctx.st, ctx.k
    rh = row_h * k * st.tsm
    widths = [wd * k for wd in widths]
    aligns = aligns or ["start"] + ["middle"] * (len(cols) - 1)
    tw = sum(widths)
    if head:
        if st.fancy:
            cv.rect(x, y, tw, rh, "A-ANNO-SYMB", fill=st.c("ink"), r=0.8 * k)
        else:
            cv.rect(x, y, tw, rh, "A-ANNO-SYMB", stroke=st.c("ink"), lw=st.lw("A-ANNO-SYMB", 0.6))
        cx = x
        for c, wd, al in zip(cols, widths, aligns):
            tx = cx + (1.2 * k if al == "start" else wd / 2 if al == "middle" else wd - 1.2 * k)
            cv.text((tx, y + rh * 0.7), c, size * k, "A-ANNO-TEXT", anchor=al, bold=True, color="#ffffff" if st.fancy else st.c("ink"))
            cx += wd
        y += rh
    for i, row in enumerate(rows):
        if st.fancy and zebra and i % 2 == 1:
            cv.rect(x, y, tw, rh, "A-ANNO-SYMB", fill="#f6f1e6")
        cx = x
        for c, wd, al in zip(row, widths, aligns):
            tx = cx + (1.2 * k if al == "start" else wd / 2 if al == "middle" else wd - 1.2 * k)
            cv.text((tx, y + rh * 0.7), c, size * k, "A-ANNO-TEXT", anchor=al)
            cx += wd
        if not st.fancy:
            cv.line((x, y + rh), (x + tw, y + rh), "A-ANNO-SYMB", lw=st.lw("A-ANNO-SYMB", 0.35))
        y += rh
    if not st.fancy:
        cv.rect(x, y - rh * (len(rows) + (1 if head else 0)), tw, rh * (len(rows) + (1 if head else 0)), "A-ANNO-SYMB", stroke=st.c("ink"), lw=st.lw("A-ANNO-SYMB", 0.7))
        cx = x
        for wd in widths[:-1]:
            cx += wd
            cv.line((cx, y - rh * (len(rows) + (1 if head else 0))), (cx, y), "A-ANNO-SYMB", lw=st.lw("A-ANNO-SYMB", 0.35))
    return y


# ------------------------------------------------------------------ the plan base
def room_label(cv, ctx, tf, r, extra=None, size=2.3, area=True, color=None):
    if not ctx.st.labels:
        return
    cx, cy = tf.pt(r["centroid"])
    k = ctx.k
    name = str(r.get("name") or r["id"]).upper()
    box_w = (r["poly"].bounds[2] - r["poly"].bounds[0]) * tf.s
    sz = max(2.42 * k, min(size * k, box_w / max(6, len(name)) * 1.9 / ctx.st.tsm))
    lines = wrap(name, max(6, int(box_w / (sz * ctx.st.tsm * 0.62)))) if len(name) * sz * ctx.st.tsm * 0.62 > box_w else [name]
    h_ = sz * ctx.st.tsm
    for i_, ln_ in enumerate(lines[:3]):
        cv.text((cx, cy - 0.4 * k - (len(lines[:3]) - 1 - i_) * h_ * 1.05), ln_, sz, "A-ANNO-TEXT", anchor="middle", bold=True, color=color, halo=ctx.st.c("paper") if ctx.st.fancy else None)
    sz = max(sz, 2.0 * k)
    yy = cy + h_ * 1.05
    if area:
        cv.text((cx, yy), f"{r['poly'].area / 1e6:.1f} m2", sz * 0.84, "A-ANNO-TEXT", anchor="middle", color=ctx.st.c("ink2"), halo=ctx.st.c("paper") if ctx.st.fancy else None)
        yy += max(sz * 0.84 * ctx.st.tsm, 2.5 * k) * 1.1
    for ln in extra or []:
        cv.text((cx, yy), ln, sz * 0.8, "A-ANNO-TEXT", anchor="middle", color=ctx.st.c("ink2"), halo=ctx.st.c("paper") if ctx.st.fancy else None)
        yy += max(sz * 0.8 * ctx.st.tsm, 2.5 * k) * 1.1


def plan_base(cv, ctx, tf, room_fill=True, labels=True, tags=False, extra=None, wall_alpha=1.0, swings=True, dims=False, fade=False, area=True):
    """Walls (poche), windows, doors with swings, rooms and their names. `extra`: {room id: [lines]} printed under the name."""
    plan, st, k = ctx.plan, ctx.st, ctx.k
    dim = 0.5 if fade else 1.0
    if room_fill:
        for r in plan.rooms:
            cv.poly(tf.geom(r["poly"]), "A-AREA", fill=st.c("room") if st.fancy else None, fop=1.0)
    walls = tf.geom(plan.walls)
    if st.fancy:
        cv.poly(walls, "A-WALL", fill=st.c("wallfill"), stroke=st.c("wall"), lw=st.lw("A-WALL", 0.3), op=wall_alpha)
    else:
        cv.poly(walls, "A-WALL", fill=None, stroke=st.c("ink"), lw=st.lw("A-WALL"))
        for p in K._polys(walls):
            for ln in K.hatch_lines(p, 45, 0.9 * k):
                cv.line(ln.coords[0], ln.coords[-1], "A-WALL-HATCH", lw=st.lw("A-WALL-HATCH"))
    for o in plan.openings:
        a, b = tf.pt(o["a"]), tf.pt(o["b"])
        n = tf.vec(o["normal"])
        nl = math.hypot(*n) or 1.0
        n = (n[0] / nl, n[1] / nl)
        t = o["wall_mm"] * tf.s
        if o["kind"] == "window":
            offs = (-0.5, -0.17, 0.17, 0.5)
            for i, f in enumerate(offs):
                p, q = (a[0] + n[0] * t * f, a[1] + n[1] * t * f), (b[0] + n[0] * t * f, b[1] + n[1] * t * f)
                cv.line(p, q, "A-GLAZ", lw=st.lw("A-GLAZ", 1.3 if i in (0, 3) else 0.9), color=st.c("ink"))
            if st.fancy and o["glazed"]:
                cv.poly(__import__("shapely.geometry", fromlist=["Polygon"]).Polygon([(a[0] - n[0] * t * 0.17, a[1] - n[1] * t * 0.17), (b[0] - n[0] * t * 0.17, b[1] - n[1] * t * 0.17),
                                                                                   (b[0] + n[0] * t * 0.17, b[1] + n[1] * t * 0.17), (a[0] + n[0] * t * 0.17, a[1] + n[1] * t * 0.17)]),
                        "A-GLAZ", fill="url(#glassg)", fop=0.95)
        elif o["kind"] == "door" and swings:
            w_ = math.hypot(b[0] - a[0], b[1] - a[1])
            room = plan.room(o["room"])
            rb = plan.room(o["room_b"]) if o.get("room_b") else None
            into = room
            sgn = -1  # swing into the host room (normal points out of it)
            if rb is not None and rb["poly"].area < room["poly"].area:
                into, sgn = rb, 1
            hx, hy = a if (hash(o["ref"]) % 2 == 0) else b
            ox, oy = b if (hx, hy) == a else a
            leaf = (hx + n[0] * sgn * w_, hy + n[1] * sgn * w_)
            cv.line((hx, hy), leaf, "A-DOOR", lw=st.lw("A-DOOR", 1.0))
            ang0 = math.atan2(leaf[1] - hy, leaf[0] - hx)
            ang1 = math.atan2(oy - hy, ox - hx)
            d = (ang1 - ang0 + math.pi) % (2 * math.pi) - math.pi
            arc = [(hx + math.cos(ang0 + d * i / 16) * w_, hy + math.sin(ang0 + d * i / 16) * w_) for i in range(17)]
            cv.pline(arc, "A-DOOR", lw=st.lw("A-DOOR", 0.55), color=st.c("ink2"), dash="1.2 0.7" if not st.fancy else None)
        if tags and st.labels and o["ref"]:
            c = tf.pt(o["centre"])
            cv.text((c[0] + n[0] * (t * 0.5 + 2.1 * k), c[1] + n[1] * (t * 0.5 + 2.1 * k) + 0.7 * k), str(o["ref"]).split("-")[-1] if "-" in str(o["ref"]) else str(o["ref"]), 1.6 * k,
                    "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"))
    if labels:
        for r in plan.rooms:
            room_label(cv, ctx, tf, r, (extra or {}).get(r["id"]), area=area)
    if dims and not fade:
        plan_dims(cv, ctx, tf)


def plan_dims(cv, ctx, tf):
    """Overall dimensions and a chain of opening widths on the four sides of the building."""
    plan, st, k = ctx.plan, ctx.st, ctx.k
    x0, y0, x1, y1 = plan.bounds
    p00, p10, p01 = tf.pt((x0, y0)), tf.pt((x1, y0)), tf.pt((x0, y1))
    P = lambda x, y: tf.pt((x, y))  # noqa: E731
    cv.dim(P(x0, y0), P(x1, y0), 13 * k, text=f"{(x1 - x0):.0f}", size=2.1 * k)
    cv.dim(P(x0, y0), P(x0, y1), -13 * k, text=f"{(y1 - y0):.0f}", size=2.1 * k)
    for side, axis, off, sel in (("S", 0, 6 * k, lambda o: o["normal"][1] < -0.9), ("N", 0, -6 * k, lambda o: o["normal"][1] > 0.9)):
        ops = sorted([o for o in plan.openings if o["exterior"] and sel(o)], key=lambda o: o["centre"][0])
        if not ops:
            continue
        yy = y0 if side == "S" else y1
        cuts = [x0]
        for o in ops:
            cuts += [o["centre"][0] - o["width_mm"] / 2, o["centre"][0] + o["width_mm"] / 2]
        cuts.append(x1)
        cuts = sorted(set(round(c) for c in cuts))
        for a, b in zip(cuts, cuts[1:]):
            if b - a > 120:
                cv.dim(P(a, yy), P(b, yy), off, text=f"{b - a:.0f}", size=1.7 * k)


# ------------------------------------------------------------------ misc geometry helpers
def clip_to(geom, rect):
    x0, y0, x1, y1 = rect
    if geom is None or geom.is_empty:
        return geom
    try:
        return geom.intersection(box(x0, y0, x1, y1))
    except Exception:  # noqa: BLE001 - a shadow union with a free hole (GEOS TopologyException): repair it, then clip
        from shapely.validation import make_valid
        return make_valid(geom).intersection(box(x0, y0, x1, y1))


def fmt_h(h):
    if h is None:
        return "-"
    return f"{int(h)}:{int(round((h % 1) * 60)):02d}"


def date_of(ctx, mmdd):
    m, d = [int(x) for x in str(mmdd).split("-")[-2:]]
    return dt.date(ctx.year, m, d)


def date_label(day):
    return day.strftime("%d %b")


def niceticks(lo, hi, n=5):
    span = hi - lo
    if span <= 0:
        return [lo]
    step = 10 ** math.floor(math.log10(span / n))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m
            break
    a = math.floor(lo / step) * step
    out = []
    while a <= hi + 1e-9:
        if a >= lo - 1e-9:
            out.append(round(a, 6))
        a += step
    return out


# ------------------------------------------------------------------ small charts (used to fill the sheets with real numbers)
def chart_frame(cv, ctx, r, xmin, xmax, ymin, ymax, xticks, yticks, xlab="", ylab="", xfmt=str, yfmt=lambda v: f"{v:g}"):
    """Axes with a light grid inside rect r; returns (px, py, (x0, y0, x1, y1)) mappers."""
    st, k = ctx.st, ctx.k
    ax0, ay0, ax1, ay1 = r[0] + 9 * k, r[1] + 3 * k, r[2] - 3 * k, r[3] - 9 * k
    px = lambda v: ax0 + (v - xmin) / (xmax - xmin) * (ax1 - ax0)  # noqa: E731
    py = lambda v: ay1 - (v - ymin) / (ymax - ymin) * (ay1 - ay0)  # noqa: E731
    grid = st.c("rule") if st.fancy else st.c("ink3")
    for t in yticks:
        cv.line((ax0, py(t)), (ax1, py(t)), "C-CHART-GRID", lw=st.lw("C-CHART-GRID"), color=grid)
        cv.text((ax0 - 1.5 * k, py(t) + 0.8 * k), yfmt(t), 1.8 * k, "A-ANNO-TEXT", anchor="end", color=st.c("ink2"))
    for t in xticks:
        cv.line((px(t), ay1), (px(t), ay1 + 1 * k), "C-CHART", lw=st.lw("C-CHART"))
        cv.text((px(t), ay1 + 4 * k), xfmt(t), 1.8 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"))
    cv.line((ax0, ay1), (ax1, ay1), "C-CHART", lw=st.lw("C-CHART"))
    cv.line((ax0, ay0), (ax0, ay1), "C-CHART", lw=st.lw("C-CHART"))
    if xlab:
        cv.text(((ax0 + ax1) / 2, r[3] - 0.5 * k), xlab, 1.8 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"))
    if ylab:
        cv.text((r[0] + 1.5 * k, (ay0 + ay1) / 2), ylab, 1.8 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"), rot=90)
    return px, py, (ax0, ay0, ax1, ay1)


def series_style(ctx, i):
    """(colour, dash) of the i-th data series: colours when rendered, dash patterns when CAD."""
    cols = [ctx.st.c("hot"), ctx.st.c("cold"), ctx.st.c("accent"), ctx.st.c("green"), ctx.st.c("rain")]
    dashes = [None, "3 1.2", "1 1", "4 1 1 1", "0.6 0.9"]
    return (cols[i % 5] if ctx.st.fancy else ctx.st.c("ink")), (None if ctx.st.fancy and i < 3 else dashes[i % 5])


def legend_inline(cv, ctx, x, y, names, size=1.9):
    k = ctx.k
    for i, n in enumerate(names):
        col, dash = series_style(ctx, i)
        cv.line((x, y), (x + 6 * k, y), "C-CHART-DATA", lw=ctx.st.lw("C-CHART-DATA", 1.4), color=col, dash=dash)
        cv.text((x + 7.5 * k, y + 0.8 * k), n, size * k, "A-ANNO-TEXT")
        x += (len(n) * 1.7 + 12) * k
