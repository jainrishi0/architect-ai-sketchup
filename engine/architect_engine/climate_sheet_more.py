"""Five more climate sheets, drawn from the same Ctx as climate_sheet_set.py: site analysis (sun-path arcs, flowing season winds,
road noise, access and views round the real house and plot), the environmental section through the house (sun fans through the
real windows, cool air in low, warm air out high), the shading strategy per facade (the overhang there now against the one this
climate needs), shadows and light hour by hour, and one sheet of charts of everything computed. Registered into SHEETS at the end
of climate_sheet_set.py."""

import datetime as dt
import math

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

try:
    from . import climate_canvas as K
    from . import climate_data as D
    from . import climate_draw as W
    from . import climate_geom as G
    from . import climate_sheet_set as S0
except ImportError:  # pragma: no cover
    import climate_canvas as K
    import climate_data as D
    import climate_draw as W
    import climate_geom as G
    import climate_sheet_set as S0

MON = D.MONTHS
SEASON_COL = {"Jun-Sep": "#2a7fd4", "Dec-Feb": "#5fb3c9", "Mar-May": "#7d9bd6", "Oct-Nov": "#8fc1e8"}
ROAD_W = {"motorway": 4, "trunk": 4, "primary": 3, "secondary": 3, "tertiary": 2, "residential": 1, "unclassified": 1, "service": 1}


# ------------------------------------------------------------------ shared
def _features(ctx, cls):
    """Site features of a class as model geometry (mm): [(LineString | Polygon | Point, properties)]."""
    out = []
    for f in ((ctx.sd or {}).get("surroundings") or {}).get("features") or []:
        p = f.get("properties") or {}
        if p.get("class") != cls or not f.get("xy"):
            continue
        pts = [G.to_model_xy(e, n, ctx.plan.north) for e, n in f["xy"]]
        pts = [(x + ctx.plan.centre[0], y + ctx.plan.centre[1]) for x, y in pts]
        if len(pts) == 1:
            g = Point(pts[0])
        elif cls in ("road",) or len(pts) < 3:
            g = LineString(pts)
        else:
            g = Polygon(pts).buffer(0)
        out.append((g, p))
    return out


def _plot(ctx):
    p = (ctx.sd or {}).get("plot")
    if not p:
        return None, None
    tm = lambda xy: Polygon([(lambda q: (q[0] + ctx.plan.centre[0], q[1] + ctx.plan.centre[1]))(G.to_model_xy(e, n, ctx.plan.north)) for e, n in xy])  # noqa: E731
    return tm(p["xy"]), (tm(p["buildable_xy"]) if p.get("buildable_xy") else None)


def wind_streams(cv, ctx, tf, rect, from_compass, speed, color, n=7, reach=None, label=None, layer="C-AIR-WIND", upto=1.0, wide=1.0, approach=False):
    """Season wind as flowing ribbons that part round the house and close behind it (indicative, not CFD): n streamlines across a
    band 3.2 x the house width, each a smooth curve bent away from the building, width by speed, tapering to an arrowhead."""
    plan, k = ctx.plan, ctx.k
    fm = (from_compass + plan.north) % 360
    ux, uy = G.v_az(fm)
    d = (-ux, -uy)  # where the air goes
    lx, ly = -d[1], d[0]
    cx, cy = plan.centre
    pts = list(plan.envelope.exterior.coords)
    hw = max(abs((x - cx) * lx + (y - cy) * ly) for x, y in pts)
    hd = max(abs((x - cx) * d[0] + (y - cy) * d[1]) for x, y in pts)
    R = reach or (hd + hw) * 2.2 + 3000
    if approach:
        R = hd + 1900  # just the margin between the panel edge and the windward wall
    w0 = (2.2 + 1.3 * min(speed, 6)) * k * wide
    out = []
    for i in range(n):
        o = (-1.6 + 3.2 * i / (n - 1)) * hw if n > 1 else 0.0
        if approach:  # only the air arriving at the windward face, gently waving (the plan fills the panel)
            o = (-0.85 + 1.7 * i / (n - 1)) * hw if n > 1 else 0.0
        sgn = 1 if o >= 0 else -1
        inner = abs(o) < hw * 1.2
        bump = (hw * 1.35 - abs(o)) if inner else hw * 0.45 * math.exp(-(abs(o) - hw) / hw)
        ln = []
        for q in range(25):
            if approach:
                t = -R + (R - hd - 350) * q / 24
                lat = o + 0.06 * hw * math.sin(t / max(hw, 1) * 3.0 + i)
            else:
                t = -R + (1 + upto) * R * q / 24
                g = math.exp(-((t / (hd + hw * 0.9)) ** 2) * 1.6)
                lat = o + sgn * bump * g
            ln.append((cx + d[0] * t + lx * lat, cy + d[1] * t + ly * lat))
        P = [tf.pt(p) for p in ln]
        P = [p for p in P if rect[0] + 2 * k < p[0] < rect[2] - 2 * k and rect[1] + 2 * k < p[1] < rect[3] - 2 * k]
        if len(P) < 4:
            continue
        ww = w0 * (1.0 if inner else 0.7)
        if ctx.st.fancy:  # layered: a wide pale band under a narrower strong one, like a marker stroke
            cv.ribbon(P, layer, ww * 1.6, ww * 0.7, color, fop=0.22, head=ww * 2.2, lw=0.01)
        cv.ribbon(P, layer, ww, ww * 0.4, color, fop=0.7, head=ww * 1.8)
        out.append(P)
    if label and out:
        p0 = out[len(out) // 2][0]
        cv.text((p0[0], p0[1] - 3 * k), label, 2.4 * k, "A-ANNO-TEXT", bold=True, color=color if ctx.st.fancy else ctx.st.c("ink"), halo=ctx.st.c("paper") if ctx.st.fancy else None)
    return out


def callout(cv, ctx, at, to, text, size=2.4, color=None):
    """A label with a leader line from the text to the thing it names."""
    k = ctx.k
    cv.line(at, to, "A-ANNO-TEXT", lw=0.18, color=color or ctx.st.c("ink2"))
    cv.circle(at, 0.6 * k, "A-ANNO-TEXT", fill=color or ctx.st.c("ink"))
    cv.text((to[0] + (1 * k if to[0] >= at[0] else -1 * k), to[1] + 0.9 * k), text, size * k, "A-ANNO-TEXT", anchor="start" if to[0] >= at[0] else "end", bold=True,
            color=color or ctx.st.c("ink"), halo=ctx.st.c("paper") if ctx.st.fancy else None)


def _sun_xy(ctx, day, hour):
    return S0.sun_pos(ctx, day, hour)  # alt, compass az, model az


# ================================================================== 08 SITE ANALYSIS
def sheet_site(ctx):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    cv, a = W.page(ctx, "Site analysis", f"Sun, wind, noise, access and views round the house  -  {ctx.meta.get('place') or ''}", "08")
    x0, y0, x1, y1 = a
    mw = (x1 - x0) * 0.70
    r = W.panel(ctx, cv, x0, y0, mw, y1 - y0, "Site analysis plan", "true north up the model; neighbours, roads and trees from OpenStreetMap")
    plot, build = _plot(ctx)
    reach = 19000.0
    ext = box(plan.centre[0] - reach, plan.centre[1] - reach, plan.centre[0] + reach, plan.centre[1] + reach)
    tf, scale = S0.fit_plan(ctx, r, margin_mm=0, extra=ext)
    clip = box(*r)
    cx, cy = tf.pt(plan.centre)
    if st.fancy:
        cv.rect(r[0], r[1], r[2] - r[0], r[3] - r[1], "C-SITE", fill=st.c("ground"), r=1 * k)
    # green, water, trees, neighbours, roads
    for g, p in _features(ctx, "green"):
        gg = W.clip_to(tf.geom(g), r)
        if gg is not None and not gg.is_empty and gg.geom_type in ("Polygon", "MultiPolygon"):
            cv.poly(gg, "C-GREEN", fill="#b9d6a3" if st.fancy else None, fop=0.8, stroke=st.c("ink3"), lw=0.15)
    for g, p in _features(ctx, "water"):
        gg = W.clip_to(tf.geom(g), r)
        if gg is not None and not gg.is_empty:
            if gg.geom_type in ("Polygon", "MultiPolygon"):
                cv.poly(gg, "C-WATER", fill="#9fcbe8" if st.fancy else None, fop=0.9, stroke=st.c("ink3"), lw=0.15)
    roads = []
    for g, p in _features(ctx, "road"):
        gg = W.clip_to(tf.geom(g), r)
        if gg is None or gg.is_empty:
            continue
        wd = ROAD_W.get(p.get("kind"), 1)
        for part in (gg.geoms if hasattr(gg, "geoms") else [gg]):
            if part.geom_type == "LineString":
                cv.pline(list(part.coords), "C-ROAD", lw=((0.9 + 1.1 * wd) if st.fancy else (0.25 + 0.2 * wd)) * k, color="#bdb7aa" if st.fancy else st.c("ink2"))
        roads.append((g, p, wd))
    for poly, hh, name, src in ctx.neigh:
        pp = W.clip_to(tf.geom(poly), r)
        if pp is not None and not pp.is_empty:
            cv.zone(pp, "neigh", "C-NEIGH")
            cv.poly(pp, "C-NEIGH", stroke=st.c("neigh_edge"), lw=0.2)
    for g, p in _features(ctx, "tree"):
        q = tf.pt(g.coords[0])
        if r[0] < q[0] < r[2] and r[1] < q[1] < r[3]:
            cv.circle(q, 2.2 * k, "C-TREE", fill="#6aa66a" if st.fancy else None, stroke="#3e7a3e" if st.fancy else st.c("ink"), lw=0.2, fop=0.85)
    # plot and setbacks
    if plot is not None:
        cv.poly(tf.geom(plot), "C-PLOT", stroke="#c0392b" if st.fancy else st.c("ink"), lw=0.6, dash="4 1.5 1 1.5")
        if build is not None:
            cv.poly(tf.geom(build), "C-PLOT", stroke=st.c("ink2"), lw=0.3, dash="1.5 1")
    # the house
    W.plan_base(cv, ctx, tf, room_fill=True, labels=False, swings=False)
    # road noise: arcs from the nearest point of each class of road
    near = {}
    for g, p, wd in roads:
        dd = g.distance(Point(plan.centre))
        if wd >= 2 and (p.get("kind") not in near or dd < near[p.get("kind")][0]):
            near[p.get("kind")] = (dd, g, p, wd)
    for dd, g, p, wd in sorted(near.values(), key=lambda v: v[0])[:2]:
        src = g.interpolate(g.project(Point(plan.centre)))
        if plan.envelope.buffer(900).contains(src):  # the road is mapped under the house: take the nearest stretch outside it
            from shapely.ops import nearest_points
            gg_ = g.difference(plan.envelope.buffer(1800))
            if not gg_.is_empty:
                src = nearest_points(gg_, Point(plan.centre))[0]
        sp = tf.pt((src.x, src.y))
        ang = math.atan2(cy - sp[1], cx - sp[0])
        for i in range(2 + wd):
            rr = (3 + i * 2.4) * k
            arc = [(sp[0] + math.cos(ang + t) * rr, sp[1] + math.sin(ang + t) * rr) for t in [(-0.7 + 1.4 * j / 10) for j in range(11)]]
            cv.pline(arc, "C-NOISE", lw=(0.9 if st.fancy else 0.35) * k, color="#d6402b" if st.fancy else st.c("ink"))
        cv.text((sp[0], sp[1] + 6 * k), f"noise: {p.get('kind')} road{(' ' + p['name']) if p.get('name') else ''}, {dd / 1000:.0f} m", 2.2 * k, "A-ANNO-TEXT", anchor="middle",
                color="#b33222" if st.fancy else st.c("ink"), halo=st.c("paper") if st.fancy else None)
    # season winds as flowing ribbons
    seas = [s for s in ("Jun-Sep", "Dec-Feb", "Mar-May") if S0.wind_for(ctx, s)]
    lab_ = ctx.det.get("season_labels") or D.SEASON_LABEL
    for si, s in enumerate(seas):
        wnd = S0.wind_for(ctx, s)
        col = SEASON_COL.get(s, "#2a7fd4") if st.fancy else st.c("ink")
        wind_streams(cv, ctx, tf, r, wnd["from"], wnd["mean10"], col, n=5 if si == 0 else 3, reach=reach * (0.95 - 0.08 * si), upto=1.0 if si == 0 else 0.15, wide=1.0 if si == 0 else 0.7,
                     label=f"{lab_.get(s, s).split(' ')[0]} wind from {wnd['name']}, {wnd['mean10']:.1f} m/s")
    # sun path arcs: 21 Jun and 21 Dec, sunrise to sunset, suns at sunrise / noon / sunset
    Rr = min(r[2] - r[0], r[3] - r[1]) * 0.40
    for idx, (lab, day) in enumerate((("21 Jun", dt.date(ctx.year, 6, 21)), ("21 Dec", dt.date(ctx.year, 12, 21)))):
        sr, ss, t = G.sun_times_h(ctx.lat, ctx.lon, ctx.off, day)
        if sr is None:
            continue
        rad = Rr * (0.98 if idx == 0 else 0.86)
        rr_ = lambda alt: rad  # noqa: E731  (constant radius: the arc is the sun's compass direction from sunrise to sunset, the altitude is written on it)
        arc = []
        for q in range(121):
            hh = sr + (ss - sr) * q / 120
            alt, az, am = _sun_xy(ctx, day, hh)
            ux, uy = G.v_az(am)
            arc.append((cx + ux * rr_(alt), cy - uy * rr_(alt)))
        if st.fancy:
            cv.pline(arc, "C-SUN-PATH", lw=(7.5 if idx == 0 else 5.5) * k, color="#f39c34" if idx == 0 else "#f7c25b", cap="round", op=0.8)
        else:
            cv.pline(arc, "C-SUN-PATH", lw=0.7, color=st.c("ink"), dash=None if idx == 0 else "3 1.2")
        for hh, tag in ((sr + 0.25, "sunrise"), ((sr + ss) / 2, "noon"), (ss - 0.25, "sunset")):
            alt, az, am = _sun_xy(ctx, day, hh)
            ux, uy = G.v_az(am)
            p = (cx + ux * rr_(alt), cy - uy * rr_(alt))
            W.sun_icon(cv, p[0], p[1], 3.2 * k, "#f2a30f" if st.fancy else st.c("ink"), glow=True)
            cv.text((p[0], p[1] - 4.6 * k), f"{lab} {tag} {W.fmt_h(hh)}  alt {alt:.0f}°  az {az:.0f}°", 2.2 * k, "A-ANNO-TEXT", anchor="middle", bold=True, halo=st.c("paper") if st.fancy else None)
    # access: from the nearest road to the front door
    doors = [o for o in plan.openings if o["kind"] == "door" and o["exterior"]]
    if doors and roads:
        dr = max(doors, key=lambda o: o["width_mm"])
        rd = min(roads, key=lambda v: v[0].distance(Point(dr["centre"])))[0]
        rp = rd.interpolate(rd.project(Point(dr["centre"])))
        tip = (dr["centre"][0] + dr["normal"][0] * 600, dr["centre"][1] + dr["normal"][1] * 600)
        p0, p1 = tf.pt((rp.x, rp.y)), tf.pt(tip)
        mid = ((p0[0] + p1[0]) / 2 + 6 * k, (p0[1] + p1[1]) / 2)
        cv.ribbon([p0, mid, p1], "C-ACCESS", 6.5 * k, 4.5 * k, "#c0392b" if st.fancy else st.c("ink"), fop=0.75, head=10 * k)
        cv.text((p0[0] + 2 * k, p0[1] - 2 * k), "vehicle and pedestrian access", 2.3 * k, "A-ANNO-TEXT", bold=True, color="#a93226" if st.fancy else st.c("ink"),
                halo=st.c("paper") if st.fancy else None)
    # views: to the nearest green and water
    for cls, word in (("green", "view to green"), ("water", "view to water")):
        fs = [(g.distance(Point(plan.centre)), g) for g, p in _features(ctx, cls)]
        if not fs:
            continue
        dd, g = min(fs, key=lambda v: v[0])
        q = g.centroid if g.geom_type != "Point" else g
        v = (q.x - plan.centre[0], q.y - plan.centre[1])
        ln = math.hypot(*v) or 1
        a_ = tf.pt((plan.centre[0] + v[0] / ln * 9000, plan.centre[1] + v[1] / ln * 9000))
        b_ = tf.pt((plan.centre[0] + v[0] / ln * 15000, plan.centre[1] + v[1] / ln * 15000))
        cv.arrow(a_, b_, "C-VIEW", lw=0.6, color="#2e8b57" if st.fancy else st.c("ink"), head=3 * k, dash="2 1")
        cv.text((b_[0], b_[1] - 2 * k), f"{word} {dd / 1000:.0f} m", 2.2 * k, "A-ANNO-TEXT", anchor="middle", bold=True, halo=st.c("paper") if st.fancy else None)
    W.north_arrow(cv, ctx, r[0] + 9 * k, r[1] + 11 * k, 5 * k)
    W.scale_bar(cv, ctx, r[0] + 6 * k, r[3] - 7 * k, scale, metres=(0, 5, 10, 15, 20))
    # right column
    tx, tw = x0 + mw + 3 * k, x1 - (x0 + mw + 3 * k)
    r2 = W.panel(ctx, cv, tx, y0, tw, (y1 - y0) * 0.20, "Legend", "")
    yy = W.legend(cv, ctx, r2[0], r2[1] + 2 * k, [("swatch:sun", "Sun path 21 Jun (outer) and 21 Dec (inner)"), ("swatch:air", "Season wind, width = speed"),
                                                   ("neigh", "Neighbouring building (OSM)"), ("swatch:green", "Green / trees"), ("line", "Road (width by class)"),
                                                   ("swatch:hot", "Road noise / access")], title="")
    if plot is not None:
        cv.line((r2[0], yy + 1.6 * k), (r2[0] + 9 * k, yy + 1.6 * k), "C-PLOT", lw=0.6, color="#c0392b" if st.fancy else st.c("ink"), dash="4 1.5 1 1.5")
        cv.text((r2[0] + 11 * k, yy + 2.6 * k), "Plot boundary; dotted: buildable inside the setbacks", 2.1 * k, "A-ANNO-TEXT")
    r3 = W.panel(ctx, cv, tx, y0 + (y1 - y0) * 0.22, tw, (y1 - y0) * 0.27, "Wind by season", "% of hours, blowing from")
    n_ = max(len(seas), 1)
    for i_, s in enumerate(seas):
        wnd = S0.wind_for(ctx, s)
        R_ = min((r3[2] - r3[0]) / n_ / 2 - 6 * k, (r3[3] - r3[1]) / 2 - 12 * k)
        S0.wind_rose(cv, ctx, r3[0] + (r3[2] - r3[0]) * (i_ + 0.5) / n_, r3[1] + R_ + 6 * k, R_, wnd["rose"], title=lab_.get(s, s).split(" ")[0], mark=wnd["from"])
    r4 = W.panel(ctx, cv, tx, y0 + (y1 - y0) * 0.51, tw, (y1 - y0) * 0.49, "Site figures and what they mean", "")
    ln_ = []
    if seas:
        w0_ = S0.wind_for(ctx, seas[0])
        ln_.append(f"Open the {G.compass_name(w0_['from'])} side to the {lab_.get(seas[0], seas[0]).split(' ')[0].lower()} wind; outlets on the opposite side.")
    if near:
        dd, g, p, wd = min(near.values(), key=lambda v: v[0])
        ln_.append(f"Noisiest edge faces the {p.get('kind')} road {dd / 1000:.0f} m away: bedrooms away from it, a planted buffer or a solid wall on that side.")
    if ctx.det.get("facades"):
        hot = max(ctx.det["facades"], key=lambda f: f["annual_kwh_m2"])
        ln_.append(f"Most sun on the {hot['facade']} facade ({hot['annual_kwh_m2']:.0f} kWh/m2 a year): {hot['shading']}.")
    ln_.append("Indicative: OpenStreetMap is volunteer-mapped; check roads, trees and neighbours on site.")
    sd_ = ctx.sd or {}
    pl_ = sd_.get("plot") or {}
    fp_ = plan.envelope.area / 1e6
    fig = [["Place", f"{ctx.lat:.4f} N, {ctx.lon:.4f} E"], ["House footprint", f"{fp_:.0f} m2, {len(ctx.scene.get('storeys') or [1])} storey(s), {plan.total_height_mm / 1000:.1f} m high"]]
    if pl_.get("area_m2"):
        fig.append(["Plot", f"{pl_['area_m2']:.0f} m2; buildable {pl_.get('buildable_area_m2') or 0:.0f} m2; footprint covers {fp_ / pl_['area_m2'] * 100:.0f}%"])
    for lab_s, day_s in (("21 Jun", dt.date(ctx.year, 6, 21)), ("21 Dec", dt.date(ctx.year, 12, 21))):
        sr_, ss_, tt_ = G.sun_times_h(ctx.lat, ctx.lon, ctx.off, day_s)
        if sr_ is not None:
            fig.append([f"Sun {lab_s}", f"rise {tt_['sunrise']}, noon alt {_sun_xy(ctx, day_s, (sr_ + ss_) / 2)[0]:.0f} deg, set {tt_['sunset']}"])
    for s_ in seas:
        w_ = S0.wind_for(ctx, s_)
        fig.append([f"Wind {lab_.get(s_, s_).split(' ')[0]}", f"from {w_['name']}, {w_['mean10']:.1f} m/s at 10 m, {(w_['rose'] or {}).get('calm_pct', 0):.0f}% calm"])
    if near:
        dd, g, p, wd = min(near.values(), key=lambda v: v[0])
        fig.append(["Nearest main road", f"{p.get('kind')}{(' ' + p['name']) if p.get('name') else ''}, {dd / 1000:.0f} m"])
    if (ctx.obs or {}).get("sky_view_pct") is not None:
        fig.append(["Sky view", f"{ctx.obs['sky_view_pct']:.0f}% (neighbours raise the horizon up to {max(((ctx.obs.get('horizon') or {}).get('alt_deg') or [0])):.0f} deg)"])
    yb_ = W.table(cv, ctx, r4[0], r4[1], ["Figure", "Value"], fig, size=2.3, row_h=min(7.5, (r4[3] - r4[1]) * 0.62 / k / (len(fig) + 1.3) / st.tsm), widths=[(r4[2] - r4[0]) / k * f_ for f_ in (0.27, 0.73)], aligns=["start", "start"])
    W.notes(cv, ctx, r4[0], yb_ + 4 * k, ln_, w=r4[2] - r4[0], title="", size=2.1)
    return cv


# ================================================================== 09 ENVIRONMENTAL SECTION
def _cut(ctx):
    """The section line: along the axis the main season wind blows, through the place that crosses the most exterior windows."""
    plan = ctx.plan
    w = S0.wind_for(ctx, "Jun-Sep") or next((S0.wind_for(ctx, s) for s in S0.SEA_ORDER if S0.wind_for(ctx, s)), None)
    fm = ((w["from"] if w else 180) + plan.north) % 360
    ux, uy = G.v_az(fm)
    axis = (1.0, 0.0) if abs(ux) >= abs(uy) else (0.0, 1.0)
    side = (axis[1], axis[0])
    b = plan.bounds
    best = None
    lo, hi = (b[1], b[3]) if axis == (1.0, 0.0) else (b[0], b[2])
    for q in range(41):
        pos = lo + (hi - lo) * (0.08 + 0.84 * q / 40)
        hits = [o for o in plan.window_openings() if abs((o["centre"][1] if axis == (1.0, 0.0) else o["centre"][0]) - pos) < 900 and abs(o["normal"][0] * axis[0] + o["normal"][1] * axis[1]) > 0.7]
        sc = len(hits) + 0.001 * (1 - abs(q - 20) / 20)
        if best is None or sc > best[0]:
            best = (sc, pos, hits)
    pos = best[1]
    if axis == (1.0, 0.0):
        line = LineString([(b[0] - 50, pos), (b[2] + 50, pos)])
        s_of = lambda p: p[0]  # noqa: E731
    else:
        line = LineString([(pos, b[1] - 50), (pos, b[3] + 50)])
        s_of = lambda p: p[1]  # noqa: E731
    windward = 1 if (ux * axis[0] + uy * axis[1]) > 0 else -1  # +1: the wind comes from the +s end
    return line, axis, s_of, best[2], windward, w


def sheet_envsection(ctx):
    """Section through every storey along the main wind: slabs, walls, windows with their chajja, levels, the sun arc and the light fans
    through each storey's windows, cool air in low and warm air out high on every floor, ground and footings."""
    plan0, st, k = ctx.plan, ctx.st, ctx.k
    cv, a = W.page(ctx, "Sun, light and air in section", f"Every floor cut along the main wind  -  {ctx.meta.get('place') or ''}", "09")
    x0, y0, x1, y1 = a
    line, axis, s_of, _wins, windward, wnd = _cut(ctx)
    pw_ = 0.74
    r = W.panel(ctx, cv, x0, y0, (x1 - x0) * pw_, (y1 - y0) * 0.855, "Section B-B along the main wind", f"cut along model {'x' if axis == (1.0, 0.0) else 'y'}; windows within 0.9 m of the cut shown")
    plans = []
    for nm in [s["name"] for s in (ctx.scene.get("storeys") or [])] or [plan0.storey]:
        try:
            plans.append(G.Plan(ctx.scene, nm))
        except ValueError:
            continue
    plans.sort(key=lambda p_: p_.z0)

    def segs_of(pl):
        out = []
        for rm in pl.rooms:
            g = rm["poly"].intersection(line)
            for part in (g.geoms if hasattr(g, "geoms") else [g]):
                if part.is_empty or part.geom_type != "LineString" or part.length < 200:
                    continue
                c = list(part.coords)
                out.append((min(s_of(c[0]), s_of(c[-1])), max(s_of(c[0]), s_of(c[-1])), rm))
        out.sort(key=lambda v: v[0])
        return out

    def end_wins(pl):
        d = {}
        for o in pl.window_openings():
            nd = o["normal"][0] * axis[0] + o["normal"][1] * axis[1]
            if line.distance(Point(o["centre"])) < 900 and abs(nd) > 0.7:
                d.setdefault(1 if nd > 0 else -1, o)
        return d

    levels = [(pl, segs_of(pl)) for pl in plans]
    levels = [(pl, sg) for pl, sg in levels if sg]
    if not levels:
        cv.text((r[0] + 5 * k, r[1] + 20 * k), "The cut does not cross a room.", 4 * k, "A-ANNO-TEXT")
        return cv
    smin = min(sg[0][0] for _, sg in levels) - 230
    smax = max(sg[-1][1] for _, sg in levels) + 230
    slab = max(float(levels[0][0].slab_mm), 150.0)
    z_top = max(pl.z0 + pl.height_mm for pl, _ in levels)
    H = z_top + slab  # top of the roof slab
    Rarc0 = (smax - smin) / 2 + 3500
    top_z = H * 0.4 + Rarc0 * 0.62 + 1200
    tot_w, tot_h = (smax - smin) + 5000, top_z + 1900
    scale = K.fit_scale(tot_w, tot_h, r[2] - r[0] - 8 * k, r[3] - r[1] - 18 * k, standard=(20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200, 250, 300))
    s_ = 1.0 / scale
    ox = (r[0] + r[2]) / 2 - ((smin + smax) / 2) * s_
    oy = (r[1] + r[3]) / 2 + (top_z - 1700) / 2 * s_
    X = lambda v: ox + v * s_  # noqa: E731
    Y = lambda z: oy - z * s_  # noqa: E731
    ink = st.c("ink")
    if st.fancy:
        cv.rect(r[0], r[1], r[2] - r[0], Y(0) - r[1], "C-SITE", fill="url(#skyg)", fop=0.55)
        cv.rect(r[0], Y(0), r[2] - r[0], r[3] - Y(0), "C-SITE", fill="#cdbf9b", fop=0.6)
    cv.line((r[0] + 2 * k, Y(0)), (r[2] - 2 * k, Y(0)), "C-SITE", lw=0.5)
    fill_cut = "#5b6168" if st.fancy else None

    def solid(x_a, x_b, z_a, z_b, fill=None, hatch=45):
        pts = [(X(x_a), Y(z_a)), (X(x_b), Y(z_a)), (X(x_b), Y(z_b)), (X(x_a), Y(z_b))]
        cv.pline(pts, "C-SECT-CUT", closed=True, fill=(fill or fill_cut) if st.fancy else None, color=st.c("wall") if st.fancy else ink, lw=0.35)
        if not st.fancy:
            for ln in K.hatch_lines(Polygon(pts), hatch, 0.9 * k):
                cv.line(ln.coords[0], ln.coords[-1], "A-WALL-HATCH", lw=0.09)

    # ground: slab on grade, strip footings, soil, ground level
    solid(smin - 1500, smax + 1500, -slab, 0)
    for xe in (smin - 230, smax - 230):
        solid(xe - 350, xe + 580, -1100, -slab, fill="#7f858c")
    cv.text((r[0] + 3 * k, Y(0) + 5 * k), "GL +0.000", 2.5 * k, "A-ANNO-TEXT", color=st.c("ink2"))
    cv.text((r[0] + 3 * k, Y(-1300) + 4 * k), "natural ground / compacted fill", 2.5 * k, "A-ANNO-TEXT", color=st.c("ink2"), italic=True)
    oh = float(ctx.spec.get("overhang_mm") or 600)
    rays = []
    cxs = (smin + smax) / 2
    Rarc = (smax - smin) / 2 + 3500
    for li, (pl, sg) in enumerate(levels):
        z0, zt = pl.z0, pl.z0 + pl.height_mm
        ew = end_wins(pl)
        nxt = levels[li + 1][0].z0 if li + 1 < len(levels) else None
        solid(smin - 300, smax + 300, zt, nxt if nxt is not None and nxt > zt + 1 else zt + slab)
        walls = [(smin, smin + 230), (smax - 230, smax)]
        for (a0, a1, ra), (b0, b1, rb) in zip(sg, sg[1:]):
            if b0 - a1 > 40:
                walls.append((a1, b0))
        for w0_, w1_ in walls:
            sgn = -1 if w0_ <= smin + 1 else 1 if w1_ >= smax - 1 else 0
            o = ew.get(sgn) if sgn else None
            if o:
                solid(w0_, w1_, z0, z0 + o["sill_mm"], hatch=45)
                solid(w0_, w1_, z0 + o["sill_mm"] + o["height_mm"], zt, hatch=45)
                cv.line((X((w0_ + w1_) / 2), Y(z0 + o["sill_mm"])), (X((w0_ + w1_) / 2), Y(z0 + o["sill_mm"] + o["height_mm"])), "A-GLAZ", lw=0.9, color=st.c("glass") if st.fancy else ink)
                xo = w0_ if sgn < 0 else w1_
                hd = z0 + o["sill_mm"] + o["height_mm"]
                cv.pline([(X(xo), Y(hd + 150)), (X(xo + sgn * oh), Y(hd + 80)), (X(xo + sgn * oh), Y(hd)), (X(xo), Y(hd))], "C-SECT-CUT", closed=True, fill=fill_cut, color=ink, lw=0.3)
            else:
                door = any(abs(s_of(dd["centre"]) - (w0_ + w1_) / 2) < 700 and dd["kind"] in ("door", "passage") and line.distance(Point(dd["centre"])) < 900 for dd in pl.openings)
                solid(w0_, w1_, z0 + (2100 if door else 0), zt)
        for a0, a1, rm in sg:
            nm_, seg_w = str(rm.get("name") or "").upper(), (a1 - a0) * s_ * 0.94
            fs_ = 2.6 * k * st.tsm if 2.6 * k * st.tsm >= 2.5 else 2.5  # the canvas never sets type under 2.5 mm
            cw_ = fs_ * 0.66  # width of one capital, mm
            lines_ = [nm_] if len(nm_) * cw_ <= seg_w else nm_.split()
            if max(len(x_) for x_ in lines_) * cw_ <= seg_w and len(lines_) <= 3:
                for q_, ln_ in enumerate(lines_):
                    cv.text((X((a0 + a1) / 2), Y(z0 + 250) - (len(lines_) - 1 - q_) * fs_ * 1.2), ln_, 2.6 * k, "A-ANNO-TEXT", anchor="middle", bold=True, color=st.c("ink2"))
            else:  # a narrow room (passage, wardrobe): the name stands up the wall
                cv.text((X((a0 + a1) / 2) + fs_ * 0.35, Y(z0 + 400)), nm_[:int(pl.height_mm * s_ * 0.85 / cw_)], 2.6 * k, "A-ANNO-TEXT", anchor="start", bold=True, color=st.c("ink2"), rot=90)
        # level mark on the left margin
        cv.line((X(smin - 2800), Y(z0)), (X(smin - 300), Y(z0)), "A-ANNO-DIMS", lw=0.2, dash="2 1", color=st.c("ink2"))
        cv.text((X(smin - 2800), Y(z0) - 1.0 * k), f"{str(pl.storey).upper()} FLOOR +{z0 / 1000:.3f}   clear height {(pl.height_mm / 1000):.2f} m", 2.5 * k, "A-ANNO-TEXT", color=st.c("ink2"))
        pl._ew = ew
    # roof: insulation, parapet
    cv.pline([(X(smin - 300), Y(H)), (X(smax + 300), Y(H)), (X(smax + 300), Y(H + 120)), (X(smin - 300), Y(H + 120))], "C-INSUL", closed=True, fill="#f3d36b" if st.fancy else None, color=ink, lw=0.2)
    if not st.fancy:
        for i in range(int((smax - smin + 600) / 300)):
            xx = smin - 300 + i * 300
            cv.line((X(xx), Y(H)), (X(xx + 150), Y(H + 120)), "C-INSUL", lw=0.12)
    solid(smin - 230, smin, H, H + 900)
    solid(smax, smax + 230, H, H + 900)
    cv.line((X(smin - 2800), Y(H)), (X(smin - 300), Y(H)), "A-ANNO-DIMS", lw=0.2, dash="2 1", color=st.c("ink2"))
    cv.text((X(smin - 2800), Y(H) - 1.0 * k), f"ROOF +{H / 1000:.3f}", 2.5 * k, "A-ANNO-TEXT", color=st.c("ink2"))
    # dotted sun-path arc and suns placed by their angle in the section plane
    cv.pline([p_ for p_ in [(X(cxs + math.cos(math.radians(t)) * Rarc), Y(math.sin(math.radians(t)) * Rarc * 0.62 + H * 0.4)) for t in range(0, 181, 3)] if r[0] + 2 * k < p_[0] < r[2] - 2 * k],
             "C-SUN-PATH", lw=0.35, color="#c98a1a" if st.fancy else ink, dash="0.6 1.6")
    for lab, day, col in (("21 Jun", dt.date(ctx.year, 6, 21), "#f08a2c"), ("21 Dec", dt.date(ctx.year, 12, 21), "#f2c230")):
        for hh in (9, 12, 15):
            alt, az, am = _sun_xy(ctx, day, hh)
            if alt < 5:
                continue
            u = G.v_az(am)
            c_ = u[0] * axis[0] + u[1] * axis[1]
            sgn = 1 if c_ >= 0 else -1
            prof = math.degrees(math.atan2(math.tan(math.radians(alt)), max(abs(c_), 1e-3)))
            t_ = prof if sgn > 0 else 180 - prof
            sp = (cxs + math.cos(math.radians(t_)) * Rarc, math.sin(math.radians(t_)) * Rarc * 0.62 + H * 0.4)
            W.sun_icon(cv, X(sp[0]), Y(sp[1]), 3.0 * k, "#f2a30f" if st.fancy else ink, glow=True)
            cv.text((X(sp[0]), Y(sp[1]) + (-4.6 * k if lab == "21 Jun" else 7.0 * k)), f"{lab} {hh}:00  {prof:.0f}°", 2.5 * k, "A-ANNO-TEXT", anchor="middle", bold=True)
            tp = math.tan(math.radians(prof))
            for pl, sg in levels:
                o = pl._ew.get(sgn)
                if not o or abs(c_) < 0.12:
                    continue
                z0 = pl.z0
                xo = smin if sgn < 0 else smax
                head, sill = o["sill_mm"] + o["height_mm"], o["sill_mm"]
                z_hi = min(head, head - oh * tp)
                if z_hi <= sill:
                    continue
                fx = lambda z, xo=xo, sgn=sgn: xo - sgn * (z / tp)  # noqa: E731
                poly = [(X(sp[0]), Y(sp[1])), (X(xo), Y(z0 + z_hi)), (X(fx(z_hi)), Y(z0)), (X(fx(sill)), Y(z0)), (X(xo), Y(z0 + sill))]
                cv.pline(poly, "C-SUN-FAN", closed=True, fill=col if st.fancy else None, fop=0.18, color=col if st.fancy else ink, lw=0.15, dash=None if st.fancy else "1 1")
                cv.line((X(fx(z_hi)), Y(z0) - 0.6 * k), (X(fx(sill)), Y(z0) - 0.6 * k), "C-SUN", lw=1.6 * k, color=col if st.fancy else ink)
                rays.append((str(pl.storey), lab, hh, abs(fx(sill) - fx(z_hi)) / 1000, sgn, prof))
    # air on every floor: cool in low on the windward side, warm up and out high on the leeward side
    for pl, sg in levels:
        z0, Hs = pl.z0, pl.height_mm
        wi, le = pl._ew.get(windward), pl._ew.get(-windward)
        xw, xl = (smax, smin) if windward > 0 else (smin, smax)
        zin = z0 + ((wi["sill_mm"] + 250) if wi else 900)
        zout = z0 + ((le["sill_mm"] + le["height_mm"] - 250) if le else Hs - 600)
        dirn = -windward
        cool = [(X(xw + windward * 2800), Y(zin - 200)), (X(xw + windward * 900), Y(zin)), (X(xw), Y(zin)), (X(xw + dirn * 1800), Y(zin - 300)), (X(cxs), Y(z0 + 650)), (X(xl - dirn * 2600), Y(z0 + 900))]
        cv.ribbon(cool, "C-AIR", 5.0 * k, 2.6 * k, "#2f7fd1" if st.fancy else ink, fop=0.8, head=6.5 * k)
        warm = [(X(xl - dirn * 2600), Y(z0 + 1300)), (X(xl - dirn * 1500), Y(z0 + Hs * 0.62)), (X(xl - dirn * 700), Y(zout)), (X(xl), Y(zout)), (X(xl + dirn * 1600), Y(zout + 500)), (X(xl + dirn * 2800), Y(zout + 1100))]
        cv.ribbon(warm, "C-AIR", 3.0 * k, 5.0 * k, "#d1431f" if st.fancy else ink, fop=0.8, head=6.5 * k)
        callout(cv, ctx, cool[1], (cool[1][0], cool[1][1] + 9 * k), f"{pl.storey}: cool air in low ({wnd['name'] if wnd else ''} wind)", color="#1f62a8" if st.fancy else None)
        callout(cv, ctx, warm[-2], (warm[-2][0], warm[-2][1] - 8 * k), f"{pl.storey}: warm air leaves high", color="#b3361a" if st.fancy else None)
    callout(cv, ctx, (X(cxs), Y(H + 60)), (X(cxs) + 18 * k, Y(H + 1700)), "roof insulation + reflective finish (heat from the roof)")
    top_pl = levels[-1][0]
    ewt = top_pl._ew
    if ewt:
        sg_ = next(iter(ewt))
        o = ewt[sg_]
        xo = smin if sg_ < 0 else smax
        hd = top_pl.z0 + o["sill_mm"] + o["height_mm"]
        callout(cv, ctx, (X(xo + sg_ * 300), Y(hd + 100)), (X(xo + sg_ * 300) + sg_ * 14 * k, Y(hd + 1300)), f"chajja {oh:.0f} mm over every window head")
    W.scale_bar(cv, ctx, r[0] + 6 * k, r[3] - 6 * k, scale, metres=(0, 1, 2, 3, 4, 5))
    # right column: key plan, light patches, levels
    tx, tw = x0 + (x1 - x0) * pw_ + 3 * k, x1 - (x0 + (x1 - x0) * pw_ + 3 * k)
    r2 = W.panel(ctx, cv, tx, y0, tw, (y1 - y0) * 0.52, "Key plan", f"cut B-B on the {levels[0][0].storey} floor")
    tfk, _ = S0.fit_plan(ctx, (r2[0], r2[1], r2[2] - 10 * k, r2[3]), margin_mm=600)
    W.plan_base(cv, ctx, tfk, room_fill=True, labels=False, swings=False)
    c0, c1 = list(line.coords)
    cv.line(tfk.pt(c0), tfk.pt(c1), "C-SECT-CUT", lw=0.6, dash="4 1 1 1", color=ink)
    for pt_ in (tfk.pt(c0), tfk.pt(c1)):
        cv.circle(pt_, 2.2 * k, "C-SECT-CUT", fill=st.c("paper"), stroke=ink, lw=0.3)
        cv.text((pt_[0], pt_[1] + 0.9 * k), "B", 2.2 * k, "A-ANNO-TEXT", anchor="middle", bold=True)
    W.north_arrow(cv, ctx, r2[2] - 5 * k, r2[1] + 8 * k, 4 * k)
    r3 = W.panel(ctx, cv, tx, y0 + (y1 - y0) * 0.54, tw, (y1 - y0) * 0.26, "Light on the floor", "depth of the sunlit strip behind each window")
    rows_t = [[f"{s_n} {l} {h}:00", f"{d:.1f} m", f"sun {p:.0f} deg", "+s end" if sg > 0 else "-s end"] for s_n, l, h, d, sg, p in rays] or [["no direct sun", "through the cut windows", "", ""]]
    W.table(cv, ctx, r3[0], r3[1], ["Floor, time", "Sunlit strip", "Profile angle", "Window"], rows_t[:14], size=2.0, row_h=min(5.0, (r3[3] - r3[1]) / k / (min(len(rows_t), 14) + 1.4) / st.tsm), widths=[(r3[2] - r3[0]) / k * f for f in (0.38, 0.22, 0.22, 0.18)])
    r5 = W.panel(ctx, cv, tx, y0 + (y1 - y0) * 0.80, tw, (y1 - y0) * 0.20, "Levels", "mm above ground level")
    lv_rows = [[str(pl.storey), f"+{pl.z0:.0f}", f"{pl.height_mm:.0f}", (f"{min(o['sill_mm'] for o in pl.window_openings()):.0f} / {max(o['sill_mm'] + o['height_mm'] for o in pl.window_openings()):.0f}" if pl.window_openings() else "-")] for pl, _ in levels]
    lv_rows.append(["Roof slab top", f"+{H:.0f}", f"slab {slab:.0f}", f"parapet +{H + 900:.0f}"])
    W.table(cv, ctx, r5[0], r5[1], ["Level", "Floor", "Clear height", "Sill / head"], lv_rows, size=2.0, row_h=min(5.0, (r5[3] - r5[1]) / k / (len(lv_rows) + 1.4) / st.tsm), widths=[(r5[2] - r5[0]) / k * f for f in (0.30, 0.22, 0.24, 0.24)])
    r4 = W.panel(ctx, cv, x0, y0 + (y1 - y0) * 0.875, (x1 - x0) * pw_, (y1 - y0) * 0.125, "Notes", "")
    W.notes(cv, ctx, r4[0], r4[1] + 2 * k, ["Sun positions are this site's (NOAA), placed by their angle in the cut plane; light fans pass each window's chajja and land on that floor.",
                                         "Air: wind pressure pushes cool air in through the low part of the windward window and warm air rises and leaves high on the far side, on every floor (indicative, not CFD).",
                                         "Footings, slab on grade and the soil line are schematic; storey heights, sills and heads come from the model."], w=r4[2] - r4[0], title="", size=2.0)
    return cv


# ================================================================== 10 SHADING STRATEGY
def _gain(ctx, day, facade_compass, sill, head, depth, fins=0.0, step=0.25):
    """Clear-sky direct sun on the glass of a window over one day (Wh/m2), with and without the overhang `depth` (mm) and side fins (mm).
    Returns (gain with no shading, gain with this shading, peak hour, profile angle at the peak)."""
    tot0 = tot1 = 0.0
    peak = None
    hh = 5.0
    while hh <= 19.0:
        alt, az, am = S0.sun_pos(ctx, day, hh)
        if alt > 3:
            ci = math.cos(math.radians(alt)) * math.cos(math.radians(az - facade_compass))
            if ci > 0.02:
                beam = 900.0 * math.sin(math.radians(alt)) ** 0.25 * ci
                cz = math.cos(math.radians(az - facade_compass))
                tp = math.tan(math.radians(alt)) / max(cz, 1e-3)
                z_hi = head - depth * tp
                lit_v = max(0.0, min(1.0, (z_hi - sill) / max(head - sill, 1)))
                lit_h = 1.0
                if fins > 0:
                    lit_h = max(0.0, 1.0 - fins * abs(math.tan(math.radians(az - facade_compass))) / 1200.0)
                tot0 += beam * step
                tot1 += beam * lit_v * lit_h * step
                if peak is None or beam > peak[0]:
                    peak = (beam, hh, math.degrees(math.atan(tp)), lit_v * lit_h)
        hh += step
    return tot0, tot1, peak


def _win_panel(cv, ctx, r, o, depth, fins, day, peak, title, gain_txt, good):
    st, k = ctx.st, ctx.k
    ink = st.c("ink")
    sill, head = o["sill_mm"], o["sill_mm"] + o["height_mm"]
    H = ctx.plan.height_mm
    s_ = min((r[2] - r[0]) / 5200.0, (r[3] - r[1] - 16 * k) / (H + 900.0))
    wx = r[0] + (r[2] - r[0]) * 0.52
    gy = r[3] - 13 * k
    X = lambda v: wx + v * s_  # noqa: E731  (v: mm, + inside the room)
    Y = lambda z: gy - z * s_  # noqa: E731
    if st.fancy:
        cv.rect(r[0], r[1], wx - r[0], gy - r[1], "C-SITE", fill="url(#skyg)", fop=0.5)
        cv.rect(wx, r[1], r[2] - wx, gy - r[1], "C-ROOM", fill="#fbe3cf" if not good else "#e3f0e6", fop=0.7)
    cv.line((r[0] + 2 * k, gy), (r[2] - 2 * k, gy), "C-SITE", lw=0.5)
    t = 230
    for za, zb in ((0, sill), (head, H)):
        cv.rect(X(0), Y(zb), t * s_, (zb - za) * s_, "C-SECT-CUT", fill="#5b6168" if st.fancy else None, stroke=ink, lw=0.3)
    cv.rect(X(-200), Y(H + 150), 5000 * s_, 150 * s_, "C-SECT-CUT", fill="#5b6168" if st.fancy else None, stroke=ink, lw=0.3)
    cv.line((X(t / 2), Y(sill)), (X(t / 2), Y(head)), "A-GLAZ", lw=0.9, color=st.c("glass") if st.fancy else ink)
    if depth > 0:
        cv.pline([(X(0), Y(head + 150)), (X(-depth), Y(head + 80)), (X(-depth), Y(head)), (X(0), Y(head))], "C-SECT-CUT", closed=True, fill="#5b6168" if st.fancy else None, color=ink, lw=0.3)
        cv.dim((X(-depth), Y(head + 150)), (X(0), Y(head + 150)), -4 * k, text=f"{depth:.0f} mm", size=2.4 * k)
    if fins > 0:
        cv.text((X(-300), Y(head + 650)), f"+ side fins {fins:.0f} mm", 2.3 * k, "A-ANNO-TEXT", anchor="end", bold=True)
    if peak:
        _, hh, prof, litf = peak
        tp = math.tan(math.radians(prof))
        z_hi = max(sill, min(head, head - depth * tp))
        z0_ = head if depth > 0 else z_hi
        L = min(2600.0, (Y(z0_) - r[1] - 12 * k) / s_ / max(tp, 1e-3), (X(-depth) - r[0] - 8 * k) / s_)  # the ray stays inside its panel
        for z_ in (head if depth == 0 else head + 0, ):
            pass
        ray_from = (X(-L), Y(z_hi + L * tp)) if depth == 0 else (X(-depth - L), Y(head + L * tp))
        if depth > 0:  # through the chajja edge down to the glass
            cv.line((X(-depth), Y(head)), (X(0), Y(z_hi)), "C-SECT-RAY", lw=0.5, color="#e8a015" if st.fancy else ink)
            cv.line(ray_from, (X(-depth), Y(head)), "C-SECT-RAY", lw=0.5, color="#e8a015" if st.fancy else ink)
        if depth == 0:
            cv.line(ray_from, (X(0), Y(z_hi)), "C-SECT-RAY", lw=0.5, color="#e8a015" if st.fancy else ink)
        W.sun_icon(cv, ray_from[0], ray_from[1], 2.6 * k, "#f2a30f" if st.fancy else ink, glow=True)
        cv.text((ray_from[0] + 3.5 * k, ray_from[1] + 1 * k), f"{day.strftime('%d %b')} {W.fmt_h(hh)}, profile {prof:.0f}°", 2.2 * k, "A-ANNO-TEXT", bold=True)
        if z_hi > sill:  # sun on the glass and the floor
            fx = lambda z: z / tp  # noqa: E731
            cv.pline([(X(t / 2), Y(z_hi)), (X(t / 2), Y(sill)), (X(fx(sill)), Y(0)), (X(fx(z_hi)), Y(0))], "C-SUN-FAN", closed=True, fill="#ffd35a" if st.fancy else None, fop=0.55,
                     color="#e8a015" if st.fancy else ink, lw=0.15)
        shade = 1 - litf
        cv.text((X(2600), Y(H * 0.55)), f"glass {shade * 100:.0f}% in shade", 2.6 * k, "A-ANNO-TEXT", anchor="middle", bold=True)
    cv.text((r[0] + 2 * k, r[1] + 3.5 * k), title, 2.8 * k, "A-ANNO-TEXT", bold=True)
    col = "#4e8f5c" if good else "#c0573a"
    cv.rect(r[0] + 1 * k, r[3] - 10 * k, r[2] - r[0] - 2 * k, 8 * k, "A-ANNO-SYMB", fill=col if st.fancy else None, stroke=None if st.fancy else ink, lw=0.3, r=1 * k)
    cv.text(((r[0] + r[2]) / 2, r[3] - 4.6 * k), gain_txt, 2.8 * k, "A-ANNO-TEXT", anchor="middle", bold=True, color="#ffffff" if st.fancy else ink)


def sheet_shading(ctx):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    cv, a = W.page(ctx, "Shading strategy per facade", f"The overhang there now against the one this climate needs, at the hottest sun  -  {ctx.meta.get('place') or ''}", "10")
    x0, y0, x1, y1 = a
    hot_m = ctx.det.get("hot_month") or 5
    day = dt.date(ctx.year, hot_m, 21)
    oh_now = float(ctx.spec.get("overhang_mm") or 600)
    facs = {}
    for o in plan.window_openings():
        if not o["glazed"]:
            continue
        nm = ["N", "E", "S", "W"][int(((o["az_compass"] % 360) + 45) // 90) % 4]
        if nm not in facs or o["glazing_m2"] > facs[nm]["glazing_m2"]:
            facs[nm] = o
    adv = {f["facade"]: f for f in (ctx.det.get("facades") or [])}
    names = [n for n in ("S", "W", "E", "N") if n in facs]
    if not names:
        cv.text((x0 + 10, y0 + 20), "No exterior glazed windows on this storey.", 4 * k, "A-ANNO-TEXT")
        return cv
    rh = (y1 - y0 - 3 * k * (len(names) - 1)) / len(names)
    rows_t = []
    for i, nm in enumerate(names):
        o = facs[nm]
        az = {"N": 0, "E": 90, "S": 180, "W": 270}[nm]
        sill, head = o["sill_mm"], o["sill_mm"] + o["height_mm"]
        a_ = adv.get(nm) or {}
        mpm = ((a_.get("overhang_m_per_m") or {}).get("hot month") or 0.0)
        fins = 0.0
        need = mpm * o["height_mm"]
        if mpm > 0.8:  # a flat overhang would be too deep: fins plus a 900 mm overhang
            fins, need = 450.0, 900.0
        need = max(0.0, round(need / 50.0) * 50.0)
        g0, g_now, pk_now = _gain(ctx, day, az, sill, head, oh_now)
        _, g_new, pk_new = _gain(ctx, day, az, sill, head, max(need, oh_now), fins)
        b_now = (1 - g_now / g0) * 100 if g0 else 100
        b_new = (1 - g_new / g0) * 100 if g0 else 100
        yy = y0 + i * (rh + 3 * k)
        pw = (x1 - x0) * 0.36
        r1 = W.panel(ctx, cv, x0, yy, pw, rh, f"{nm} facade  -  window {o['ref']}  ({o['width_mm']:.0f} x {o['height_mm']:.0f})", "existing")
        _win_panel(cv, ctx, r1, o, oh_now, 0, day, pk_now, f"NOW: chajja {oh_now:.0f} mm", f"SOLAR GAIN BLOCKED: {b_now:.0f}%", b_now >= 70)
        r2 = W.panel(ctx, cv, x0 + pw + 3 * k, yy, pw, rh, f"{nm} facade  -  recommended", a_.get("shading") or "")
        _win_panel(cv, ctx, r2, o, max(need, oh_now), fins, day, pk_new, (f"RECOMMENDED: {max(need, oh_now):.0f} mm" + (" + fins" if fins else "")) if (need > oh_now or fins)
                   else f"RECOMMENDED: keep the {oh_now:.0f} mm chajja (enough)", f"SOLAR GAIN BLOCKED: {b_new:.0f}%",
                   b_new >= 70)
        r3 = W.panel(ctx, cv, x0 + 2 * (pw + 3 * k), yy, x1 - (x0 + 2 * (pw + 3 * k)), rh, f"{nm} facade in numbers", f"21 {MON[hot_m - 1]}, hottest month")
        w_m2 = o["width_mm"] * o["height_mm"] / 1e6
        lines = [f"Direct sun on this glass on 21 {MON[hot_m - 1]} (clear sky): {g0 / 1000:.1f} kWh/m2 a day, {g0 / 1000 * w_m2:.1f} kWh through the {w_m2:.1f} m2 window.",
                 f"Now: {b_now:.0f}% blocked. Recommended: {b_new:.0f}% blocked, {max(0, g_now - g_new) / 1000 * w_m2 * 0.6:.2f} kWh less heat a day (glass SHGC 0.6).",
                 f"Year on this facade: {a_.get('annual_kwh_m2', 0):.0f} kWh/m2 ({a_.get('level', '-')}); glass {a_.get('glazing', '-')}.",
                 "Less sun on the glass means a cooler room: every kWh kept out is a kWh the fan or AC does not remove (indicative, clear sky)."]
        tb_ = [["Overhang depth", f"{oh_now:.0f} mm", f"{max(need, oh_now):.0f} mm"], ["Side fins", "none", (f"{fins:.0f} mm" if fins else "none")],
               ["Solar gain blocked", f"{b_now:.0f}%", f"{b_new:.0f}%"], ["Sun on the glass a day", f"{g_now / 1000 * w_m2:.1f} kWh", f"{g_new / 1000 * w_m2:.1f} kWh"],
               ["Window", f"{o['width_mm']:.0f} x {o['height_mm']:.0f}", f"{w_m2:.1f} m2"], ["Year on this facade", f"{a_.get('annual_kwh_m2', 0):.0f} kWh/m2", str(a_.get("level", "-"))]]
        yb_ = W.table(cv, ctx, r3[0], r3[1], ["Measure", "Now", "Recommended"], tb_, size=2.4, row_h=min(7.5, (r3[3] - r3[1]) * 0.5 / k / (len(tb_) + 1.3) / st.tsm),
                      widths=[(r3[2] - r3[0]) / k * f_ for f_ in (0.42, 0.29, 0.29)])
        W.notes(cv, ctx, r3[0], yb_ + 3 * k, lines[:2], w=r3[2] - r3[0], title="", size=2.4)
        rows_t.append((nm, b_now, b_new))
    return cv


# ================================================================== 11 SHADOWS AND LIGHT HOUR BY HOUR
def _shadow_plan(cv, ctx, rect, scale, day, h):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    tf = K.Tf(scale, plan.centre, ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2))
    alt, az, am = S0.sun_pos(ctx, day, h)
    if st.fancy:
        cv.rect(rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1], "C-SITE", fill=st.c("ground"), r=0.8 * k)
    shadows = []
    for poly, hh, name, src in ctx.neigh:
        sh = G.shadow_of(poly, hh, alt, am)
        if sh is not None:
            shadows.append(sh)
    sb = G.shadow_of(plan.envelope, plan.total_height_mm, alt, am)
    if sb is not None:
        shadows.append(sb)
    if shadows:
        shp = W.clip_to(tf.geom(unary_union(shadows).difference(plan.envelope)), rect)
        if shp is not None and not shp.is_empty:
            cv.zone(shp, "shadow", "C-SHADOW")
    for poly, hh, name, src in ctx.neigh:
        pp = W.clip_to(tf.geom(poly), rect)
        if pp is not None and not pp.is_empty:
            cv.zone(pp, "neigh", "C-NEIGH")
    W.plan_base(cv, ctx, tf, room_fill=True, labels=False, swings=False)
    lit = 0.0
    if alt > 4:
        pts = [G.room_sun_patch(plan, rm, alt, am, az, float(ctx.spec.get("overhang_mm") or 600), ctx.obs) for rm in plan.rooms]
        pts = [p for p in pts if p is not None]
        if pts:
            u = unary_union(pts)
            lit = u.area / 1e6
            pp = tf.geom(u)
            cv.poly(pp, "C-SUN-HATCH", fill=st.c("sun") if st.fancy else "#8c8c8c", fop=0.8 if st.fancy else 0.45)
            for pg in K._polys(pp):
                cv.pline(list(pg.exterior.coords), "C-SUN", lw=0.35, closed=True, color="#c77800" if st.fancy else st.c("ink"))
        ux, uy = G.v_az(am)
        c_ = (rect[2] - 6 * k, rect[1] + 6 * k)
        W.sun_icon(cv, c_[0] + ux * 3.5 * k, c_[1] - uy * 3.5 * k, 1.8 * k, st.c("sun") if st.fancy else st.c("ink"))
    return alt, lit


def sheet_timeseries(ctx):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    cv, a = W.page(ctx, "Shadows and light through the day", f"Ground shadows and the sun on the floor every two hours, three days of the year  -  {ctx.meta.get('place') or ''}", "11")
    x0, y0, x1, y1 = a
    days = [dt.date(ctx.year, 3, 21), dt.date(ctx.year, 6, 21), dt.date(ctx.year, 12, 21)]
    hours = [7, 9, 11, 13, 15, 17]
    lw_ = 24 * k
    gh = (y1 - y0) * 0.66
    cw, ch = (x1 - x0 - lw_) / len(hours), gh / len(days)
    inner_w, inner_h = cw - 3 * k, ch - 9 * k
    _, scale = S0.fit_plan(ctx, (0, 0, inner_w, inner_h), margin_mm=1500)
    for j, h in enumerate(hours):
        cv.text((x0 + lw_ + (j + 0.5) * cw, y0 + 3 * k), f"{h:02d}:00", 3.5 * k, "A-ANNO-TEXT", anchor="middle", bold=True)
    series = {}
    for i, day in enumerate(days):
        cv.text((x0 + 1 * k, y0 + 6 * k + (i + 0.5) * ch), day.strftime("%d %b"), 3.5 * k, "A-ANNO-TEXT", bold=True)
        for j, h in enumerate(hours):
            rx, ry = x0 + lw_ + j * cw, y0 + 6 * k + i * ch
            cv.rect(rx + 0.5 * k, ry, cw - 1 * k, ch - 1 * k, "A-ANNO-SYMB", stroke=st.c("rule") if st.fancy else st.c("ink"), lw=0.2, fill=st.c("panel") if st.fancy else None)
            alt, lit = _shadow_plan(cv, ctx, (rx + 1.5 * k, ry + 1 * k, rx + cw - 1.5 * k, ry + ch - 7 * k), scale, day, h)
            cv.text((rx + 2 * k, ry + ch - 3 * k), (f"sun {alt:.0f}°, {lit:.1f} m2 lit" if alt > 0 else "night"), 2.2 * k, "A-ANNO-TEXT", color=st.c("ink2"))
    W.north_arrow(cv, ctx, x0 + 7 * k, y0 + 6 * k + gh - 10 * k, 4 * k)
    # strip chart: sunlit floor by hour
    ty = y0 + gh + 9 * k
    rc = W.panel(ctx, cv, x0, ty, (x1 - x0) * 0.42, y1 - ty, "Sunlit floor of the whole house by hour", "m2")
    oh = float(ctx.spec.get("overhang_mm") or 600)
    for day in days:
        vals = []
        for q in range(0, 49):
            hh = 6 + q * 0.25
            alt, az, am = S0.sun_pos(ctx, day, hh)
            vals.append(sum((G.room_sun_patch(plan, rm, alt, am, az, oh, ctx.obs).area / 1e6) if alt > 4 and G.room_sun_patch(plan, rm, alt, am, az, oh, ctx.obs) is not None else 0.0
                            for rm in plan.rooms))
        series[day.strftime("%d %b")] = vals
    ym = max([max(v) for v in series.values()] + [1.0]) * 1.15
    px, py, fr = W.chart_frame(cv, ctx, rc, 6, 18, 0, ym, [6, 8, 10, 12, 14, 16, 18], W.niceticks(0, ym, 4), xfmt=lambda v: f"{int(v)}h")
    for i_, (nm, vals) in enumerate(series.items()):
        col, dash = W.series_style(ctx, i_)
        cv.pline([(px(6 + q * 0.25), py(v)) for q, v in enumerate(vals)], "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 1.4), color=col, dash=dash)
    W.legend_inline(cv, ctx, fr[0] + 3 * k, rc[1] + 2 * k, list(series))
    # three 3D views of 21 Jun
    vx = x0 + (x1 - x0) * 0.42 + 3 * k
    vw = (x1 - vx - 6 * k) / 3
    H = plan.total_height_mm
    for i_, hh in enumerate((9, 13, 17)):
        r_ = W.panel(ctx, cv, vx + i_ * (vw + 3 * k), ty, vw, y1 - ty, f"21 Jun {hh}:00, 3D", None)
        alt, az, am = S0.sun_pos(ctx, days[1], hh)
        try:
            S0._axon_view(cv, ctx, r_, math.radians(35), math.radians(28), alt, am, az, H, days[1], hh)
        except Exception as e:  # noqa: BLE001 - a view that cannot be drawn is named, the sheet stands
            cv.text((r_[0], r_[1] + 6 * k), f"3D view not drawn ({str(e)[:60]})", 2.2 * k, "A-ANNO-TEXT")
    return cv


# ================================================================== 12 CHARTS OF EVERYTHING
def _bars(cv, ctx, r, labels, series, names=None, ymax=None, ref=None, fmt=lambda v: f"{v:g}"):
    st, k = ctx.st, ctx.k
    n = len(labels)
    vals = [v for s in series for v in s if v is not None]
    ym = ymax or (max(vals + [1e-6]) * 1.15)
    px, py, fr = W.chart_frame(cv, ctx, r, 0, n, 0, ym, [], W.niceticks(0, ym, 4), yfmt=fmt)
    gw = (fr[2] - fr[0]) / max(n, 1)
    bw = gw * 0.78 / max(len(series), 1)
    for si, s in enumerate(series):
        col, dash = W.series_style(ctx, si)
        for i, v in enumerate(s):
            if v is None or v <= 0:
                continue
            xx = fr[0] + i * gw + gw * 0.11 + si * bw
            hh = (min(v, ym)) / ym * (fr[3] - fr[1])
            cv.rect(xx, fr[3] - hh, bw, hh, "C-CHART-DATA", fill=col if st.fancy else None, stroke=st.c("ink"), lw=0.12, fop=0.85)
            if not st.fancy:
                for ln in K.hatch_lines(box(xx, fr[3] - hh, xx + bw, fr[3]), 45 + 45 * (si % 2), 0.8 * k * (1 + si)):
                    cv.line(ln.coords[0], ln.coords[-1], "C-CHART-DATA", lw=0.08)
    for i, lb in enumerate(labels):
        mx_ = max(7, int(gw / (1.05 * k)))  # characters that fit under one group of bars; longer names wrap to two lines, never cut
        words_, ln1, ln2 = str(lb).split(), "", ""
        for w_ in words_:
            if not ln2 and len((ln1 + " " + w_).strip()) <= mx_:
                ln1 = (ln1 + " " + w_).strip()
            else:
                ln2 = (ln2 + " " + w_).strip()
        for q_, tx_ in enumerate([t_ for t_ in (ln1 or str(lb)[:mx_], ln2[:mx_ + 2]) if t_]):
            cv.text((fr[0] + (i + 0.5) * gw, fr[3] + (3.6 + 2.3 * q_) * k), tx_, 1.7 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"))
    if ref is not None:
        cv.line((fr[0], py(ref[0])), (fr[2], py(ref[0])), "C-CHART", lw=0.3, dash="2 1", color=st.c("ink"))
        cv.text((fr[2], py(ref[0]) - 0.8 * k), ref[1], 1.8 * k, "A-ANNO-TEXT", anchor="end")
    if names:
        W.legend_inline(cv, ctx, fr[0] + 2 * k, r[1] + 1 * k, names, size=1.8)
    return px, py, fr


def _lines(cv, ctx, r, xs, series, names=None, ymin=None, ymax=None, xt=None, xfmt=str, band=None):
    st = ctx.st
    vals = [v for s in series for v in s if v is not None]
    lo = ymin if ymin is not None else min(vals + [0])
    hi = ymax if ymax is not None else max(vals + [1]) * 1.1
    px, py, fr = W.chart_frame(cv, ctx, r, xs[0], xs[-1], lo, hi, xt or xs, W.niceticks(lo, hi, 4), xfmt=xfmt)
    if band:
        a_, b_ = band
        cv.pline([(px(x), py(v)) for x, v in zip(xs, a_)] + [(px(x), py(v)) for x, v in reversed(list(zip(xs, b_)))], "C-CHART-DATA", closed=True,
                 fill=st.c("comfort") if st.fancy else None, fop=0.25, color=st.c("ink3"), lw=0.1)
    for si, s in enumerate(series):
        col, dash = W.series_style(ctx, si)
        pts = [(px(x), py(v)) for x, v in zip(xs, s) if v is not None]
        cv.pline(pts, "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 1.3), color=col, dash=dash)
    if names:
        W.legend_inline(cv, ctx, fr[0] + 2 * k_of(ctx), r[1] + 1 * k_of(ctx), names, size=1.8)
    return px, py, fr


def k_of(ctx):
    return ctx.k


def sheet_charts(ctx):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    cv, a = W.page(ctx, "Climate and performance in charts", f"Every figure the study works out, month by month and room by room  -  {ctx.meta.get('place') or ''}", "12")
    x0, y0, x1, y1 = a
    det = ctx.det
    rows = det.get("monthly") or []
    nc, nr = 4, 4
    gap = 3 * k
    cw, ch = (x1 - x0 - gap * (nc - 1)) / nc, (y1 - y0 - gap * (nr - 1)) / nr
    cells = [(x0 + (i % nc) * (cw + gap), y0 + (i // nc) * (ch + gap)) for i in range(nc * nr)]
    mi = list(range(1, 13))
    mfmt = lambda v: MON[int(v) - 1][0] if 1 <= int(v) <= 12 else ""  # noqa: E731
    it = iter(cells)

    def P(title, sub=""):
        cx_, cy_ = next(it)
        r_ = W.panel(ctx, cv, cx_, cy_, cw, ch, title, sub)
        return (r_[0], r_[1] + 4 * k, r_[2], r_[3])

    if rows:
        cf = det.get("comfort") or [None] * 12
        _lines(cv, ctx, P("Temperature", "mean high / mean / mean low, C; green: comfort band"), mi, [[r_["tmax_mean_c"] for r_ in rows], [r_["tmean_c"] for r_ in rows], [r_["tmin_mean_c"] for r_ in rows]],
               ["high", "mean", "low"], xfmt=mfmt, band=([c["lo"] if c else None for c in cf], [c["hi"] if c else None for c in cf]) if all(cf) else None)
        _lines(cv, ctx, P("Humidity", "mean relative humidity, %"), mi, [[r_["rh_pct"] for r_ in rows]], ymin=0, ymax=100, xfmt=mfmt)
        px, py, fr = _bars(cv, ctx, P("Rain", "mm a month (bars), rain days (line, right scale x10)"), [MON[i][0] for i in range(12)], [[r_["precip_mm"] for r_ in rows]])
        rd = [r_["rain_days"] or 0 for r_ in rows]
        ym_ = max([r_["precip_mm"] or 0 for r_ in rows] + [1]) * 1.15
        cv.pline([(fr[0] + (i + 0.5) * (fr[2] - fr[0]) / 12, fr[3] - min(d * 10, ym_) / ym_ * (fr[3] - fr[1])) for i, d in enumerate(rd)], "C-CHART-DATA", lw=0.5, color=st.c("hot"))
        _bars(cv, ctx, P("Wind speed", "mean at 10 m, m/s"), [MON[i][0] for i in range(12)], [[r_.get("wind_ms") or 0 for r_ in rows]])
    else:
        for _ in range(4):
            P("No stored climate")
    # wind roses per season
    r_ = P("Wind by season", "% of hours, blowing from")
    ws = det.get("wind_seasons") or {}
    seas = [s for s in ("Jun-Sep", "Mar-May", "Dec-Feb", "Oct-Nov") if ws.get(s)]
    for i_, s in enumerate(seas):
        R_ = min((r_[2] - r_[0]) / 4, (r_[3] - r_[1]) / 4) - 7.5 * k
        S0.wind_rose(cv, ctx, r_[0] + (r_[2] - r_[0]) * ((i_ % 2) * 0.5 + 0.25), r_[1] + (r_[3] - r_[1]) * ((i_ // 2) * 0.5 + 0.22), R_, ws[s], mark=ws[s]["prevailing"]["deg"])
        cv.text((r_[0] + (r_[2] - r_[0]) * ((i_ % 2) * 0.5 + 0.25), r_[1] + (r_[3] - r_[1]) * ((i_ // 2) * 0.5 + 0.22) + R_ + 5.5 * k), s, 2.0 * k, "A-ANNO-TEXT", anchor="middle", bold=True)
    rad = (det.get("radiation") or {}).get("months") or []
    if rad:
        _lines(cv, ctx, P("Sun on each facade", "kWh/m2 a day"), mi, [[m_[f] for m_ in rad] for f in ("N", "E", "S", "W", "roof")], ["N", "E", "S", "W", "roof"], ymin=0, xfmt=mfmt)
    else:
        P("Sun on each facade")
    sun = det.get("sun") or []
    _lines(cv, ctx, P("Day length", "hours, 21st of each month"), mi, [[s_["day_length_h"] for s_ in sun]], xfmt=mfmt) if sun else P("Day length")
    hrs = [h_ / 2 for h_ in range(10, 40)]
    ser = []
    for day in (dt.date(ctx.year, 6, 21), dt.date(ctx.year, 3, 21), dt.date(ctx.year, 12, 21)):
        ser.append([max(0.0, S0.sun_pos(ctx, day, h_)[0]) for h_ in hrs])
    _lines(cv, ctx, P("Sun height through the day", "degrees above the horizon"), hrs, ser, ["21 Jun", "21 Mar", "21 Dec"], ymin=0, ymax=90, xt=[6, 9, 12, 15, 18], xfmt=lambda v: f"{int(v)}h")
    cf = det.get("comfort") or []
    if cf and all(cf):
        _bars(cv, ctx, P("Comfortable hours", "% of hours, without / with a fan (humidity counted)"), [MON[i][0] for i in range(12)],
              [[c["pct_hours_comfort"] for c in cf], [c["pct_hours_comfort_with_air"] for c in cf]], ["still air", "fan 0.9 m/s"], ymax=100)
    else:
        P("Comfortable hours")
    if rows:
        _bars(cv, ctx, P("Degree days", "heating base 18 C / cooling base 24 C"), [MON[i][0] for i in range(12)], [[r_.get("hdd18") or 0 for r_ in rows], [r_.get("cdd24") or 0 for r_ in rows]],
              ["heating", "cooling"])
    else:
        P("Degree days")
    m = S0.room_metrics(ctx)
    rooms = [rm for rm in plan.rooms if m[rm["id"]]["windows"]]
    names_ = [str(rm.get("name") or rm["id"]) for rm in rooms]
    dfs = []
    for rm in rooms:
        try:
            dfs.append(G.daylight_field(plan, rm, ctx.obs)["avg"])
        except Exception:  # noqa: BLE001
            dfs.append(0.0)
    _bars(cv, ctx, P("Daylight factor per room", "% (overcast sky); dashed: 2 %"), names_, [dfs], ref=(2.0, "2 %"))
    _bars(cv, ctx, P("Direct sun per room", "hours on the floor: 21 Mar / 21 Jun / 21 Dec"), names_, [[m[rm["id"]]["sun"][l][0] for rm in rooms] for l in ("21 Mar", "21 Jun", "21 Dec")],
          ["Mar", "Jun", "Dec"])
    seasons = [s for s in ("Jun-Sep", "Mar-May", "Dec-Feb") if S0.wind_for(ctx, s)]
    hab = [rm for rm in plan.rooms if not S0._pass(rm, rm["poly"].area / 1e6)]
    achs = []
    for s in seasons:
        w_ = S0.wind_for(ctx, s)
        res = G.airflow(plan, w_["from"], w_["v"])
        achs.append([min(res["rooms"][rm["id"]]["ach"], 100) for rm in hab])
    _bars(cv, ctx, P("Air changes per room", "per hour in each season's wind (indicative)"), [str(rm.get("name") or rm["id"]) for rm in hab], achs, [s.split("-")[0] for s in seasons])
    _bars(cv, ctx, P("Glazing to floor", "% per room; dashed: 10 % guidance"), names_, [[m[rm["id"]]["ratio"] * 100 for rm in rooms]], ref=(10.0, "10 %"))
    fac = det.get("facades") or []
    fac4 = [f for f in fac if f["facade"] in ("N", "E", "S", "W")]
    _bars(cv, ctx, P("Shading need per facade", "overhang depth per metre of window, hottest month"), [f["facade"] for f in fac4],
          [[(f.get("overhang_m_per_m") or {}).get("hot month") or 0 for f in fac4]], fmt=lambda v: f"{v:.2g}")
    glz = {"N": 0.0, "E": 0.0, "S": 0.0, "W": 0.0}
    for o in plan.window_openings():
        glz[["N", "E", "S", "W"][int(((o["az_compass"] % 360) + 45) // 90) % 4]] += o["glazing_m2"]
    gain = [(f["annual_kwh_m2"] * glz.get(f["facade"], 0) * 0.6) for f in fac4]
    _bars(cv, ctx, P("Solar heat through the glass", "kWh a year per facade (glazing x sun x SHGC 0.6)"), [f"{f['facade']} {glz.get(f['facade'], 0):.1f}m2" for f in fac4], [gain],
          fmt=lambda v: f"{v:.0f}")
    return cv


SHEETS = {"site": ("08", sheet_site), "envsection": ("09", sheet_envsection), "shading": ("10", sheet_shading), "timeline": ("11", sheet_timeseries),
          "charts": ("12", sheet_charts)}
TITLES = {"site": "Site analysis", "envsection": "Sun, light and air in section", "shading": "Shading strategy per facade", "timeline": "Shadows and light through the day",
          "charts": "Climate and performance in charts"}
