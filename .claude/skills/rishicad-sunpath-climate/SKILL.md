---
name: rishicad-sunpath-climate
description: Sun path, shadow study, climate and facade shading sheets for any owner site, drawn on the final plan with the cadkit/sheetlib pipeline. Covers setting true north from the owner's entry orientation, NOAA solar position code (no dependency), stereographic sun path, 3 x 4 shadow matrix (Jun / Mar / Dec at 9-12-15-17 h), climate charts (normals + current year + EPW RH and wind roses, all cited), solar per facade, overhang / louvre / fin depths, and the VANA Jaipur results (VP3-16..16C). Use for any sun path, shadow, daylight, solar exposure, climate or shading request.
---

# rishicad-sunpath-climate

Full learnings, including the NOAA code, Jaipur values with sources, code map and traps, are in `references/LEARNINGS_sunpath_climate.md`. Read it before you build.

## Owner rules
- Use the final plan, not the zoning plan. That means the full DXF with every layer, plus the tree belt outside the boundary. No zone fills.
- Orientation comes from the owner's word. VANA: "entry is on the SOUTH side", with entry D03 at plan-left. So true N = plan +x, S = -x, E = -y and W = +y.
- Write the settled north on every sheet. Do not use `K.north()`: it prints "CONFIRM ON SITE SURVEY". Insert the arrow block and write your own text instead.
- Plan strip names are plan-relative ('NORTH STRIP' = true WEST at VANA). Say so on the sheet.
- Every sheet carries a short "HOW TO READ" note.
- Climate charts show the normals and the current year ("add 2026 reports").
- Never invent a number. Each value is either computed or cited, and anything not in the plan is marked ASSUMED.
- These sheets are new ones only. Never change the approved set (VANA VP3-01..15A is locked).

## Sheet set (VANA codes)
| Code | Content |
|---|---|
| 16 | Stereographic sun path over the final plan, true north, hour lines, Jun / Mar-Sep / Dec arcs |
| 16A | Shadow matrix: Jun 21, Mar 21 and Dec 21 at 09, 12, 15 and 17 h, plus penetration through the entry, glazing and roof oval |
| 16B | Climate: monthly max/min temperature, rain and RH (normals + current year), EPW wind roses by season, design conditions, sources |
| 16C | Sunlit floor plan, solar kWh/m2 per face with hot hours, one shading detail per bad face, at most 6 recommendations |

Generator: `plan3_sheets\sheets_h.py`, registered in `run.py` next to `sheets_g1`..`g5`. Build with `run.py 16 16A 16B 16C`.

## Method
- **Solar position:** NOAA spreadsheet equations in IST decimal hours (code in the reference). Remember that 12:00 IST in Jaipur is 25–35 min before solar noon.
- **Shadow height** = soffit + slab + parapet (VANA: 25'-0" + 6" + 3'-0" ASSUMED = 8.84 m).
- **Overhang depth:** D = h / tan(minimum vertical shadow angle) over the months to be shaded.
- **Louvres:** depth d = spacing / tan(cut-off angle).
- **Low west sun:** an overhang would need about 1.7 h, so use angled fins or a jaali.
- **Winter check:** always confirm the winter sun share that gets through (the sun you want in Dec).

## VANA Jaipur results (26.9 N, 75.8 E)
- **Noon altitude:** Jun 86.5°, Mar 63.4°, Dec 39.7°.
- **Solar per face (kWh/m2·yr, hours ≥35 °C in brackets):**
  - N 499 (138)
  - E 1,069 (187)
  - S 1,274 (200)
  - W 1,001 (321)
  - roof 1,951 (567)
- **Hottest face:** the WEST pod glazing and the NW corner, on hot Apr–Jun afternoons. The roof gets 1.5 x the worst wall, so roof insulation matters most.
- **South entry overhang:** 1,225 mm (4'-0") for 8'-0" glass. Full shade 10–14 h from Mar to Sep; at Dec noon 59% of the glass is in sun.
- **East curtain wall:** louvres 250 deep at 150 c/c, 1'-0" off the glass, cut-off 33.5°.
- **West pod glazing:** fins 600 deep at 300, turned 45° to SW. Full shade 15:00–17:30, Apr–Aug.
- **Evaporative cooling:** summer W/NW wind blows across the pond to the pods. That cools them while RH is about 30% (Apr–Jun). Don't use misting in the monsoon (RH 69–77%).

## One-pass recipe (any site)
1. Read the plan DXF. Find the entry, foyer and road, then set north from the owner's word. Write `to_sun()` and assert two bearings.
2. Set LAT, LON and TZ. Fetch the EPW (climate.onebuilding.org, nearest WMO station, latest TMYx), the national normals (IMD / NOAA), and the current year (ERA5, labelled as model data).
3. Set the constants: roof and parapet height (ASSUMED if not given), glazing runs with outward normals, roof openings, and the footprint.
4. Draw sheets A–D as in the table above. Then shading: overhang / louvre / fin per face, plus the winter check.
5. Build with a private TEMP and one plot queue. Aim for QC 10 / AUDIT 0. Look at every preview, export JPGs, and combine into a NEW DWG name.

Related: rishicad-sheet-pipeline (build and combine), rishicad-vana (project values), rishicad-hvac-kitchen (loads).
