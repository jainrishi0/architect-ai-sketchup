"""The seven climate and environment sheets: climate data, sun path, shadow plans, ventilation, daylight, sun section, axonometric.
Each function takes a Ctx and returns a finished Canvas. Looks (rendered / CAD / custom) come from the Style on the Ctx."""

import datetime as dt
import math

from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

try:
    from . import climate_canvas as K
    from . import climate_data as D
    from . import climate_geom as G
    from . import climate_draw as W
except ImportError:
    import climate_canvas as K
    import climate_data as D
    import climate_geom as G
    import climate_draw as W

MON = D.MONTHS
SEA_ORDER = ["Jun-Sep", "Mar-May", "Dec-Feb", "Oct-Nov"]


# ------------------------------------------------------------------ shared figures
def fit_plan(ctx, rect, margin_mm=1200, rot=0.0, extra=None):
    x0, y0, x1, y1 = rect
    b = ctx.plan.bounds
    if extra is not None and not extra.is_empty:
        e = extra.bounds
        b = (min(b[0], e[0]), min(b[1], e[1]), max(b[2], e[2]), max(b[3], e[3]))
    bw, bh = b[2] - b[0] + 2 * margin_mm, b[3] - b[1] + 2 * margin_mm
    if rot:
        a = math.radians(rot)
        bw, bh = abs(bw * math.cos(a)) + abs(bh * math.sin(a)), abs(bw * math.sin(a)) + abs(bh * math.cos(a))
    scale = ctx.spec.get("scale") or K.fit_scale(bw, bh, x1 - x0, y1 - y0)
    return K.Tf(scale, ctx.plan.centre, ((x0 + x1) / 2, (y0 + y1) / 2), rot), scale


def room_metrics(ctx):
    """Glazing, openable area, direct-sun hours and daylight score per room (cached on the context)."""
    if getattr(ctx, "_rm", None):
        return ctx._rm
    plan = ctx.plan
    out = {}
    days = {"21 Mar": dt.date(ctx.year, 3, 21), "21 Jun": dt.date(ctx.year, 6, 21), "21 Dec": dt.date(ctx.year, 12, 21)}
    oh = float(ctx.spec.get("overhang_mm") or 0)
    for r in plan.rooms:
        wins = [w for w in plan.window_openings() if w["room"] == r["id"] and w["glazed"]]
        area = r["poly"].area / 1e6
        glz = sum(w["glazing_m2"] for w in wins)
        opn = sum(o["openable_m2"] for o in plan.openings if o["room"] == r["id"] and o["kind"] in ("window", "door", "passage") and o["exterior"])
        sun = {lbl: G.sun_hours_room(plan, r, ctx.lat, ctx.lon, ctx.off, d, oh, ctx.obs) for lbl, d in days.items()} if wins else {lbl: (0.0, 0.0) for lbl in days}
        ratio = glz / area if area else 0
        win_h = sun["21 Dec"][0]
        score = 60 * min(ratio / 0.10, 1) + 15 * min(max(ratio - 0.10, 0) / 0.05, 1) + 25 * min(win_h / 2.0, 1)
        habit = r.get("type") in ("bedroom", "master bedroom", "living", "dining", "kitchen", "study", "guest bedroom", "kids bedroom", "drawing")
        out[r["id"]] = {"area": area, "glazing_m2": glz, "ratio": ratio, "openable_m2": opn, "open_ratio": opn / area if area else 0, "sun": sun, "score": round(score),
                        "habitable": habit, "windows": len(wins)}
    ctx._rm = out
    return out


PASS_TYPES = {"hall", "passage", "lobby", "corridor", "foyer", "wardrobe", "dress", "store", "utility", "shaft", "stair"}


def _pass(rm, area_m2):
    """A room the air sweeps through (passage, wardrobe, utility, under 4 m2): its air changes say nothing about comfort."""
    nm = str(rm.get("name") or "").lower()
    return area_m2 < 4.0 or rm.get("type") in PASS_TYPES or any(t in nm for t in ("hall", "lobby", "wardrobe", "foyer", "passage", "utility"))


ACH_BANDS = [(5, "#e8a9a0", "under 5 ACH: stuffy"), (15, "#f3d79a", "5-15 ACH: fair"), (1e9, "#a9d8b0", "15+ ACH: well ventilated")]


def _ach(v):
    """Air changes per hour as printed: the value the pressure model gives (one decimal below 100, whole numbers above)."""
    return f"{v:.1f}" if v < 100 else f"{v:.0f}"


def wind_for(ctx, season):
    ws = (ctx.det.get("wind_seasons") or {}).get(season) or next((v for v in (ctx.det.get("wind_seasons") or {}).values() if v), None)
    if not ws:
        return None
    z = max(ctx.plan.z0 / 1000.0 + 1.5, 3.0)
    v = ws["mean_ms"] * ((z / 10.0) ** 0.25) * 0.5  # 0.5: sheltered urban plot, turbulence and partitions (indicative)
    return {"from": ws["prevailing"]["deg"], "name": ws["prevailing"]["name"], "pct": ws["prevailing"]["pct"], "v": round(v, 2), "mean10": ws["mean_ms"], "rose": ws, "season": season}


def sun_pos(ctx, day, hour):
    return G.sun_at(ctx.lat, ctx.lon, ctx.off, day, hour, ctx.plan.north)


def wind_rose(cv, ctx, cx, cy, R, rose, title=None, mark=None, bins=True):
    """16-sector rose (percent of hours); mark = compass direction to highlight."""
    st, k = ctx.st, ctx.k
    if not rose:
        return
    mx = max((s["pct"] for s in rose["sectors"]), default=1) or 1
    rmax = math.ceil(mx / 2.0) * 2.0 or 2.0
    for i in range(1, 5):
        cv.circle((cx, cy), R * i / 4, "C-CHART-GRID", stroke=st.c("rule") if st.fancy else st.c("ink3"), lw=st.lw("C-CHART-GRID"))
    for d in range(0, 360, 45):
        a = math.radians(d)
        cv.line((cx, cy), (cx + math.sin(a) * R, cy - math.cos(a) * R), "C-CHART-GRID", lw=st.lw("C-CHART-GRID"), color=st.c("rule") if st.fancy else st.c("ink3"))
    for s in rose["sectors"]:
        a0, a1 = math.radians(s["deg"] - 9.5), math.radians(s["deg"] + 9.5)
        rr = R * s["pct"] / rmax
        pts = [(cx, cy)] + [(cx + math.sin(a0 + (a1 - a0) * i / 5) * rr, cy - math.cos(a0 + (a1 - a0) * i / 5) * rr) for i in range(6)]
        hot = mark is not None and G.angdiff(s["deg"], mark) < 12
        fill = (st.c("accent") if hot else st.c("air")) if st.fancy else None
        cv.pline(pts, "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 0.7), closed=True, fill=fill, fop=0.78, color=st.c("ink") if not st.fancy else st.c("air"))
        if not st.fancy:
            # hatch density by share
            poly = Polygon(pts)
            sp = 1.5 if hot else 3.2
            for ln in K.hatch_lines(poly, 45, sp * k):
                cv.line(ln.coords[0], ln.coords[-1], "C-CHART-DATA", lw=0.09)
    for d, t in ((0, "N"), (90, "E"), (180, "S"), (270, "W")):
        a = math.radians(d)
        cv.text((cx + math.sin(a) * (R + 2.6 * k), cy - math.cos(a) * (R + 2.6 * k) + 0.9 * k), t, 2.2 * k, "A-ANNO-TEXT", anchor="middle", bold=True)
    cv.text((cx + R * 0.76, cy + R * 0.12 + 0.0), f"{rmax / 4:g}%", 1.5 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"))
    cv.text((cx + R * 0.02, cy + 1.6 * k), "calm" if False else "", 1.2 * k)
    if title:
        cv.text((cx, cy + R + 7 * k), title, 2.3 * k, "A-ANNO-TEXT", anchor="middle", bold=True)
        pv = rose["prevailing"]
        cv.text((cx, cy + R + 11 * k), f"from {pv['name']} {pv['pct']:.0f}%  mean {rose['mean_ms']:.1f} m/s  calm {rose['calm_pct']:.0f}%", 1.9 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"))


# ================================================================== 01 CLIMATE DATA
def sheet_climate(ctx):
    d = ctx.det
    st, k = ctx.st, ctx.k
    cv, a = W.page(ctx, "Site and climate data", f"{ctx.meta.get('place') or 'Site'}  -  lat {ctx.lat:.3f}, lon {ctx.lon:.3f}  -  {((ctx.sd or {}).get('climate') or {}).get('period') or 'no stored history'}", "01")
    x0, y0, x1, y1 = a
    gap = 4 * k
    cols = 4
    cw = (x1 - x0 - gap * (cols - 1)) / cols
    rows_h = [(y1 - y0 - gap * 2) * f for f in (0.42, 0.38, 0.20)]
    ry = [y0, y0 + rows_h[0] + gap, y0 + rows_h[0] + rows_h[1] + 2 * gap]
    cx = lambda c, span=1: x0 + c * (cw + gap)  # noqa: E731
    rows = d.get("monthly")
    ink, ink2 = st.c("ink"), st.c("ink2")

    def month_axis(r, ymin, ymax, ticks, unit, nlab=12):
        """Chart frame: returns (px, py) mappers."""
        ax0, ay0, ax1, ay1 = r[0] + 7 * k, r[1] + 3 * k, r[2] - 1 * k, r[3] - 7.5 * k
        px = lambda m: ax0 + (m + 0.5) * (ax1 - ax0) / 12.0  # noqa: E731
        py = lambda v: ay1 - (v - ymin) / (ymax - ymin) * (ay1 - ay0)  # noqa: E731
        for t in ticks:
            cv.line((ax0, py(t)), (ax1, py(t)), "C-CHART-GRID", lw=st.lw("C-CHART-GRID"), color=st.c("rule") if st.fancy else st.c("ink3"))
            cv.text((ax0 - 1.2 * k, py(t) + 0.7 * k), f"{t:g}", 1.7 * k, "A-ANNO-TEXT", anchor="end", color=ink2)
        cv.line((ax0, ay1), (ax1, ay1), "C-CHART", lw=st.lw("C-CHART"))
        cv.line((ax0, ay0), (ax0, ay1), "C-CHART", lw=st.lw("C-CHART"))
        for m in range(12):
            cv.text((px(m), ay1 + 3.2 * k), MON[m][0] if nlab == 1 else MON[m], 1.7 * k, "A-ANNO-TEXT", anchor="middle", color=ink2)
        cv.text((ax0 - 6 * k, ay0 + 1.5 * k), unit, 1.7 * k, "A-ANNO-TEXT", color=ink2)
        return px, py, (ax0, ay0, ax1, ay1)

    # -- temperature + comfort
    r = W.panel(ctx, cv, cx(0), ry[0], cw, rows_h[0], "Temperature and comfort band", "monthly, C")
    if rows and all(m.get("tmean_c") is not None for m in rows):
        lo = min(min(m["tmin_abs_c"] if m["tmin_abs_c"] is not None else m["tmin_mean_c"] for m in rows) - 2, 5)
        hi = max(max(m["tmax_abs_c"] if m["tmax_abs_c"] is not None else m["tmax_mean_c"] for m in rows) + 2, 40)
        lo, hi = math.floor(lo / 5) * 5, math.ceil(hi / 5) * 5
        px, py, fr = month_axis(r, lo, hi, W.niceticks(lo, hi, 6), "C")
        com = d.get("comfort") or []
        if com and all(c for c in com):
            top = [(px(m), py(c["hi"])) for m, c in enumerate(com)]
            bot = [(px(m), py(c["lo"])) for m, c in enumerate(com)]
            band = top + bot[::-1]
            if st.fancy:
                cv.pline(band, "C-CHART", closed=True, fill=st.c("comfort"), fop=0.28, color=st.c("comfort"), lw=0.15)
            else:
                cv.pline(band, "C-CHART", closed=True, lw=st.lw("C-CHART", 0.6), color=ink, dash="1.5 1")
                for ln in K.hatch_lines(Polygon(band), 0, 1.6 * k):
                    cv.line(ln.coords[0], ln.coords[-1], "C-CHART-GRID", lw=0.09)
            cv.pline([(px(m), py(c["hi_with_air"])) for m, c in enumerate(com)], "C-CHART", lw=st.lw("C-CHART", 0.7), color=st.c("comfort") if st.fancy else ink, dash="0.8 0.8")
        for m, row in enumerate(rows):
            x = px(m)
            cv.line((x, py(row["tmin_abs_c"] if row["tmin_abs_c"] is not None else row["tmin_mean_c"])), (x, py(row["tmax_abs_c"] if row["tmax_abs_c"] is not None else row["tmax_mean_c"])), "C-CHART",
                    lw=st.lw("C-CHART", 0.5), color=st.c("ink3"))
            cv.rect(x - 1.4 * k, py(row["tmax_mean_c"]), 2.8 * k, py(row["tmin_mean_c"]) - py(row["tmax_mean_c"]), "C-CHART-DATA", fill=st.c("hot") if st.fancy else None, fop=0.85,
                    stroke=ink, lw=st.lw("C-CHART-DATA", 0.6))
        cv.pline([(px(m), py(row["tmean_c"])) for m, row in enumerate(rows)], "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 1.3), color=st.c("ink"))
        cv.text((r[0] + 8 * k, r[3] - 0.2 * k), "bars: mean daily min-max; whisker: extremes; line: mean; band: adaptive comfort (80%); dashed: with 0.9 m/s air", 1.55 * k, "A-ANNO-TEXT", color=ink2)
        if st.fancy:
            pass
    else:
        cv.text((r[0], r[1] + 8 * k), "No 10-year climate stored: run the site lookup.", 2.2 * k, "A-ANNO-TEXT", color=ink2)

    # -- rainfall, rain days, humidity, monsoon
    r = W.panel(ctx, cv, cx(1), ry[0], cw, rows_h[0], "Rainfall, humidity and monsoon", "monthly")
    if rows and all(m.get("precip_mm") is not None for m in rows):
        mx = max(m["precip_mm"] for m in rows)
        top = max(50, math.ceil(mx / 100.0) * 100)
        px, py, fr = month_axis(r, 0, top, W.niceticks(0, top, 5), "mm")
        mons = set((d.get("monsoon") or {}).get("months") or [])
        for m, row in enumerate(rows):
            x = px(m)
            wet = (m + 1) in mons
            cv.rect(x - 2.0 * k, py(row["precip_mm"]), 4.0 * k, py(0) - py(row["precip_mm"]), "C-CHART-DATA", fill=st.c("rain") if st.fancy else None, fop=0.9 if wet else 0.45,
                    stroke=ink, lw=st.lw("C-CHART-DATA", 0.5))
            if not st.fancy and wet:
                for ln in K.hatch_lines(box(x - 2.0 * k, py(row["precip_mm"]), x + 2.0 * k, py(0)), 45, 0.9 * k):
                    cv.line(ln.coords[0], ln.coords[-1], "C-CHART-DATA", lw=0.09)
            cv.text((x, py(row["precip_mm"]) - 1.0 * k), f"{row['precip_mm']:.0f}", 1.4 * k, "A-ANNO-TEXT", anchor="middle", color=ink2)
        rh = [m.get("rh_pct") for m in rows]
        if all(v is not None for v in rh):
            pr = lambda v: fr[3] - v / 100.0 * (fr[3] - fr[1])  # noqa: E731
            cv.pline([(px(m), pr(v)) for m, v in enumerate(rh)], "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 1.2), color=st.c("cold") if st.fancy else ink, dash=None if st.fancy else "2 1")
            cv.text((fr[2] - 0.5 * k, pr(rh[-1]) - 1.2 * k), "RH %", 1.6 * k, "A-ANNO-TEXT", anchor="end", color=st.c("cold") if st.fancy else ink)
        mo = d.get("monsoon") or {}
        cv.text((r[0] + 1 * k, r[3] - 0.2 * k), mo.get("text", "") + f"  |  rain days a year {((ctx.sd or {}).get('climate') or {}).get('annual', {}).get('rain_days', '-')}", 1.55 * k, "A-ANNO-TEXT", color=ink2)

    # -- hourly typical temperature heat map
    r = W.panel(ctx, cv, cx(2), ry[0], cw, rows_h[0], "Typical day, every month", "temperature by hour, C")
    hr = d.get("hourly")
    if hr and all(v is not None for row in hr["temp_c"] for v in row):
        ax0, ay0, ax1, ay1 = r[0] + 7 * k, r[1] + 2 * k, r[2] - 9 * k, r[3] - 8 * k
        allv = [v for row in hr["temp_c"] for v in row]
        lo, hi = min(allv), max(allv)
        cwid, chei = (ax1 - ax0) / 24.0, (ay1 - ay0) / 12.0
        com = d.get("comfort") or []
        levels = [(18, "df0"), (22, "df1"), (26, "df2"), (30, "df3"), (34, "df4"), (99, "df5")]
        for m in range(12):
            for h in range(24):
                v = hr["temp_c"][m][h]
                idx = next(i for i, (t, _) in enumerate(levels) if v < t)
                inband = com and com[m] and com[m]["lo"] <= v <= com[m]["hi"]
                if st.fancy:
                    t = (v - lo) / max(hi - lo, 1)
                    col = _ramp(t)
                    cv.rect(ax0 + h * cwid, ay0 + m * chei, cwid + 0.02, chei + 0.02, "C-CHART-DATA", fill=col)
                else:
                    cell = box(ax0 + h * cwid, ay0 + m * chei, ax0 + (h + 1) * cwid, ay0 + (m + 1) * chei)
                    if idx >= 1:
                        for ln in K.hatch_lines(cell, 45, 2.4 * k / (idx)):
                            cv.line(ln.coords[0], ln.coords[-1], "C-CHART-DATA", lw=0.09)
                if inband and not st.fancy:
                    cv.circle((ax0 + (h + 0.5) * cwid, ay0 + (m + 0.5) * chei), 0.28 * k, "C-CHART-DATA", fill=ink)
        cv.rect(ax0, ay0, ax1 - ax0, ay1 - ay0, "C-CHART", stroke=ink, lw=st.lw("C-CHART"))
        for h in range(0, 24, 3):
            cv.text((ax0 + (h + 0.5) * cwid, ay1 + 3 * k), f"{h:02d}", 1.6 * k, "A-ANNO-TEXT", anchor="middle", color=ink2)
        for m in range(12):
            cv.text((ax0 - 1 * k, ay0 + (m + 0.7) * chei), MON[m][:3], 1.5 * k, "A-ANNO-TEXT", anchor="end", color=ink2)
        # scale
        for i, (t, _) in enumerate(levels):
            yy = ay0 + i * (ay1 - ay0) / 6
            if st.fancy:
                cv.rect(ax1 + 3 * k, yy, 3 * k, (ay1 - ay0) / 6 + 0.02, "C-CHART-DATA", fill=_ramp(i / 5))
            else:
                cell = box(ax1 + 3 * k, yy, ax1 + 6 * k, yy + (ay1 - ay0) / 6)
                for ln in K.hatch_lines(cell, 45, 2.4 * k / i) if i else []:
                    cv.line(ln.coords[0], ln.coords[-1], "C-CHART-DATA", lw=0.09)
                cv.rect(ax1 + 3 * k, yy, 3 * k, (ay1 - ay0) / 6, "C-CHART", stroke=ink, lw=0.1)
            cv.text((ax1 + 7 * k, yy + 3 * k), ("<18" if i == 0 else f"{levels[i - 1][0]}-{t}" if t < 99 else ">34"), 1.4 * k, "A-ANNO-TEXT", color=ink2)
        cv.text((r[0] + 1 * k, r[3] - 0.2 * k), ("dots: inside the adaptive comfort band. " if not st.fancy else "") + hr["source"][:70], 1.35 * k, "A-ANNO-TEXT", color=ink2)

    # -- radiation per orientation
    r = W.panel(ctx, cv, cx(3), ry[0], cw, rows_h[0], "Solar radiation on facades", "kWh/m2/day, monthly")
    rad = d.get("radiation")
    if rad:
        top = math.ceil(max(max(m["roof"], m["E"], m["W"], m["S"], m["N"]) for m in rad["months"]) + 0.5)
        px, py, fr = month_axis(r, 0, top, W.niceticks(0, top, 5), "kWh")
        series = [("roof", "Roof", st.c("accent"), None), ("S", "S", st.c("hot"), "6 2"), ("E", "E", st.c("sun"), "2 1.5"), ("W", "W", st.c("air_out") if st.fancy else ink, "1 1"), ("N", "N", st.c("cold"), "4 1 1 1")]
        for key, lab, col, dash in series:
            pts = [(px(m), py(row[key])) for m, row in enumerate(rad["months"])]
            cv.pline(pts, "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 1.2 if key != "roof" else 1.8), color=col if st.fancy else ink, dash=None if st.fancy else dash)
            cv.text((pts[-1][0] + 1 * k, pts[-1][1] + 0.7 * k), lab, 1.6 * k, "A-ANNO-TEXT", color=col if st.fancy else ink, bold=True)
        ann = rad["annual_kwh_m2"]
        cv.text((r[0] + 1 * k, r[3] - 0.2 * k), "Annual kWh/m2: " + "  ".join(f"{n} {ann[n]:.0f}" for n in ("roof", "N", "E", "S", "W")), 1.5 * k, "A-ANNO-TEXT", color=ink2)

    # -- wind roses by season (2 columns wide)
    r = W.panel(ctx, cv, cx(0), ry[1], cw * 2 + gap, rows_h[1], "Wind by season", "% of hours, direction wind blows from")
    seasons = [s for s in SEA_ORDER if (d.get("wind_seasons") or {}).get(s)]
    n = max(len(seasons), 1)
    rw = (r[2] - r[0]) / n
    R = min(rw * 0.40, (r[3] - r[1]) * 0.30)
    for i, s in enumerate(seasons):
        rose = d["wind_seasons"][s]
        lab = (d.get("season_labels") or D.SEASON_LABEL).get(s, s)
        wind_rose(cv, ctx, r[0] + rw * (i + 0.5), r[1] + (r[3] - r[1]) * 0.38, R, rose, f"{lab} ({s})", mark=rose["prevailing"]["deg"])
    ws_rows = []
    for s_ in seasons:
        ro_ = d["wind_seasons"][s_]
        pv_ = ro_["prevailing"]
        ws_rows.append([(d.get("season_labels") or D.SEASON_LABEL).get(s_, s_), s_, f"{pv_['name']} ({pv_['deg']:.0f} deg)", f"{pv_.get('pct', 0):.0f}%", f"{ro_.get('mean_ms', 0):.1f} m/s", f"{ro_.get('calm_pct', 0):.0f}%"])
    if ws_rows:
        W.table(cv, ctx, r[0], r[1] + (r[3] - r[1]) * 0.74, ["Season", "Months", "Blows from", "Of hours", "Mean speed", "Calm"], ws_rows, size=2.2,
                row_h=min(6.5, (r[3] - r[1]) * 0.24 / k / (len(ws_rows) + 1.3) / st.tsm), widths=[(r[2] - r[0]) / k * f_ for f_ in (0.26, 0.12, 0.20, 0.13, 0.17, 0.12)])
    if seasons and d["wind_seasons"][seasons[0]].get("source", "").startswith("modelled"):
        cv.text((r[0], r[3]), "Season roses are modelled round the stored prevailing direction (hourly record not fetched).", 1.8 * k, "A-ANNO-TEXT", color=ink2)

    # -- sun times
    r = W.panel(ctx, cv, cx(2), ry[1], cw, rows_h[1], "Sunrise, sunset, day length", "21st of each month")
    sun = d.get("sun") or []
    rws = [[MON[s["month"] - 1], s["sunrise"] or "-", s["sunset"] or "-", f"{s['day_length_h']:.1f}", f"{s['noon_alt_deg']:.0f}" if s["noon_alt_deg"] is not None else "-"] for s in sun]
    W.table(cv, ctx, r[0], r[1], ["Month", "Rise", "Set", "Day h", "Alt at solar noon"], rws, size=2.0, row_h=min(6.5, (r[3] - r[1]) / 13.4 / k / st.tsm), widths=[(r[2] - r[0]) / k * f for f in (0.22, 0.2, 0.2, 0.18, 0.2)])

    # -- summary
    r = W.panel(ctx, cv, cx(3), ry[1], cw, rows_h[1], "Climate summary", "")
    ann = d.get("annual") or {}
    kp = d.get("koppen") or {}
    zone = d.get("zone") or {}
    lines = []
    if kp:
        lines.append(("Koppen", f"{kp['code']}  {kp['name']}"))
    if zone:
        lines.append(("India zone", f"{zone.get('zone')}"))
    if ann:
        lines += [("Mean temp", f"{ann.get('tmean_c')} C"), ("Rain", f"{ann.get('precip_mm'):.0f} mm, {ann.get('rain_days'):.0f} days"), ("Humidity", f"{ann.get('rh_pct')} % mean"),
                  ("Cooling DD (24)", f"{ann.get('cdd24'):.0f}"), ("Heating DD (18)", f"{ann.get('hdd18'):.0f}"), ("Solar", f"{ann.get('radiation_kwh_m2_year'):.0f} kWh/m2/yr"),
                  ("Sunshine", f"{ann.get('sunshine_h_year'):.0f} h/yr")]
    lines.append(("Design mode", d.get("mode", "-")))
    if d.get("monsoon", {}).get("months"):
        lines.append(("Monsoon", ", ".join(MON[m - 1] for m in d["monsoon"]["months"])))
    com = d.get("comfort")
    if com and all(com):
        lines.append(("Comfort hours", f"{sum(c['pct_hours_comfort'] or 0 for c in com) / 12:.0f} % (with air {sum(c['pct_hours_comfort_with_air'] or 0 for c in com) / 12:.0f} %)"))
    if rows and all(m.get("tmean_c") is not None for m in rows):
        hot_ = max(range(12), key=lambda i: rows[i]["tmean_c"])
        cold_ = min(range(12), key=lambda i: rows[i]["tmean_c"])
        lines += [("Hottest month", f"{MON[hot_]}  mean {rows[hot_]['tmean_c']:.1f} C, mean high {rows[hot_]['tmax_mean_c']:.1f} C"), ("Coolest month", f"{MON[cold_]}  mean {rows[cold_]['tmean_c']:.1f} C, mean low {rows[cold_]['tmin_mean_c']:.1f} C")]
    if rows and all(m.get("precip_mm") is not None for m in rows):
        wet_ = max(range(12), key=lambda i: rows[i]["precip_mm"])
        dry_ = min(range(12), key=lambda i: rows[i]["precip_mm"])
        lines += [("Wettest month", f"{MON[wet_]}  {rows[wet_]['precip_mm']:.0f} mm"), ("Driest month", f"{MON[dry_]}  {rows[dry_]['precip_mm']:.0f} mm")]
    if d.get("sun"):
        dl_ = [x_["day_length_h"] for x_ in d["sun"] if x_.get("day_length_h") is not None]
        if dl_:
            lines.append(("Day length", f"{min(dl_):.1f} h (shortest) to {max(dl_):.1f} h (longest)"))
    for s_ in seasons[:4]:
        ro_ = d["wind_seasons"][s_]
        lines.append((f"Wind {(d.get('season_labels') or D.SEASON_LABEL).get(s_, s_).split(' ')[0]}", f"from {ro_['prevailing']['name']}, {ro_['prevailing'].get('pct', 0):.0f}% of hours"))
    yy = r[1] + 6 * k
    pitch_ = min(8.0 * k, (r[3] - r[1] - 8 * k) / max(len(lines), 1))
    for key, val in lines:
        cv.text((r[0] + 1 * k, yy), key, 2.4 * k, "A-ANNO-TEXT", color=ink2)
        cv.text((r[0] + 36 * k, yy), val, 2.5 * k, "A-ANNO-TEXT", bold=True)
        if not st.fancy:
            cv.line((r[0], yy + 1.6 * k), (r[2], yy + 1.6 * k), "A-ANNO-SYMB", lw=0.09)
        yy += pitch_

    # -- facade recommendations
    r = W.panel(ctx, cv, cx(0), ry[2], cw * 3 + gap * 2, rows_h[2], "Design recommendations per facade", "indicative planning targets, confirm against ECBC / local bye-laws")
    facs = d.get("facades") or []
    rows_t = []
    for f in facs:
        sh = f["sun_hours"]
        rows_t.append([f["facade"] if f["facade"] != "main" else f"main {f['azimuth']:.0f}", f"{f['annual_kwh_m2']:.0f} ({f['level']})",
                       f"{sh['21 Mar']:.1f} / {sh['21 Jun']:.1f} / {sh['21 Dec']:.1f}", f["shading"], f["wwr"], f["glazing"], f["insulation"], f["ventilation"]])
    wd = [(r[2] - r[0]) / k * f for f in (0.06, 0.09, 0.09, 0.19, 0.07, 0.17, 0.17, 0.16)]
    yb = W.table(cv, ctx, r[0], r[1], ["Facade", "kWh/m2/yr", "Sun h 21 Mar/Jun/Dec", "Shading", "WWR", "Glazing", "Wall insulation", "Ventilation role"], rows_t,
                 size=2.0, row_h=min(9.0, (r[3] - r[1] - 30 * k) / k / st.tsm / (len(rows_t) + 1)), widths=wd, aligns=["start"] * 8)
    if d.get("roof"):
        cv.text((r[0] + 1 * k, yb + 4 * k), "Roof: " + d["roof"]["text"], 1.9 * k, "A-ANNO-TEXT", color=ink)
    ys = yb + 9 * k
    for ln in (d.get("notes") or [])[:3]:
        cv.text((r[0] + 1 * k, ys), "Note: " + ln, 1.7 * k, "A-ANNO-TEXT", color=ink2)
        ys += 3.4 * k

    # -- legend / sources
    r = W.panel(ctx, cv, cx(3), ry[2], cw, rows_h[2], "Sources and method", "")
    src = ["Climate: Open-Meteo archive (ERA5 reanalysis), CC BY 4.0, 10 years; places and buildings: OpenStreetMap (ODbL).",
           "Sun: NOAA solar position algorithm, computed locally. Radiation on facades: hourly clearness-index model (Erbs), isotropic sky, albedo 0.2.",
           "Comfort: ASHRAE 55 adaptive model, 80 % band; air movement raises the upper limit by 1.8 C at 0.9 m/s.",
           "Shading depth: overhang per metre of window height that shades 10:00-15:00 on the hottest month's 21st."]
    W.notes(cv, ctx, r[0] + 1 * k, r[1] + 3 * k, src, w=r[2] - r[0] - 2 * k, title="BASIS", size=1.75)
    return cv


def _ramp(t):
    t = max(0.0, min(1.0, t))
    stops = [(0.0, (46, 58, 110)), (0.25, (47, 127, 181)), (0.5, (79, 184, 147)), (0.7, (247, 210, 60)), (1.0, (209, 86, 31))]
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if t <= b:
            f = (t - a) / (b - a)
            return "#%02x%02x%02x" % tuple(int(ca[i] + (cb[i] - ca[i]) * f) for i in range(3))
    return "#d1561f"


# ================================================================== 02 SUN PATH
def stereo(alt):
    return math.tan(math.radians(90 - alt) / 2.0)


def sheet_sunpath(ctx):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    cv, a = W.page(ctx, "Sun path diagram", f"Stereographic projection, true north up, {ctx.meta.get('place') or ''}  lat {ctx.lat:.2f}", "02")
    x0, y0, x1, y1 = a
    side = min(y1 - y0 - 6 * k, (x1 - x0) * 0.58)
    px = W.panel(ctx, cv, x0, y0, side + 6 * k, y1 - y0, "Sun path and obstruction mask", f"1 year, local time UTC{ctx.off:+g}")
    cx0, cy0 = (px[0] + px[2]) / 2, (px[1] + px[3]) / 2 - 1 * k
    R = min(px[2] - px[0], px[3] - px[1]) / 2 - 8 * k
    if st.fancy:
        cv.circle((cx0, cy0), R, "C-SUN-PATH", fill="#fbf6ea", stroke=st.c("ink3"), lw=0.25)
    else:
        cv.circle((cx0, cy0), R, "C-SUN-PATH", stroke=st.c("ink"), lw=st.lw("C-SUN-PATH", 1.5))
    gridc = st.c("rule") if st.fancy else st.c("ink3")
    for al in range(10, 90, 10):
        r = R * stereo(al)
        cv.circle((cx0, cy0), r, "A-ANNO-GRID", stroke=gridc, lw=st.lw("A-ANNO-GRID"))
        cv.text((cx0 + 0.8 * k, cy0 - r - 0.6 * k), f"{al}", 1.5 * k, "A-ANNO-TEXT", color=st.c("ink2"))
    for az in range(0, 360, 15):
        t = math.radians(az)
        cv.line((cx0, cy0), (cx0 + math.sin(t) * R, cy0 - math.cos(t) * R), "A-ANNO-GRID", lw=st.lw("A-ANNO-GRID"), color=gridc)
        lab = {0: "N", 90: "E", 180: "S", 270: "W"}.get(az, f"{az}")
        big = az % 90 == 0
        cv.text((cx0 + math.sin(t) * (R + 3.2 * k), cy0 - math.cos(t) * (R + 3.2 * k) + 0.9 * k), lab, (3.4 if big else 1.6) * k, "A-ANNO-TEXT", anchor="middle", bold=big, color=st.c("ink") if big else st.c("ink2"))

    def P(alt, az):
        r = R * stereo(alt)
        t = math.radians(az)
        return (cx0 + math.sin(t) * r, cy0 - math.cos(t) * r)

    # obstruction mask from the site horizon profile
    hz = (ctx.obs or {}).get("horizon") or {}
    prof = hz.get("alt_deg")
    if prof and max(prof) > 0.4:
        stp = hz.get("step_deg", 2)
        outer = [P(0, i * stp) for i in range(len(prof))]
        inner = [P(max(h, 0.0), i * stp) for i, h in enumerate(prof)]
        ring = Polygon(outer).difference(Polygon(inner)) if len(outer) > 3 else None
        if ring is not None and not ring.is_empty:
            cv.zone(ring, "shadow_dense", "C-SHADOW")
            cv.pline(inner, "C-SHADOW-OUT", lw=st.lw("C-SHADOW-OUT", 1.2), closed=True, color=st.c("ink"))
        cv.text((cx0 + R * 0.55, cy0 + R * 1.02), f"obstruction mask (max {max(prof):.0f} deg, sky view {((ctx.obs or {}).get('sky_view_pct') or 0):.0f}%)", 1.6 * k, "A-ANNO-TEXT", color=st.c("ink2"))
    # the plan in the middle, true north up
    scale_plan = 1000.0 * max(plan.bounds[2] - plan.bounds[0], plan.bounds[3] - plan.bounds[1]) / 1000.0 / (R * 0.46 * 2) if False else None
    span = max(plan.bounds[2] - plan.bounds[0], plan.bounds[3] - plan.bounds[1])
    sc = K.fit_scale(span, span, R * 0.40, R * 0.40)
    tf = K.Tf(sc, plan.centre, (cx0, cy0), rot=ctx.north)
    cv.group("plan-overlay", lambda: W.plan_base(cv, ctx, tf, room_fill=False, labels=False, swings=False, fade=True))
    # sun paths
    year = ctx.year
    special = [("21 Dec", dt.date(year, 12, 21), 1.9), ("21 Mar / 23 Sep", dt.date(year, 3, 21), 1.5), ("21 Jun", dt.date(year, 6, 21), 1.9)]
    col = {"21 Dec": st.c("cold") if st.fancy else st.c("ink"), "21 Mar / 23 Sep": st.c("accent"), "21 Jun": st.c("hot") if st.fancy else st.c("ink")}
    others = [dt.date(year, m, 21) for m in (1, 2, 4, 5, 7, 8, 10, 11)]
    for day in others:
        pts = _day_arc(ctx, day, P)
        if len(pts) > 1:
            cv.pline(pts, "C-SUN-PATH", lw=st.lw("C-SUN-PATH", 0.35), color=st.c("sun") if st.fancy else st.c("ink3"), op=0.8)
    # hour lines (figure-eight curves) from every 6th day
    days = [dt.date(year, 1, 1) + dt.timedelta(days=i) for i in range(0, 366, 4)]
    for hr in range(5, 20):
        pts = []
        for day in days:
            alt, az, _ = sun_pos(ctx, day, hr + 0.0)
            if alt > 0:
                pts.append(P(alt, az))
        if len(pts) > 6:
            cv.pline(pts + pts[:1] if False else pts, "C-SUN-PATH", lw=st.lw("C-SUN-PATH", 0.3), color=st.c("ink2"), dash="0.6 0.9")
            best = min(pts, key=lambda p: (p[1]))
            cv.text((best[0], best[1] - 1.0 * k), f"{hr:02d}h", 1.5 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"), halo=st.c("paper") if st.fancy else None)
    for lab, day, lw in special:
        pts = _day_arc(ctx, day, P)
        if len(pts) > 1:
            cv.pline(pts, "C-SUN-PATH", lw=st.lw("C-SUN-PATH", lw), color=col[lab])
            # hourly dots
            for hr in range(5, 20):
                alt, az, _ = sun_pos(ctx, day, hr)
                if alt > 0:
                    cv.circle(P(alt, az), 0.6 * k, "C-SUN-PATH", fill=col[lab] if st.fancy else st.c("ink"))
            # label at the highest point
            hi = min(pts, key=lambda p: p[1])
            cv.text((hi[0], hi[1] - 2.0 * k), lab, 2.0 * k, "A-ANNO-TEXT", anchor="middle", bold=True, color=col[lab], halo=st.c("paper") if st.fancy else None)
        sr, ss, t = G.sun_times_h(ctx.lat, ctx.lon, ctx.off, day)
        if sr is not None:
            for hh, nm in ((sr, "sunrise"), (ss, "sunset")):
                alt, az, _ = sun_pos(ctx, day, hh + (0.02 if nm == "sunrise" else -0.02))
                p0 = P(0, az)
                cv.circle(p0, 0.9 * k, "C-SUN-PATH", fill=col[lab] if st.fancy else st.c("paper"), stroke=st.c("ink"), lw=0.2)
    # side: tables
    tx = px[2] + 10 * k
    tw = x1 - tx
    p1 = W.panel(ctx, cv, tx - 6 * k, y0, tw + 6 * k, (y1 - y0) * 0.27, "Sun position table", "altitude / compass azimuth, degrees")
    hours = [8, 10, 12, 14, 16]
    rows_t = []
    for lab, day, _ in special:
        row = [lab]
        for h in hours:
            alt, az, _ = sun_pos(ctx, day, h)
            row.append(f"{alt:.0f} / {az:.0f}" if alt > 0 else "-")
        rows_t.append(row)
    yb = W.table(cv, ctx, p1[0], p1[1], ["Date"] + [f"{h:02d}:00" for h in hours], rows_t, size=2.7, row_h=7.6, widths=[(p1[2] - p1[0]) / k * f for f in (0.25, 0.15, 0.15, 0.15, 0.15, 0.15)])
    rows_t = []
    for lab, day, _ in special:
        sr, ss, t = G.sun_times_h(ctx.lat, ctx.lon, ctx.off, day)
        if sr is None:
            rows_t.append([lab, "-", "-", "-", "-"])
            continue
        _, az_r, _ = sun_pos(ctx, day, sr + 0.02)
        _, az_s, _ = sun_pos(ctx, day, ss - 0.02)
        rows_t.append([lab, t["sunrise"], f"{az_r:.0f} {G.compass_name(az_r)}", t["sunset"], f"{az_s:.0f} {G.compass_name(az_s)}"])
    yb = W.table(cv, ctx, p1[0], yb + 4 * k, ["Date", "Sunrise", "Azimuth", "Sunset", "Azimuth"], rows_t, size=2.7, row_h=7.6, widths=[(p1[2] - p1[0]) / k * f for f in (0.25, 0.15, 0.25, 0.15, 0.2)])
    p2 = W.panel(ctx, cv, tx - 6 * k, y0 + (y1 - y0) * 0.29, tw + 6 * k, (y1 - y0) * 0.17, "Direct sun on the facades", "hours on the 21st, after site obstruction")
    rows_t = []
    for nm, az in (("N", 0), ("E", 90), ("S", 180), ("W", 270)):
        row = [nm]
        for _, day, _ in special:
            row.append(f"{G.facade_sun_hours(ctx.lat, ctx.lon, ctx.off, day, az, 0, ctx.obs):.1f}")
        row.append(f"{G.required_overhang(ctx.lat, ctx.lon, ctx.off, dt.date(year, ctx.det.get('hot_month', 5), 21), az, obs=ctx.obs):.2f}")
        rows_t.append(row)
    W.table(cv, ctx, p2[0], p2[1], ["Facade", "21 Dec", "21 Mar", "21 Jun", "Overhang m/m"], rows_t, size=2.7, row_h=7.6, widths=[(p2[2] - p2[0]) / k * f for f in (0.2, 0.2, 0.2, 0.2, 0.2)])
    pc = W.panel(ctx, cv, tx - 6 * k, y0 + (y1 - y0) * 0.48, tw + 6 * k, (y1 - y0) * 0.34, "Direct sun hours per facade through the year", "21st of each month, after obstruction")
    series = {nm: [G.facade_sun_hours(ctx.lat, ctx.lon, ctx.off, dt.date(year, m, 21), az, 0, ctx.obs) for m in range(1, 13)] for nm, az in (("N", 0), ("E", 90), ("S", 180), ("W", 270))}
    ymax = max(max(v) for v in series.values()) + 1
    px_, py_, fr_ = W.chart_frame(cv, ctx, pc, 1, 12, 0, ymax, list(range(1, 13)), W.niceticks(0, ymax, 5), xfmt=lambda m: MON[int(m) - 1][0], ylab="hours")
    for i_, (nm, vals) in enumerate(series.items()):
        col, dash = W.series_style(ctx, i_)
        cv.pline([(px_(m + 1), py_(v)) for m, v in enumerate(vals)], "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 1.4), color=col, dash=dash)
    W.legend_inline(cv, ctx, fr_[0] + 3 * k, pc[1] + 2 * k, list(series))
    p3 = W.panel(ctx, cv, tx - 6 * k, y0 + (y1 - y0) * 0.84, tw + 6 * k, (y1 - y0) * 0.16, "How to read", "")
    W.notes(cv, ctx, p3[0], p3[1] + 3 * k, ["Centre = overhead, rim = horizon; rings are 10 degree altitudes, spokes 15 degree azimuths (compass, N up).",
                                            "Solid arcs: solstices and equinox; thin arcs: other months. Dotted figure-eights: each clock hour through the year.",
                                            "Grey band: horizon blocked by mapped neighbours at this floor height (OSM heights; assumed 3 m a storey when untagged).",
                                            f"Plan overlay shown true north up (model north angle {ctx.north:.0f} deg)."], w=p3[2] - p3[0], size=2.0)
    north_arrow(cv, ctx, px[0] + 8 * k, px[1] + 9 * k)
    return cv


def north_arrow(cv, ctx, x, y):
    W.north_arrow(cv, ctx, x, y, 5 * ctx.k, rot_ccw=ctx.north)


def _day_arc(ctx, day, P):
    pts = []
    for m in range(0, 24 * 60 + 1, 10):
        alt, az, _ = sun_pos(ctx, day, m / 60.0)
        if alt > 0:
            pts.append(P(alt, az))
    return pts


# ================================================================== 03 SHADOWS
def sheet_shadows(ctx):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    cv, a = W.page(ctx, "Shadow and sun-patch plans", f"Shadows of the building and neighbours, sunlit floor through windows  -  {ctx.meta.get('place') or ''}", "03")
    x0, y0, x1, y1 = a
    dates = [W.date_of(ctx, d) for d in ctx.spec.get("dates")][:4]
    hours = list(ctx.spec.get("hours"))[:5]
    nr, nc = len(dates), len(hours)
    tw = 190 * k
    gap = 3 * k
    gx1 = x1 - tw - gap
    cw, ch = (gx1 - x0 - gap * (nc - 1)) / nc, (y1 - y0 - gap * (nr - 1)) / nr
    inner = (0, 0, cw - 6 * k, ch - 15 * k)
    foot = plan.envelope
    height = plan.total_height_mm
    oh = float(ctx.spec.get("overhang_mm") or 0)
    # one scale for every panel
    tf0, scale = fit_plan(ctx, (0, 0, inner[2], inner[3]), margin_mm=2000)
    lit = {}
    for i, day in enumerate(dates):
        for j, h in enumerate(hours):
            px0, py0 = x0 + j * (cw + gap), y0 + i * (ch + gap)
            r = W.panel(ctx, cv, px0, py0, cw, ch, f"{W.date_label(day)}  {h:02d}:00", None)
            alt, az, am = sun_pos(ctx, day, h)
            rect = (r[0], r[1], r[2], r[3] - 6 * k)
            tf = K.Tf(scale, plan.centre, ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2))
            clip = box(*rect)
            if st.fancy:
                cv.rect(rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1], "C-SITE", fill=st.c("ground"), r=1 * k)
            # neighbours
            shadows = []
            for poly, hh, name, src in ctx.neigh:
                pp = tf.geom(poly)
                if not pp.intersects(clip.buffer(80 * k)):
                    continue
                sh = G.shadow_of(poly, hh, alt, am)
                if sh is not None:
                    shadows.append(sh)
            sb = G.shadow_of(foot, height, alt, am)
            if sb is not None:
                shadows.append(sb)
            if shadows:
                shp = unary_union(shadows).difference(foot)
                shp_p = W.clip_to(tf.geom(shp), rect)
                cv.group(f"sh-{i}-{j}", lambda: cv.zone(shp_p, "shadow", "C-SHADOW"), filter_id="soft")
                if not st.fancy and shp_p is not None and not shp_p.is_empty:
                    for pg in K._polys(shp_p):
                        cv.pline(list(pg.exterior.coords), "C-SHADOW-OUT", lw=st.lw("C-SHADOW-OUT"), closed=True, dash="1.4 0.9", color=st.c("ink"))
            for poly, hh, name, src in ctx.neigh:
                pp = W.clip_to(tf.geom(poly), rect)
                if pp is not None and not pp.is_empty:
                    cv.zone(pp, "neigh", "C-NEIGH")
                    cv.poly(pp, "C-NEIGH", stroke=st.c("neigh_edge"), lw=st.lw("C-NEIGH"))
                    if hh >= 9000:
                        c = pp.representative_point()
                        cv.text((c.x, c.y), f"{hh / 1000:.0f} m", 1.5 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"), halo=st.c("paper") if st.fancy else None)
            # sun patches in rooms
            tot = {}
            patches = []
            for rm in plan.rooms:
                p = G.room_sun_patch(plan, rm, alt, am, az, oh, ctx.obs) if alt > 4 else None
                lit[(rm["id"], i, j)] = (p.area / 1e6) if p is not None else 0.0
                if p is not None:
                    patches.append(p)
            W.plan_base(cv, ctx, tf, room_fill=True, labels=False, swings=False)
            if patches:  # the sunlit floor: solid sun colour (rendered) or a dense hatch with a heavy outline (CAD), the first thing the eye finds
                pp = tf.geom(unary_union(patches))
                cv.poly(pp, "C-SUN-HATCH", fill=st.c("sun") if st.fancy else "#8c8c8c", fop=0.78 if st.fancy else 0.4)
                cv.zone(pp, "sun", "C-SUN-HATCH")
                for pg in K._polys(pp):
                    cv.pline(list(pg.exterior.coords), "C-SUN", lw=st.lw("C-SUN", 1.6), closed=True, color="#c77800" if st.fancy else st.c("ink"))
            # sun arrow + caption
            ang = math.radians(am)
            sx, sy = math.sin(ang), -math.cos(ang)
            cxr, cyr = rect[2] - 9 * k, rect[1] + 9 * k
            if alt > 0:
                W.sun_icon(cv, cxr + sx * 5.5 * k, cyr + sy * 5.5 * k, 2.2 * k, st.c("sun") if st.fancy else st.c("ink"))
                cv.arrow((cxr + sx * 3.4 * k, cyr + sy * 3.4 * k), (cxr - sx * 4.5 * k, cyr - sy * 4.5 * k), "C-SUN", lw=st.lw("C-SUN", 0.9), color=st.c("sun") if st.fancy else st.c("ink"), head=2.4 * k)
            cap = f"sun alt {alt:.0f}  az {az:.0f} {G.compass_name(az)}" if alt > 4 else (f"sun at {alt:.0f} deg: below horizon" if alt <= 0 else f"sun {alt:.0f} deg: too low for shadows")
            cv.text((r[0], r[3] - 1.5 * k), cap, 2.0 * k, "A-ANNO-TEXT", color=st.c("ink2"))
            W.north_arrow(cv, ctx, rect[0] + 6 * k, rect[1] + 7 * k, 3.4 * k, label=True)
            if True:
                W.scale_bar(cv, ctx, rect[0] + 12 * k, rect[3] - 3.5 * k, scale, metres=(0, 2, 4, 6) if scale >= 100 else (0, 1, 2, 3))
    # right column: tables
    tx = gx1 + gap
    # key plan: the room names and north for the small plans (they carry no names)
    r = W.panel(ctx, cv, tx, y0, tw, (y1 - y0) * 0.29, "Key plan", "rooms and north")
    tfk, _sk = fit_plan(ctx, (r[0], r[1], r[2] - 14 * k, r[3]), margin_mm=400)
    W.plan_base(cv, ctx, tfk, room_fill=True, labels=False, swings=False)
    for rm in plan.rooms:
        W.room_label(cv, ctx, tfk, rm, None, size=2.4, area=False)
    W.north_arrow(cv, ctx, r[2] - 7 * k, r[1] + 8 * k, 4.5 * k, label=True)
    m = room_metrics(ctx)
    hab = [rm for rm in plan.rooms if m[rm["id"]]["windows"]]
    r2 = W.panel(ctx, cv, tx, y0 + (y1 - y0) * 0.31, tw, (y1 - y0) * 0.26, "Direct sun hours on the floor", "hours (peak sunlit m2)")
    rows_t = [[str(rm.get("name") or rm["id"])[:26]] + [f"{m[rm['id']]['sun'][lbl][0]:.1f} h ({m[rm['id']]['sun'][lbl][1]:.1f} m2)" for lbl in ("21 Mar", "21 Jun", "21 Dec")] for rm in hab]
    rh_ = min(7.0, (r2[3] - r2[1]) / k / (len(rows_t) + 1.3) / st.tsm)
    W.table(cv, ctx, r2[0], r2[1], ["Room (with windows)", "21 Mar", "21 Jun", "21 Dec"], rows_t, size=2.0, row_h=rh_, widths=[(r2[2] - r2[0]) / k * f for f in (0.31, 0.23, 0.23, 0.23)], aligns=["start", "middle", "middle", "middle"])
    rc = W.panel(ctx, cv, tx, y0 + (y1 - y0) * 0.59, tw, (y1 - y0) * 0.22, "Sunlit floor of the whole flat by hour", "m2")
    ser = {}
    for day in dates:
        ser[day.strftime("%d %b")] = [sum((lambda p_: (p_.area / 1e6 if p_ is not None else 0.0))(G.room_sun_patch(plan, rm_, *(lambda a_: (a_[0], a_[2], a_[1]))(sun_pos(ctx, day, hh + 0.5)), oh, ctx.obs) if sun_pos(ctx, day, hh + 0.5)[0] > 4 else None) for rm_ in plan.rooms) for hh in range(6, 18)]
    ym = max([max(v) for v in ser.values()] + [1.0]) * 1.15
    px_, py_, fr_ = W.chart_frame(cv, ctx, rc, 6, 18, 0, ym, [6, 9, 12, 15, 18], W.niceticks(0, ym, 4), xfmt=lambda h: f"{int(h)}h")
    for i_, (nm, vals) in enumerate(ser.items()):
        col, dash = W.series_style(ctx, i_)
        cv.pline([(px_(6.5 + j), py_(v)) for j, v in enumerate(vals)], "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 1.4), color=col, dash=dash)
    W.legend_inline(cv, ctx, fr_[0] + 3 * k, rc[1] + 2 * k, list(ser))
    r3 = W.panel(ctx, cv, tx, y0 + (y1 - y0) * 0.83, tw, (y1 - y0) * 0.17, "Legend and notes", "")
    yy = W.legend(cv, ctx, r3[0], r3[1] + 2 * k, [("sun", "Sunlit floor"), ("shadow", "Shadow on ground"), ("neigh", "Neighbouring building (OSM)")], title="LEGEND")
    W.notes(cv, ctx, r3[0] + 78 * k, r3[1] + 2 * k, [f"Chajja {oh:.0f} mm at every window head; side fins, trees and balconies not modelled.", "Neighbour heights from OSM (assumed 3 m a storey when untagged).",
                                                      "Shadows computed for flat ground; one tone for the shadow of the house and of its neighbours."], w=tw - 82 * k, size=2.0)
    return cv


# ================================================================== 04 VENTILATION
def sheet_ventilation(ctx):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    cv, a = W.page(ctx, "Ventilation and airflow", f"Wind-driven cross ventilation through the openable windows and doors  -  {ctx.meta.get('place') or ''}", "04")
    x0, y0, x1, y1 = a
    seasons = [s for s in ctx.spec.get("wind_seasons") if wind_for(ctx, s)][:4] or [s for s in SEA_ORDER if wind_for(ctx, s)][:3]
    extra_mon = ctx.st.show("monsoon_wind", False)
    n = len(seasons) + (1 if extra_mon else 0)
    if not seasons:
        cv.text((x0 + 10, y0 + 20), "No wind record stored: run the site lookup for the wind rose.", 4 * k, "A-ANNO-TEXT")
        return cv
    gap = 3 * k
    pw = (x1 - x0 - gap * (n - 1)) / n
    eb_ = plan.envelope.bounds  # panel height follows the plan's own proportions (+ the approach arrows), the rest goes to the table and chart
    ph = max((y1 - y0) * 0.40, min((y1 - y0) * 0.74, pw * (eb_[3] - eb_[1] + 3600) / max(1.0, eb_[2] - eb_[0] + 3600) + 20 * k))
    results = {}
    scale = None
    open_doors = ctx.st.show("interior_doors_open", True)
    for i, s in enumerate(seasons):
        wnd = wind_for(ctx, s)
        res = G.airflow(plan, wnd["from"], wnd["v"], interior_doors_open=open_doors)
        results[s] = (wnd, res)
        px0 = x0 + i * (pw + gap)
        lab = (ctx.det.get("season_labels") or D.SEASON_LABEL).get(s, s)
        r = W.panel(ctx, cv, px0, y0, pw, ph, f"{lab}  ({s})", f"wind from {wnd['name']}  {wnd['v']:.1f} m/s at floor")
        rect = (r[0], r[1], r[2], r[3] - 5 * k)
        tf, sc = fit_plan(ctx, rect, margin_mm=1500) if scale is None else (K.Tf(scale, plan.centre, ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)), scale)
        scale = scale or sc
        tf = K.Tf(scale, plan.centre, ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2))
        _vent_panel(cv, ctx, tf, rect, wnd, res, scale)
        wind_rose(cv, ctx, r[2] - 11 * k, r[1] + 11 * k, 7.5 * k, wnd["rose"], mark=wnd["from"])
        W.north_arrow(cv, ctx, r[0] + 6 * k, r[1] + 7 * k, 3.4 * k)
        W.scale_bar(cv, ctx, r[0] + 12 * k, r[3] - 4.5 * k, scale, metres=(0, 2, 4, 6))
    if extra_mon:
        _monsoon_panel(cv, ctx, x0 + len(seasons) * (pw + gap), y0, pw, ph)
    # table of rooms
    ty = y0 + ph + gap
    th = y1 - ty
    r = W.panel(ctx, cv, x0, ty, (x1 - x0) * 0.66, th, "Room ventilation summary", "openable area >= 5 % of floor (guidance); ACH = air changes per hour in the wind shown")
    m = room_metrics(ctx)
    head = ["Room", "Floor m2", "Openable m2", "Open %", "Walls open on"] + [f"ACH {s}" for s in seasons] + ["Cross-vent " + seasons[0]]
    rows_t = []
    for rm in plan.rooms:
        mm = m[rm["id"]]
        sides = sorted({G.compass_name(o["az_compass"]) for o in plan.openings if o["room"] == rm["id"] and o["exterior"] and o["openable_m2"] > 0})
        row = [str(rm.get("name") or rm["id"])[:26], f"{mm['area']:.1f}", f"{mm['openable_m2']:.2f}", f"{mm['open_ratio'] * 100:.0f}" + ("" if mm["open_ratio"] >= 0.05 or not mm["habitable"] else " !"), ",".join(sides) or "-"]
        for s in seasons:  # a passage or wardrobe is swept through, its air changes say nothing
            row.append("pass-through" if _pass(rm, mm["area"]) else _ach(results[s][1]["rooms"][rm["id"]]["ach"]))
        row.append(results[seasons[0]][1]["rooms"][rm["id"]]["through"])
        rows_t.append(row)
    wd = [38, 14, 18, 13, 24] + [16] * len(seasons) + [30]
    sc_w = (r[2] - r[0]) / k / sum(wd)
    W.table(cv, ctx, r[0], r[1], head, rows_t, size=2.2, row_h=min(10.0, (r[3] - r[1]) / k / (len(rows_t) + 1.2) / st.tsm), widths=[wd_ * min(1.6, sc_w * 0.6) for wd_ in wd], aligns=["start"] + ["middle"] * (len(head) - 1))
    rb = (r[0] + (r[2] - r[0]) * 0.60, r[1], r[2], r[3])
    ids = [rm["id"] for rm in plan.rooms if not _pass(rm, m[rm["id"]]["area"])]
    ymax = (max([results[s_][1]["rooms"][i_]["ach"] for s_ in seasons for i_ in ids] + [1.0]) * 1.15)
    cv.text((rb[0], rb[1] + 3 * k), "AIR CHANGES PER HOUR BY ROOM AND SEASON (values printed on the bars)", 2.0 * k, "A-ANNO-TEXT", bold=True)
    bx0, by0, bx1, by1 = rb[0] + 8 * k, rb[1] + 8 * k, rb[2] - 2 * k, rb[3] - 12 * k
    grp = (bx1 - bx0) / max(len(ids), 1)
    for t_ in W.niceticks(0, ymax, 4):
        yy_ = by1 - t_ / ymax * (by1 - by0)
        cv.line((bx0, yy_), (bx1, yy_), "C-CHART-GRID", lw=st.lw("C-CHART-GRID"), color=st.c("rule") if st.fancy else st.c("ink3"))
        cv.text((bx0 - 1 * k, yy_ + 0.8 * k), f"{t_:g}", 1.7 * k, "A-ANNO-TEXT", anchor="end")
    for j_, i_ in enumerate(ids):
        for q_, s_ in enumerate(seasons):
            v_ = min(results[s_][1]["rooms"][i_]["ach"], ymax)
            col, dash = W.series_style(ctx, q_)
            wb = grp * 0.8 / len(seasons)
            xx_ = bx0 + j_ * grp + grp * 0.1 + q_ * wb
            cv.rect(xx_, by1 - v_ / ymax * (by1 - by0), wb, v_ / ymax * (by1 - by0), "C-CHART-DATA", fill=col if st.fancy else None, stroke=st.c("ink"), lw=0.15, fop=0.85)
            if not st.fancy and v_ > 0:
                for ln in K.hatch_lines(box(xx_, by1 - v_ / ymax * (by1 - by0), xx_ + wb, by1), 45 + 45 * (q_ % 2), 0.9 * k * (1 + q_)):
                    cv.line(ln.coords[0], ln.coords[-1], "C-CHART-DATA", lw=0.09)
            if wb > 3.2 * k:
                cv.text((xx_ + wb / 2, by1 - v_ / ymax * (by1 - by0) - 0.8 * k), _ach(results[s_][1]["rooms"][i_]["ach"]).split(".")[0], 1.5 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"))
        nm_ = str(plan.room(i_).get("name") or i_)
        mx_ = max(7, int(grp / (0.9 * k)))
        l1_, l2_ = (nm_, "") if len(nm_) <= mx_ else ((nm_[:nm_.rfind(" ", 0, mx_ + 1)], nm_[nm_.rfind(" ", 0, mx_ + 1) + 1:]) if nm_.rfind(" ", 0, mx_ + 1) > 0 else (nm_[:mx_], nm_[mx_:]))
        cv.text((bx0 + j_ * grp + grp / 2, by1 + 3.5 * k), l1_, 1.5 * k, "A-ANNO-TEXT", anchor="middle")
        if l2_:
            cv.text((bx0 + j_ * grp + grp / 2, by1 + 5.6 * k), l2_[:mx_ + 2], 1.5 * k, "A-ANNO-TEXT", anchor="middle")
    W.legend_inline(cv, ctx, bx0 + 2 * k, rb[3] - 3 * k, [(ctx.det.get("season_labels") or D.SEASON_LABEL).get(s_, s_).split(" ")[0] for s_ in seasons], size=1.7)
    lx = x0 + (x1 - x0) * 0.67
    r = W.panel(ctx, cv, lx, ty, x1 - lx, th, "Legend and notes", "")
    yy = W.legend(cv, ctx, r[0], r[1] + 2 * k, [("arrow", "Air path (thicker = more flow)"), ("stag", "Still-air pocket (no stream within 1.5 m)"), ("wall", "Wall")], title="LEGEND")
    if st.fancy:
        for lim_, col_, lab_ in ACH_BANDS:
            cv.rect(r[0], yy, 9 * k, 3.2 * k, "A-ANNO-SYMB", fill=col_, r=0.8 * k)
            cv.text((r[0] + 11 * k, yy + 2.8 * k), "Room: " + lab_, 2.1 * k, "A-ANNO-TEXT")
            yy += 5.4 * k
    W.notes(cv, ctx, r[0], yy + 4 * k, ["Pressure network solved for wind pressure on every wall (Cp from the wall angle to the wind); openable area = glazing x 0.9 casement, 0.8 french, 0.5 sliding.",
                                         "Exterior openings pass about a third of that (insect mesh 0.6 x sashes and curtains partly open 0.6); interior doors open; exterior doors closed unless french or sliding.",
                                         "Wind speed = 10 m mean for the season scaled to floor height, sheltered urban factor 0.5.",
                                         "Air paths run window to door to door to outlet inside each room; arrow width follows the flow. ACH not given for rooms under 4 m2 (swept through).",
                                         "+ / - circles: wind pressure coefficient on each wall. Indicative only; not a CFD study."], w=(x1 - lx) - 8 * k, size=2.0)
    return cv


def _vent_panel(cv, ctx, tf, rect, wnd, res, scale):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    # ground tint
    if st.fancy:
        cv.rect(rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1], "C-SITE", fill=st.c("ground"), r=1 * k, fop=0.55)
    ext_only = ctx.plan.envelope
    # stagnant pockets first (under the plan)
    paths = G.airpaths(plan, res)
    stag = G.stagnant_zones(plan, paths)
    af = ctx.spec.get("airflow") or {}
    W.plan_base(cv, ctx, tf, room_fill=True, labels=False, swings=True)
    if st.fancy:
        for rm in plan.rooms:
            if _pass(rm, rm["poly"].area / 1e6):
                continue
            a_ = res["rooms"][rm["id"]]["ach"]
            col_ = next(c for lim, c, _ in ACH_BANDS if a_ < lim)
            cv.poly(tf.geom(rm["poly"].buffer(-60)), "C-AIR-ZONE", fill=col_, fop=0.55)
    if af.get("show_stagnant", True):
        for rid, z in stag.items():
            if z is not None:
                cv.zone(tf.geom(z), "stag", "C-AIR-STAG")
                c = tf.pt(z.representative_point().coords[0])
                cv.text((c[0], c[1] + 0.5 * k), "still air", 1.4 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("stag") if st.fancy else st.c("ink"), italic=True)
    # incoming wind lines from the upwind side
    ang = math.radians((wnd["from"] + plan.north))
    vx, vy = math.sin(ang), math.cos(ang)  # model vector pointing to where the wind comes from
    cx, cy = plan.centre
    rad = max(plan.bounds[2] - plan.bounds[0], plan.bounds[3] - plan.bounds[1]) / 2 + 1500
    # the outside wind as flowing streamlines that part round the house (drawn under the plan)
    try:  # imported here: climate_sheet_more imports this module at load time
        from . import climate_sheet_more as _MORE
    except ImportError:  # pragma: no cover
        import climate_sheet_more as _MORE
    _MORE.wind_streams(cv, ctx, tf, rect, wnd["from"], wnd["v"] * 2.0, "#8fb7d6" if st.fancy else st.c("ink3"), n=5, wide=0.5, approach=True)
    # pressure coefficients on the longer envelope edges
    if af.get("show_pressure", True):
        coords = list(plan.envelope.exterior.coords)
        for a_, b_ in zip(coords, coords[1:]):
            ln = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
            if ln < 2200:
                continue
            nx, ny = (b_[1] - a_[1]) / ln, -(b_[0] - a_[0]) / ln
            mid = ((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2)
            if plan.envelope.contains(Point(mid[0] + nx * 120, mid[1] + ny * 120)):
                nx, ny = -nx, -ny
            azc = (math.degrees(math.atan2(nx, ny)) - plan.north) % 360
            cpv = G.cp_wall(azc, wnd["from"])
            pp = tf.pt((mid[0] + nx * 1000, mid[1] + ny * 1000))
            cv.circle(pp, 1.9 * k, "C-AIR-WIND", fill=(st.c("air_out") if cpv > 0 else st.c("air_in")) if st.fancy else st.c("paper"), stroke=st.c("ink"), lw=0.15, fop=0.9)
            cv.text(pp, ("+" if cpv > 0 else "-") + f"{abs(cpv):.1f}"[:3], 1.15 * k, "A-ANNO-TEXT", anchor="middle", base="middle", color="#ffffff" if st.fancy else st.c("ink"), bold=True)
    # opening arrows
    mx = max([abs(f["q_m3s"]) for f in res["flows"]] + [1e-6])
    wmul = float(af.get("width") or 1.0)
    style = af.get("arrow") or "filled"
    for f in res["flows"]:
        if not f["exterior"] or abs(f["q_m3s"]) < 4e-3:
            continue
        c, n = f["centre"], f["normal"]
        rel = min(1.0, abs(f["q_m3s"]) / max(mx, 1e-6))
        L = 1000 + 900 * rel
        o_t = 250
        pin, pout = (c[0] + n[0] * (L + 250), c[1] + n[1] * (L + 250)), (c[0] - n[0] * 500, c[1] - n[1] * 500)
        if f["q_m3s"] > 0:
            p, q = tf.pt(pin), tf.pt(pout)
            col = st.c("air_in")
        else:
            p, q = tf.pt((c[0] - n[0] * 400, c[1] - n[1] * 400)), tf.pt((c[0] + n[0] * (L + 250), c[1] + n[1] * (L + 250)))
            col = st.c("air_out")
        if f["q_m3s"] > 0 and res["rooms"][f["room"]]["out_m3s"] < 2e-3:  # inlet only: the jet runs into the room and dies out
            rm_ = plan.room(f["room"])
            reach = min(2600.0, rm_["poly"].intersection(LineString([c, (c[0] - n[0] * 9000, c[1] - n[1] * 9000)])).length * 0.7)
            q = tf.pt((c[0] - n[0] * reach, c[1] - n[1] * reach))
        cv.arrow(p, q, "C-AIR", lw=(0.35 + 0.9 * rel) * wmul * st.lwm, color=col, head=(2.2 + 1.4 * rel) * k, style=style)
    for p in paths:  # inside: a tapering ribbon along each window-door-door-window path, width by flow
        rel = min(1.0, p["q_m3s"] / max(mx, 1e-6))
        pts = [tf.pt(q) for q in p["pts"]]
        if len(pts) >= 2:
            wd = (0.8 + 2.6 * rel) * wmul * k
            cv.ribbon(pts, "C-AIR", wd, wd * 0.55, af.get("color") or st.c("air"), fop=0.72, head=wd * 2.0, smooth=3)
    for rm in plan.rooms:
        d = res["rooms"][rm["id"]]
        W.room_label(cv, ctx, tf, rm, ["pass-through" if _pass(rm, rm["poly"].area / 1e6) else f"{_ach(d['ach'])} ACH"], area=False, size=2.4)


def _monsoon_panel(cv, ctx, x, y, w, h):
    st, k = ctx.st, ctx.k
    r = W.panel(ctx, cv, x, y, w, h, "Monsoon wind and driving rain", "Jun-Sep")
    ws = (ctx.det.get("wind_seasons") or {}).get("Jun-Sep")
    if not ws:
        return
    wind_rose(cv, ctx, (r[0] + r[2]) / 2, r[1] + (r[3] - r[1]) * 0.30, min((r[2] - r[0]) * 0.3, (r[3] - r[1]) * 0.22), ws, "Monsoon rose", mark=ws["prevailing"]["deg"])
    rows_t = []
    for f in ctx.det.get("facades", []):
        if f["facade"] == "main":
            continue
        ang = G.angdiff(f["azimuth"], ws["prevailing"]["deg"])
        exp = "driven rain: deep sunshade, recess the window" if ang <= 55 else "side-on: moderate" if ang <= 100 else "sheltered from monsoon wind"
        rows_t.append([f["facade"], f"{ang:.0f}", exp])
    W.table(cv, ctx, r[0], r[1] + (r[3] - r[1]) * 0.62, ["Facade", "off wind", "Exposure"], rows_t, size=1.6, row_h=4.2, widths=[12, 14, (r[2] - r[0]) / k - 28], aligns=["start", "middle", "start"])


# ================================================================== 05 DAYLIGHT
def sheet_daylight(ctx):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    cv, a = W.page(ctx, "Daylight analysis", f"Daylight factor, glazing ratio and direct sun per room  -  {ctx.meta.get('place') or ''}", "05")
    x0, y0, x1, y1 = a
    lw_ = (x1 - x0) * 0.60
    lh_ = (y1 - y0) * 0.66  # the plan keeps the top two thirds; the window schedule fills the rest of the column
    r = W.panel(ctx, cv, x0, y0, lw_, lh_, "Daylight factor on the working plane (0.85 m)", "CIE overcast sky, % of outside illuminance")
    rect = (r[0], r[1], r[2], r[3] - 4 * k)
    tf, scale = fit_plan(ctx, rect, margin_mm=1000)
    levels = list(ctx.spec.get("df_levels") or [1, 2, 3, 5])
    fields = {}
    stats = {}
    for rm in plan.rooms:
        f = G.daylight_field(plan, rm, ctx.obs, cell_mm=160.0 if scale <= 100 else 200.0)
        fields[rm["id"]] = f
    # colour per cell (rendered) or banded hatch (CAD)
    ramp_tok = ["df0", "df1", "df2", "df3", "df4", "df5"]

    def band(v):
        return sum(1 for lv in levels if v >= lv)

    for rm in plan.rooms:
        f = fields[rm["id"]]
        if st.fancy:
            def cells(f=f):
                h = f["cell_mm"] / 2
                for x, y, df in f["cells"]:
                    t = min(1.0, df / (levels[-1] * 1.4))
                    p = tf.pt((x, y))
                    s = f["cell_mm"] * tf.s
                    cv.rect(p[0] - s / 2, p[1] - s / 2, s + 0.15, s + 0.15, "C-DAYL", fill=_ramp(1 - t) if False else _dfcol(df, levels))
            cv.group(f"df-{rm['id']}", cells, filter_id="soft")
        else:
            polys = G.df_band_polys(f, levels)
            prev = tf.geom(rm["poly"])
            for i, lv in enumerate(levels):
                pg = polys.get(lv)
                if pg is None or pg.is_empty:
                    continue
                pp = tf.geom(pg)
                nxt = polys.get(levels[i + 1]) if i + 1 < len(levels) else None
                zone = pp.difference(tf.geom(nxt)) if nxt is not None and not nxt.is_empty else pp
                for p_ in K._polys(zone):
                    for ln in K.hatch_lines(p_, 45, 3.0 * k / (1 + i * 1.3)):
                        cv.line(ln.coords[0], ln.coords[-1], "C-DAYL-HATCH", lw=st.lw("C-DAYL-HATCH"))
                for p_ in K._polys(pp):
                    cv.pline(list(p_.exterior.coords), "C-DAYL", lw=st.lw("C-DAYL", 1.1), closed=True)
                    c = p_.representative_point()
                    cv.text((c.x, c.y), f"{lv:g}%", 1.5 * k, "A-ANNO-TEXT", anchor="middle", halo=st.c("paper"))
    W.plan_base(cv, ctx, tf, room_fill=False, labels=False, swings=True, tags=True)
    m = room_metrics(ctx)
    for rm in plan.rooms:
        f = fields[rm["id"]]
        mm = m[rm["id"]]
        W.room_label(cv, ctx, tf, rm, [f"DF {f['avg']:.1f}%"], area=False, size=2.4,
                     color=st.c("ink") if not st.fancy else "#111")
    # windows: size labels
    for o in plan.window_openings():
        c = tf.pt(o["centre"])
        n = tf.vec(o["normal"])
        nl = math.hypot(*n) or 1
        cv.text((c[0] + n[0] / nl * 5.4 * k, c[1] + n[1] / nl * 5.4 * k + 0.6 * k), f"{o['width_mm']:.0f}x{o['height_mm']:.0f}", 1.3 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"))
    W.north_arrow(cv, ctx, rect[2] - 8 * k, rect[1] + 9 * k, 4 * k)
    W.scale_bar(cv, ctx, rect[0] + 3 * k, rect[3] - 3 * k, scale, metres=(0, 2, 4, 6))
    W.plan_dims(cv, ctx, tf) if not st.fancy else None
    # right side
    tx = x0 + lw_ + 3 * k
    tw = x1 - tx
    r2 = W.panel(ctx, cv, tx, y0, tw, (y1 - y0) * 0.46, "Room daylight table", "")
    head = ["Room", "Floor", "Glazing", "Ratio", "DF avg", "DF min", "Sun h Dec", "Score"]
    rows_t = []
    for rm in plan.rooms:
        mm, f = m[rm["id"]], fields[rm["id"]]
        flag = "" if (mm["ratio"] >= 0.10 or not mm["habitable"]) else " !"
        rows_t.append([str(rm.get("name") or rm["id"])[:24], f"{mm['area']:.1f}", f"{mm['glazing_m2']:.2f}", f"{mm['ratio'] * 100:.0f}%{flag}", f"{f['avg']:.1f}", f"{f['min']:.1f}",
                       f"{mm['sun']['21 Dec'][0]:.1f}", f"{mm['score']}"])
    ww = [28, 12, 14, 14, 13, 13, 16, 12]
    sc_ = min(1.4, (r2[2] - r2[0]) / k / sum(ww))
    yb = W.table(cv, ctx, r2[0], r2[1], head, rows_t, size=2.0, row_h=min(8.5, (r2[3] - r2[1]) / k / (len(rows_t) + 1.3) / st.tsm), widths=[w_ * sc_ for w_ in ww], aligns=["start"] + ["middle"] * 7)
    # score bars
    by = yb + 5 * k
    cv.text((r2[0], by), "DAYLIGHT SCORE (0-100)", 2.0 * k, "A-ANNO-TEXT", bold=True)
    by += 2 * k
    bw = (r2[2] - r2[0]) - 38 * k
    for rm in plan.rooms:
        sc = m[rm["id"]]["score"]
        if by > r2[3] - 3 * k:
            break
        cv.text((r2[0], by + 2.6 * k), str(rm.get("name") or rm["id"])[:24], 1.7 * k, "A-ANNO-TEXT")
        cv.rect(r2[0] + 30 * k, by + 0.6 * k, bw, 2.8 * k, "A-ANNO-SYMB", stroke=st.c("ink3"), lw=0.12)
        col = st.c("df5") if sc >= 70 else st.c("df3") if sc >= 45 else st.c("df1")
        if st.fancy:
            cv.rect(r2[0] + 30 * k, by + 0.6 * k, bw * sc / 100.0, 2.8 * k, "A-ANNO-SYMB", fill=col)
        else:
            for ln in K.hatch_lines(box(r2[0] + 30 * k, by + 0.6 * k, r2[0] + 30 * k + bw * sc / 100.0, by + 3.4 * k), 45, 0.8 * k):
                cv.line(ln.coords[0], ln.coords[-1], "A-ANNO-SYMB", lw=0.1)
            cv.rect(r2[0] + 30 * k, by + 0.6 * k, bw * sc / 100.0, 2.8 * k, "A-ANNO-SYMB", stroke=st.c("ink"), lw=0.2)
        cv.text((r2[0] + 31 * k + bw, by + 2.6 * k), f"{sc}", 1.7 * k, "A-ANNO-TEXT", bold=True)
        by += 4.1 * k
    rh_ = W.panel(ctx, cv, tx, y0 + (y1 - y0) * 0.48, tw, (y1 - y0) * 0.22, "Share of habitable floor area by daylight factor", "%")
    cells = [df for rm in plan.rooms if m[rm["id"]]["habitable"] for _, _, df in fields[rm["id"]]["cells"]] or [0.0]
    edges = [0.0] + levels + [99.0]
    labs = [f"< {levels[0]:g}"] + [f"{levels[i]:g}-{levels[i + 1]:g}" for i in range(3)] + [f">= {levels[3]:g}"]
    shares = [100.0 * sum(1 for v in cells if edges[i] <= v < edges[i + 1]) / len(cells) for i in range(5)]
    bx0, bw_ = rh_[0] + 24 * k, rh_[2] - rh_[0] - 40 * k
    for i, (lb, sh_) in enumerate(zip(labs, shares)):
        yy_ = rh_[1] + 2 * k + i * 6.6 * k
        cv.text((rh_[0], yy_ + 3.6 * k), lb + " %", 2.0 * k, "A-ANNO-TEXT")
        cv.rect(bx0, yy_, bw_, 4.6 * k, "A-ANNO-SYMB", stroke=st.c("ink3"), lw=0.12)
        col = _dfcol(([0.5] + levels + [levels[3] * 1.7])[i], levels)
        if st.fancy:
            cv.rect(bx0, yy_, bw_ * sh_ / 100.0, 4.6 * k, "A-ANNO-SYMB", fill=col)
        else:
            for ln in K.hatch_lines(box(bx0, yy_, bx0 + bw_ * sh_ / 100.0, yy_ + 4.6 * k), 45, 3.0 * k / (1 + i * 1.3)):
                cv.line(ln.coords[0], ln.coords[-1], "A-ANNO-SYMB", lw=0.1)
            cv.rect(bx0, yy_, bw_ * sh_ / 100.0, 4.6 * k, "A-ANNO-SYMB", stroke=st.c("ink"), lw=0.2)
        cv.text((bx0 + bw_ + 1.5 * k, yy_ + 3.6 * k), f"{sh_:.0f}", 2.0 * k, "A-ANNO-TEXT", bold=True)
    r3 = W.panel(ctx, cv, tx, y0 + (y1 - y0) * 0.72, tw, (y1 - y0) * 0.28, "Legend and basis", "")
    rows = [(f"swatch:{ramp_tok[i]}", lab) for i, lab in enumerate(["< 1 %  poor", "1-2 %  low", "2-3 %  adequate", "3-5 %  good", "5-8 %  bright", ">= 8 %  very bright"])] if st.fancy else [(f"swatch:{ramp_tok[i + 1]}", lab) for i, lab in enumerate(["1-2 %", "2-3 %", "3-5 %", ">= 5 %"])]
    yy = W.legend(cv, ctx, r3[0], r3[1] + 2 * k, rows, title="DAYLIGHT FACTOR")
    wy0 = y0 + lh_ + 3 * k
    rw_ = W.panel(ctx, cv, x0, wy0, lw_, y1 - wy0, "Window schedule: glass and openable area", f"{G.compass_name(0)} = true north; sizes from the model")
    wl_ = sorted(plan.window_openings(), key=lambda o: (o["room"], o["az_compass"]))
    wrows = [[str(o.get("ref") or ""), str((plan.room(o["room"]) or {}).get("name") or o["room"])[:22], f"{G.compass_name(o['az_compass'])} {o['az_compass']:.0f}", f"{o['width_mm']:.0f} x {o['height_mm']:.0f}", f"{o['sill_mm']:.0f}", f"{o['glazing_m2']:.2f}", f"{o['openable_m2']:.2f}", str(o.get("family") or "")[:12]] for o in wl_]
    tot_ = sum(o["glazing_m2"] for o in wl_)
    wrows.append(["", "Total", "", "", "", f"{tot_:.2f}", f"{sum(o['openable_m2'] for o in wl_):.2f}", f"{tot_ / max(sum(rm['poly'].area for rm in plan.rooms) / 1e6, 1e-6) * 100:.0f}% of floor"])
    W.table(cv, ctx, rw_[0], rw_[1], ["Ref", "Room", "Faces", "Width x height", "Sill", "Glass m2", "Openable m2", "Type"], wrows[:16], size=2.0,
            row_h=min(8.5, (rw_[3] - rw_[1]) / k / (min(len(wrows), 16) + 1.3) / st.tsm), widths=[(rw_[2] - rw_[0]) / k * f_ for f_ in (0.08, 0.24, 0.12, 0.17, 0.08, 0.10, 0.11, 0.10)])
    W.notes(cv, ctx, r3[0] + 66 * k, r3[1] + 2 * k, ["DF = (indoor / outdoor) horizontal illuminance, overcast sky, work plane 0.85 m; sky component of each window summed over a sample grid + BRE internal reflected component (reflectances 0.5).",
                                                      "Glass transmittance 0.70, no furniture, no side-wall reveals; neighbouring buildings reduce each window by cos2 of their obstruction angle.",
                                                      "Guidance: habitable rooms glazing >= 10 % of floor (!), kitchens/living average DF >= 2 %, bedrooms >= 1 %.",
                                                      "Score: 60 x glazing ratio, 15 x extra above 10 %, 25 x winter (21 Dec) direct sun hours up to 2 h (planning figure)."], w=tw - 70 * k, size=1.55)
    return cv


def _dfcol(df, levels):
    stops = [(0, "#2e3a6e"), (levels[0], "#2f7fb5"), (levels[1], "#4fb893"), (levels[2], "#c2d94e"), (levels[3], "#f7d23c"), (levels[3] * 1.6, "#f08a2c")]
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if df <= b:
            f = (df - a) / max(b - a, 1e-6)
            ra, rb = [int(ca[i:i + 2], 16) for i in (1, 3, 5)], [int(cb[i:i + 2], 16) for i in (1, 3, 5)]
            return "#%02x%02x%02x" % tuple(int(ra[i] + (rb[i] - ra[i]) * f) for i in range(3))
    return stops[-1][1]


# ================================================================== 06 SECTION
def sheet_section(ctx):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    room = plan.main_room(ctx.spec.get("room"))
    if not ctx.spec.get("room"):
        # no room asked for: cut through the biggest window that faces the sun side (south north of the equator), where the sun
        # angles, the chajja and the winter / summer contrast tell the most; else the main room
        eq = 180.0 if ctx.lat >= 0 else 0.0
        habit = {"bedroom", "living", "dining", "kitchen", "study"}
        cand = [w for w in plan.window_openings() if w["glazed"] and (plan.room(w["room"]) or {}).get("type") in habit]
        if cand:
            best = max(cand, key=lambda w: w["glazing_m2"] * (1.2 + math.cos(math.radians(w["az_compass"] - eq))))
            room = plan.room(best["room"]) or room
    wins = sorted([w for w in plan.window_openings() if w["room"] == room["id"] and w["glazed"]], key=lambda w: -w["glazing_m2"] * (1.2 + math.cos(math.radians(w["az_compass"] - (180.0 if ctx.lat >= 0 else 0.0)))))
    cv, a = W.page(ctx, f"Sun section through {room.get('name') or room['id']}", f"Sun angles, overhang and stack ventilation  -  {ctx.meta.get('place') or ''}", "06")
    x0, y0, x1, y1 = a
    if not wins:
        cv.text((x0 + 10, y0 + 20), "The chosen room has no exterior window to cut through.", 4 * k, "A-ANNO-TEXT")
        return cv
    w = wins[0]
    n = w["normal"]
    depth = room["poly"].intersection(LineString([w["centre"], (w["centre"][0] - n[0] * 40000, w["centre"][1] - n[1] * 40000)])).length
    depth = float(depth) or 4000.0
    t = w["wall_mm"]
    H = plan.height_mm
    slab = plan.slab_mm
    sill, head = w["sill_mm"], w["sill_mm"] + w["height_mm"]
    oh = float(ctx.spec.get("overhang_mm") or 600)
    left_w = (x1 - x0) * 0.70
    sec_h = (y1 - y0) * 0.60  # the section takes the top 60 %: the yearly shading chart and table fill the rest
    rp = W.panel(ctx, cv, x0, y0, left_w, sec_h, f"Section A-A  through the {G.compass_name(w['az_compass'])}-facing window", f"cut perpendicular to the wall, looking {G.compass_name((w['az_compass'] + 180) % 360)}")
    ext_w = 2000 + oh * 1.0
    total_w = ext_w + depth + 900
    total_h = H + 2200
    scale = ctx.spec.get("scale") or K.fit_scale(total_w, total_h, rp[2] - rp[0] - 6 * k, rp[3] - rp[1] - 16 * k, standard=(10, 12.5, 15, 20, 25, 30, 40, 50, 60, 75, 100))
    s = 1.0 / scale
    ox = rp[0] + 3 * k + ext_w * s - 0 * k  # paper x of the window plane
    oy = rp[1] + (rp[3] - rp[1] - 16 * k - H * s) / 2 + H * s + 4 * k  # paper y of the finished floor level, drawing centred
    X = lambda sv: ox + sv * s  # noqa: E731
    Y = lambda z: oy - z * s  # noqa: E731
    wall_in, wall_out = t / 2, -t / 2
    opp = depth + wall_in  # inside face of the far wall (distance from window plane)
    ink = st.c("ink")

    def hatch(poly_pts, ang, sp):
        pg = Polygon(poly_pts)
        for ln in K.hatch_lines(pg, ang, sp * k):
            cv.line(ln.coords[0], ln.coords[-1], "A-WALL-HATCH", lw=st.lw("A-WALL-HATCH"))

    def solid(pts, hang=45, hsp=0.9, fill=None):
        if st.fancy:
            cv.pline(pts, "C-SECT-CUT", closed=True, fill=fill or st.c("wallfill"), color=st.c("wall"), lw=st.lw("C-SECT-CUT", 0.35))
        else:
            cv.pline(pts, "C-SECT-CUT", closed=True, lw=st.lw("C-SECT-CUT"))
            hatch(pts, hang, hsp)

    # sky / ground
    if st.fancy:
        cv.rect(rp[0], rp[1], rp[2] - rp[0], rp[3] - rp[1], "C-SITE", fill="url(#skyg)", fop=0.6)
        cv.rect(rp[0], Y(-250), X(wall_out) - rp[0] - 0.0, 14 * k, "C-SITE", fill="#cdbf9b", fop=0.7)
    cv.line((rp[0] + 2 * k, Y(-250)), (X(wall_out) - 0.1, Y(-250)), "C-SITE", lw=st.lw("A-WALL", 0.9))
    # floor slab and ceiling slab (cut)
    far = opp + 150
    solid([(X(-ext_w * 0.55), Y(0)), (X(far), Y(0)), (X(far), Y(-slab)), (X(-ext_w * 0.55), Y(-slab))], 135, 0.9, fill="#5b6168")
    solid([(X(-oh - t / 2 - 150), Y(H - slab)), (X(far), Y(H - slab)), (X(far), Y(H)), (X(-oh - t / 2 - 150), Y(H))], 135, 0.9, fill="#5b6168")
    # exterior wall with window opening
    solid([(X(wall_out), Y(0)), (X(wall_in), Y(0)), (X(wall_in), Y(sill)), (X(wall_out), Y(sill))], 45, 0.8)
    solid([(X(wall_out), Y(head)), (X(wall_in), Y(head)), (X(wall_in), Y(H - slab)), (X(wall_out), Y(H - slab))], 45, 0.8)
    # lintel + chajja
    if oh > 0:
        solid([(X(wall_out - oh), Y(head + 150)), (X(wall_in), Y(head + 150)), (X(wall_in), Y(head)), (X(wall_out - oh), Y(head + 60))], 135, 0.7, fill="#5b6168")
    # window frame and glass
    cv.line((X(0), Y(sill)), (X(0), Y(head)), "A-GLAZ", lw=st.lw("A-GLAZ", 2.2), color=st.c("glass") if st.fancy else ink)
    cv.line((X(-60), Y(sill)), (X(-60), Y(head)), "A-GLAZ", lw=st.lw("A-GLAZ", 0.8), color=ink)
    cv.line((X(60), Y(sill)), (X(60), Y(head)), "A-GLAZ", lw=st.lw("A-GLAZ", 0.8), color=ink)
    # far wall (cut) and the room outline
    solid([(X(opp), Y(0)), (X(far), Y(0)), (X(far), Y(H)), (X(opp), Y(H))], 45, 0.8)
    # temperature stratification (rendered)
    if st.fancy:
        cv.pline([(X(wall_in), Y(H - slab)), (X(opp), Y(H - slab)), (X(opp), Y(0)), (X(wall_in), Y(0))], "C-AIR", closed=True, fill="url(#heatg)", fop=0.0)
        for i in range(8):
            z0 = i / 8 * (H - slab)
            cv.rect(X(wall_in), Y(z0 + (H - slab) / 8), (opp - wall_in) * s, (H - slab) / 8 * s + 0.1, "C-AIR", fill=_ramp(0.15 + 0.75 * (i / 7) ** 1.4), fop=0.10)
    # break lines below the slab
    for xx in (X(wall_out), X(far)):
        cv.pline([(xx, Y(-slab) + 0.4 * k), (xx + 0.8 * k, Y(-slab) + 2.2 * k), (xx - 0.8 * k, Y(-slab) + 4.0 * k), (xx, Y(-slab) + 5.8 * k)], "C-SECT-CUT", lw=st.lw("C-SECT-CUT", 0.5))
    # sun rays
    days = [("Winter noon 21 Dec", dt.date(ctx.year, 12, 21)), ("Equinox 21 Mar", dt.date(ctx.year, 3, 21)), ("Summer 21 Jun", dt.date(ctx.year, 6, 21))]
    rows_t = []
    rcol = {0: st.c("cold") if st.fancy else ink, 1: st.c("accent") if st.fancy else ink, 2: st.c("hot") if st.fancy else ink}
    dash = {0: None, 1: "3 1.2", 2: "1 1"}
    for idx, (lab, day) in enumerate(days):
        best = None
        for hh in [12 + 0.5 * i for i in range(-8, 9)]:
            alt, az, am = sun_pos(ctx, day, hh)
            if alt < 8:
                continue
            ci = G.v_az(am)[0] * n[0] + G.v_az(am)[1] * n[1]
            if ci < 0.05:
                continue
            score_ = (1 - abs(hh - 12) / 12.0) * 0.2 + ci * 0.0 + (alt / 90) * 0.3 + ci * 0.5
            if best is None or score_ > best[0]:
                best = (score_, hh, alt, az, ci)
        if best is None:
            rows_t.append([lab, "-", "-", "-", "-", "sun not on this facade"])
            cv.text((X(-ext_w * 0.5), Y(H + 1500) + idx * 4.2 * k), f"{day.strftime('%d %b')}: the sun stays behind this facade all day (no direct sun)", 2.2 * k, "A-ANNO-TEXT",
                    color=rcol[idx], italic=True)
            continue
        _, hh, alt, az, ci = best
        tp = math.tan(math.radians(alt)) / ci
        prof = math.degrees(math.atan(tp))
        z_hi = min(head, head - oh * tp) if oh > 0 else head
        shaded = max(0.0, min(1.0, (head - max(z_hi, sill)) / (head - sill))) if z_hi > sill else 1.0
        dp_lo, dp_hi = sill / tp, (max(z_hi, sill)) / tp
        cosp, sinp = math.cos(math.radians(prof)), math.sin(math.radians(prof))
        L = 1700
        col = rcol[idx]
        lw_ray = st.lw("C-SECT-RAY", 1.2)
        # ray through the head corner (blocked ones stop at the chajja edge) and through the sill corner
        for zc, blocked in ((head, False), (sill, False)):
            p0 = (-oh * 0 - L * cosp, zc + L * sinp)
            if zc == head and oh > 0:
                # the ray touching the chajja outer edge reaches the window plane at z_hi: draw it solid in, dashed beyond
                p_edge = (-t / 2 - oh, head)
                p_end_z = z_hi
            if zc == head or sill < 100:
                cv.line((X(-L * cosp), Y(zc + L * sinp)), (X(0), Y(zc)), "C-SECT-RAY", lw=lw_ray, color=col, dash=dash[idx], op=0.95)
            fs = zc / tp
            cv.line((X(0), Y(zc)), (X(min(fs, opp)), Y(max(0, zc - min(fs, opp) * tp))), "C-SECT-RAY", lw=lw_ray, color=col, dash=dash[idx], op=0.95)
        # sunlit floor band
        if z_hi > sill:
            lo_, hi_ = dp_lo, min(dp_hi, opp)
            cv.line((X(lo_), Y(0) - 0.5 * k), (X(hi_), Y(0) - 0.5 * k), "C-SUN", lw=st.lw("C-SUN", 3.2) if st.fancy else st.lw("C-SUN", 3.0), color=col, dash=None, cap="butt")
            cv.text((X((lo_ + hi_) / 2), Y(0) - 2.2 * k - idx * 3 * k), f"{(hi_ - lo_) / 1000:.1f} m lit", 1.55 * k, "A-ANNO-TEXT", anchor="middle", color=col if st.fancy else ink, bold=True)
        # sun arrow with label (outside)
        cv.text((X(-L * cosp) - 1.0 * k, Y(head + L * sinp) - 1.0 * k + idx * 3.4 * k), f"{lab.split(' ')[0]} {day.strftime('%d %b')}  {hh:.0f}:{int((hh % 1) * 60):02d}  alt {alt:.0f}", 1.7 * k, "A-ANNO-TEXT", color=col if st.fancy else ink, bold=True) if False else None
        # sun symbol at the ray start
        sp_ = (X(-L * cosp - 200), Y(head + L * sinp + 160 * 1))
        W.sun_icon(cv, X(-L * cosp * 1.04), Y(head + L * sinp * 1.04) - 0 * k, 1.9 * k, st.c("sun") if st.fancy else ink)
        cv.text((X(-L * cosp * 1.04) + 3.4 * k, Y(head + L * sinp * 1.04) + 0.8 * k), f"{day.strftime('%d %b')} {hh:.0f}:{int((hh % 1) * 60):02d}  sun {alt:.0f} deg, profile {prof:.0f} deg", 2.4 * k,
                "A-ANNO-TEXT", color=col if st.fancy else ink, bold=True)
        # the angle itself, drawn at the sill: an arc between the floor line and the ray
        rr_ = 600
        arc_ = [(X(-rr_ * math.cos(math.radians(a_))), Y(sill + rr_ * math.sin(math.radians(a_)))) for a_ in [prof * q / 12 for q in range(13)]]
        cv.pline(arc_, "C-SECT-RAY", lw=st.lw("C-SECT-RAY", 0.8), color=col)
        cv.line((X(-rr_ * 1.15), Y(sill)), (X(0), Y(sill)), "C-SECT-RAY", lw=st.lw("C-SECT-RAY", 0.5), color=col, dash="1 1")
        cv.text((X(-rr_ * 1.2 * math.cos(math.radians(prof / 2))) - 1 * k, Y(sill + rr_ * 1.2 * math.sin(math.radians(prof / 2)))), f"{prof:.0f}\u00b0", 2.4 * k, "A-ANNO-TEXT", anchor="end",
                color=col, bold=True)
        rows_t.append([lab, f"{hh:.0f}:{int((hh % 1) * 60):02d}", f"{alt:.0f}", f"{prof:.0f}", f"{shaded * 100:.0f}%", f"{max(0, (min(dp_hi, opp) - dp_lo) / 1000):.1f} m" if z_hi > sill else "none"])
    # stack effect arrows
    ax = X(opp) - 12 * k
    cv.curve_arrow([(X(0.0) + 3 * k, Y(sill + 200)), (X(opp * 0.30), Y(sill * 0.45)), (X(opp * 0.55), Y(sill * 0.55))], "C-AIR", st.lw("C-AIR", 1.3), st.c("air_in"), head=2.6 * k) if False else None
    cv.curve_arrow(G._chaikin([(X(-oh * 0.2), Y(sill + 250)), (X(500), Y(sill + 120)), (X(1500), Y(600)), (X(opp * 0.60), Y(520))], 3), "C-AIR", st.lw("C-AIR", 1.4), st.c("air_in"), head=2.6 * k)
    cv.curve_arrow(G._chaikin([(X(opp * 0.6), Y(H * 0.40)), (X(opp * 0.78), Y(H * 0.68)), (X(opp * 0.55), Y(H - slab - 300)), (X(150), Y(head - 150)), (X(-oh * 0.7), Y(head + 200))], 3), "C-AIR", st.lw("C-AIR", 1.4),
                    st.c("air_out") if st.fancy else ink, head=2.6 * k)
    cv.text((X(opp * 0.30), Y(H - slab - 520)), "warm air collects at the ceiling and leaves by the window head", 1.6 * k, "A-ANNO-TEXT", color=st.c("air_out") if st.fancy else ink, anchor="start", italic=True) if False else None
    cv.text((X(opp * 0.5), Y(H - slab - 200)), "STACK EFFECT (schematic)", 1.8 * k, "A-ANNO-TEXT", anchor="middle", bold=True, color=st.c("air_out") if st.fancy else ink)
    cv.text((X(opp * 0.5), Y(H - slab - 200) + 3.4 * k), "cool air in low, warm air out high", 1.6 * k, "A-ANNO-TEXT", anchor="middle", color=st.c("ink2"))
    # dimensions
    dx = X(far) + 7 * k
    cv.dim((dx, Y(0)), (dx, Y(H)), -0 + 6 * k, text=f"{H:.0f}", size=1.8 * k)
    cv.dim((X(-ext_w * 0.55) + 0 * k, Y(sill)), (X(-ext_w * 0.55), Y(0)), 6 * k * -1 if False else -7 * k, text=f"sill {sill:.0f}", size=1.6 * k)
    cv.dim((X(-ext_w * 0.55), Y(head)), (X(-ext_w * 0.55), Y(sill)), -7 * k, text=f"{head - sill:.0f}", size=1.6 * k)
    cv.dim((X(-ext_w * 0.55), Y(H)), (X(-ext_w * 0.55), Y(head)), -7 * k, text=f"{H - head:.0f}", size=1.6 * k)
    if oh > 0:  # overhang depth callout
        cv.dim((X(wall_out - oh), Y(head + 150)), (X(wall_out), Y(head + 150)), -5 * k, text=f"chajja {oh:.0f}", size=2.4 * k)
    cv.dim((X(wall_in), Y(-slab) + 7 * k), (X(opp), Y(-slab) + 7 * k), 4 * k, text=f"room depth {depth:.0f}", size=1.8 * k)
    cv.dim((X(wall_out), Y(0) + 0 * k - 7 * k * 0), (X(wall_in), Y(0)), 0, text="", size=1) if False else None

    cv.text((X(wall_in) + 1.0 * k, Y(0) + 3.0 * k + 0.0), "+0.00 FFL", 1.7 * k, "A-ANNO-SYMB", color=st.c("ink2"))
    cv.text((X(far) - 1 * k, Y(H) - 1.2 * k), f"+{H / 1000:.2f} slab top", 1.6 * k, "A-ANNO-SYMB", anchor="end", color=st.c("ink2"))
    cv.text((X(opp - 100), Y(H * 0.5)), str(room.get("name") or "").upper(), 2.6 * k, "A-ANNO-TEXT", anchor="end", bold=True, color=st.c("ink2"))
    cv.text((X(-ext_w * 0.5), Y(-250) + 3.6 * k), "OUTSIDE", 1.8 * k, "A-ANNO-TEXT", color=st.c("ink2"))
    W.scale_bar(cv, ctx, rp[0] + 4 * k, rp[3] - 6.5 * k, scale, metres=(0, 1, 2, 3))
    # right: table, key plan, advice
    tx = x0 + left_w + 3 * k
    tw = x1 - tx
    th_ = 0.15  # the table panel is sized to its four rows and the footnote
    r2 = W.panel(ctx, cv, tx, y0, tw, (y1 - y0) * th_, "Sun angles at the window", f"facade azimuth {w['az_compass']:.0f} {G.compass_name(w['az_compass'])}")
    ty_ = W.table(cv, ctx, r2[0], r2[1], ["Case", "Time", "Alt", "Profile", "Shaded", "Sun on floor"], rows_t, size=2.0, row_h=5.0,
                  widths=[(r2[2] - r2[0]) / k * f for f in (0.30, 0.11, 0.1, 0.13, 0.14, 0.22)], aligns=["start"] + ["middle"] * 5)
    W.notes(cv, ctx, r2[0], ty_ + 3.5 * k, ["Profile = sun angle measured in the section plane; shaded = share of the window height the chajja shades."], w=r2[2] - r2[0], title="", size=1.9)
    rc = W.panel(ctx, cv, tx, y0 + (y1 - y0) * (th_ + 0.02), tw, (y1 - y0) * 0.27, "Sun angle in the section plane through the day", "profile angle, degrees")
    px_, py_, fr_ = W.chart_frame(cv, ctx, rc, 6, 18, 0, 90.0, [6, 8, 10, 12, 14, 16, 18], [0, 30, 60, 90], xfmt=lambda h: f"{int(h)}h")
    for i_, (lab, day) in enumerate(days):
        col_, dash_ = W.series_style(ctx, i_)
        pts_ = []
        for q in range(12 * 4 + 1):
            hh_ = 6 + q / 4.0
            alt_, az_, am_ = sun_pos(ctx, day, hh_)
            ci_ = G.v_az(am_)[0] * n[0] + G.v_az(am_)[1] * n[1]
            if alt_ > 3 and ci_ > 0.05:
                pts_.append((px_(hh_), py_(math.degrees(math.atan(math.tan(math.radians(alt_)) / ci_)))))
            else:
                if len(pts_) > 1:
                    cv.pline(pts_, "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 1.4), color=col_, dash=dash_)
                pts_ = []
        if len(pts_) > 1:
            cv.pline(pts_, "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 1.4), color=col_, dash=dash_)
    if oh > 0:
        pshade = math.degrees(math.atan((head - sill) / oh))
        cv.line((fr_[0], py_(pshade)), (fr_[2], py_(pshade)), "C-SECT-RAY", lw=st.lw("C-SECT-RAY", 1.2), color=st.c("ink"), dash="2 1")
        cv.text((fr_[2] - 1 * k, py_(pshade) - 1 * k), f"window fully shaded above {pshade:.0f} deg", 1.7 * k, "A-ANNO-TEXT", anchor="end")
    W.legend_inline(cv, ctx, fr_[0] + 3 * k, rc[1] + 2 * k, [d_[0].split(" ")[0] + " " + d_[1].strftime("%d %b") for d_ in days], size=1.7)
    r3 = W.panel(ctx, cv, tx, y0 + (y1 - y0) * 0.46, tw, (y1 - y0) * 0.30, "Key plan", "cut A-A")
    rect = (r3[0], r3[1], r3[2], r3[3])
    tfk, sk = fit_plan(ctx, rect, margin_mm=1200)
    W.plan_base(cv, ctx, tfk, room_fill=False, labels=False, swings=False)
    c0 = tfk.pt(w["centre"])
    d1 = tfk.pt((w["centre"][0] + n[0] * 3000, w["centre"][1] + n[1] * 3000))
    d2 = tfk.pt((w["centre"][0] - n[0] * (depth + 1500), w["centre"][1] - n[1] * (depth + 1500)))
    cv.line(d1, d2, "C-SECT-CUT", lw=st.lw("C-SECT-CUT", 1.0), dash="4 1 1 1", color=ink)
    for pt_ in (d1, d2):
        cv.circle(pt_, 1.6 * k, "C-SECT-CUT", fill=st.c("paper"), stroke=ink, lw=0.3)
        cv.text((pt_[0], pt_[1] + 0.6 * k), "A", 1.7 * k, "A-ANNO-TEXT", anchor="middle", bold=True)
    W.north_arrow(cv, ctx, r3[2] - 6 * k, r3[1] + 7 * k, 3.4 * k)
    # the whole year at this window: noon sun, the angle it makes in the section plane, and how much of the glass the chajja shades
    by0 = y0 + sec_h + 3 * k
    rb = W.panel(ctx, cv, x0, by0, left_w, y1 - by0, "This window through the year", f"21st of each month, solar noon; chajja {oh:.0f} mm; glass {(head - sill) / 1000:.2f} m high, facing {G.compass_name(w['az_compass'])}")
    mrows = []
    prof_s, shade_s, alt_s = [], [], []
    for mo in range(1, 13):
        day_ = dt.date(ctx.year, mo, 21)
        best_ = max(((sun_pos(ctx, day_, 9 + q / 12.0), 9 + q / 12.0) for q in range(0, 73)), key=lambda t_: t_[0][0])
        (alt_m, az_m, am_m), hnoon = best_
        ci_m = G.v_az(am_m)[0] * n[0] + G.v_az(am_m)[1] * n[1]
        alt_s.append(alt_m)
        if alt_m > 3 and ci_m > 0.05:
            pr_ = math.degrees(math.atan(math.tan(math.radians(alt_m)) / ci_m))
            sh_ = min(1.0, oh * math.tan(math.radians(pr_)) / max(head - sill, 1.0)) * 100
            prof_s.append(pr_)
            shade_s.append(sh_)
            mrows.append([day_.strftime("%b"), f"{int(hnoon)}:{int((hnoon % 1) * 60):02d}", f"{alt_m:.0f}", f"{az_m:.0f} {G.compass_name(az_m)}", f"{pr_:.0f}", f"{sh_:.0f}%", f"{(1 - sh_ / 100) * (head - sill) / 1000 * (w['width_mm'] / 1000):.2f} m2"])
        else:
            prof_s.append(None)
            shade_s.append(None)
            mrows.append([day_.strftime("%b"), f"{int(hnoon)}:{int((hnoon % 1) * 60):02d}", f"{alt_m:.0f}", f"{az_m:.0f} {G.compass_name(az_m)}", "-", "sun behind the wall", "0.00 m2"])
    cw_ = (rb[2] - rb[0]) * 0.52
    W.table(cv, ctx, rb[0], rb[1], ["Month", "Noon", "Sun alt", "Azimuth", "Profile", "Glass shaded", "Sunlit glass"], mrows, size=2.0,
            row_h=min(6.0, (rb[3] - rb[1]) / k / (len(mrows) + 1.3) / st.tsm), widths=[cw_ / k * f for f in (0.12, 0.11, 0.12, 0.2, 0.12, 0.19, 0.14)])
    rcc = (rb[0] + cw_ + 4 * k, rb[1], rb[2], rb[3])
    pxm, pym, frm = W.chart_frame(cv, ctx, rcc, 0.5, 12.5, 0, 100, list(range(1, 13)), [0, 25, 50, 75, 100], xfmt=lambda v: "JFMAMJJASOND"[int(v) - 1])
    for si_, (vals_, nm_) in enumerate(((shade_s, "glass shaded by the chajja, %"), ([v_ / 90 * 100 if v_ is not None else None for v_ in prof_s], "profile angle, % of 90 deg"), ([a_ / 90 * 100 for a_ in alt_s], "noon sun altitude, % of 90 deg"))):
        col_, dash_ = W.series_style(ctx, si_)
        seg_ = []
        for mo_, v_ in enumerate(vals_, start=1):
            if v_ is None:
                if len(seg_) > 1:
                    cv.pline(seg_, "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 1.4), color=col_, dash=dash_)
                seg_ = []
            else:
                seg_.append((pxm(mo_), pym(v_)))
        if len(seg_) > 1:
            cv.pline(seg_, "C-CHART-DATA", lw=st.lw("C-CHART-DATA", 1.4), color=col_, dash=dash_)
    W.legend_inline(cv, ctx, frm[0] + 2 * k, rcc[1] + 1.5 * k, ["glass shaded %", "profile angle (of 90)", "noon altitude (of 90)"], size=1.7)
    r4 = W.panel(ctx, cv, tx, y0 + (y1 - y0) * 0.78, tw, (y1 - y0) * 0.22, "Shading advice", "")
    adv = ctx.det.get("facades") or []
    mine = min(adv, key=lambda f: G.angdiff(f["azimuth"], w["az_compass"])) if adv else None
    lines = []
    if mine:
        lines.append(f"Facade {G.compass_name(w['az_compass'])}: {mine['annual_kwh_m2']:.0f} kWh/m2 a year ({mine['level']} solar exposure).")
        lines.append(f"Hot month: {mine['shading']}. Present chajja {oh:.0f} mm on a {w['height_mm'] / 1000:.1f} m window = {oh / w['height_mm']:.2f} m per metre.")
        lines.append(f"Glazing: {mine['glazing']}.")
    lines.append(f"Stack height between the sill and head openings is {(head - sill) / 1000:.1f} m: keep the top sash openable so warm air can leave at the head.")
    W.notes(cv, ctx, r4[0], r4[1] + 3 * k, lines, w=r4[2] - r4[0], size=2.2)
    return cv


# ================================================================== 07 AXONOMETRIC
def sheet_axon(ctx):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    cv, a = W.page(ctx, "Axonometric with sun shadows", f"Building and neighbours with the shadows they cast  -  {ctx.meta.get('place') or ''}", "07")
    x0, y0, x1, y1 = a
    dates = [W.date_of(ctx, d) for d in ctx.spec.get("dates")][:3]
    times = [10, 12, 15] if len(dates) >= 3 else [12, 15]
    cases = [(dates[min(i, len(dates) - 1)], times[i % len(times)]) for i in range(min(3, max(len(dates), 2)))]
    if len(dates) >= 3:
        cases = [(dates[1], 15), (dates[2], 12), (dates[0], 10)]
    n = len(cases)
    gap = 3 * k
    cw = (x1 - x0 - gap * (n - 1)) / n
    ay = ctx.spec.get("axon") or {}
    yaw, pitch = math.radians(float(ay.get("yaw", 35))), math.radians(float(ay.get("pitch", 28)))
    H = plan.total_height_mm
    rows_t = []
    imgs = [im for im in (getattr(ctx, "render_images", None) or []) if st.fancy][:2]
    for i, (day, hh) in enumerate(cases):
        top_h = (y1 - y0) * 0.84
        if n == 3:  # one large view and two smaller ones: the building fills its panels
            wl = (x1 - x0) * 0.52
            wr = (x1 - x0) - wl - gap
            rects = [(x0, y0, wl, top_h), (x0 + wl + gap, y0, wr, (top_h - gap) / 2), (x0 + wl + gap, y0 + (top_h + gap) / 2, wr, (top_h - gap) / 2)]
        else:
            rects = [(x0 + j * (cw + gap), y0, cw, top_h) for j in range(n)]
        alt, az, am = sun_pos(ctx, day, hh)
        if not (i > 0 and n == 3 and len(imgs) >= 2):  # else the right column shows the two real 3D views of the model
            r = W.panel(ctx, cv, *rects[i], f"{day.strftime('%d %b')}  {hh:02d}:00", None)
            _axon_view(cv, ctx, r, yaw, pitch, alt, am, az, H, day, hh)
        rows_t.append([f"{day.strftime('%d %b')} {hh:02d}:00", f"{alt:.0f}", f"{az:.0f} {G.compass_name(az)}", f"{H / math.tan(math.radians(alt)) / 1000:.1f} m" if alt > 4 else "-",
                       f"{max([h_ for _, h_, _, _ in ctx.neigh] + [0]) / math.tan(math.radians(alt)) / 1000:.1f} m" if alt > 4 and ctx.neigh else "-"])
    ty = y0 + (y1 - y0) * 0.84 + gap
    tabw = 0.55
    if imgs and n == 3 and len(imgs) >= 2:
        import base64
        top_h = (y1 - y0) * 0.84
        wl = (x1 - x0) * 0.52
        wr = (x1 - x0) - wl - gap
        for j_, im in enumerate(imgs[:2]):
            ri = W.panel(ctx, cv, x0 + wl + gap, y0 + j_ * (top_h + gap) / 2, wr, (top_h - gap) / 2, im.get("caption") or "3D view", "SketchUp model, site sun")
            try:
                with open(im["path"], "rb") as fh_:
                    uri = "data:image/png;base64," + base64.b64encode(fh_.read()).decode("ascii")
                bw, bh = ri[2] - ri[0], ri[3] - ri[1]
                iw_, ih_ = (bw, bw * 0.75) if bw * 0.75 <= bh else (bh / 0.75, bh)
                cv.image(uri, ri[0] + (bw - iw_) / 2, ri[1] + (bh - ih_) / 2, iw_, ih_)
            except OSError:
                cv.text((ri[0], ri[1] + 6 * k), "3D view not readable", 2.2 * k, "A-ANNO-TEXT")
        imgs = []
    if imgs:
        import base64
        import os
        iw = (x1 - x0) * 0.30
        for j_, im in enumerate(imgs):
            path_ = im["path"] if isinstance(im, dict) else im
            cap_ = (im.get("caption") if isinstance(im, dict) else None) or "ARCHITECT AI Render"
            ri = W.panel(ctx, cv, x0 + j_ * (iw + gap), ty, iw, y1 - ty, cap_, "built-in renderer")
            try:
                with open(path_, "rb") as fh_:
                    uri = "data:image/png;base64," + base64.b64encode(fh_.read()).decode("ascii")
                cv.image(uri, ri[0], ri[1], ri[2] - ri[0], ri[3] - ri[1])
            except OSError:
                cv.text((ri[0], ri[1] + 6 * k), "render image not readable", 2.2 * k, "A-ANNO-TEXT")
        tx0 = x0 + len(imgs) * (iw + gap)
        tabw = 1.0
    else:
        tx0 = x0
    full = (x1 - x0) if not imgs else (x1 - tx0)
    r2 = W.panel(ctx, cv, tx0, ty, full * (0.55 if not imgs else 1.0), (y1 - ty) * (1.0 if not imgs else 0.52), "Sun and shadow lengths", "flat ground")
    W.table(cv, ctx, r2[0], r2[1], ["Date, time", "Sun alt", "Azimuth", "Shadow of the building", "Longest neighbour shadow"], rows_t, size=2.0, row_h=5.0,
            widths=[(r2[2] - r2[0]) / k * f for f in (0.2, 0.12, 0.18, 0.24, 0.26)])
    if imgs:
        r3 = W.panel(ctx, cv, tx0, ty + (y1 - ty) * 0.54, full, (y1 - ty) * 0.46, "Notes", "")
    else:
        r3 = W.panel(ctx, cv, x0 + (x1 - x0) * 0.56, ty, (x1 - x0) * 0.44, y1 - ty, "Notes", "")
    W.notes(cv, ctx, r3[0], r3[1] + 3 * k, ["Axonometric: yaw 35 deg, pitch 28 deg, parallel projection; ground shadow of the building and mapped neighbours.",
                                             "Neighbour heights from OpenStreetMap, 3 m a storey when untagged. Windows and doors drawn at their schedule sizes.",
                                             "Shadows on facades and roofs of neighbours are not drawn."], w=r3[2] - r3[0], size=2.0)
    return cv


def _axon_view(cv, ctx, r, yaw, pitch, alt, am, az, H, day, hh):
    plan, st, k = ctx.plan, ctx.st, ctx.k
    cxm, cym = plan.centre

    def proj(x, y, z):
        x, y = x - cxm, y - cym
        u = x * math.cos(yaw) + y * math.sin(yaw)
        d = -x * math.sin(yaw) + y * math.cos(yaw)
        return (u, d * math.sin(pitch) + z * math.cos(pitch))

    # extent of everything drawn (ground tile 2 x plan)
    span = max(plan.bounds[2] - plan.bounds[0], plan.bounds[3] - plan.bounds[1]) * 0.5 + 2600
    tile = box(cxm - span, cym - span, cxm + span, cym + span)
    pts = [proj(x, y, z) for x, y in tile.exterior.coords for z in (0, H + 900)]
    us, vs = [p[0] for p in pts], [p[1] for p in pts]
    sc = min((r[2] - r[0]) / (max(us) - min(us)), (r[3] - r[1] - 22 * k) / (max(vs) - min(vs)))
    ox, oy = (r[0] + r[2]) / 2 - (max(us) + min(us)) / 2 * sc, (r[1] + r[3] - 14 * k) / 2 + (max(vs) + min(vs)) / 2 * sc + 3 * k

    def P(x, y, z=0.0):
        u, v = proj(x, y, z)
        return (ox + u * sc, oy - v * sc)

    def ring(g, z=0.0):
        return [P(x, y, z) for x, y in list(g.exterior.coords)]

    # ground
    if st.fancy:
        cv.pline(ring(tile), "C-AXON", closed=True, fill=st.c("ground"), color=st.c("rule"), lw=0.3)
    else:
        cv.pline(ring(tile), "C-AXON", closed=True, lw=st.lw("C-AXON", 0.7))
    # shadows on the ground
    foot = plan.envelope
    bodies = [(foot, H)] + [(p_, h_) for p_, h_, _, _ in ctx.neigh if p_.intersects(tile.buffer(1000))]
    sh = [G.shadow_of(p_, h_, alt, am) for p_, h_ in bodies]
    sh = [s_ for s_ in sh if s_ is not None]
    if sh:
        shp = unary_union(sh).intersection(tile)
        for pg in K._polys(shp):
            def draw(pg=pg):
                pts_ = ring(pg)
                if st.fancy:
                    cv.pline(pts_, "C-SHADOW", closed=True, fill=st.c("shadow"), fop=0.34, color=st.c("shadow"), lw=0.05)
                else:
                    flat = Polygon(pts_)
                    for ln in K.hatch_lines(flat, 45, 1.2 * k):
                        cv.line(ln.coords[0], ln.coords[-1], "C-SHADOW", lw=0.09)
                    cv.pline(pts_, "C-SHADOW-OUT", closed=True, lw=st.lw("C-SHADOW-OUT"), dash="1.5 1")
            cv.group("axon-shadow", draw, filter_id="soft")
    # solids, far to near
    def depth_key(poly):
        c = poly.centroid
        return -((c.x - cxm) * -math.sin(yaw) + (c.y - cym) * math.cos(yaw))

    sx, sy = G.v_az(am)

    def draw_box(poly, h, wall_col, roof_col, windows=False, label=None):
        coords = list(poly.exterior.coords)
        if not poly.exterior.is_ccw:
            coords = coords[::-1]
        faces = []
        for a_, b_ in zip(coords, coords[1:]):
            ln = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
            if ln < 1:
                continue
            nx, ny = (b_[1] - a_[1]) / ln, -(b_[0] - a_[0]) / ln  # outward for ccw
            dview = -nx * math.sin(yaw) + ny * math.cos(yaw)
            if dview >= -1e-6:
                continue  # facing away from the camera
            mid = ((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2)
            faces.append((dview, a_, b_, nx, ny))
        faces.sort(key=lambda f: -((f[1][0] + f[2][0]) / 2 - cxm) * -math.sin(yaw) - ((f[1][1] + f[2][1]) / 2 - cym) * math.cos(yaw))
        for dv, a_, b_, nx, ny in faces:
            quad = [P(a_[0], a_[1], 0), P(b_[0], b_[1], 0), P(b_[0], b_[1], h), P(a_[0], a_[1], h)]
            lit = nx * sx + ny * sy
            if st.fancy:
                shade = 0.0 if alt <= 0 else max(0.0, lit)
                base = wall_col
                col = _shade(base, 0.70 + 0.30 * shade)
                cv.pline(quad, "C-AXON", closed=True, fill=col, color=st.c("wall"), lw=0.18)
            else:
                cv.pline(quad, "C-AXON", closed=True, lw=st.lw("C-AXON", 1.0), fill=st.c("paper"))
                if lit <= 0.05 or alt <= 0:
                    for ln in K.hatch_lines(Polygon(quad), 80, 1.0 * k):
                        cv.line(ln.coords[0], ln.coords[-1], "C-AXON-HATCH", lw=0.09)
            if windows:
                for o in plan.openings:
                    if not o["exterior"]:
                        continue
                    if abs(o["normal"][0] * nx + o["normal"][1] * ny) < 0.95:
                        continue
                    seg = LineString([a_, b_])
                    if seg.distance(Point(o["centre"])) > 250:
                        continue
                    z0 = o["sill_mm"] if o["kind"] == "window" else 0.0
                    z1 = z0 + o["height_mm"]
                    w2 = o["width_mm"] / 2
                    t = o["tangent"]
                    c = o["centre"]
                    q = [P(c[0] - t[0] * w2, c[1] - t[1] * w2, z0), P(c[0] + t[0] * w2, c[1] + t[1] * w2, z0), P(c[0] + t[0] * w2, c[1] + t[1] * w2, z1), P(c[0] - t[0] * w2, c[1] - t[1] * w2, z1)]
                    z_fl = plan.z0
                    if st.fancy:
                        cv.pline(q, "C-AXON", closed=True, fill="url(#glassg)" if o["kind"] == "window" else "#8a6a43", color="#2f3338", lw=0.15)
                    else:
                        cv.pline(q, "C-AXON", closed=True, lw=st.lw("C-AXON", 0.7))
                        if o["kind"] == "window":
                            cv.line(q[0], q[2], "C-AXON", lw=0.1)
                            cv.line(q[1], q[3], "C-AXON", lw=0.1)
        roof = ring(poly, h)
        if st.fancy:
            cv.pline(roof, "C-AXON", closed=True, fill=roof_col, color=st.c("wall"), lw=0.2)
        else:
            cv.pline(roof, "C-AXON", closed=True, lw=st.lw("C-AXON", 1.0), fill=st.c("paper"))

    mesh = (ctx.scene or {}).get("mesh") or {}
    mesh_ok = bool(mesh.get("polys"))
    drawn_mesh = []

    def draw_mesh():
        """The real model's faces (exported from SketchUp), far to near, lit by the sun of this view; only the visible edges are stroked."""
        if drawn_mesh:  # one house per view
            return
        drawn_mesh.append(1)
        pal = mesh["pal"]
        ux_, uy_ = math.cos(yaw), math.sin(yaw)
        vx_, vy_, vz_ = -math.sin(yaw) * math.sin(pitch), math.cos(yaw) * math.sin(pitch), math.cos(pitch)
        wv = (uy_ * vz_, -ux_ * vz_, ux_ * vy_ - uy_ * vx_)  # screen right x screen up: points at the viewer when z > 0
        if wv[2] < 0:
            wv = (-wv[0], -wv[1], -wv[2])
        tsun = math.tan(math.radians(max(alt, 1.0)))
        sv = (sx, sy, tsun)
        sl = math.sqrt(sv[0] ** 2 + sv[1] ** 2 + sv[2] ** 2)
        sv = (sv[0] / sl, sv[1] / sl, sv[2] / sl)
        order = []
        for q in mesh["polys"]:
            n_ = (len(q) - 2) // 3
            if n_ < 3:
                continue
            pts3 = [(q[2 + 3 * i], q[3 + 3 * i], q[4 + 3 * i]) for i in range(n_)]
            cx_ = sum(t[0] for t in pts3) / n_ - cxm
            cy_ = sum(t[1] for t in pts3) / n_ - cym
            cz_ = sum(t[2] for t in pts3) / n_
            depth = (-cx_ * math.sin(yaw) + cy_ * math.cos(yaw)) * math.cos(pitch) - cz_ * math.sin(pitch)  # larger = farther from the camera
            order.append((depth, q, pts3))
        order.sort(key=lambda t: -t[0])
        for depth, q, pts3 in order:
            a_, b_, c_ = pts3[0], pts3[1], pts3[2]
            ux1, uy1, uz1, ux2, uy2, uz2 = b_[0] - a_[0], b_[1] - a_[1], b_[2] - a_[2], c_[0] - a_[0], c_[1] - a_[1], c_[2] - a_[2]
            nx_, ny_, nz_ = uy1 * uz2 - uz1 * uy2, uz1 * ux2 - ux1 * uz2, ux1 * uy2 - uy1 * ux2
            nl = math.sqrt(nx_ * nx_ + ny_ * ny_ + nz_ * nz_)
            if nl < 1e-9:
                continue
            nx_, ny_, nz_ = nx_ / nl, ny_ / nl, nz_ / nl
            if nx_ * wv[0] + ny_ * wv[1] + nz_ * wv[2] < 0:
                nx_, ny_, nz_ = -nx_, -ny_, -nz_
            if abs(nx_ * wv[0] + ny_ * wv[1] + nz_ * wv[2]) < 0.04:
                continue  # edge on to the camera
            lit = max(0.0, nx_ * sv[0] + ny_ * sv[1] + nz_ * sv[2]) if alt > 0 else 0.0
            sp = [P(t[0], t[1], t[2]) for t in pts3]
            r_, g_, b2_, lay_ = pal[q[0]]
            if st.fancy:
                col = _shade("#%02x%02x%02x" % (r_, g_, b2_), 0.80 + 0.20 * lit)
                if lay_ == "Windows" and r_ > 150 and b2_ > r_:
                    col = _shade("#9fd0ea", 0.85 + 0.15 * lit)
            else:
                col = "#ffffff" if lit > 0.05 else "#dcdcdc"
            ecol = "#3a3d42" if st.fancy else st.c("ink")
            elw = 0.08 if st.fancy else st.lw("C-AXON", 0.18)
            if q[1] == (1 << len(sp)) - 1:  # every edge visible: one outlined shape
                cv.pline(sp, "C-AXON", closed=True, fill=col, color=ecol, lw=elw)
                continue
            cv.pline(sp, "C-AXON", closed=True, fill=col, color=col, lw=0.04)
            for j in range(len(sp)):
                if q[1] >> j & 1:
                    cv.line(sp[j], sp[(j + 1) % len(sp)], "C-AXON", lw=elw, color=ecol)

    items = [(p_, h_, name) for p_, h_, name, _ in ctx.neigh if p_.intersects(tile) and not p_.intersects(foot.buffer(1600))]
    allb = [("n", p_, h_) for p_, h_, _ in items] + [("h", foot, H)]
    allb.sort(key=lambda t: depth_key(t[1]))
    for kind, p_, h_ in allb:
        pc = p_.intersection(tile)
        for pg in K._polys(pc):
            if kind == "h":
                if mesh_ok:
                    draw_mesh()
                else:
                    draw_box(pg, h_, "#efe6d2", "#faf7ef", windows=True)
            else:
                draw_box(pg, h_, "#cfc8b8", "#e6e1d4")
    # sun and legend
    sxp, syp = r[2] - 12 * k, r[1] + 14 * k
    vx, vy = proj(sx * 10, sy * 10, math.tan(math.radians(max(alt, 1))) * 10)
    ln = math.hypot(vx, vy) or 1
    W.sun_icon(cv, sxp, syp, 3.4 * k, st.c("sun") if st.fancy else st.c("ink"), glow=True)
    cv.arrow((sxp - vx / ln * 6 * k, syp + vy / ln * 6 * k), (sxp - vx / ln * 14 * k, syp + vy / ln * 14 * k), "C-SUN", lw=st.lw("C-SUN", 1.0), color=st.c("sun") if st.fancy else st.c("ink"), head=2.4 * k)
    cv.text((r[0] + 1 * k, r[3] - 5 * k), f"sun altitude {alt:.0f} deg, azimuth {az:.0f} {G.compass_name(az)}   ground shadow of building and mapped neighbours", 1.8 * k, "A-ANNO-TEXT", color=st.c("ink2"))
    cv.text((r[0] + 1 * k, r[3] - 1.2 * k), f"building {H / 1000:.1f} m high; neighbours: OSM heights, 3 m a storey when untagged", 1.6 * k, "A-ANNO-TEXT", color=st.c("ink2"))
    # north marker on the ground
    nv = P(cxm + G.v_az(plan.north)[0] * (span * 0.93), cym + G.v_az(plan.north)[1] * (span * 0.93))
    cv.text((nv[0], nv[1]), "N", 3.4 * k, "A-ANNO-NPLT", anchor="middle", bold=True)
    cv.arrow(P(cxm + G.v_az(plan.north)[0] * span * 0.80, cym + G.v_az(plan.north)[1] * span * 0.80), (nv[0], nv[1] + 1.4 * k), "A-ANNO-NPLT", lw=st.lw("A-ANNO-NPLT", 0.9), head=2.4 * k)


def _shade(hexcol, f):
    c = [int(hexcol[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v * f))) for v in c)


SHEETS = {
    "climate": ("01", sheet_climate), "sunpath": ("02", sheet_sunpath), "shadows": ("03", sheet_shadows), "ventilation": ("04", sheet_ventilation),
    "daylight": ("05", sheet_daylight), "section": ("06", sheet_section), "axon": ("07", sheet_axon),
}
# the five later sheets (climate_sheet_more.py) are merged in climate_sheets.py: climate_sheet_more imports this module, so this one must not import it back
