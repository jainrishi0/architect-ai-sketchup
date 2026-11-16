# Climate and environment sheets: panel actions

Seven analysis drawing sheets of the built house for its site, each in three versions: **rendered** (colour, soft shadows, icons, presentation
header), **cad** (black and white, line weights per layer, hatching, dimensions, north arrow, scale bar, legend, notes, title block; SVG + DXF with layers + PDF)
and **custom** (either look, changed by an options spec the owner edits, or that words are turned into). Ruby: `extension/architect_ai/climate_sheets.rb`.
Engine: `climate_sheets.py` (build job, options from words), `climate_sheet_set.py` (the seven sheets), `climate_draw.py` (page, title block, plan base, tables),
`climate_canvas.py` (SVG + DXF writer, styles), `climate_geom.py` (sun, shadows, sun patches, airflow network, daylight, radiation), `climate_data.py`
(detailed climate). Every action is `(args, &done)` and calls `done.call(ok, text, data)` once; `ok = false` carries a plain sentence. Nothing changes the model
except the remembered file list (a model attribute, one undo step).

Run `site_lookup` first (see `PANEL_ACTIONS_SITE.md`): the sheets use its location, 10-year climate, wind rose and obstruction. Without a stored lookup
`climate_sheets_build` needs `lat` and `lon` and the climate comes from the web cache or the offline model.

## Actions

| action | args | data |
|---|---|---|
| `climate_sheets_build` | `version` / `versions` (`rendered`, `cad`, `custom`, `all`, or a list; default `cad`); `sheets` (ids or `all`); `spec` (options, below); `storey` (name, `first` default, or `all`); `dir`; `formats` (`svg png pdf dxf`, default all; DXF is written for the cad look only); `lat` `lon` `utc_offset_h` (only without a stored lookup); `north_angle` (else the SketchUp north angle); `no_network` (true: no hourly climate fetch); `render` (false: skip the ARCHITECT AI Render step, default true when the rendered version and the `axon` sheet are asked for); `render_views` (1 or 2 views, default 2); `render_images` (extra PNG paths placed on the rendered axon sheet) | `{dir, built:[{sheet, title, version, storey, paper, sheet_no, files:{svg,png,pdf,dxf}, seconds, items}], warnings:[text], storeys, spec_used, climate:{mode, hourly_source, wind_source}}` |
| `climate_sheets_spec_from_prompt` | `prompt` (words); `spec` (current options, optional); `provider` (`local` default, `openai`, `gemini`, `anthropic`), `model`, `no_ai` | `{spec (the new full spec), patch (what changed), changes:[text], via ("rules" or "local AI qwen3:14b + rules"), model, notes}` |
| `climate_sheets_list` | none | `{sheets, versions, paper, formats, last:{dir, built:[{sheet, version, files}]} or null}` (use on page open) |
| `climate_sheets_open` | `path` (a built file) | `{path}`; the page uses the shared `open_file` action instead (only files inside `*_climate_sheets` / `ArchitectAI` folders open) |

Sheet ids: `climate` (01), `sunpath` (02), `shadows` (03), `ventilation` (04), `daylight` (05), `section` (06), `axon` (07). Files:
`<dir>/<version>/CL-<nn>_<id>.<ext>` (`<version>_<storey>` when several storeys). Default paper A1 landscape. A failing sheet is reported in `warnings` and the others are still written.

## The sheets

| id | content |
|---|---|
| `climate` | temperature bars with extremes and the ASHRAE 55 adaptive comfort band (with and without 0.9 m/s air), rainfall + rain days + humidity + monsoon months, typical-day temperature by hour for every month (Open-Meteo hourly archive, 3 years, cached; modelled from monthly highs and lows offline, and the sheet says which), solar radiation per orientation (kWh/m2/day by month, annual per orientation and roof), wind roses per season, sunrise / sunset / day length / noon altitude per month, climate summary (Koppen, India zone, degree days, comfort hours), design recommendations per facade (annual radiation, sun hours 21 Mar/Jun/Dec after obstruction, shading depth, window-to-wall ratio, glazing, wall insulation, ventilation role) and roof advice |
| `sunpath` | stereographic sun path, true north up, solstice / equinox arcs, other months, hour lines, sunrise / sunset azimuths, the site obstruction mask, the plan overlaid; tables of altitude / azimuth, sunrise / sunset azimuth, direct-sun hours on the four facades and required overhang |
| `shadows` | plan with ground shadows of the building and the mapped neighbours (extruded OSM footprints) and the sunlit floor patches through every window (chajja, site horizon), default 21 Mar / 21 Jun / 21 Dec at 9 / 12 / 15 h; table of sunlit m2 per room and time; direct-sun hours per room |
| `ventilation` | per season (default Jun-Sep, Mar-May, Dec-Feb) the wind-driven airflow network solved for the storey: arrows through every openable window, door and passage to the exits, pressure coefficients on the walls, still-air pockets, per-room ACH and openable ratio, season rose; table of rooms; optional monsoon wind and driving-rain panel |
| `daylight` | daylight-factor field per room (CIE overcast sky, BRE internal reflected component), glazing ratio, daylight score, direct sun hours in December, window sizes; bars and table |
| `section` | section through the main room across its largest window: slabs, wall, chajja, summer / equinox / winter sun rays with the lit floor depth, stack-effect arrows (schematic), dimensions, key plan, sun-angle table and shading advice |
| `axon` | parallel-projection views (21 Jun, 21 Dec, 21 Mar) of the building and neighbours with the ground shadows and the windows; table of shadow lengths; the rendered version replaces the two smaller drawn views with two real 3D views of the SketchUp model (SketchUp viewport, parallel projection, site sun and shadows: 21 Jun 15:00 and 21 Dec 12:00; written to `<dir>/views/`; camera and shadow settings put back); a view that cannot be written is skipped and named in `warnings` |

## Options spec (`spec`, all keys optional)

```
base          "cad" | "rendered"        look of the custom version (the other two versions are fixed looks)
paper         "A0".."A4" (default A1)   orientation "landscape" | "portrait" (layouts are designed landscape)
scale         20 25 50 75 100 125 150 200 250 300 400 500, or null = fit
line_weight   0.3..3 (1 = normal)       text_scale 0.6..2         labels true | false
colors        {token: "#RRGGBB"}        tokens: paper ink ink2 wall wallfill room glass sun sun_fill shadow air air_in air_out stag hot cold rain comfort green accent ground neigh df0..df5
dates         ["MM-DD", ...] (max 4)    shadow plans and axon; default ["03-21","06-21","12-21"]
hours         [9, 12, 15] (5..19, max 5)
wind_seasons  ["Jun-Sep","Mar-May","Dec-Feb","Oct-Nov"]   seasons of the ventilation sheet
show          {monsoon_wind: bool, interior_doors_open: bool}
airflow       {color "#RRGGBB", width 0.3..4 (multiplier), arrow "filled"|"open", show_stagnant, show_pressure}
overhang_mm   0..1500 (chajja assumed at every window head, default 600)
df_levels     4 ascending daylight-factor percents, default [1,2,3,5]
axon          {yaw, pitch}              storey, room (name or id for the section)
title_block   {project, client, drawn_by, checked_by, date, revision, sheet_prefix, location}
```
Unknown keys and bad values are dropped and named in `warnings`. Example prompt: "make the airflow arrows blue and thicker, add a monsoon wind diagram, A2 landscape"
gives `{"airflow":{"color":"#1f7fd1","width":1.6},"show":{"monsoon_wind":true},"paper":"A2","orientation":"landscape"}`. The local AI (Ollama, qwen3:14b when installed, else the
`command_ai` pick) writes a patch that is validated by the same rules; plain rules always run too, so the common phrases work with no AI running (`via: "rules"`).

## Engine jobs (`server.py KINDS`)

```
"climate.sheets": lambda params, job: __import__("architect_engine.climate_sheets", fromlist=["job"]).job(params, job.report),
"climate.spec": _direct(lambda d: __import__("architect_engine.climate_sheets", fromlist=["spec_job"]).spec_job(d)),
```
`climate.sheets` params: `{scene, versions, sheets, spec, dir, storey, formats, no_network, render_images}`; the scene is built by `ClimateSheets.scene` (rooms with outlines in model mm,
openings with centre / normal / sizes, storeys, SketchUp north angle, the slimmed site lookup). PDF and PNG are written with the installed Chrome or Edge in headless mode.

## Registration (done 2026-11-15: main.rb loads `climate_sheets`; actions.rb PUBLIC has build, spec_from_prompt, list; before that the page answered "Unknown action")

- `main.rb` load list (line 6): add `climate_sheets` after `simulation` and `drawings_ai` and before `actions` (it uses `Simulation`, `Site`, `House`, `Floorplan`, `Jobs` at call time).
- `actions.rb` action name list (~line 957): add `climate_sheets_build climate_sheets_spec_from_prompt climate_sheets_list climate_sheets_open`. `NEEDS_UNITS`: none (nothing is modelled).
- `commander.rb` catalogue (name => [description, writes_model, schema]):
  - `'climate_sheets_build' => ['Build the climate and environment drawing sheets (climate data, sun path, shadow plans, ventilation and airflow, daylight, sun section, axonometric) as rendered, AutoCAD-style or custom versions; SVG PNG PDF DXF (versions rendered|cad|custom|all, sheets, spec, storey, dir)', false, o('version' => t, 'storey' => t, 'dir' => t)]`
  - `'climate_sheets_spec_from_prompt' => ['Turn words into climate sheet options (paper, colours, arrow style, dates, scale, extra diagrams)', false, o('prompt' => t)]`
  - `'climate_sheets_list' => ['List the climate sheet versions and the last build', false, o]`
- `server.py` `KINDS`: the two lines above. The package `engine/architect_engine` gets the five `climate_*.py` files.
- `site.rb` `apply_sun`: the shadow time is set with `Simulation.calibrate` + `Simulation.set_time` (the time-offset fix; SketchUp reads the clock fields of `ShadowTime` in its own way).

## UI contract (Site page)

- On open: `site_last` then `climate_sheets_list`. Section "Sheets": version tabs `Rendered | AutoCAD | Custom`, a sheet picker (the 7 ids as checkboxes, "all"), storey picker if several,
  paper picker (A1 / A2 / A3), buttons `Build` (`climate_sheets_build` with the selected version, sheets, spec) and `Build all three versions` (`version: "all"`).
- Preview: the built `files.png` of the selected sheet and version (an image element with a `file:///` URL), thumbnails per sheet; buttons `Open PDF`, `Open SVG`, `Open DXF` (`open_file`), `Open folder` (`dir`).
- Custom tab: a form bound to the spec (paper, orientation, scale, base look, line weight, text scale, labels, colours as colour pickers for sun / shadow / air / wall, dates and hours as chips,
  seasons, airflow colour / width / arrow, extra diagrams, title block fields) with the current spec shown as JSON; a prompt box ("Ask AI to change the sheets") that calls
  `climate_sheets_spec_from_prompt {prompt, spec}`, shows `changes` and `via`, puts the returned `spec` into the form and offers `Build`. Builds take 10 to 40 s: show job progress (the job reports per sheet).
- Show `warnings` under the preview; show the sheet title block basis line: "indicative planning study, not a code-compliance certificate".

## Known limits

Printed ACH is capped at ">60" (the pressure model gives very high figures in small through-flow rooms). Neighbours enter as extruded OSM footprints (heights tagged or 3 m a storey); trees, balconies and side fins do not shade. Interior walls are drawn from the room outlines (150 / 230 mm),
door swings are chosen into the smaller room. The airflow is a wind-driven pressure network (Cp from the wall angle, no buoyancy, no CFD); wind speed is the seasonal 10 m mean scaled to floor height
with a sheltered-urban factor 0.5. The daylight factor is simplified (no furniture, side reveals or detailed obstruction). Season roses are modelled round the stored prevailing direction when the hourly
record cannot be fetched (the sheet says so). The section cuts through one window of the chosen room; the stack effect is schematic. Portrait paper swaps the sheet size only.

## Update 2026-11-16 (twelve sheets, real house, speed)

- Sheets 08 to 12 (`site`, `envsection`, `shading`, `timeline`, `charts`) are in `climate_sheet_more.py`; Ruby `SHEETS` and the page list all twelve (36 files per build). Sheet ids and numbers come from `climate_sheets.ALL_SHEETS` (the seven in `climate_sheet_set.SHEETS` plus the five).
- Imports: `climate_sheet_set` no longer imports `climate_sheet_more` at load time (it did, and `climate_sheet_more` imports `climate_sheet_set`, so importing the second module alone failed). `climate_sheets` merges the two dictionaries. Every `climate_*` module imports alone (test `ImportAndSunTests`).
- Speed: drawing the SVG stays in the job thread; the Chrome / Edge PNG and PDF conversions of every sheet run three at a time in other processes while the next sheet is drawn, and progress is reported per sheet ("Writing PNG and PDF files (n of m)"). House4, 2 versions x 12 sheets x svg+png+pdf+dxf: 87 s offline (was about 100 s for PNG alone).
- Shadows: `clip_to` repairs a polygon with a free hole (GEOS TopologyException that stopped sheet 11 on the real house).
- Checks: sun positions against the Astronomical Almanac low-precision series (worst 0.034 deg over 3 cities x 3 dates x 5 hours) and solstice solar-noon altitude = 90 - |lat - declination| (85.62 deg at 19.06 N), both in `tests/test_climate_sheets.py`.
- Known gaps (see the report): sheets draw the storey given by `storey` (default the first); the section is a single-storey cut; neighbour shadows use OSM heights; the page-side `.baseVal` script error seen in the e2e run came from the test helper `T.drag` dispatching a synthetic `mousemove` on `document` into Leaflet's Draggable (real mouse events target an element), not from the page code.

## Update 2026-11-16 (later): every storey, real model in the axonometric, two-floor section

- **Storeys.** `storey: "all"` is now the page default ("Every storey"). The floor-dependent sheets (`shadows`, `ventilation`, `daylight`, `timeline`; `STOREY_SHEETS` in `climate_sheets.py`) are drawn once per storey: the first storey keeps the plain file name `CL-04_ventilation.png`, the others get a suffix `CL-04_ventilation_First.png`, the title carries the floor name, and `built[].storey` / `built[].title` say which. The other eight sheets are whole-house sheets, drawn once. A G+1 house therefore builds 16 files per version (48 in all).
- **Axonometric from the model.** `ClimateSheets.mesh` (climate_sheets.rb) exports the exterior faces of the house group (skips furniture, lighting, ceilings, finishes, trims, room groups): about 19.5 k polygons for house4 in 0.4 s, passed to the engine as `scene.mesh` = `{pal: [[r,g,b,layer]], polys: [[palette, visible-edge mask, x,y,z,...]]}` in millimetres, in the room-outline frame. `_axon_view` draws them far to near with the sun of the view (rendered: lit colours, CAD: white / grey with ink edges). Without a mesh it falls back to the extruded envelope. The rendered sheet still shows the two SketchUp viewport images beside it.
- **Section (09).** Cuts every storey along the main wind: slabs, walls, windows with chajja, level marks, footings, sun arc, light fans per floor, cool / warm air per floor, levels table, light table. Sheet 06 gained a "This window through the year" table and chart (12 months: noon sun, profile angle, glass shaded by the chajja, sunlit glass).
- **ACH** is printed as the model's value (no ">60"); the ventilation bar chart prints the number on every bar.
- **Text floor:** the canvas never sets type below 2.5 mm on any paper size.
- **Axon / mesh size:** the mesh SVG is large (about 9 MB rendered, 22 MB CAD) because every face is an element; the PDF / PNG conversion handles it (offline: whole 2-version build 76 s).
