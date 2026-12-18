# LEARNINGS - sun path, shadow, climate + facade shading study (VANA R185, Jaipur) - 18 Dec 2026

Sheets VP3-16, 16A, 16B, 16C (new, add-on to the locked VP3-01..15A set). Generator `plan3_sheets\sheets_h.py`.
All four: QC 10, AUDIT [0,0]. JPGs 5960 x 4210 in `VANA_PORTFOLIO\plan3_sheets_R185\`.

## 1) Owner rules

- Owner 18-12: "entry is on the SOUTH side". On R185 the entry D03, foyer and road steps are on the PLAN-LEFT edge
  (x ~ 3,700-4,600; text "UP 3R ROAD -1'-6""). So true SOUTH = plan -x, true NORTH = plan +x (plan right),
  EAST = plan -y (bottom), WEST = plan +y (top).
- This equals the R185 north arrow block `VANA-NORTH-ARROW` (its "N" text sits at +x of the block, rotation 0).
  The old "north arrow" OWNER OPEN item is now closed. Write it on every sheet: "TRUE NORTH (R185 ARROW) / OWNER
  18 DEC 2026: ENTRY D03 FACES SOUTH / R185 NORTH OPEN ITEM - CLOSED". Do not call `K.north()`: it prints
  "CONFIRM ON SITE SURVEY". Insert the block and write your own text (`north_settled()`).
- R185 strip names are plan-relative: 'NORTH STRIP' (top) = true WEST, '5'-0" SOUTH STRIP' (bottom) = true EAST,
  'EAST GARDEN' (right) = true NORTH. Say so on the sheet. Never reuse VP3-03's "PLAN-SOUTH" words.
- Owner: "use the final plan, not the zoning plan". The base is the R185 DXF with all layers (walls, furniture,
  landscape, pond) plus the neem + ashoka tree belt outside the boundary, as VP3-00 shows. No zone fills.
- New sheets only. Do not edit sheetlib.py, combine*.py or other sheets. Register in run.py with one exact
  replace: `"sheets_g5")` -> `"sheets_g5", "sheets_h")`.
- Owner 18-12 (after first look): the sun path and sun penetration sheets must look professional and carry a
  short "HOW TO READ" note. Add an east glass facade shading detail like the south entry one.
- Owner 18-12: "Add 2026 reports" on the climate charts (temperature, rain, humidity).
- Don't invent numbers. Every value is computed or cited; anything not in R185 is written ASSUMED.

## 2) Method

NOAA solar position (spreadsheet equations), IST decimal hour, no dependency:

```python
LAT, LON, TZ = 26.91, 75.80, 5.5
def sunpos(m, dd, hr, YEAR=2026):
    y, mm = (YEAR - 1, m + 12) if m <= 2 else (YEAR, m)
    A = y // 100
    jd = int(365.25*(y+4716)) + int(30.6001*(mm+1)) + dd + 2 - A + A//4 - 1524.5 + (hr - TZ)/24
    T = (jd - 2451545)/36525
    L0 = (280.46646 + T*(36000.76983 + T*0.0003032)) % 360
    M = 357.52911 + T*(35999.05029 - 0.0001537*T)
    e = 0.016708634 - T*(0.000042037 + 0.0000001267*T)
    r = math.radians
    C = (math.sin(r(M))*(1.914602 - T*(0.004817 + 0.000014*T)) + math.sin(r(2*M))*(0.019993 - 0.000101*T)
         + math.sin(r(3*M))*0.000289)
    om = 125.04 - 1934.136*T
    lam = L0 + C - 0.00569 - 0.00478*math.sin(r(om))
    eps = 23 + (26 + (21.448 - T*(46.815 + T*(0.00059 - T*0.001813)))/60)/60 + 0.00256*math.cos(r(om))
    dec = math.degrees(math.asin(math.sin(r(eps))*math.sin(r(lam))))
    yv = math.tan(r(eps/2))**2
    eot = 4*math.degrees(yv*math.sin(2*r(L0)) - 2*e*math.sin(r(M)) + 4*e*yv*math.sin(r(M))*math.cos(2*r(L0))
                         - 0.5*yv*yv*math.sin(4*r(L0)) - 1.25*e*e*math.sin(2*r(M)))
    ha = r(((hr*60 + eot + 4*LON - 60*TZ) % 1440)/4 - 180)
    la, de = r(LAT), r(dec)
    cz = max(-1, min(1, math.sin(la)*math.sin(de) + math.cos(la)*math.cos(de)*math.cos(ha)))
    az = (math.degrees(math.atan2(math.sin(ha), math.cos(ha)*math.sin(la) - math.tan(de)*math.cos(la))) + 180) % 360
    return 90 - math.degrees(math.acos(cz)), az      # altitude, azimuth (true, clockwise from N)
```

- Self-check: `assert abs(sunpos(6,21,12.476)[0] - 86.5) < 0.3` (June noon alt = 90 - lat + 23.44).
- Plan vector towards the sun: `to_sun(A) = (cos A, -sin A)` when N = plan +x. Assert `to_sun(90)` points to -y
  and `to_sun(180)` to -x. A sign error here flips every finding.
- Stereographic sun path: r = R * tan((90 - alt)/2); point = centre + r * to_sun(A). The edge is the horizon and
  the centre is the zenith. Paths for JUN 21, MAR 21 (= SEP 21) and DEC 21, sampled sunrise to sunset (alt
  -0.833 crossing). Hour lines (IST) join each hour from DEC 21 to JUN 21, every 6 days. Dots at 09/12/15/17.
- Shadow of the roofed building on flat ground: L = H / tan(alt); vector v = -to_sun(A) * L.
  Shadow = union(footprint, footprint + v, every edge's swept quadrilateral). Do NOT use a convex hull: the plan
  is L/U-shaped. Then `.buffer(0)` (GEOS TopologyException otherwise), minus the footprint, clipped to the cell.
- Footprint = union of rooms.json room polygons (no GARDEN) .buffer(240, mitre).buffer(-10), simplify(40).
  Gives 7,993 sq ft against Table A gross 7,823 (+2 %, acceptable).
- Sun patch through vertical glass: run a-b, outward normal n; lit only if to_sun . n > 0. Patch = quad
  a, b, b + d, a + d with d = -to_sun * h_glass / tan(alt). Clip to footprint.buffer(-230).
- Roof oval patch: oval (semi-axes 3450 x 2650 at TREE_XY 29562,-12180) projected down from the roof top
  AND from the soffit; the lit floor is the intersection of the two.
- Overhang depth: VSA = atan(tan alt / cos(A - face_az)); D = h / tan(VSA). Size it for the worst VSA over the
  dates and hours to shade.
- Horizontal louvres (spacing s, depth d): shaded share = min(1, d * tan(VSA) / s).
- Vertical fins at a bearing (west face): shaded share = |d * (ft - fn*ut/un)| / s, in wall-tangent / normal
  components (`fin_shade()`).
- Facade solar: EPW DNI * max(0, cos(alt) cos(A - n)) + DHI/2 + 0.2 * GHI/2 per face; roof DNI sin(alt) + DHI.
  EPW hours are hour-ending, so take the sun position at h - 0.5. Report per season, year, and hours with DB >= 35 C.

## 3) Jaipur values used (sources on sheet VP3-16B)

- Site 26.91 N, 75.80 E, IST +5:30. EPW station 423480 at 26.82 N 75.82 E, 385 m.
- IMD normals 1991-2020, Jaipur (Sanganer) stn 42348. Values read from the Wikipedia 'Jaipur' weather box that
  cites IMD Pune CDSP. Get the raw wikitext with `curl ...index.php?title=Jaipur&action=raw`; the HTML WebFetch
  returned nothing.
  - Max C: 22.5 26.1 32.0 37.6 41.1 39.7 34.8 32.7 34.2 34.1 29.6 25.1
  - Min C: 8.4 12.0 17.4 22.8 27.1 27.9 26.2 24.9 24.0 20.1 14.4 9.9
  - Rain mm: 5.9 10.2 4.4 7.1 12.2 61.9 190.5 203.4 79.6 19.4 1.9 3.8 (year 600.3)
  - Rain days: 0.6 0.9 0.7 0.9 1.3 4.2 9.8 9.4 4.8 1.2 0.2 0.3 (34.3)
- RH and wind: climate.onebuilding.org `IND_RJ_Jaipur.Intl.AP.423480_TMYx.2009-2023.zip`, saved in
  `plan3_sheets\_climate_src\`.
  - RH 24 h mean: 58 50 41 29 29 44 73 77 69 51 48 57 %
  - Wind by season (% of hours):
    - Summer: W 21, NW 20, E 18; calm 14 %, 3.0 m/s
    - Monsoon: W 34, NW 19, E 18; calm 6 %, 3.3 m/s
    - Post-monsoon: E 15, W 14; calm 28 %
    - Winter: E 23, N 12, NW 12; calm 27 %, 2.2 m/s
- Design (ASHRAE 2021 via .stat): cooling 0.4 % 42.4 DB / 20.8 MCWB (May); evaporation 28.3 WB / 31.4 MCDB;
  heating 99.6 % 7.4 C; daily range 11.8 K; wind 4.2 m/s from 290; ASHRAE zone 1B, Koppen BSh.
- 2026: ERA5 reanalysis via the Open-Meteo archive
  (`archive-api.open-meteo.com/v1/archive?latitude=26.91&longitude=75.80&start_date=2026-01-01&end_date=2026-12-17&daily=...`),
  1 Jan - 17 Dec. Rain 472 mm (79 % of normal), hottest May (mean max 39.4). Model values: checked against
  Meteostat stn 42348 for Jan-Feb (max about 1 C low, rain within 5 %). Label it as model data, not a station reading.

## 4) Code map (sheets_h.py)

- Sun and site: `sunpos`, `to_sun`, `rise_set_noon`, `footprint`, `shadow`, `final_block`, `put_block`, `tgeom`.
- `final_block` patches `K._inside` so the L-PLNT tree belt outside PLAN_BOX comes in.
- Drawing helpers: `ring` (circle as a 2-bulge polyline, not a loose circle), `dot` / `arrow` / fin = blocks
  VP3-SUN-DOT / VP3-ARROWHEAD / VP3-FIN, `north_settled`, `own_scalebar` (K.scalebar does only 30 ft at >= 1:75),
  `titles`, `finish` (drops zero-length lines).
- Climate data: `epw`, `epw_rh`, `wind_roses`, `face_irradiance`, `y2026`, constants IMD_*.
- Shading: `vsa`, `south_overhang`, `east_louvres`, `fin_shade`, `west_fins`.
- Sheets:
  - `s16` VP3-16: sun path over the final plan at 1:125 (centre = building centre, R 248 mm), sun tables,
    legend, HOW TO READ.
  - `s16a` VP3-16A: 3 x 4 shadow plans at 1:400 (dates x 09/12/15/17), one plan block inserted 12 times.
  - `s16b` VP3-16B: temperature (IMD bars + 2026 ticks and rows), rain (normal vs 2026 grouped), RH (EPW vs
    2026), 4 wind roses, design table, sources.
  - `s16c` VP3-16C: sun penetration plan 1:100; side column = how-to-read, solar table, legend,
    recommendations, north. Three equal panels: south overhang section 1:25, east louvre section 1:25,
    west fins plan 1:10.
- Build: from plan3_sheets, `TEMP=kt_16 PYTHONPATH="A:/AUTO CAD/cadkit"
  "A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 16 16A 16B 16C`. Run `mkdir kt_16` first.
- JPG export: fitz page at 180 dpi -> 5960 x 4210, quality 90. Do NOT run combine.py: it rewrites the approved
  set PDF.
- Combined DWG: run combine_dwg.py in-process with NAME / OUT / DWG overridden to
  `..._COMBINED_WITH_SUN_STUDY`, so the approved COMBINED.dwg is kept. It picks up the VP3-16* folders by itself.

## 5) Findings (VANA)

- Sun: Jun 21 noon alt 86.5 (sun south); Mar 63.4; Dec 39.7. Sunrise / sunset IST: Jun 05:33 / 19:23,
  Mar 06:29 / 18:38, Dec 07:11 / 17:38. 12:00 IST is 25-35 min before solar noon.
- Shadow H 29'-0" (8.84 m) = soffit 25'-0" + 6" slab + 3'-0" parapet (ASSUMED). Dec noon shadow 10.8 m falls on
  the true-north "EAST GARDEN"; Dec 17:00 shadow 75.6 m.
- Solar per face, kWh/m2 a year (hours with air >= 35 C in brackets):
  - N 499 (138)
  - E hall curtain 1,069 (187)
  - S entry 1,274 (200)
  - W pod glazing 1,001 (321)
  - Roof 1,951 (567)
- HOTTEST FACE = WEST pod glazing plus the curved NW corner: most sun while the air is hot (Apr-Jun afternoons).
  South gets the most over the year, but that is winter sun and wanted. The roof is 1.5 x the worst wall.
- South entry overhang: D = 0.50 x glass height = 1,225 mm (4'-0") for 8'-0" glass. Full shade 10:00-14:00,
  Mar 21 - Sep 21. Dec 21 noon: 59 % of the glass in sun.
- East hall curtain wall: horizontal louvres 250 deep @ 150 c/c, 1'-0" off the glass. Cut-off 33.5 deg =
  Mar 21 09:00. Full shade from 09:00, Mar-Sep; Dec 21 09:00: 22 % of the glass in sun. A plain overhang would need
  1.5 h. Profile angle at 09:00: Jun 43, Mar 33, Dec 25 deg.
- West pod glazing: Jun 17:00 VSA 31 deg, HSA 13 deg, so an overhang would need 1.7 h and straight fins fail.
  Fins 600 deep @ 300 turned 45 deg to SW give full shade 15:00-17:30, Apr-Aug, and admit winter SW sun
  (Dec 15:00: 25 % shaded). Alternative: a stone jaali.
- Pods are downwind of the summer W / NW wind over the pond: evaporative gain while RH is ~30 % (Apr-Jun);
  no misting in the monsoon (RH 69-77 %).

## 6) Traps

- The parent brief said "entry on the plan's south edge". The entry is on plan-LEFT. Read D03 / foyer / road text
  in the DXF before setting north.
- Never write a new data folder named `VP3-xx...` inside plan3_sheets: combine.py and combine_dwg.py
  auto-collect `VP3-\d\d[A-Z]?` folders. Use `_climate_src`.
- Shapely: shadow unions gave "TopologyException: side location conflict". Use `.buffer(0)` on the union, the
  difference and the footprint.
- QC text-struck-by-line on the sun path: hour labels on the line end, rings and facade tags over the plan.
  Fix: label beyond the line end (4.5 / 7 / 10 mm), test a 5.2 x 3.2 box against every hour line and path and the
  building rectangle, otherwise skip (midday hours stay unlabelled over the plan). Ring labels only outside the
  plan. No facade tags on 16.
- text-outside-frame: the right edge of the draw area is paper x 790. north_settled text runs about 80 mm right
  of px - 14, so px <= 700.
- Low sun: Dec 17:00 (alt 6.7) through the west glass gave a 20 m patch across the pods. Leave out sun below 15 deg
  (the boundary wall and tree belt cut it) and say so.
- The 18-30 C "comfort band" was not sourced, so it was removed. Don't draw any reference band without a source.
- Rainy-day labels inside short bars overlapped: put the data rows (2026, rain days) under the month labels.
- EPW precipitation is a typical year, not a normal (June 24 vs 62 mm). Use IMD for rain and temperature, EPW only
  for RH, wind and design conditions.
- The Meteostat bulk 2026 file stops at the end of March. GHCN-D via the NCEI API returned an empty file for
  IN019180800. ERA5 via Open-Meteo covers to about 5 days ago.
- The 16A sheet PDF is 24 MB (12 plan inserts). Send the JPG or DWG, not the PDF. Send limit 30 MB.
- The portfolio session (make_vana.py) needs the vector_pass.py file-size fix (512 MB) before it can add the
  pages: four `sheet_page()` keys VP3-16_SUN_PATH, VP3-16A_SHADOW_STUDY, VP3-16B_CLIMATE,
  VP3-16C_FACADE_SHADING plus ORDER, before Open Decisions.

## 7) One-pass recipe for any site

1. Read the plan DXF: find the entry door, foyer and road text, then set N in plan terms with the owner's word.
   Write `to_sun()` for that north and assert two bearings.
2. Set LAT, LON, TZ. Get the EPW (climate.onebuilding.org, nearest WMO, TMYx latest) into `_climate_src`. Get the
   national normals (IMD / NOAA) from a cited table. Get the current year from the ERA5 archive (label it as model data).
3. Constants: roof / parapet height (mark ASSUMED), glazing runs with outward normals, roof openings, footprint
   from rooms.
4. Sheets, each with a HOW TO READ note and a settled north:
   - A: sun path over the final plan
   - B: 3 x 4 shadow matrix
   - C: climate charts, normal + current year + EPW RH and wind roses + design conditions + sources
   - D: sunlit floor plan + solar per face table + one shading detail per bad face + max 6 recommendations
5. Shading: overhang D = h / tan(min VSA) for the months to shade; louvres d = s / tan(cut-off); west / low-sun
   faces need angled fins or a screen. Check that the winter sun share is left in.
6. Build with a private TEMP, one plot queue. Aim for QC 10 / AUDIT 0. Look at every preview. Export JPGs from
   each PDF. Combine into a NEW DWG name. Never overwrite the approved set.
