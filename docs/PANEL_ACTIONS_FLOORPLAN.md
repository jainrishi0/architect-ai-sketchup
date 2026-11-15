# Panel actions: floor plan screen

Code: `extension/architect_ai/floorplan.rb` (`ArchitectAI::Floorplan`, wrappers in `ArchitectAI::Actions`).
The six actions still have to be registered in `Actions::PUBLIC` (and in the MCP list if wanted), and the file
required from `main.rb`: it does not register itself.

Engine side: `engine/architect_engine/plan_edit.py` (new operations `window`, `heights`, door `add` / `remove`,
operations given as data through `ops`) and `server.py` (`ai.plan_edit` accepts `ops`). Tests:
`engine/tests/test_floorplan_ops.py`.

Status: the engine part is tested (12 tests, and a two-storey house was built engine-side at changed heights).
The Ruby file is written and read through, **not yet run in SketchUp and not syntax-checked by Ruby** (no Ruby on this
machine outside SketchUp). Run the test script at the end before building the screen on it.

Every action answers `done.call(ok, text, data)`. `ok` false means nothing changed; `text` says why. Lengths are
millimetres unless the key ends in `_ft`, `_m2` or `_ft2`.

## How a change is made

A plan change is never drawn in SketchUp directly. The engine writes the next plan version (a `v<n>` folder beside
the plan, checked against every planning rule: a change that breaks a rule is refused with the rule), and that version
is built with `House.plan_use`: the whole house is replaced in **one undo step**, with the build's QA result. This is
the same path as a plan edit in words (`plan_edit`).

Only a house **drafted from a brief** has an editable plan (`editable: true`). A house built from a drawing can be
read (`floor_info`), made transparent (`floor_opacity`) and given false ceilings (`floor_set` with `ceiling_mm`), but
its plan tools, room height and slab cannot be changed.

## 1. `floor_info {}`

Reads only. Works without a house.

```json
{
  "has_house": true,
  "editable": true,
  "heights_scope": "house",
  "limits": { "room_height_mm": [2400, 4500], "slab_mm": [100, 300], "ceiling_min_mm": 2400, "ceiling_drop_mm": [100, 600] },
  "opacity": { "walls_pct": 100, "floors_pct": 100 },
  "storeys": [
    {
      "index": 0,
      "name": "Ground",
      "level_mm": 0, "level_ft": 0.0,
      "room_height_mm": 3000, "room_height_ft": 9.84,
      "ceiling_mm": 2780,
      "slab_mm": 200,
      "total_height_mm": 3200, "total_height_ft": 10.5,
      "rooms": [
        { "id": "G-R1", "name": "Master bedroom", "type": "bedroom", "area_m2": 22.23, "area_ft2": 239.3,
          "width_mm": 4810, "depth_mm": 4735, "ceiling_type": "cove", "ceiling_mm": 2780, "plan_id": "BRM" }
      ],
      "interior_area_m2": 174.6, "interior_area_ft2": 1879.4,
      "built_up_m2": 195.2, "built_up_ft2": 2101.1
    }
  ],
  "totals": {
    "storeys": 2, "rooms": 29,
    "interior_area_m2": 331.2, "interior_area_ft2": 3565.0,
    "built_up_m2": 390.4, "built_up_ft2": 4202.2,
    "building_height_mm": 6400, "building_height_ft": 21.0
  }
}
```

- `room_height_mm`: floor to slab soffit. `total_height_mm`: room height + the slab over it.
- `heights_scope` is always `"house"`: the engine has **one room height and one slab for all storeys**.
- Storey `ceiling_mm`: the false / cove ceiling level most of its rooms have, `null` when every room is a flat soffit.
  Room `ceiling_type`: `flat` | `false` | `cove`; room `ceiling_mm` is `null` for `flat`. For `cove` it is the level of
  the perimeter ring (the centre is raised).
- `width_mm` / `depth_mm`: the room outline's extent along x (east-west) and y (north-south).
- `plan_id`: the room's key in the drafted plan (`null` for a house built from a drawing). `plan_tool_apply` takes
  either id.
- `built_up_m2`: the plan's outline to the outside of its 230 mm outer walls (bays and balconies not counted);
  `null` for a house built from a drawing. `building_height_mm`: ground floor level to the top of the roof slab
  (parapet not counted). Any of these is `null` when the house does not carry the value.
- `opacity`: the last `floor_opacity` setting. A rebuild makes new materials, so set it again after a plan change.
- Without a house: `has_house: false`, `editable: false`, `storeys: []`, `totals: null`.

## 2. `floor_set {storey, room_height_mm?, slab_mm?, ceiling_mm?}`

`storey`: a name from `floor_info` or its `index` (default 0; the digits as a string, `"1"`, are taken as the index
when no storey has that name). At least one of the three values. A value that is not a finite number is refused:
`"<key>: a number is needed"` (the same in `floor_opacity` and `plan_tool_apply`).

| Value | Limits | Path | Applies to |
|---|---|---|---|
| `room_height_mm` | 2400..4500 | plan operation `heights` -> next plan version -> build | **every storey** |
| `slab_mm` | 100..300 | the same | **every storey** |
| `ceiling_mm` | 2400 and up, 100..600 below the slab, or the room height itself for no false ceiling | design: a `false` ceiling in each room of the storey -> `House.rebuild_all` | the named storey (shafts and garages keep their soffit) |

Refused (ok false, nothing changed) when: a value is outside its limits; the house has no editable plan (room height /
slab: `data.missing` says what); a lower room height leaves no lintel over the plan's openings (windows, open passages
and bays stand up to 2400 mm high, so a plan with them needs 2550 mm); a taller storey would give the stair risers
over 190 mm.

Room height / slab and a ceiling in the same call are **two builds and two undo steps** (plan version, then design).
Each alone is one.

Result `data` (the build result plus):

```json
{
  "applied": ["room height 3000 -> 3300 mm, slab 200 -> 150 mm on every storey (3450 mm floor to floor)"],
  "version": 3,
  "folder": "C:/.../drafted_plans/20261115-101500/v3",
  "checks_passed": 41, "checks": 42, "failing": ["toilet: not seen from the dining table"],
  "parts": 871, "rooms": [], "design": {}, "choices": [],
  "validation": { "rules": 30, "pass": 24, "fail": 6, "by_severity": { "warn": 4, "info": 2 } },
  "floor_info": { "...": "as floor_info returns" }
}
```

`applied`, `version`, `folder`, `checks*`, `failing` are there only when the plan changed (room height / slab).
On a refusal from the engine: `{ "refused": [{ "text": "...", "why": "..." }], "questions": [], "validation": {}, "floor_info": {} }`.
When the values are already what the storey has: ok true, `text` "Nothing to change ...", `data.floor_info` only.

## 3. `floor_add {where: "above" | "below", confirm?}`

`above`: the planner places the stair and all floors together, so a storey is added by drafting the plan again from the same
brief with one more floor (at most 3). The first call (no `confirm`) answers `ok false`, `data.needs ["confirm"]`,
`data.redraft true`, `floors_now`, `floors_then` and the text explaining it: show it and ask. The second call with
`confirm: "yes"` re-drafts and rebuilds the house in one undo step (edits made since the first draft are replaced);
`data` then carries what `ai_plan` returns plus `redrafted true` and `floors`.

`below` (a basement or stilt floor) is `ok false` with `available false`: not built.

## 4. `floor_opacity {walls_pct?, floors_pct?, reset?}`

Sets the alpha of the materials on the wall parts (`walls_pct`) and on the floor finishes and slabs
(`floors_pct`), 0..100 (100 = opaque). A value left out keeps its last setting. `reset: true` (or both back at 100)
restores every material's own alpha. The originals are kept in the model's `architect_ai` attribute dictionary
(`floorplan_opacity`). The plan, the design and the house attributes are not touched. One undo step.

It is not view only: it edits the model's materials, so the setting **stays in the saved model until Reset** (the
text says so, `persists` is true). Only a material carried by wall parts alone, or by floor parts alone, is changed;
one that furniture, the other kind or anything else in the model also carries is left as it is and counted in
`skipped_shared`. `materials` counts the ones changed.

```json
{ "walls_pct": 40, "floors_pct": 100, "materials": { "walls": 9, "floors": 6 } }
```

Known limit: a material is shared by everything painted with it, so a wall paint also used on a ceiling or a lintel
turns transparent there too.

## 5. `plan_tools {}`

```json
{
  "has_house": true,
  "editable": true,
  "why_not_editable": null,
  "groups": ["Draw room", "Doors and windows", "Structures"],
  "tools": [
    {
      "id": "door", "group": "Doors and windows", "label": "Door",
      "variants": [
        { "id": "single", "label": "Single door", "available": true, "why_not": null },
        { "id": "double", "label": "Double door", "available": true, "why_not": null },
        { "id": "sliding", "label": "Sliding door", "available": true, "why_not": null },
        { "id": "unequal_double", "label": "Unequal double door", "available": true, "why_not": null },
        { "id": "frame", "label": "Door frame", "available": true, "why_not": null }
      ],
      "needs": ["room_id", "wall"],
      "optional": ["offset_mm", "width_mm", "to_room_id"],
      "available": true, "why_not": null
    }
  ]
}
```

`available` says whether the engine can build it; show `false` as "Soon" with `why_not` as the tooltip. A variant has
its own `available`. When `editable` is false no tool can run on this house (`why_not_editable` says why).

| id | group | variants (available) | variants (Soon) | needs | optional |
|---|---|---|---|---|---|
| `wall_straight` | Draw room | (none) | | room_id, wall | depth_mm, width_mm, door |
| `room_rect` | Draw room | (none) | | room_id, wall, depth_mm, use | width_mm, door |
| `external_area` | Draw room | `balcony` | | room_id | wall, depth_mm, width_mm |
| `wall_move` | Draw room | (none) | | room_id, wall, offset_mm | |
| `corner_cut` | Draw room | (none) | | room_id | corner, size_mm |
| `door` | Doors and windows | `single`, `double`, `sliding`, `unequal_double`, `frame` | | room_id, wall | offset_mm, width_mm, to_room_id |
| `door_edit` | Doors and windows | `widen`, `move`, `remove` | | room_id | to_room_id, width_mm, wall, offset_mm |
| `window` | Doors and windows | `linear`, `french`, `bay`, `curved` | | room_id | wall, offset_mm, width_mm, depth_mm, sill_mm, height_mm |
| `window_edit` | Doors and windows | `resize`, `move`, `remove` | | room_id | wall, width_mm, offset_mm |
| `opening` | Doors and windows | `open_wall`, `door_opening`, `custom`, `window_opening` | | room_id, wall | to_room_id, offset_mm, width_mm, sill_mm, height_mm |
| `column` | Structures | (none) | | room_id | corner, wall, offset_mm, size_mm, grid_mm |
| `beam` | Structures | `wall`, `columns` | | room_id, wall | offset_mm, width_mm, size_mm, depth_mm |
| `staircase` | Structures | `u`, `straight`, `l`, `spiral` | | | floor, confirm |
| `flue` | Structures | (none) | | room_id, corner | size_mm |
| `partition` | Structures | `glass`, `timber`, `slats`, `remove` | | room_id, wall | to_room_id, door |
| `niche` | Structures | (none) | | room_id, wall | offset_mm, width_mm, height_mm, sill_mm, depth_mm |

## 6. `plan_tool_apply {tool, variant?, room_id?, wall?, offset_mm?, width_mm?, depth_mm?, size_mm?, sill_mm?, height_mm?, grid_mm?, use?, corner?, to_room_id?, door?, floor?}`

- `tool`, `variant`: ids from `plan_tools`. Without `variant` the tool's first one is used.
- `room_id`: a room id from `floor_info` (`G-R3`) or its `plan_id`. `to_room_id`: the room on the other side, in place
  of (or with) `wall`.
- `wall`: `n` | `e` | `s` | `w` (the plan's north is +y).
- `offset_mm`: for doors and windows, the opening's **centre along the wall, measured from the room's west end (n / s
  walls) or south end (e / w walls)**; left out, the engine takes the middle of the widest clear stretch.
  For `wall_move`: how far the wall moves, + outwards (the room grows), - inwards.
  For `door_edit` `move`: how far the door moves towards `wall` (a direction along its wall).
- `floor`: the storey index, only for tools without a room (`staircase`).

What each tool does with the fields:

| tool / variant | fields | notes |
|---|---|---|
| `door` `single` | room_id, wall, width_mm (700..1250, default 900), offset_mm | an inner wall: a door to the room across it (opens into `room_id`); an outer wall: a door to the outside. Refused when the two rooms already have a door or are open to each other |
| `door` `double` | the same, width_mm 1300..1800 (default 1500) | built as a pair of leaves |
| `door_edit` `widen` | room_id, width_mm (700..1800), to_room_id when the room has several doors | |
| `door_edit` `move` | room_id, wall (direction), offset_mm (distance) | |
| `door_edit` `remove` | room_id, to_room_id when the room has several doors | refused when a room would be cut off |
| `window` `linear` | room_id, wall (an outer wall; default: the outer wall with the fewest windows), width_mm (default 1200, 450 and up), offset_mm | sill and head are the plan's usual ones: the engine builds every window at the house's sill and head, so `sill_mm` / `height_mm` are **not** taken |
| `window` `bay` / `curved` | room_id, wall, depth_mm (default 750 / 900), width_mm (default 2700) | replaces the windows on that stretch |
| `window_edit` `resize` | room_id, width_mm, wall when the room has windows on several walls | keeps its centre |
| `window_edit` `move` | room_id, offset_mm, wall as above | |
| `window_edit` `remove` | room_id, wall as above | refused when the room would lose its daylight |
| `opening` `open_wall` | room_id, wall or to_room_id | the wall between two rooms comes out (one L-, T- or plain-shaped space); baths and private / public pairs are refused |
| `external_area` `balcony` | room_id, wall (outer), depth_mm (default 1500), width_mm (default 3600) | adds a glazed door onto it |
| `wall_move` | room_id, wall (an inner wall), offset_mm | the rooms across the wall give or take the space |
| `corner_cut` | room_id, corner (`ne` `nw` `se` `sw`, an outer corner of the building), size_mm (default 900) | |
| `door` `sliding` | room_id, wall, width_mm (800..1800, default 1200), offset_mm | the leaf hangs on the room's wall face and parks beside the opening, on the side with a free run of wall as long as the opening plus 50 mm (the text says which side); refused when neither side has it |
| `door` `unequal_double` | room_id, wall, width_mm (1300..1800, default 1500) | two leaves, about 65 % and 35 % of the opening |
| `door` `frame` | room_id, wall or to_room_id, width_mm (700..1800, default 1000) | an interior doorway cut through the wall, with a timber frame and threshold and no leaf; never to the outside, never for a bath or a private room with a public one |
| `window` `french` | room_id, wall (outer), width_mm (1200..2400, default 1500), sill_mm (100..450, default 300), height_mm (default: head at 2100) | a timber pair of divided lights; it has its own sill and head (the other windows keep the house's) |
| `opening` `door_opening` | room_id, wall or to_room_id, width_mm (700..1800, default 1000) | like `door` `frame` without the frame: the wall is cut through, lintel above |
| `opening` `window_opening` | room_id, wall (outer), width_mm (450..3000, default 1200), sill_mm (default 900), height_mm (default: head at 2100) | an unglazed cut: sill wall below, lintel above, no frame or glass. The daylight check counts it as glazing |
| `opening` `custom` | the same, with height_mm (default sill 900) | the same cut with its own sill and height; refused when the head leaves under 250 mm of lintel below the slab, or the height is under 600 mm |
| `column` | room_id and (corner `ne` `nw` `se` `sw`, or wall + offset_mm along it), size_mm (230..600, default 300), grid_mm (snap of the position, default 50) | a free RCC column at the wall corner or point; on an outer wall it stands flush with the outer face. Refused when it would stand in a door, window, opening, the stair or furniture, or on a column the engine placed already |
| `beam` `wall` | room_id, wall, offset_mm + width_mm (start and length along the wall; default the whole wall), size_mm (section width, 150..450, default the wall's), depth_mm (200..600, default 300) | an RCC beam under the slab along the wall. Refused when it would hang below the head of a door, window or opening it crosses. As wide as its wall it is flush with it; wider, it shows as a downstand |
| `beam` `columns` | room_id, wall, size_mm, depth_mm | the same over the whole wall, only when a column stands at both ends (add them with `column`) |
| `flue` | room_id, corner (inside that room's corner), size_mm (clear side, 200..900, default 300) | a shaft with 115 mm brick walls in the same place on every storey, with the slabs and the roof slab cut through it. Refused when it would not stand inside one room on every storey, or touches a door, window, column, beam, furniture or the stair |
| `wall_straight` | room_id, wall, depth_mm (the new wall's distance from that wall; default half the room), width_mm (its door), door (`hinged` default, `sliding`, or `open` = no door) | a new 150 mm wall parallel to that wall: the strip beside it becomes a second room ("name 2", same kind). Each part is at least 1200 mm. Doors, windows, bays and furniture stay where they are: a new wall that would cross one is refused |
| `room_rect` | room_id, wall, depth_mm, use (`store` `study` `bedroom` `utility` `pooja` `gym` ...), width_mm, door | the same cut; the strip becomes a room of that use. The entrance, a room with a partition, an acoustic wall or a shaft keeps its shape |
| `niche` | room_id, wall, offset_mm (centre along the wall; default the middle of the widest clear stretch), width_mm (200..1500, default 600), height_mm (200..1500, default 900), sill_mm (>= 300, default 900), depth_mm (60..250, default 100) | a furred niche: four plasterboard-on-frame pieces (sill block, head block, two 100 mm jambs) built out from the wall face; the wall behind is not cut. Refused within 300 mm of a corner, 100 mm of an opening, on a bay wall, over a column or shaft, or with furniture against it (sill under 1000 mm) |
| `staircase` | variant, confirm | with a stair in the plan: the stair type in its stair room (refused when it does not fit). On a plan **without** one a stair needs another storey, so the plan is **drafted again from the same brief with one more floor** (the planner places stair core, stacked walls and slab opening together; at most 3 floors). The first call answers ok false with `data.redraft true`, `needs ["confirm"]` and the text saying so; show that text and ask; the second call with `confirm: "yes"` re-drafts and rebuilds the house (one undo step; edits since the first draft are replaced). `data.redrafted true`, `data.floors` |
| `partition` `glass` / `timber` / `slats` | room_id, wall or to_room_id, door (`hinged` \| `sliding` \| `open`) | the wall between two rooms becomes a partition |
| `partition` `remove` | room_id, wall or to_room_id | the opening stays open |

Result `data` when it worked (ok true): the same as `floor_set` after a plan change (`applied`, `version`, `folder`,
`checks_passed`, `checks`, `failing`, `parts`, `rooms`, `design`, `choices`, `validation`, `floor_info`). `text`
is the engine's sentence plus the build summary, for example
`"D-BR2-2: a 900 mm door in the S wall of Bedroom 2, from Master bedroom. Plan tool: Door (Single door): 871 parts; ... (Ctrl+Z to undo)"`.

When refused (ok false): `text` is the reason (the planning rule it would break, a question such as
"Which window of Master bedroom? Name its wall: E, S", a missing field, or the "Soon" reason), and `data` holds
`refused` / `questions` from the engine, or `{ "available": false }`, or `{ "needs": [...] }`, plus `validation` and
`floor_info` when the engine was asked.

## Nothing is shown as "Soon"

Every tile in `plan_tools` is available. The tiles that cannot be built properly were taken out: arc wall, L-shaped and U-shaped
windows, floor opening and bay window sill (a bay has its own sill). `floor_add {where: "above"}` re-drafts the plan from the
same brief with one more floor, with the same `confirm: "yes"` step as the staircase (`data.needs ["confirm"]` first);
`where: "below"` (a basement or stilt floor) is still refused with its reason: it is an action, not a tile. Room height and slab
are per house, not per storey, and cannot be changed on a house built from a drawing.

Unglazed openings (window opening, custom opening; doorways are passages) are not glazing: `Plan.glazed()` leaves them out of the
daylight and ventilation checks and the schedule entry has `glazed: false` (`validation.glazed_windows(report)` returns the glass
only: use it in any daylight or ventilation sum over a report). A bedroom or bath keeps a door even when it is open to another
room; a living room, bedroom or kitchen keeps a window even when it has a bay.

The plan drawing (`plan.svg`) shows columns (solid), beams (dashed), flues (walled box with a cross) and niches.

How the new tools are kept: `Plan.extras` in plan.json (`posts`, `beams`, `dstyle`, `wstyle`, `pframes`, `flues`), turned and
mirrored with the plan, built by `cad_house.py` (columns and shaft walls as wall hatch, beams under the slab, door and window
styles from `openings.py`, slabs cut at the shafts). The operations are in `plan_features.py`; each goes through the same plan
checks as every other edit and nothing it does moves or removes an existing wall, door, window, beam or column.

## SketchUp test script (Ruby console, on a house already built from a brief)

```ruby
A = ArchitectAI::Actions
show = lambda { |name| lambda { |ok, text, data| puts "#{name}: #{ok} | #{text}"; $fp = data if data } }

A.floor_info({}) { |ok, text, d| puts "floor_info: #{ok} | #{text}"; $info = d }
puts $info['storeys'].map { |s| "#{s['name']}: room #{s['room_height_mm']} slab #{s['slab_mm']} ceiling #{s['ceiling_mm'].inspect} #{s['rooms'].size} rooms" }
puts $info['totals'].inspect

A.plan_tools({}) { |ok, text, d| puts "plan_tools: #{ok} | #{text} | editable #{d['editable']}"; puts d['tools'].map { |t| "#{t['id']}: #{t['available'] ? 'ok' : 'Soon'}" }.join(', ') }

A.floor_opacity({ 'walls_pct' => 35 }, &show.call('opacity 35'))    # walls turn see-through
A.floor_opacity({ 'reset' => true }, &show.call('opacity reset'))  # and back

A.floor_add({ 'where' => 'above' }, &show.call('floor_add'))        # ok false, with the reason

# the next two rebuild the house (a job each: wait for the first to finish before running the second)
bed = $info['storeys'][0]['rooms'].find { |r| r['type'] == 'bedroom' }
A.plan_tool_apply({ 'tool' => 'window', 'variant' => 'linear', 'room_id' => bed['id'], 'width_mm' => 900 }, &show.call('window'))
# a door: pick a wall with a room behind it; a refusal names the rule (try another wall)
A.plan_tool_apply({ 'tool' => 'door', 'variant' => 'single', 'room_id' => bed['id'], 'wall' => 's', 'width_mm' => 900 }, &show.call('door'))

A.floor_set({ 'storey' => 0, 'slab_mm' => 150 }, &show.call('floor_set slab'))
A.floor_set({ 'storey' => 0, 'ceiling_mm' => 2700 }, &show.call('floor_set ceiling'))
# after each: $fp['floor_info']['storeys'][0] shows the new values; Ctrl+Z takes one step back
```
