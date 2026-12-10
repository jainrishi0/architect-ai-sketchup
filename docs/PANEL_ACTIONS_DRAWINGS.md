# Panel actions: drawing intelligence (room sections, elevations, ceiling plan, schedules, sheet)

File: `extension/architect_ai/drawings_ai.rb` (`ArchitectAI::DrawingsAI`, wrappers in `ArchitectAI::Actions`).
All actions take `(args, &done)` and call `done.call(ok, text, data)` once. They need a built house (`House.find`, rooms
drafted by `ai_plan` / `house_build`); otherwise `ok: false, "Build a house first ..."`.

Existing code reused (nothing duplicated): the house rooms and levels (`House.read(house, 'rooms' | 'storeys' | 'schedule')`,
`House.storey_groups`), the same room zone groups `Inspector.rooms` / `Layers` use (`type = zone`, `zone = room`, `room_id`),
`Builder.operation` for the undo step, `Builder::PLAN_SYMBOLS` (door swings in the plan), `Units` (dimension text and areas), the
Furniture Studio `schedule` attribute on furniture groups (the data `furniture_schedule` reads), and the `pdf_export` idea of the
engine (headless Chrome / Edge prints SVG to PDF; done in Ruby so no engine call is needed). The older `drawings` action
(whole-model plan / front / right / iso scenes) is unchanged.

## How a drawing is made

1. The room is found (see Room arguments).
2. The visible geometry around it (walls, slabs, wall linings, floor and ceiling finishes, furniture, decor, doors, windows,
   lights) is read from the real model, in world mm.
3. For each view the faces are cut by the view's plane, projected on orthographic axes, hidden surfaces are removed by depth
   order, and the faces cut by the plane are filled as poche (walls solid dark, slabs hatched, furniture grey).
4. Dimensions and labels come from the model: room outline, the house opening schedule (width, height, sill), furniture bounds,
   finishes. Nothing is typed.
5. The same cut plane and parallel camera are also created as SketchUp scenes (section plane + scene named `AI Section - ...`,
   `AI Elevation - ...`, `AI Plan - ...`, `AI RCP - ...`) with a PNG of each scene. The scenes replace earlier ones of the
   same name; the user's camera and active section plane come back after the call. One undo step.

Output per drawing: `.svg` (vector, A3 landscape, title block), `.dxf` (R12, layers `A-WALL-CUT`, `A-DIMS`, ... outlines, text),
optional `.pdf`. Folder: `args.dir`, else `<model folder>/<model title>_drawings/<Room name>/`, else
`%TEMP%/ArchitectAI/drawings/<Room name>/`.

## Room arguments (all actions)

One of:

| arg | meaning |
|---|---|
| `room` or `room_id` | room id (`A-R5`) or name (`Bedroom 1`, case-insensitive, partial name accepted) |
| `point_mm` | `[x, y]` or `[x, y, z]` world mm: the click point; the room whose outline contains it (z picks the storey) |
| none | the current selection: a room group (zone), or any object / face inside a room (centre of the selection) |

## Common optional arguments

| arg | default | meaning |
|---|---|---|
| `dir` | see above | output folder (a room sub-folder is added unless `dir_exact` is true) |
| `scenes` | true | create the SketchUp scenes and section planes; `false` writes files only |
| `png` | true | write a PNG of every created scene (SketchUp export, 1600 px wide) |
| `dxf` | true | write the DXF next to every SVG |
| `pdf` | false (sheet: true) | PDF of each drawing (sheet: of the sheet) through the installed Chrome or Edge |

## drawings_rooms `{}`

Lists the rooms a drawing can be made for (for a room picker in the panel).
`data.rooms = [{id, name, type, storey, area_m2, width_mm, depth_mm, height_mm}]`.

## drawings_space_section `{room | point_mm, direction?, at_mm?}`

`direction`: `both` (default: one section looking North and one looking East), or `N`, `E`, `S`, `W` (the direction the
section looks). `at_mm`: where the plane cuts, along the looking axis (world mm; a number, or `{ "N": 1800 }`); default the
room centre, or the `point_mm` click. The drawing shows the room cut: floor slab, side walls and ceiling in poche, the far wall
with its doors / windows, furniture beyond the cut; dimensions: clear width, floor-to-ceiling height, opening widths, heights and
sill heights; levels `FFL +0` / `FCL`; labels of furniture and decor with size; finish notes (floor, ceiling, wall).

```json
{"ok": true, "text": "2 section(s) of Bedroom 1: ...", "data": {
  "room": {"id": "A-R5", "name": "Bedroom 1", "type": "bedroom", "storey": "Apartment", "area_m2": 11.3, "width_mm": 2998, "depth_mm": 3760, "height_mm": 3000},
  "sections": [{"side": "N", "name": "SECTION A-A - BEDROOM 1", "scale": "1:25", "cut_at_mm": 1995,
                "files": {"svg": ".../Bedroom_1_section_north.svg", "dxf": ".../Bedroom_1_section_north.dxf"},
                "shapes": 410, "scene": {"scene": "AI Section - Bedroom 1 - looking North", "png": ".../Bedroom_1_section_north.png", "section_plane": "..."}}],
  "scenes": [{"scene": "...", "png": "...", "section_plane": "..."}], "dir": "..."}}
```

## Renovation phases: phase_set `{phase}`, phase_list, and `phase` on every drawing
`phase_set` marks the selected groups and components `existing`, `demolish` or `new` (`clear` removes it; no phase reads
as existing; a demolished or new group holds for everything inside it). Every `drawings_*`, `model_*` and `schedules_*` action then takes
`phase`:
| phase | what is drawn |
|---|---|
| `existing` | the building before the work: new work left out |
| `demolition` | what stays, with what is removed drawn dashed and grey on `<layer>-DEMO` layers |
| `proposed` | the building after the work: removals left out, new work heavier on `<layer>-NEW` layers |

Without `phase` everything is drawn as it is (as before). A phase drawing goes in a folder of its own (`.../<room>/<phase>/`),
its scenes are named with the phase, its title says the phase, and a piece the phase leaves out is neither named on the
drawing nor scheduled. Doors and windows of the house schedule take the phase of the opening group, wall or partition
they stand in (a new door is left out of the existing drawings; an opening in a demolished wall goes with the wall).
The drawing is made in one pass, so existing work hides demolished or new work behind it. In the DXF the -DEMO layers
are grey (ACI 9) and the -NEW layers blue (ACI 5). An explicit `dir` with `dir_exact` is used as given, with no phase folder.

## drawings_room_wall_elevations `{room | point_mm, walls?}`

One square-on elevation for every wall of a room at any angle: L-shaped, bayed and splayed rooms. `walls` = wall numbers (default all; numbered in the outline's order, shown on each sheet's key plan). Pieces of a wall either side of a nib, a column or a jog under 300 mm are one wall (measured from its first piece, so steps do not add up); three or more short facets turning a little each (a round room, a curved bay) are one curved wall, drawn on its chord. Each stretch of a wall is drawn only as deep as the room is before it (a stretch facing a slanted wall is halved until its depth is even, and keeps its least), so the long wall of an L does not show the next room through the notch. `present_board` draws such a room wall by wall too, its elevations bare and marked not to scale. The finish schedule takes a wall face that runs on past a partition, and a door or window in it, to the room each part faces. `drawings_room_elevations` without `walls` uses this for a room four compass views cannot show. Result `elevations[]`: `wall` (number), `looking` (N, NE, ...), `length_mm`, `scale`, `files`, `openings`. `drawings_room_sheet` puts these on the sheet too, in rows of four.

## drawings_room_elevations `{room | point_mm, walls?}`

The interior elevation (wall positioning view) of each wall, seen from inside the room, parallel projection, cropped to the
room: floor line, ceiling line, wall faces, doors, windows, furniture, curtains, wall panels. Dimensions: overall width,
floor-to-ceiling height, every opening's width above it, its sill height and its height beside it; labels of furniture and decor
(name, width x height); notes of the floor, ceiling and wall finish. `walls`: any of `["N","E","S","W"]`, default all four.
`data.elevations = [{wall, name, scale, files, openings}]`, `data.scenes` as above (scenes `AI Elevation - <room> - <Side> wall`).

## drawings_room_ceiling `{room | point_mm}`

Reflected ceiling plan (seen from below, drawn as a plan so left and right match the floor plan: the SketchUp scene is the true
view from below, named `... (looking up)`) AND the floor plan with dimensions. Floor plan: cut 1200 mm above the floor, cut
walls in poche, door swings, windows, furniture, floor pattern for wood / tile finishes; dimension chains along each wall
(wall segment, opening, wall segment), the overall room size, opening tags, room name and area, north arrow. Ceiling plan:
ceiling, coves, cornice, lights, a legend of the fittings, ceiling finish and FCL.
`data = {ceiling_plan: {name, scale, files}, floor_plan: {...}, scenes, room, dir}`.

## drawings_room_plan `{room | point_mm}`

The floor plan only (same drawing as above). `data = {floor_plan: {...}, scenes, room, dir}`.

## drawings_room_sheet `{room | point_mm, pdf?, png?, at_mm?}`

One A1 landscape sheet (SVG, plus PDF and PNG when a browser is installed) with: floor plan, reflected ceiling plan,
section A-A (looking North) and B-B (looking East), the four elevations, the finish schedule, the door / window schedule and the
furniture and fittings schedule, border and title block (project, room, sheet number, scale, date, unit note). The scale is the
first of 1:10 ... 1:200 at which everything fits. It also creates the scenes of all the views.
`data = {room, files: {svg, pdf, png}, scale, paper, drawings: [{number, title, scale}], schedules: {finish|openings|furniture: {header, rows}}, dir}`.

## schedules_finish `{room | point_mm | all: true, dir?}`

Per room: floor finish (name, material, area), wall finishes (material and net area, measured on the room-side faces of the
wall lining, openings already excluded; falls back to the wall faces), ceiling (type, material, area), skirting, cornice, light
fittings. Areas are measured on the model's faces, not computed from the plan. Writes `<room>_finish_schedule.csv`
(`house_finish_schedule.csv` with `all`).

```json
{"ok": true, "text": "Finish schedule: 1 room(s), 6 lines. ...csv", "data": {
  "rooms": [{"room_id": "A-R5", "room": "Bedroom 1", "area_m2": 11.3, "height_mm": 3000,
             "floor": {"finish": "Herringbone Oak Parquet", "material": "Herringbone Oak Parquet", "area_m2": 11.2},
             "walls": [{"finish": "Warm Grey Paint", "area_m2": 31.4}], "walls_by_side": {"N": [...]},
             "ceiling": {"finish": "(paint on slab soffit)", "material": "White Paint", "area_m2": 11.2},
             "skirting": "yes", "cornice": "yes", "lights": {"Downlight": 4}}],
  "totals": [{"surface": "Walls", "finish": "Warm Grey Paint", "area_m2": 31.4, "area_text": "31.4 m2"}],
  "table": [["Bedroom 1", "Floor", "...", "...", 11.2]], "csv": "..."}}
```

## schedules_doors_windows `{room | point_mm | all: true}`

Every door, window and passage standing in the room's walls, from the house opening schedule: ref, type, room, what it leads to
(room name or Outside), width, height, sill height, head height, style, interior / exterior. `summary` groups equal openings
with a count. CSV `<room>_door_window_schedule.csv`.
`data = {openings: [...], summary: [{kind, width_mm, height_mm, sill_mm, family, count, refs}], table, csv}`.

## schedules_furniture `{room | point_mm | all: true}`

Furniture, soft furnishings (rug, curtains), decor and lighting in the room: name, type, width x depth x height (the object's own
axes), materials and board count (the cutting list the Furniture Studio stored on the item, the data `furniture_schedule`
uses). CSV `<room>_furniture_schedule.csv`. `data = {items, lighting: [{room, fitting, qty}], table, csv}`.

## Registration (the lines to add; this file owns none of them)

`main.rb`, the load list: add `drawings_ai` AFTER `floorplan` and BEFORE `actions`, so that `Actions.guard` exists when it
loads and `Actions::PUBLIC` finds the methods:

```ruby
%w[bridge engine jobs units builder models assets style house layers design_nl studio site inspector presets floorplan drawings_ai ai_design workspace render_studio actions ...
```

(`drawings_ai.rb` defines `ArchitectAI::Actions.drawings_*` itself; `Actions.guard` is looked up when an action RUNS, so loading
before `actions.rb` is fine, but it must load after `house`, `builder` and `units`, whose constants it uses at run time.)

`actions.rb`, `PUBLIC`: add after `floor_info floor_set floor_add floor_opacity plan_tools plan_tool_apply`:

```
drawings_rooms drawings_space_section drawings_room_elevations drawings_room_ceiling drawings_room_plan drawings_room_sheet schedules_finish schedules_doors_windows schedules_furniture
```

`actions.rb`, `NEEDS_UNITS` (these create scenes and section planes; the schedules only read and write CSV files):

```
drawings_space_section drawings_room_elevations drawings_room_ceiling drawings_room_plan drawings_room_sheet
```

`commander.rb` catalogue (id => [description, mutating, owner-style third value as the other rows]):

```ruby
'drawings_space_section' => ['Section drawing through the selected room (both directions or one), scenes + SVG/DXF', true, o],
'drawings_room_elevations' => ['The four interior elevations of the selected room with dimensions and labels', true, o],
'drawings_room_ceiling' => ['Reflected ceiling plan and dimensioned floor plan of the selected room', true, o],
'drawings_room_plan' => ['Dimensioned floor plan of the selected room', true, o],
'drawings_room_sheet' => ['One A1 sheet of the selected room: plan, ceiling plan, sections, elevations, schedules, title block', true, o],
'schedules_finish' => ['Finish schedule (floor, walls, ceiling with measured areas) of the selected room or the whole house', false, o],
'schedules_doors_windows' => ['Door and window schedule (sizes, sill heights, counts) of the selected room or the house', false, o],
'schedules_furniture' => ['Furniture, decor and lighting schedule of the selected room or the house', false, o],
'drawings_rooms' => ['List the rooms drawings can be made for', false, o],
```

`mcp.rb` (tool list, same shape as `'drawings' => ['Create plan and elevation scenes', true]`): the same ids, descriptions and
mutating flags as above.

Panel: a "Drawings" section needs a room picker (`drawings_rooms`), buttons for the five drawing actions, three schedule
buttons, and to show `data.files.svg` / `data.files.png` and `data.scenes[].png` (use `Assets.url(file)` for the preview) and
`data.schedules` / `data.table` as tables.

## Test

`A:\SKETCHUP\FurniMaker\review\drawings_test.rb` (loads `drawings_ai.rb` from the repo after ArchitectAI, drafts a 2BHK with
`ai_plan`, then runs every action for a bedroom and the living room and checks scenes, files, dimensions and schedule rows).
Run with `run_wait.ps1 -script ...drawings_test.rb -done ...drawings_result.json`. Samples: `A:\SKETCHUP\FurniMaker\review\drawings_out\`.

## Known limits

- Hidden surfaces use depth order of faces (painter), not exact per-pixel visibility: wrong only for faces that interpenetrate.
- A room that is not a rectangle (nibs, L shape) gets elevations of its bounding rectangle; areas still use the real outline.
- Wall thickness for the margins is 230 mm on an outer wall, 150 mm inside (read from the wall block's position), not measured per wall.
- The DXF holds outlines on layers (no hatch fill); the SVG / PDF hold the fills.
- The PDF / PNG of a sheet need Chrome or Edge installed (looked up in the usual Windows folders); without one the SVG is still written.

## Image to CAD: cad_from_image `{image, mm_per_px | known_mm + known_px | overall_width_mm, dir}`
A PNG or JPEG plan drawing (dark lines on a light page; light on dark is turned over) becomes an editable DXF, made
in the engine (`image_to_cad.py`), local, no AI model. Scale is never guessed: give `mm_per_px`, or one measured length
as `known_mm` with `known_px`, or the plan's width as `overall_width_mm`; without one the DXF is in pixels (units unset)
and the answer says so.
- Thick horizontal and vertical strokes become closed `LWPOLYLINE` wall outlines on `A-WALL` (corners merged; the rings
  inside are the rooms, counted with their areas only where the walls close, so a door gap opens a room).
- Thin straight strokes become `LINE`s on `A-LINE`.
- Everything else (arcs, text, hatching, diagonals, furniture) is counted and boxed on `A-UNCLASSIFIED`; `ink_explained`
  is the share of the ink the geometry explains, and a warning says when it is low. Not read at all: perspective
  photos, coloured renders, hand sketches, PDFs.
Writes `<name>.dxf`, `<name>_overlay.png` (the DXF over the faded picture: check it) and `<name>_report.json` in `dir`
(default `<picture>_cad`). Measured on the owner's own images: the VANA plan 3 plot (3974 x 2807 px, busy with curves and
text) 42 % of the ink explained in 3 s (116 lines, the rest boxed), no walls because its walls are paired thin lines; the coloured concept plan `ref_plan.webp` 32 %, as expected.
Tests: `engine/tests/test_image_to_cad.py` (a plan drawn here, where the rooms are known: areas within 3 %, size within
1 %, DXF reopened by ezdxf and `cad.inventory`, refusals in words).

## Background remover: image_remove_background `{image, box, dir}`
A picture of a piece (furniture, a plant, an object) without its background: `<name>_cutout.png` (transparent) and
`<name>_mask.png` (white = subject), on this computer, nothing uploaded. It is FurniMaker's own cut-out
(`furnimaker/furnimaker_cutout.py`, run in the FurniMaker environment on A: as a separate process, so SketchUp never waits):
BiRefNet first (`tools/ai_models/birefnet_run.py`, MIT weights in `A:/AI_MODELS/trellis2/weights/birefnet`, run in the TRELLIS.2
environment; it finds the subject on a busy picture too), else SAM 2.1, a local rembg model, or the cut of a plain backdrop from
the picture's own border. A picture that already
has transparency (also a palette picture with a transparent colour) keeps it. A sideways phone photo is stood up first;
16-bit greys are read. `include` = boxes (fractions) round a part the cut-out took for background, typically a metal or mirror panel, which reflects the room and so looks like it: inside each box the subject's own pixels are joined by their convex hull (the bench's metal side table: `include: [[0.66, 0.15, 0.83, 0.9]]`). No model sees a mirror panel by itself. `box` = `[x0, y0, x1, y1]` fractions of the picture round the subject: the cut-out is made inside it
and everything outside is transparent (the result keeps the picture's size, so it lines up with the original). The mask is
cleaned where it was clearly wrong (small gaps closed without eating the picture's edge, specks gone, small holes filled);
the cut-out's own soft edge (glass, sheer cloth) is kept. Refused in words: a flat picture, a file that is no picture, a
picture over 80 megapixels, nothing found. Answers `png`, `mask`, `how`, `share`, `size` and a `warning` when the middle of
a box came out transparent or almost nothing was removed. Earlier files of the same name in `dir` are replaced.
Measured on the owner's own images: the bedroom bench in a busy render, cut with SAM, kept only part of its seat; with
BiRefNet it comes out whole, with its legs and the glasses on it. About 30 s a picture (the model loads each time).
With no subject standing out, BiRefNet takes what is most prominent: draw a box round the one you want. BiRefNet looks at the picture at two scales (768 and 1024 pixels) and joins the masks: it errs differently at each (on the bench one scale lost the right bolster, the other kept it). On a plain backdrop a second look at the picture with its contrast stretched is joined to the first, so a subject close to its backdrop in tone (a dark slab on grey, leather, pale wood) is no longer half transparent; haze under 10 % is flattened. Still weak: a subject almost the colour of its backdrop (cream on pale grey) can come out partly faded. Checks: `furnimaker/test_cutout_cli.py` (run with the FurniMaker venv); the action itself ran in hidden SketchUp.
