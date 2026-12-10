# Panel actions: Present (how the SketchUp model is shown)

File: `extension/architect_ai/present.rb` (`ArchitectAI::Present`, wrappers in `ArchitectAI::Actions` in the same file).
Every action takes `(args, &done)` and calls `done.call(ok, text, data)` once. The views and sheets need a built house
(`ai_plan` / `house_build`); otherwise `ok: false, "Build a house first ..."`.

Nothing here changes the design. Temporary changes needed for a picture (section planes inside the house / storey groups,
other rooms hidden, an exploded piece, shadows off for orthographic views) are made inside an operation that is
**aborted** after the picture is written, so the model and its undo stack are never left changed. Only `present_style`,
`present_restore` and `present_views` (scenes, one root section plane per storey) commit a step.

Reused (nothing duplicated): `DrawingsAI.rooms / find_room / classify / clean / in_poly? / bounds_mm / room_summary`,
`DrawingsAI.room_elevations` (the board), `DrawingsAI.svg_to_png / svg_to_pdf` (headless Chrome / Edge), `Package.check_image`,
`House.find / read / storey_groups`, `Builder.operation`.

Output folder: `args.dir`, else `<model folder>/<model title>_present/`, else `%LOCALAPPDATA%/ArchitectAI/present/<title>_present/`
(views in `views/`, sheets in `sheets/<name>/`). `open_file` accepts files under any `*_present/` folder.

## present_style
| arg | meaning |
|---|---|
| `variant` | `clean_white` (default look), `linework` (white model, monochrome mode + dark edges, reference 18), `presentation` (textures, deeper shadows, softer edges), `dark_studio`; `status` or empty only reads |

Sets (only keys this SketchUp reports): white / light background, no sky, ground, horizon or fog, the image-based light's
skydome off (it still lights the model), thin dark edges with 1-2 px profiles, no extensions / endpoints / jitter / depth
cue / back edges, hidden geometry and objects off, axes and guides hidden, textures on, sun shadows (21 March 14:00,
light / dark per variant, also on the ground plane), ambient occlusion on, section cuts filled grey with a dark 2 px outline,
section planes hidden. The first change saves the user's own settings (model attribute `present_prev_style`).
A built house gets `clean_white` by default (`Style.apply` calls `Present.apply_look`).

Result data: `current`, `variants [{id, label}]`, `has_previous`, `ambient_occlusion`, `set`, `missing`.

## present_restore
No args. Gives back the settings saved before the first Present style (rendering options, shadows, skydome).
Data as `present_style status`.

## present_views
| arg | meaning |
|---|---|
| `kinds` | any of `dollhouse`, `plan`, `cutaway`, `eye` (default all) |
| `rooms` | room ids or names, or `["all"]`; default the main rooms (bedrooms, living, dining, kitchen, study ... >= 6 m2) |
| `style` | a variant to use (default the current Present style, else `clean_white`) |
| `width` | picture width in px (default 3840; 16:9, cut-aways 4:3) |
| `cut_mm` | wall cut height above the floor for dollhouse / plan / cut-aways (default 2400) |
| `per_room` | eye-level views per room (1-4, default 3) |
| `dir` | output folder |

- dollhouse: per storey a root section plane at floor + 2400 (kept, attribute `type = present_cut`, inactive outside its
  scenes) + parallel axonometric. Scene `AI Present - Dollhouse <storey>` + PNG.
- plan: same cut, straight down, shadows on. Scene `AI Present - Plan <storey>` + PNG.
- eye: standpoints at the room corners and wall middles 450 mm in, never inside furniture (200 mm clear), eye 1300 mm,
  target at eye height (verticals straight), aimed between the far corner and the main piece, vertical fov 46-64 deg so
  the main piece is whole. Scenes `AI Present - <room> view n` + PNG.
- cutaway: the two near walls cut 40 mm inside the room (planes in the house and every storey group), ceiling cut at
  `cut_mm`, other rooms hidden, parallel view from the near corner, clipped to the outline of the room box. PNG only (the
  nested cuts cannot stay in the model without cutting the user's normal view).
Earlier `AI Present - ` scenes and present cut planes are replaced; the user's scenes are kept; the camera comes back.

Data: `dir`, `images [{kind, name, room?, png, ok, check}]`, `scenes [names]`, `style`, `notes`.

## present_room_axon_sheet
| arg | meaning |
|---|---|
| `room` / `room_id` / `point_mm` | the room (default the selected room, else the largest bedroom) |
| `width` | picture size px (default 2600, square) |
| `pdf` | false skips the PDF |

A3 landscape: the room cut open on its two near walls, ceiling and slab kept, seen in perspective from outside the near
corner; clipped to the room box; leader-line callouts read from the room's real parts (category + main material: ceiling
detail, wall finish, art, lights, furniture, curtains, rug, floor finish, skirting, cornice, the RCC slab under it) in a
right-hand column in top-to-bottom order; dimensions ROOM WIDTH, ROOM DEPTH, CEILING HEIGHT and the main piece's height;
title block. Data: `room`, `files {svg, png, pdf}`, `image`, `callouts`, `dir`.

## present_furniture_sheet
| arg | meaning |
|---|---|
| `object` | a piece name (e.g. `dining table`); default the selected piece, else a dining table, else the largest piece |
| `set` | false: the piece alone; default also the smaller pieces within 900 mm (chairs round a table) |
| `pdf` | false skips the PDF |

A3 landscape (Coohom "detailed plans"): top view of the set with its dimensions, front view of the piece with width /
height, exploded axonometric (child groups, or the piece's loose faces split into connected solids, pulled apart), a
perspective with callouts (pieces and main materials), a "Material & Finishes" legend with swatches of its real
textures. Data: `piece`, `room`, `set`, `files`, `views`, `materials`, `notes`, `dir`.

## present_board
| arg | meaning |
|---|---|
| `room` / `room_id` | the room (default as above) |
| `walls` | subset of `N E S W` (default all four) |
| `images` | pictures (e.g. photoreal renders) to use instead of the views, one per wall in order |
| `pdf` | false skips the PDF |

A1 landscape: the room's dimensioned wall elevations (`DrawingsAI.room_elevations`, SVG) above eye-level views square to
the same walls (portrait 3:4, whole wall in the picture, standpoint clear of furniture). Data: `room`, `files`, `views`,
`elevations`, `dir`.

## present_deck
| arg | meaning |
|---|---|
| `rooms` | room ids or names (default the main rooms, as `present_views`) |
| `views` / `sheets` / `boards` | false leaves out the plan and dollhouse views / each room's A1 sheet / its board |
| `images` | more pictures (renders, PNG or JPEG), a slide each |
| `dir` | where the deck and its pictures go (default `<model>_present/deck`) |
| `background` | false makes the deck in one go (default: in the background, a step a timer tick) |

A PowerPoint deck, 16:9: a cover (project, rooms, date, the dollhouse view), then a slide a picture, titled, with a footer
and page numbers. Each room's sheet and board are made in a folder of their own (two rooms of one name never overwrite
each other; their slides say the storey). A picture that cannot be read, a view that failed, or a room that cannot be
drawn is left out and named; the rest of the deck is made. The views are pictures only: the model's own scenes and
style are left as they were. The deck is made in the background (`background`, default true): one view, sheet or board
a timer tick, so SketchUp answers between them; the panel shows it as a job with progress and Cancel, the status bar
says where it is, and the action answers when the deck is written. A second deck is refused while one is made; opening
another model stops it (nothing written). `background: false` makes it in one go, SketchUp busy until it is done. A deck open in PowerPoint is not replaced: the new one is saved as `<name> (2).pptx`. Written by
`deck.rb` in plain Ruby (zlib), no other program: `tools/test_deck.rb` checks the package and
reopens it with python-pptx, and with PowerPoint when installed and not in use. A room that cannot be drawn is left out
and named in the answer. Data: `pptx`, `slides`, `rooms`, `skipped`, `files`, `dir`.

## Registration (applied)
- `main.rb` load list: `... render_ai present deck actions panel ...` (present and deck before actions: PUBLIC is built from `method`).
- `actions.rb`: `PUBLIC` += `present_style present_restore present_views present_room_axon_sheet present_furniture_sheet present_board`;
  `NEEDS_UNITS` += `present_views present_room_axon_sheet present_furniture_sheet present_board`; `OPEN_DIRS` += `[^/]*_present`.
- `commander.rb` catalogue: six rows after `house_scenes`.

## Present screen (panel)
Rail button `data-tab="present"` after Drawings; `<section id="tab-present">` with `#present-root`, filled by the
Present block in `panel.js` (`prLoad` on opening the tab: `present_style status` + `drawings_rooms`):
1. Style: four chips (pressed = current), "Restore my style" (shown only when there is something to restore).
2. Presentation views: four kind checkboxes, room picker (main rooms or one room), "Create views".
3. Sheets: room picker + "Labelled room section" / "Elevations + views board"; furniture name field + "Furniture detail sheet".
4. Result gallery: every picture / sheet as a thumbnail with Open PNG / PDF / SVG buttons (`open_file`).
