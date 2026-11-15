# Inspiration library: panel actions (`presets_*`)

Code: `extension/architect_ai/presets.rb` (`ArchitectAI::Presets`, wrappers in `ArchitectAI::Actions`).
Engine check of the built-in presets: `engine/tests/test_presets_builtin.py`.

Every action answers `done.call(ok, text, data)`. `ok` is `true` or `false`, `text` is one message for the owner,
`data` is the JSON below (absent on some refusals). A refusal is `ok: false` with the reason in `text`.

## The preset object

```json
{
  "id": "living_japandi_calm",
  "name": "Japandi calm living",
  "room_type": "living",
  "style": "japandi",
  "source": "builtin",
  "kind": "text",
  "image": null,
  "prompt": "Japandi calm look in this room: light oak plank floor, limewash feature wall, oak slats ceiling, warm dim light.",
  "palette": ["#ded6c8", "#c4a47c", "#c29e70"],
  "description": "walls limewash plaster; floor light oak planks; feature wall limewash plaster; slats ceiling; 2700 K dim light; japandi furniture style",
  "concept": "japandi_calm"
}
```

| field | built-in (`source: "builtin"`) | the owner's (`source: "mine"`) |
|---|---|---|
| `kind` | always `"text"` | `"photo"` or `"moodboard"` |
| `image` | always `null`: draw a colour card from `palette` | `file:///...` URL, or `null` when the file is gone |
| `palette` | 2 to 4 hex colours: walls, floor, feature wall, ceiling feature (the finishes the engine plans) | `[]` |
| `prompt` | the design text | `null` |
| `style` | engine furniture style (`contemporary`, `industrial`, `japandi`, `modern`, `neoclassical`, `scandinavian`) | the owner's note, may be `""` |
| `concept` | engine concept id | absent |
| extra | none | `path` (absolute), `file`, `in_place` (bool), `exists` (bool), `added` (`"2026-11-15 14:02"`) |

Room types (`room_type`): `living`, `bedroom`, `kitchen`, `bathroom`, `dining`, `kids`, `office`, `balcony`, `prayer`.
A room of the house fits a room type by its engine type or by a word in its name: `kids` fits every bedroom,
`office` fits `study`, `balcony` and `prayer` fit the generic type `room` and names such as Balcony, Terrace, Pooja.

## `presets_list`

Args (all optional): `{ "room_type": "bedroom", "source": "builtin" | "mine", "q": "oak" }`

```json
{
  "presets": [ { "...preset object..." } ],
  "total": 35,
  "room_types": [ { "id": "living", "label": "Living room", "count": 5 } ],
  "rooms": [
    { "id": "G-R3", "name": "Master Bedroom", "type": "bedroom", "storey": "G", "area_m2": 14.2,
      "references": [], "photos": 0, "moodboards": 0, "preset_types": ["bedroom", "kids"] }
  ],
  "house": true,
  "kinds": ["photo", "moodboard"],
  "max_image_mb": 12,
  "folder": "A:/SKETCHUP/ArchitectAI Models/_presets"
}
```

- `presets`: at most 300; `total` is the number before that cap.
- `room_types`: always all nine, with `count` after the `source` and `q` filters and before the `room_type` filter (use it for tabs).
- `rooms`: the same objects as `room_refs_list` plus `preset_types`; `[]` and `house: false` when no house is built (the list still works).
- Refusals: unknown `room_type`, unknown `source`.

## `presets_add`

Args: `{ "paths": ["C:/x/a.jpg"], "room_type": "bedroom", "kind": "photo" | "moodboard", "name": "Hotel suite", "style": "warm, walnut" }`

`room_type` and `kind` are required. `name` and `style` are optional (several paths with a name become `name 1`, `name 2`).
Without `paths` the file dialog opens for one image. The images are copied to `<Models.root>/_presets/<room_type>/`.
Each path: JPG, PNG, WebP or BMP, must exist, not empty, at most 12 MB; at most 40 paths per call, 600 presets in all.

```json
{
  "added": [ { "...preset object, source mine, in_place false..." } ],
  "refused": [ { "path": "C:/x/b.txt", "reason": "not an image (JPG, PNG, WebP, BMP)" } ],
  "room_type": "bedroom",
  "kind": "photo",
  "picked": false
}
```

`ok` is `true` when at least one image was added. Dialog closed: `ok: false`, `text: "No image chosen"`, `data: { "picked": true }`.

## `presets_import_folder`

Args: `{ "path": "A:/SKETCHUP/References/Bedrooms", "room_type": "bedroom", "kind": "photo", "style": "" }`

Only `path` is required. The folder is read with its sub-folders; nothing is copied and nothing is written into the
folder: the absolute paths go into the private index. Without `room_type` each image takes the room type its folder or
file name says (kids, prayer, balcony, bathroom, kitchen, dining, living, bedroom, office); an image whose name says
none is refused. Without `kind`: `moodboard` when the name says mood, board, palette or swatch, else `photo`.
At most 200 images per call (`truncated: true` when the folder holds more: call again for a sub-folder).

```json
{
  "added": [ { "...preset object, source mine, in_place true..." } ],
  "refused": [ { "path": "A:/.../x.jpg", "reason": "already in the library" } ],
  "refused_count": 1,
  "folder": "A:/SKETCHUP/References/Bedrooms",
  "truncated": false,
  "in_place": true
}
```

`refused` holds the first 50; `refused_count` is the full number.

## `presets_remove`

Args: `{ "id": "mine_0a1b2c3d4e5f" }`

```json
{ "removed": "mine_0a1b2c3d4e5f", "file_deleted": true, "path": "A:/.../_presets/bedroom/ab12cd34ef_suite.jpg", "in_place": false }
```

Only the owner's presets. A copy inside `_presets` is deleted (`file_deleted: true`). An image registered in place is
the owner's original: its entry is removed and the file is never touched (`file_deleted: false`).
Refusals: built-in id (`"Built-in presets cannot be removed"`), unknown id, missing id.

## `presets_apply`

Args: `{ "id": "bedroom_japandi_rest", "room_id": "G-R3", "all_of_type": false, "force": false, "apply": true }`

- `room_id` (one room) or `all_of_type: true` (every room that fits the preset room type).
- `apply: false` is a preview: nothing changes.
- A room of another type is refused unless `force: true`.

What runs:

| preset kind | path | time |
|---|---|---|
| `text` | `DesignNL.run` (the `house_design` path) with the preset intent, scope = the chosen rooms; no model call; one rebuild, one undo step | seconds |
| `photo` | Room Generator (`RoomGenerator.generate_action`), room by room | minutes per room (local AI) |
| `moodboard` | `House.reference_ai` with target `room:<id>`, room by room, one rebuild each | about a minute per room (local AI) |

Result, text preset (`ok: true`):

```json
{
  "preset": { "...preset object..." },
  "kind": "text",
  "rooms": [ { "id": "G-R3", "name": "Master Bedroom", "type": "bedroom" } ],
  "forced": false,
  "mismatch": [],
  "applied_now": true,
  "applied": [
    { "room_id": "G-R3", "name": "Master Bedroom",
      "changes": { "walls": { "before": "paint_warm_white", "after": "wallpaper_linen" },
                   "light": { "before": null, "after": { "kelvin": 2700, "level": "dim" } } } }
  ],
  "planned": [ "...the same rows; on a preview applied is [] and planned holds them..." ],
  "not_applied": [],
  "notes": ["A text preset sets finishes, ceiling, panelling, lighting and furniture style; the furniture layout and pieces stay as built"],
  "qa": { "text": "Checks: 2 failing (0 errors); 2 were failing before. None got worse. Structure unchanged (41 parts).",
          "ok": true, "failing": ["R12", "R30"], "errors": 0, "got_worse": [], "structure_changed": [], "structure_parts": 41 },
  "new_warnings": []
}
```

- `changes` keys: `floor`, `walls`, `ceiling`, `skirting`, `style`, `panels`, `lighting`, `floor_pattern`, `floor_border`, `wall_feature`, `rails`, `light`, `furniture`, `materials`. A room that already looks like the preset has no row.
- `not_applied`: sentences, one per part the engine could not do (not in the library, refused by the design check, not built yet, open question). When `ok` is `false` its first entry is `"everything: <reason>"`.
- `qa.ok` is `false` when a structural part changed (its count, or the world bounds of any part to 1 mm; `structure_changed` lists the names) or an error-level check got worse. The design path undoes a rebuild that changes a part count itself and answers `ok: false` (`"Refused and undone: ..."`); a rebuild that moved or resized a part is undone by the preset (one undo step, only when the house was rebuilt by this run), `ok: false`, and `qa.rolled_back` says whether the structure is back.
- On a preview `qa` is `{ "text": "Preview: nothing was changed, so there is nothing to check", "ok": true }`.

Result, photo or mood board preset:

```json
{
  "preset": { "...preset object..." },
  "kind": "moodboard",
  "rooms": [ { "id": "G-R3", "name": "Master Bedroom", "type": "bedroom" } ],
  "forced": false,
  "mismatch": [],
  "applied_now": true,
  "results": [
    { "room_id": "G-R3", "name": "Master Bedroom", "ok": true, "text": "...", "via": "reference_ai",
      "applied": ["walls sage_paint"], "not_applied": ["a curved ceiling"], "qa": { "...as above..." } }
  ],
  "applied": [ { "room_id": "G-R3", "name": "Master Bedroom", "via": "reference_ai", "applied": ["walls sage_paint"] } ],
  "not_applied": ["Master Bedroom: a curved ceiling"],
  "notes": [],
  "qa": { "text": "Master Bedroom: Checks: ...", "ok": true }
}
```

- `via`: `room_generator` (photo) or `reference_ai` (mood board).
- `ok` is `true` when at least one room was done; a failed room is in `results` with `ok: false` and in `not_applied` as `"<room>: not applied - <reason>"`.
- A run that changes structure (part count or world bounds) is rolled back, reported as failed, and ends the loop: the rooms after it are not run (`not_applied` lists them, `stopped_at` names the room, else `null`). A mood board rebuild is one undo step, undone only when the house was rebuilt by this run. A Room Generator run is undone one step at a time, never more steps than it committed, until the structure is as before. `results[].qa.rolled_back` is `true` when the structure is back; when it is `false` the `text` says so plainly and the model needs a look.
- One apply at a time (`"A preset is already being applied ..."`); a run whose callback never came back stops blocking after 15 minutes.
- At most 8 rooms per call for image presets.

Refusal for a wrong room type (`ok: false`):

```json
{
  "preset": { "...preset object..." }, "kind": "text",
  "rooms": [ { "id": "G-R3", "name": "Master Bedroom", "type": "bedroom" } ],
  "forced": false,
  "mismatch": [ { "room_id": "G-R3", "name": "Master Bedroom", "type": "bedroom", "preset_room_type": "bathroom" } ],
  "needs_force": true
}
```

`text`: `"Japandi spa bathroom is a Bathroom preset and Master Bedroom is a bedroom: not applied. Pass force: true to apply it anyway."`
Show it and offer one button that calls again with `force: true`.

Other refusals (no `data` or the base fields only): no house, unknown preset id, unknown room, no room fits
(`all_of_type`), image gone or too large, another preset still being applied.

## Built-in presets (35)

| room type | presets |
|---|---|
| living | Warm contemporary lounge, Japandi calm living, Modern luxury marble living, Industrial loft living, Art Deco panelled salon |
| bedroom | Japandi rest bedroom, Modern luxury suite, Scandinavian light bedroom, Classic panelled bedroom, Biophilic sage bedroom |
| kitchen | Modern Indian kitchen, Minimalist white kitchen, Scandinavian oak kitchen, Industrial loft kitchen |
| bathroom | Japandi spa bathroom, Modern luxury marble bath, Mediterranean sun bathroom, Minimalist calm bathroom |
| dining | Warm contemporary dining, Art Deco dining room, Mediterranean dining, Transitional dining |
| kids | Sage and oak kids room, Navy feature kids room, Sunny Mediterranean kids room |
| office | Minimalist focus office, Classic panelled study, Industrial studio office, Japandi quiet study |
| balcony | Green garden balcony, Mediterranean terrace, Scandinavian oak deck |
| prayer | Traditional Indian prayer room, White marble prayer room, Teak and warm light prayer room |

Each is an engine concept plus asks the engine resolves (finishes, cove or feature ceiling, panelling, pendants, track,
downlights, lamp colour and level, a plant, art or mirror). They do not add or move furniture.

## Test in SketchUp (Ruby console, a house already built)

```ruby
A = ArchitectAI::Actions
say = proc { |ok, text, data| puts ok, text; $last = data }

# 1. list
A.presets_list({}, &say)
puts $last['presets'].size, $last['room_types'].map { |t| "#{t['id']} #{t['count']}" }.join(', ')

# 2. one text preset on one bedroom: preview, then apply (one undo step)
bed = $last['rooms'].find { |r| r['type'] == 'bedroom' }
A.presets_apply({ 'id' => 'bedroom_japandi_rest', 'room_id' => bed['id'], 'apply' => false }, &say)
A.presets_apply({ 'id' => 'bedroom_japandi_rest', 'room_id' => bed['id'] }, &say)   # answers when the rebuild ends
# then: puts $last['qa']['text'], $last['not_applied'].inspect

# 3. wrong room type is refused
A.presets_apply({ 'id' => 'bathroom_japandi_spa', 'room_id' => bed['id'] }, &say)   # false, needs_force

# 4. add and remove one image preset from a temp PNG
require 'tmpdir'
png = File.join(Dir.tmpdir, 'preset_test.png')
Sketchup.active_model.active_view.write_image(png, 320, 240)
A.presets_add({ 'paths' => [png], 'room_type' => 'bedroom', 'kind' => 'moodboard', 'name' => 'Test board' }, &say)
id = $last['added'][0]['id']
copy = $last['added'][0]['path']
A.presets_remove({ 'id' => id }, &say)
puts File.file?(copy)   # false: the copy is deleted
puts File.file?(png)    # true: the source is never touched
File.delete(png)
```

Engine check (no SketchUp): `cd engine; .venv\Scripts\python -m unittest tests.test_presets_builtin`
