# Assets library: panel actions (`assets_*`)

Code: `extension/architect_ai/assets.rb` (`ArchitectAI::Assets`), previews `thumb_render.rb` (SketchUp studio, Blender queue) and
`thumb_blender.py` (Blender board + sphere, crop). Wrappers in `ArchitectAI::Actions`.
Every action answers `done.call(ok, text, data)`; a refusal is `ok: false` with the reason in `text`.

## Three libraries: `group`

Every item has a top-level `group`:

| group | what | `type` |
|---|---|---|
| `finishes` | every material: built-in, the owner's, AI-made ("AI ..."), colours, textures, metals, glass, fabric, paint, plaster, stone, tile, wood | `material` |
| `construction` | treatments (feature walls, panelling, partitions, ceilings) and the owner's models filed as `door window stairs railing column beam moulding` (and the four treatment categories) | `treatment`, or `furniture` with a construction `category` |
| `furniture` | furniture, decor, lighting, sanitary ware and fixtures, appliances | `furniture` |

`assets_list` args: `group` (`finishes|construction|furniture`), plus the old `type room category colour source search sort favourites limit offset`,
and `refresh: true` (re-read the engine's finishes), `auto: false` (do not queue missing previews).
Result adds: `groups` `{finishes: n, construction: n, furniture: n}` (tab counts: before the group, room, category and colour filters),
`previews` (per group and `all`: `total ready rendering missing failed`), `facets.group`, `vocabulary.groups`,
`vocabulary.group_categories` (category chips per tab). When `group` is given, `facets` and `total` are of that group.

**UI contract (tabs):** three tabs Finishes | Construction | Furniture, each with its count from `groups`; every list call passes the tab's `group`.
Finishes tab: one grid, every card is the same board + sphere picture. Category chips from `vocabulary.group_categories[group]`.

## Item fields (new)

`group`, `preview`, `thumb`, and for the owner's furniture (`source: "mine"`, has `path`):
`size_mm` (W, D, H mm = X, Y, Z of the model: the owner's size when set, else the model's own), `base_size_mm` (the model's own), `size_set` (bool),
`lock_proportions` (bool), `materials` (`{slot name: finish id | [r,g,b]}`), `variant` (bool: a variant file exists).

`preview`: `ready` (thumb shown) | `rendering` (queued or being drawn; a ready one may be drawn again) | `missing` | `failed`.
`thumb` is a `file:///` URL only when the studio render exists; otherwise `null`: **show a placeholder** (never a flat colour, never SketchUp's own
thumbnail). Previews are queued automatically (listing, adding, editing), in the background: finishes in Blender (own process), the rest in small
SketchUp batches while no drawing tool is active. The panel only has to poll `assets_list` (or `assets_thumbs`) every 2 to 3 s while `previews.all.rendering > 0`
and replace placeholders when `thumb` appears. Every picture is square 512 px.

## Actions

| action | args | result |
|---|---|---|
| `assets_list` | see above | `items[]` (page), `total`, `offset`, `limit`, `facets`, `groups`, `previews`, `folder`, `engine_error`, `vocabulary` |
| `assets_thumbs` | `ids[]`, `group`, `rebuild` (bool: draw again), `limit` (SketchUp pictures per call, default 12, max 40), `budget_s` | `built[]` `{id, thumb}`, `failed[]` `{id, reason}`, `remaining` (SketchUp pictures left), `left_ids`, `queued` (sent to Blender now), `pending` (in Blender), `blender` (bool), `suspect` (id => reason, blank pictures), `summary` (as `previews`), `no_picture`, `seconds`. Finishes are queued all at once; poll until `remaining == 0` and `pending == 0`. |
| `assets_materials` | `id` | `editable` (false for built-in items: `slots: []`), `base_size_mm`, `size_mm`, `size_set`, `lock_proportions`, `variant`, `limits {size_min_mm 10, size_max_mm 10000, scale_min 0.02, scale_max 50}`, `slots[]` `{slot, rgb, textured, faces, share (% of surface), replaced_by: null \| {id, name} \| {rgb}}` |
| `assets_update` | `id` and any of: `name room category favourite remove`; **`size_mm [w, d, h]`** (null keeps one) or `width_mm depth_mm height_mm`; `proportional` (bool, stored); `reset_size`; **`materials {slot: finish id \| [r,g,b] \| null}`**; `reset_materials` | `item` (public fields, fresh), text. Size and materials only for `source: "mine"` with a `path`. |
| `assets_use` | `id`, `target`, `mode` | an owner's piece is placed with its variant (size and materials set in the drawer), click to place. A built-in template (`tpl:`) is built by the engine at its standard size and placed the same way (click). A finish (no `target.room_id`): `mode` `selection` (default) paints the selected faces, or every face inside a selected group / component (nested ones made unique first, so other copies keep their look); `mode: "replace"` takes the material of the selected face (else the one covering most of the selected object) and puts the finish in its place on every face, group and component of the model. One undo step each. Data: `applied`, `material`, `count`, `replaced` |
| `assets_add_material` / `assets_add_furniture` / `assets_import_folder` | as before | the result has `thumb: null`, `preview: "rendering"`; the 3D preview is queued; no flat swatch, no SketchUp thumbnail |

Validation (`ok: false`, text says why): each dimension 10 to 10000 mm; at most 50x bigger or 50x smaller than the model; numbers only;
`size_mm` needs 3 entries; unknown slot name (the text lists the slots); a finish id that is not a `fin:` / `mat:` material of the library;
`proportional` with one dimension given scales the other two by the same ratio (computed from the current size).

## Drawer contract (furniture of the owner)

1. Open the drawer: call `assets_materials {id}` (loads the model once, 1 to 2 s; show a spinner).
2. **Size**: three number fields W, D, H (mm) filled from `size_mm`; a lock toggle (`lock_proportions`); the model's own size shown as a hint with a
   "reset size" button (`reset_size`). On change (blur or Enter): with lock on, send only the changed field as `size_mm` with `null` for the others and
   `proportional: true`; with lock off, send the changed field only (others `null`). Show the returned `item.size_mm`.
3. **Materials**: one row per `slots[]` entry: swatch from `rgb` (or a texture mark), the slot name, the share, and a "replace" button opening the
   finishes library (`assets_list {group: "finishes"}`, the same cards as the Finishes tab). Choosing a finish sends `assets_update {id, materials: {<slot>: <finish id>}}`;
   "original" sends `{<slot>: null}`; "reset all" sends `reset_materials: true`. A row with `replaced_by` shows the finish name. `(default)` is the surface with no material.
4. After each `assets_update` the preview is drawn again from the variant: the returned `item.preview` is `rendering` and `thumb` is `null`; show the
   placeholder on the drawer picture and card, poll `assets_list` / `assets_thumbs {ids: [id]}` every 2 s until `preview == "ready"`, then show the new `thumb`.
5. The values are the piece's defaults: `assets_use` and placing from the library use them. The owner's .skp is never changed: the variant is a separate
   file in `<library>/_assets/variants/`; a reset removes it.

Not covered: built-in furniture templates (`tpl:`) and fixtures take their size from the engine (`design_furniture` params), so the drawer shows no size or
slot editing for them (`editable: false`): the drawer says so and points to Properties (place the piece, select it, change its size and materials there).
Replacing a material paints the faces with the finish's colour or texture at SketchUp's default texture mapping.

## The screen (panel.js `#assets-root`, built 2026-11-15)

- Three library tabs at the top, **Finishes | Construction | Furniture**, each with its count (`groups`); the tab is remembered. Every `assets_list` call passes the tab's `group`.
- The tree on the left shows only the open tab's categories (finish types with colour dots; construction kinds; furniture by room with each room's categories, lighting, decor) plus My: favourites, Mine (uploads), recently used.
- Toolbar: search, sort (name, room, category, colour, size, recently used, favourites first), colour filter, All / Built-in / Mine, favourites only, card size, Add.
- Cards show the studio preview only. Without one: a "Rendering preview…" placeholder (a finish's colour as a dot), never a flat swatch or a SketchUp thumbnail. A progress line above the grid ("Studio previews: 85 of 90 ready, 5 being rendered…") shows while any is queued; the page asks `assets_thumbs` (the cards in view first) every 2 s and swaps each picture in; it stops after 6 rounds with nothing moving.
- After a renderer change (`ThumbRender::VERSION`) every older picture stays shown and is redrawn by itself in the background (`ensure_previews` queues the stale ones).
- Drawer, owner's piece: W / D / H (mm) with "Keep proportions", "Reset to the model size", the model's own size, the material slots with Replace (the finishes library as preview cards with a search), Original, "Put every original material back"; the picture goes back to the placeholder and returns when redrawn; "Place in the model" uses the edit.
- Drawer, finish: "Apply to the selection" and "Replace everywhere" (`assets_use` `mode`).

## Previews: what the studio hides (thumb_render.rb `core_box`, `hide_junk`)

At every depth of a library model: `Sketchup::Image` (logos, reference photos), text, dimensions, section planes, guides, renderer
lights (V-Ray sphere lights draw as balls), scale figures (1.4 to 2.1 m, square footprint, dressed: skin / hair / shirt materials).
At the top level also: ground or backdrop sheets (one or two flat faces over 2 m), parts named as people / logos, and parts far from
the piece (the piece is the biggest cluster of parts by faces, not the single biggest part). A material showing a renderer's
placeholder texture (V-Ray Texture Helper) is drawn plain. The picture is cropped to the piece's 3D box as projected by the camera
(never from pixel colours: white cabinets on the pale backdrop were cut in half). Tinted weaves (rough_linen) use the texture's grain
only, around the finish colour (the texture itself is blue).

Sizes: an owner's piece is measured by the same core box (the piece without a stray figure, ground sheet or far-off copy in its
file), for the library size, the drawer's "model's own size" and the variant's scaling (`ThumbRender.core_box`). A variant is
saved with that junk hidden. Search treats `_` as a space (`pavone_chair` finds "pavone chair").

## Proof (2026-11-15)

Test: `A:\SKETCHUP\FurniMaker\review\assets_panel_test.rb` (result `assets_panel_result.json`; quick loop without the house:
`assets_drawer_debug.rb`). It drafts a 2BHK with `ai_plan`, opens the real panel and drives its own controls (tabs, search,
Mine, sort, cards, drawer fields, Replace, Place, Apply, Replace everywhere, Properties fields and buttons), then reads the page,
the model (faces' materials, bounds, UVs) and the disk (MD5 of the original, the variant file). Contact sheets of every preview:
`A:\SKETCHUP\FurniMaker\review\assets_proof\` (`assets_sheets.py <items.json> <dir> <tag>`).
