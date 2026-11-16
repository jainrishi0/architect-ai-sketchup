"""More detailed site and climate data for the climate sheets, built on the stored site lookup (site.py): sunrise / sunset per month,
typical hourly temperature and humidity (Open-Meteo archive, cached; modelled from the monthly highs and lows when offline), wind by
season (16-sector roses), solar radiation on every orientation, adaptive comfort, monsoon months and design advice per facade.
Free no-key services only; nothing is fetched when `fetch` is false."""

import datetime as dt
import math

try:
    from . import climate_geom as G
    from . import site
except ImportError:
    import climate_geom as G
    from architect_engine import site

SEASONS = {"Dec-Feb": (12, 1, 2), "Mar-May": (3, 4, 5), "Jun-Sep": (6, 7, 8, 9), "Oct-Nov": (10, 11)}
SEASON_LABEL = {"Dec-Feb": "Winter", "Mar-May": "Summer (pre-monsoon)", "Jun-Sep": "Monsoon", "Oct-Nov": "Post-monsoon"}
SEASON_SOUTH = {"Dec-Feb": "Summer", "Mar-May": "Autumn", "Jun-Sep": "Winter", "Oct-Nov": "Spring"}
ORIENT8 = [("N", 0), ("NE", 45), ("E", 90), ("SE", 135), ("S", 180), ("SW", 225), ("W", 270), ("NW", 315)]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DAYS = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
AIR_SPEED_BONUS = {0.6: 1.2, 0.9: 1.8, 1.2: 2.2}  # ASHRAE 55 elevated air speed: degrees C added to the upper comfort limit


def _num(v, d=None):
    return d if v is None else v


# ------------------------------------------------------------------ hourly typical day (Open-Meteo archive hourly, cached)
def fetch_hourly(lat, lon, years=3):
    """Mean temperature and humidity of every month x clock hour over `years` full years, from the Open-Meteo archive (hourly, local time).
    Raises site.SiteError when the service is not reachable."""
    y1 = dt.date.today().year - 1
    y0 = y1 - years + 1
    d = site._fetch(site._om("archive-api.open-meteo.com", "archive", latitude=lat, longitude=lon, start_date=f"{y0}-01-01", end_date=f"{y1}-12-31",
                             hourly="temperature_2m,relative_humidity_2m", timezone="auto", wind_speed_unit="ms"), ttl=site.TTL["archive"], timeout=120)["hourly"]
    acc_t = [[[] for _ in range(24)] for _ in range(12)]
    acc_h = [[[] for _ in range(24)] for _ in range(12)]
    for tm, t, h in zip(d["time"], d["temperature_2m"], d["relative_humidity_2m"]):
        m, hr = int(tm[5:7]) - 1, int(tm[11:13])
        if t is not None:
            acc_t[m][hr].append(t)
        if h is not None:
            acc_h[m][hr].append(h)
    mean = lambda v: round(sum(v) / len(v), 1) if v else None  # noqa: E731
    return {"temp_c": [[mean(c) for c in row] for row in acc_t], "rh_pct": [[mean(c) for c in row] for row in acc_h],
            "source": f"Open-Meteo archive (ERA5) hourly, {y0}-{y1}", "years": [y0, y1]}


def model_hourly(rows):
    """Typical hourly temperature from the monthly mean highs and lows: a skewed daily wave (minimum near 05:30, maximum near 15:00)."""
    temp, rh = [], []
    for r in rows:
        lo, hi = r.get("tmin_mean_c"), r.get("tmax_mean_c")
        mean_rh = r.get("rh_pct") or 60
        if lo is None or hi is None:
            temp.append([None] * 24)
            rh.append([None] * 24)
            continue
        t, h = [], []
        for hr in range(24):
            ph = (hr - 15.0) / 24.0
            w = 0.5 * (1 + math.cos(2 * math.pi * ph))  # 1 at 15:00, 0 at 03:00
            t.append(round(lo + (hi - lo) * (w ** 1.1), 1))
            h.append(round(max(15.0, min(100.0, mean_rh + (0.5 - w) * 0.45 * mean_rh)), 0))
        temp.append(t)
        rh.append(h)
    return {"temp_c": temp, "rh_pct": rh, "source": "modelled from the monthly mean highs and lows (no hourly data fetched)", "years": None}


# ------------------------------------------------------------------ wind by season
def season_roses(times, speeds, dirs):
    """16-sector rose (percent of the season's hours) and mean speed per season, from hourly wind."""
    cnt = {s: [0] * 16 for s in SEASONS}
    tot = {s: 0 for s in SEASONS}
    calm = {s: 0 for s in SEASONS}
    ssum = {s: 0.0 for s in SEASONS}
    sbin = {s: [[0] * 5 for _ in range(16)] for s in SEASONS}
    for tm, v, a in zip(times, speeds, dirs):
        if v is None or a is None:
            continue
        m = int(tm[5:7])
        for s, ms in SEASONS.items():
            if m in ms:
                tot[s] += 1
                ssum[s] += v
                if v < 0.5:
                    calm[s] += 1
                    break
                i = int(((a % 360) + 11.25) // 22.5) % 16
                cnt[s][i] += 1
                for b, (lo, hi, _) in enumerate(site.WIND_BINS):
                    if lo <= v < hi:
                        sbin[s][i][b] += 1
                        break
                break
    out = {}
    for s in SEASONS:
        if not tot[s]:
            out[s] = None
            continue
        sec = [{"name": site.SECTORS[i], "deg": i * 22.5, "pct": round(100 * cnt[s][i] / tot[s], 2),
                "bins_pct": [round(100 * c / tot[s], 2) for c in sbin[s][i]]} for i in range(16)]
        b = max(range(16), key=lambda i: cnt[s][i])
        out[s] = {"sectors": sec, "calm_pct": round(100 * calm[s] / tot[s], 1), "mean_ms": round(ssum[s] / tot[s], 2),
                  "prevailing": {"name": site.SECTORS[b], "deg": b * 22.5, "pct": sec[b]["pct"]}, "source": "hourly archive"}
    return out


def model_roses(wind):
    """When the hourly record cannot be fetched: a rose per season shaped as a lobe round the stored prevailing direction of that season."""
    out = {}
    pv = (wind or {}).get("prevailing_by_season") or {}
    mean = (wind or {}).get("mean_speed_ms_10m") or 2.0
    for s in SEASONS:
        p = pv.get(s) or (wind or {}).get("prevailing")
        if not p:
            out[s] = None
            continue
        spread = 38.0
        raw = [math.exp(-0.5 * (G.angdiff(i * 22.5, p["deg"]) / spread) ** 2) + 0.04 for i in range(16)]
        tot = sum(raw)
        share = 100.0 - ((wind or {}).get("calm_pct") or 8.0)
        sec = [{"name": site.SECTORS[i], "deg": i * 22.5, "pct": round(share * raw[i] / tot, 2), "bins_pct": []} for i in range(16)]
        b = max(range(16), key=lambda i: raw[i])
        out[s] = {"sectors": sec, "calm_pct": (wind or {}).get("calm_pct") or 8.0, "mean_ms": round(mean, 2),
                  "prevailing": {"name": site.SECTORS[b], "deg": p["deg"], "pct": p.get("pct_of_season") or sec[b]["pct"]},
                  "source": "modelled lobe round the stored prevailing direction"}
    return out


# ------------------------------------------------------------------ comfort, radiation, advice
def heat_index(t, rh):
    """Felt temperature (C) of warm humid air: NWS heat index (Rothfusz, with the Steadman form below 26.7 C). Below 20 C: the air temperature."""
    if t is None or rh is None or t < 20:
        return t
    f = t * 9 / 5 + 32
    hi = 0.5 * (f + 61.0 + (f - 68.0) * 1.2 + rh * 0.094)
    if (hi + f) / 2 >= 80:
        hi = (-42.379 + 2.04901523 * f + 10.14333127 * rh - 0.22475541 * f * rh - 6.83783e-3 * f * f - 5.481717e-2 * rh * rh
              + 1.22874e-3 * f * f * rh + 8.5282e-4 * f * rh * rh - 1.99e-6 * f * f * rh * rh)
    return (hi - 32) * 5 / 9


def comfort(rows, hourly, speed=0.9):
    """Adaptive comfort (ASHRAE 55: T_comf = 0.31 T_mean + 17.8, 80 % band +-3.5) per month, with and without 0.9 m/s of air movement.
    Humidity counts: the upper limit is tested with the felt temperature (heat index from the hourly humidity), so a humid 29 C monsoon
    afternoon is not called comfortable. hot / cold: 24 flags per month for the hours above / below the band."""
    out = []
    bonus = AIR_SPEED_BONUS.get(speed, 1.8)
    for m, r in enumerate(rows):
        tm = r.get("tmean_c")
        if tm is None:
            out.append(None)
            continue
        tc = 0.31 * tm + 17.8
        lo, hi = tc - 3.5, tc + 3.5
        row = hourly["temp_c"][m]
        rhs = (hourly.get("rh_pct") or [[None] * 24] * 12)[m]
        felt = [heat_index(t, h) if t is not None else None for t, h in zip(row, rhs)]
        ok = [(t, f) for t, f in zip(row, felt) if t is not None]
        n = len(ok)
        in_band = sum(1 for t, f in ok if t >= lo and f <= hi) / n * 100 if n else None
        in_band_air = sum(1 for t, f in ok if t >= lo and f <= hi + bonus) / n * 100 if n else None
        out.append({"month": m + 1, "t_comf": round(tc, 1), "lo": round(lo, 1), "hi": round(hi, 1), "hi_with_air": round(hi + bonus, 1),
                    "pct_hours_comfort": None if in_band is None else round(in_band), "pct_hours_comfort_with_air": None if in_band_air is None else round(in_band_air),
                    "felt_c": [None if f is None else round(f, 1) for f in felt], "hot": [f is not None and f > hi for f in felt],
                    "cold": [t is not None and t < lo for t in row], "method": "adaptive band, upper limit on the heat index (humidity)",
                    "valid": 10 <= tm <= 33.5})
    return out


def radiation(lat, lon, off, rows, year):
    """Daily radiation (kWh/m2/day) on eight vertical orientations and the roof for every month (mid-month day), and the annual sums."""
    az = [a for _, a in ORIENT8]
    months = []
    for m in range(12):
        h = rows[m].get("radiation_kwh_m2_day") if rows and rows[m] else None
        h = 5.0 if h is None else h
        day = dt.date(year, m + 1, 15)
        res, kt = G.daily_on_surfaces(lat, lon, off, day, h, az)
        months.append({"month": m + 1, "horizontal": round(h, 2), "kt": round(kt, 2), "roof": round(res["roof"], 2),
                       **{name: round(res[a], 2) for name, a in ORIENT8}})
    ann = {k: round(sum(months[i][k] * DAYS[i] for i in range(12)), 0) for k in ["roof"] + [n for n, _ in ORIENT8]}
    return {"months": months, "annual_kwh_m2": ann, "method": "hourly Erbs split of the measured daily horizontal total, isotropic sky, ground albedo 0.2"}


def monsoon(rows):
    if not rows or any(r.get("precip_mm") is None for r in rows):
        return {"months": [], "text": "no rainfall record"}
    ann = sum(r["precip_mm"] for r in rows)
    ms = [r["month"] for r in rows if r["precip_mm"] >= 100 or (ann and r["precip_mm"] / ann >= 0.12)]
    share = round(100 * sum(rows[m - 1]["precip_mm"] for m in ms) / ann) if ann and ms else 0
    if not ms:
        return {"months": [], "text": "no distinct wet season", "share_pct": 0}
    names = [MONTHS[m - 1] for m in ms]
    return {"months": ms, "text": f"Wet season {names[0]}-{names[-1]}: {share}% of the year's rain ({ann:.0f} mm)", "share_pct": share}


def facade_advice(lat, lon, off, year, north_is_up, rows, rad, wind_seasons, obs, mode, facing=None, hot_month=5):
    """One row per vertical facade (N, E, S, W and the main facade): radiation, sun hours, shading depth, glazing, insulation, ventilation role."""
    hot_day = dt.date(year, hot_month, 21)
    mono = wind_seasons.get("Jun-Sep") or wind_seasons.get("Mar-May") or next((v for v in wind_seasons.values() if v), None)
    facs = [("N", 0.0), ("E", 90.0), ("S", 180.0), ("W", 270.0)]
    if facing is not None:
        facs.append(("main", float(facing)))
    ann = rad["annual_kwh_m2"]
    vals = [ann[n] for n, _ in ORIENT8]
    mean = sum(vals) / len(vals)
    out = []
    for name, az in facs:
        key = {"N": "N", "E": "E", "S": "S", "W": "W"}.get(name) or G.compass_name(az)
        key = key if key in ann else min(ORIENT8, key=lambda o: G.angdiff(o[1], az))[0]
        a = ann[key]
        hours = {lbl: G.facade_sun_hours(lat, lon, off, dt.date(year, mo, 21), az, 0, obs) for lbl, mo in (("21 Mar", 3), ("21 Jun", 6), ("21 Dec", 12))}
        depth = {"21 Mar": G.required_overhang(lat, lon, off, dt.date(year, 3, 21), az, obs=obs), "21 Jun": G.required_overhang(lat, lon, off, dt.date(year, 6, 21), az, obs=obs),
                 "hot month": G.required_overhang(lat, lon, off, hot_day, az, obs=obs)}
        level = "high" if a >= mean * 1.12 else "low" if a <= mean * 0.88 else "medium"
        d = depth["hot month"]
        shade = ("no fixed shading needed" if a < 0.2 * mean or d == 0 else
                 f"overhang about {d:.2f} m per metre of window height" if d <= 0.8 else "vertical fins or louvres (a flat overhang would have to be deeper than 0.8 m per metre)")
        if mode == "cooling":
            wwr = "10-15 %" if level == "high" else "15-25 %" if level == "medium" else "25-35 %"
            glz = "SHGC 0.25 or lower, VT 0.4 or higher" if level != "low" else "SHGC 0.35 or lower"
            ins = ("wall U 0.6 W/m2K or lower (insulated cavity or AAC), light external colour" if level == "high" else "wall U about 1.0 W/m2K")
        elif mode == "heating":
            wwr = "25-35 %" if level == "high" else "10-20 %"
            glz = "double glazing, U 1.8 or lower, SHGC 0.5 or higher" if level == "high" else "double glazing, U 1.8 or lower"
            ins = "wall U 0.45 W/m2K or lower"
        else:
            wwr = "15-25 %" if level == "high" else "20-30 %"
            glz = "SHGC about 0.3, U 2.2 or lower"
            ins = "wall U about 0.8 W/m2K"
        role = "-"
        if mono:
            d_in = G.angdiff(az, mono["prevailing"]["deg"])
            role = "inlet in the main wind season" if d_in <= 50 else "outlet (leeward) in the main wind season" if d_in >= 130 else "side-on to the main wind: use wing walls"
        out.append({"facade": name, "azimuth": az, "annual_kwh_m2": a, "level": level, "sun_hours": hours, "overhang_m_per_m": depth, "shading": shade,
                    "wwr": wwr, "glazing": glz, "insulation": ins, "ventilation": role})
    return out


def roof_advice(mode, rad, rows):
    r = rad["annual_kwh_m2"]["roof"]
    if mode == "cooling":
        return {"roof_kwh_m2": r, "text": "Roof gets the most sun: U 0.4 W/m2K or lower insulation, high-reflectance (cool) finish, terrace shading or a ventilated double roof."}
    if mode == "heating":
        return {"roof_kwh_m2": r, "text": "Roof insulation U 0.25 W/m2K or lower; keep the roof free of shade for solar water heating."}
    return {"roof_kwh_m2": r, "text": "Roof insulation U 0.4 W/m2K or lower with a reflective finish."}


# ------------------------------------------------------------------ the whole detailed climate
def detail(site_data, lat, lon, off, year=None, fetch=True, facing=None, obs=None, wind_hourly=None):
    """The detailed climate of a stored site lookup. Returns the dict the climate sheet and the other sheets draw from."""
    year = year or dt.date.today().year
    sd = site_data or {}
    clim = sd.get("climate") or {}
    rows = clim.get("monthly")
    notes = []
    if not rows:
        rows = None
        notes.append("No stored 10-year climate: charts that need it are drawn from the offline model or left out.")
    wind = sd.get("wind_rose")
    hourly = None
    roses = None
    if fetch and rows:
        try:
            hourly = fetch_hourly(lat, lon)
        except Exception as e:  # noqa: BLE001 - any network failure falls back to the model
            notes.append(f"Hourly climate not fetched ({str(e)[:90]}): typical day modelled from the monthly highs and lows.")
        try:
            y1 = dt.date.today().year - 1
            roses = season_roses(*(wind_hourly or site.fetch_archive_wind(lat, lon, y1 - 9, y1)))
        except Exception as e:  # noqa: BLE001
            notes.append(f"Hourly wind not fetched ({str(e)[:90]}): season roses modelled from the stored prevailing directions.")
    if rows and hourly is None:
        hourly = model_hourly(rows)
    if roses is None or not any(roses.values()):
        roses = model_roses(wind)
    # sun times on the 21st of every month
    sun = []
    for m in range(1, 13):
        t = site.sun_times(lat, lon, dt.date(year, m, 21), off)
        alt = None
        if t["solar_noon"]:
            noon_h = int(t["solar_noon"][:2]) + int(t["solar_noon"][3:5]) / 60
            alt, _ = site.solar_position(lat, lon, site._local_to_utc(dt.date(year, m, 21), noon_h, off))
        sun.append({"month": m, "sunrise": t["sunrise"], "sunset": t["sunset"], "solar_noon": t["solar_noon"], "day_length_h": t["day_length_h"],
                    "noon_alt_deg": None if alt is None else round(alt, 1)})
    out = {"lat": lat, "lon": lon, "utc_offset_h": off, "year": year, "monthly": rows, "sun": sun, "hourly": hourly, "wind_seasons": roses,
           "season_labels": SEASON_LABEL if lat >= 0 else SEASON_SOUTH, "notes": notes, "monsoon": monsoon(rows) if rows else None}
    if rows and all(r.get("tmean_c") is not None for r in rows):
        out["comfort"] = comfort(rows, hourly)
        ann = clim.get("annual") or {}
        cdd, hdd = ann.get("cdd24") or 0, ann.get("hdd18") or 0
        mode = "cooling" if cdd > 2 * hdd else "heating" if hdd > 2 * cdd else "mixed"
        hot = max(rows, key=lambda r: r["tmax_mean_c"] if r["tmax_mean_c"] is not None else -99)["month"]
        out["mode"], out["hot_month"] = mode, hot
        out["radiation"] = radiation(lat, lon, off, rows, year)
        out["facades"] = facade_advice(lat, lon, off, year, True, rows, out["radiation"], roses, obs or sd.get("obstruction"), mode, facing, hot)
        out["roof"] = roof_advice(mode, out["radiation"], rows)
        out["koppen"], out["zone"], out["annual"] = clim.get("koppen"), clim.get("india_zone"), ann
    else:
        out["mode"], out["hot_month"] = "mixed", 5
        out["radiation"] = radiation(lat, lon, off, [{"radiation_kwh_m2_day": None}] * 12, year)
        out["facades"] = facade_advice(lat, lon, off, year, True, None, out["radiation"], roses, obs or sd.get("obstruction"), "mixed", facing, 5)
        out["roof"] = roof_advice("mixed", out["radiation"], None)
        out["notes"].append("Radiation uses a default clearness index (no measured radiation stored).")
    return out
