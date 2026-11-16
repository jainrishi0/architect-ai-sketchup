# Panel actions: object inspector and studio view

Code: `extension/architect_ai/inspector.rb` (`ArchitectAI::Inspector`, wrappers in `ArchitectAI::Actions`).
The five actions still have to be registered in `Actions::PUBLIC` (and in the MCP list if wanted): the file does not
register itself.

Status (2026-11-15): run through the real Properties screen in SketchUp 2026 by `A:\SKETCHUP\FurniMaker\review\assets_panel_test.rb`
on a library sofa placed in a 2BHK: opens by itself on selection, length field, height from floor, turn, flip, sit on the floor,
duplicate, material replace from the finishes library, texture scale (proportional) and angle change the face UVs, restore
default, hide, delete and undo (results in `assets_panel_result.json`).

Every action answers `done.call(ok, text, data)`. `ok` false means nothing changed; `text` says why. All lengths are
millimetres, all angles degrees. The object is always the **one group or component selected in SketchUp**.

## The object record

`object_selected`, `object_set`, `object_material_replace` and `object_material_adjust` all return this as `data`
(the last two add a few keys, listed with them).

```json
{
  "selected": true,
  "entity": 12345,
  "name": "Sofa",
  "definition": "Sofa 3 seater",
  "kind": "group",
  "thumb": "file:///C:/Users/.../Temp/ArchitectAI/inspector/obj_678.png?t=1763200000000",
  "size": { "length_mm": 2200.0, "width_mm": 950.0, "height_mm": 800.0 },
  "floor_mm": 0.0,
  "floor_level_mm": 3150.0,
  "rotation_deg": 90.0,
  "locked": false,
  "structure": false,
  "editable": true,
  "materials": [
    {
      "name": "Fabric_Linen_Beige",
      "display_name": "Fabric Linen Beige",
      "colour": "#c8b9a2",
      "texture": true,
      "thumb": "file:///C:/Users/.../Temp/ArchitectAI/inspector/mat_0123456789abcdef.png",
      "faces": 148,
      "adjust": { "angle_deg": 0.0, "offset_u_pct": 0.0, "offset_v_pct": 0.0, "scale_u_pct": 100.0, "scale_v_pct": 100.0 }
    }
  ]
}
```

| Key | Meaning |
| --- | --- |
| `entity` | SketchUp entityID (changes between sessions). |
| `kind` | `group` or `component`. |
| `thumb` | Picture of the object, or `null` if SketchUp wrote none. |
| `size` | Along the object's own axes: length = its X, width = its Y, height = its Z. |
| `floor_mm` | Lowest point of the object above the floor of the room or storey it is in; above z = 0 when it is in none. |
| `floor_level_mm` | World height of that floor (0 when no room was found). |
| `rotation_deg` | Turn of the object's X axis about the vertical, 0 to 360. |
| `structure` | True for the house / storey / room containers, for an engine part (`type` part) whose `category` is not Furniture, Styling, Decor or Lighting (walls, slabs, beams, columns, lintels, plinth, parapet, ceilings, finishes ...), for an object named as structure (wall, slab, door, window, beam, column, stair / stairs, roof, plinth, parapet, lintel), and for a group or component that holds any of these. |
| `editable` | False when locked, structure, or while a group or component is open for editing: `object_set` will refuse. Material actions refuse only locked objects. |
| `materials[].name` | The name to send back as `from` / `material`. Show `display_name`. |
| `materials[].faces` | Faces showing it. 0 = used only on back faces or on a part with no bare faces. |
| `materials[].thumb` | Picture of the material, or `null`. |
| `materials[].adjust` | The texture position set here earlier (the defaults when never set). |

When nothing usable is selected, `data` is:

```json
{ "selected": false, "count": 0 }
```

`count` is how many things are selected (0, or 2 and more, or 1 loose face / edge).

## 1. `object_selected`

Args: `{}`

Result: `ok` true always. `data` is the object record, or `{ "selected": false, "count": n }`.

## 2. `object_set`

Args (all optional, at least one of the sizes, `floor_mm` or `rotation_deg`):

```json
{ "length_mm": 2400, "width_mm": 950, "height_mm": 800, "uniform": false, "floor_mm": 0, "rotation_deg": 90 }
```

- Sizes are clamped to 10..20000 mm. The object is scaled about its bottom centre along its own axes (the SketchUp
  Scale tool, not a rebuild: textures stretch with it).
- `uniform: true`: the first size given (length, then width, then height) sets one factor for all three sides.
- `floor_mm`: height of the lowest point above the floor, held to -5000..50000. `rotation_deg`: absolute angle, about
  the bottom centre, held to -3600..3600.
- One undo step.

Result: `data` is the object record after the change.

Refusals (`ok` false, `data` is the unchanged object record): locked object; structure (the text names the reason, for
example `an engine part of category Wall` or `it holds ...`); a group or component open for editing (`"... close the
group first ..."`); no number given; a text that is not a number, or a number that is not finite (`"<key>: a number is
needed"`); a size asked along an axis where the object has none.

## 3. `object_material_replace`

Args:

```json
{ "from": "Fabric_Linen_Beige", "to": "mat:1a2b3c", "scope": "object" }
```

- `from`: `materials[].name` of the object record.
- `to`: a library asset id from `assets_list` (`mat:...` the owner's, `fin:...` built in), or the name of a material
  already in the model. A model material name wins when both exist.
- `scope`: `object` (default): only this object; a definition shared with other objects is made unique first.
  `same_in_model`: every placed face and object in the model that carries `from`, except structure and locked
  objects and everything inside them (a definition shared with one of those is left too). When nothing else carries
  it the action is refused and nothing changes.
- Result adds `outside_selection` (painted parts changed outside the selected object; 0 for `object`) and `skipped`
  (structure / locked objects left as they are).
- One undo step. The answer comes after the library is read (a built-in finish needs the AI engine running).

Result: the object record plus:

```json
{ "replaced": 148, "scope": "object", "material": "Oak_Natural" }
```

`replaced` counts painted faces and painted parts changed; `material` is the new material's model name.

Refusals: locked object; `from` not in the model or not on the object; `to` empty or unknown; `to` is the same material.

## 4. `object_material_adjust`

Args (`material` needed, plus at least one other):

```json
{ "material": "Oak_Natural", "angle_deg": 90, "offset_u_pct": 25, "offset_v_pct": 0, "scale_u_pct": 150, "scale_v_pct": 150, "reset": false }
```

- All values are **absolute** (not added to the last one). A key left out keeps its last value.
- `angle_deg`: turn of the texture about each face's centre, expected counter-clockwise seen from the front.
- `offset_u_pct`, `offset_v_pct`: shift, in percent of one tile.
- `scale_u_pct`, `scale_v_pct`: 100 = as it was, 200 = twice as large. 1 to 10000.
- `reset: true`: back to the position the faces had before any adjustment here.
- Only this object changes (per-face texture position; the material itself and other objects keep their size). A
  definition shared with other objects is made unique first. Faces with no paint that show the material through
  their parent are painted with it, since only a painted face can hold a texture position.
- One undo step.

Result: the object record plus:

```json
{ "faces_changed": 140, "faces_skipped": 8 }
```

Not done, by design (reported, never faked):

- A material with no texture: refused.
- Faces with a distorted (perspective / projected) texture are left as they were and counted in `faces_skipped`. If
  every face is like that, the action is refused and nothing changes.
- Back faces are not adjusted.

## 5. `viewport_look`

Args:

```json
{ "mode": "studio" }
```

`mode`: `studio`, `plain` or `status` (default).

- `studio`: textures on, no profiles / extensions / endpoints / jitter / depth cue / back edges, sky and ground off,
  axes hidden, warm light-grey background, soft shadows on, ambient occlusion on when this SketchUp has the setting.
  The values from before are kept in the model (attribute `architect_ai / inspector_look`).
- `plain`: puts those values back. Nothing to put back: `ok` true, unchanged.
- Each setting is touched only if SketchUp has that key with the same kind of value; the rest are listed in
  `unsupported`. Edge on/off and ambient occlusion distance / intensity are left as the owner has them.

Result (all three modes):

```json
{
  "mode": "studio",
  "ambient_occlusion": true,
  "ambient_occlusion_on": true,
  "shadows": true,
  "applied": ["RenderMode", "Texture", "DrawSilhouettes", "DisplayShadows", "Light", "Dark"],
  "unsupported": []
}
```

`ambient_occlusion`: this SketchUp has the setting. `ambient_occlusion_on` / `shadows`: `null` when the key is missing.
`applied`: settings the studio look changed (empty in plain mode).

Known limits: shadows darken a room that has a ceiling; picking a scene or a style in SketchUp overrides the look
(the stored values stay until `plain` is called).

## Test script (run in SketchUp's Ruby console)

Save as `tools/tests/inspector_test.rb` or paste. It builds one textured box, selects it and calls each action.
Everything it makes is removed by Edit > Undo.

```ruby
# frozen_string_literal: true

module ArchitectAI
  module InspectorTest
    def self.call(name, args)
      Actions.public_send(name, args) do |ok, text, data|
        puts "#{ok ? 'ok  ' : 'FAIL'} #{name}: #{text}"
        yield data if ok && block_given?
      end
    end

    def self.check(what, pass)
      puts "#{pass ? 'ok  ' : 'FAIL'}   #{what}"
    end

    def self.run
      load File.join(__dir__, '..', '..', 'extension', 'architect_ai', 'inspector.rb') unless defined?(Inspector)
      model = Sketchup.active_model
      model.start_operation('Inspector test', true)
      g = model.entities.add_group
      face = g.entities.add_face([0, 0, 0], [1000.mm, 0, 0], [1000.mm, 500.mm, 0], [0, 500.mm, 0])
      face.reverse! if face.normal.z.negative?
      face.pushpull(400.mm)
      g.name = 'Inspector test box'
      a = model.materials.add('Inspector test A')
      a.color = Sketchup::Color.new(200, 60, 60)
      b = model.materials.add('Inspector test B')
      b.color = Sketchup::Color.new(60, 60, 200)
      g.entities.grep(Sketchup::Face).each { |f| f.material = a }
      model.commit_operation
      model.selection.clear
      model.selection.add(g)

      call(:object_selected, {}) do |d|
        check("size 1000 x 500 x 400 (got #{d['size'].values.join(' x ')})", d['size'].values == [1000.0, 500.0, 400.0])
        check("one material with 6 faces (got #{d['materials'].map { |m| [m['name'], m['faces']] }})", d['materials'].size == 1 && d['materials'][0]['faces'] == 6)
        check('thumbnails are file URLs or null', [d['thumb'], d['materials'][0]['thumb']].all? { |u| u.nil? || u.start_with?('file:///') })
      end
      call(:object_set, { 'length_mm' => 1200, 'floor_mm' => 300, 'rotation_deg' => 90 }) do |d|
        check("length 1200, lifted 300, turned 90 (got #{d['size']['length_mm']}, #{d['floor_mm']}, #{d['rotation_deg']})",
              d['size']['length_mm'] == 1200.0 && d['floor_mm'] == 300.0 && d['rotation_deg'] == 90.0)
      end
      call(:object_set, { 'height_mm' => 800, 'uniform' => true }) do |d|
        check("uniform x2 (got #{d['size'].values.join(' x ')})", d['size'].values == [2400.0, 1000.0, 800.0])
      end
      call(:object_set, { 'length_mm' => 5 }) { |d| check("clamped to 10 mm (got #{d['size']['length_mm']})", d['size']['length_mm'] == 10.0) }
      call(:object_material_replace, { 'from' => 'Inspector test A', 'to' => 'Inspector test B', 'scope' => 'object' }) do |d|
        check("6 faces now on B (got #{d['replaced']}, #{d['materials'].map { |m| m['name'] }})", d['replaced'] == 6 && d['materials'].map { |m| m['name'] } == ['Inspector test B'])
      end
      # a plain colour cannot be turned: this one must be refused
      Actions.object_material_adjust({ 'material' => 'Inspector test B', 'angle_deg' => 45 }) { |ok, text, _| check("plain colour refused: #{text}", !ok) }
      tex = Dir.glob(File.join(Sketchup.find_support_file('Materials').to_s, '**', '*.{jpg,png}')).first
      if tex
        b.texture = [tex, 300.mm, 300.mm]
        call(:object_material_adjust, { 'material' => 'Inspector test B', 'angle_deg' => 45, 'scale_u_pct' => 200, 'scale_v_pct' => 200 }) do |d|
          check("6 faces turned (got #{d['faces_changed']} changed, #{d['faces_skipped']} skipped)", d['faces_changed'] == 6)
          check('state kept on the object', d['materials'][0]['adjust']['angle_deg'] == 45.0)
        end
        call(:object_material_adjust, { 'material' => 'Inspector test B', 'reset' => true }) { |d| check('reset clears the state', d['materials'][0]['adjust']['angle_deg'] == 0.0) }
      else
        puts 'skip object_material_adjust: no texture image found to test with'
      end
      g.locked = true
      Actions.object_set({ 'length_mm' => 500 }) { |ok, text, _| check("locked refused: #{text}", !ok) }
      g.locked = false
      g.name = 'Wall'
      Actions.object_set({ 'length_mm' => 500 }) { |ok, text, _| check("structure refused: #{text}", !ok) }
      g.name = 'Inspector test box'

      before = model.rendering_options['DrawSilhouettes']
      call(:viewport_look, { 'mode' => 'studio' }) { |d| check("studio (AO supported: #{d['ambient_occlusion']}, unsupported: #{d['unsupported']})", d['mode'] == 'studio') }
      call(:viewport_look, { 'mode' => 'plain' }) { |d| check('plain restores profiles', d['mode'] == 'plain' && model.rendering_options['DrawSilhouettes'] == before) }
      call(:viewport_look, { 'mode' => 'status' })
      model.selection.clear
      call(:object_selected, {}) { |d| check('nothing selected', d['selected'] == false) }
      puts "rendering_options keys: #{model.rendering_options.keys.sort.join(', ')}"
    end
  end
end

ArchitectAI::InspectorTest.run
```

Expected: every line starts with `ok`. A `FAIL` line shows the action text or the value it got. The last line lists
this SketchUp's rendering option keys, to confirm the ambient occlusion key name.

## Object toolbar and automatic selection (Coohom style)

Code: `inspector.rb` (section "object toolbar"). Test: `A:\SKETCHUP\FurniMaker\review\inspector_test2.rb`.

### The page gets the selection by itself: `App.selected(data)`

Ruby calls `App.selected(<json>)` through `Panel.js` (only when the Panel is open). `<json>` is the `object_selected`
data (below) when exactly one group / component is selected, else `null` (nothing, several objects, loose faces).
Sent once, 150 ms after the last change of a burst of selection events. The page defines `App.selected = function (d)`:
`d === null` hides or empties the Properties screen; otherwise it shows it (switch to the Properties tab) and fills it.
After a panel reload the page may call `object_selected` once. Wiring: `Inspector.watch(model)` (once per model).

### `object_selected` data (new keys on top of size, floor_mm, rotation_deg, materials ...)

| key | value |
| --- | --- |
| `kind` | `furniture`, `decor`, `lighting`, `owner model` (a library .skp), `other` |
| `library_id` | Assets id `skp:...` of a placed library model, else `null` |
| `hidden` | true when the object is hidden |
| `can` | `{resize, flip, rotate, align, duplicate, replace, delete, hide, lock}` booleans (false: locked, structure, or a group is open; `lock` is true on a locked object) |
| `axes_deg` | `{x, y, z}` turn about the world axes, R = Rz * Ry * Rx; `z` equals `rotation_deg` (a mirrored piece reads as turned, no flag) |
| `proportion_locked` | default of the lock-proportion switch: true for library / generated pieces, false otherwise (the page owns the switch; resize with `object_set` `uniform: true`) |

### New actions (all: one selected object; refused when locked, structure or a group is open; one undo step; answer is the fresh object_selected data)

| action | args | does |
| --- | --- | --- |
| `object_flip` | `axis` x/y/z | mirror along its own axis about its bottom centre (z: about its middle, so it stays on the floor) |
| `object_rotate` | `axis` x/y/z, `deg` | incremental turn about the world axis through its bottom centre (z the common one, x / y tilt decor) |
| `object_align` | `to` floor / wall / centre_room | floor: bottom on the floor of its room or storey (as `floor_mm`); wall: nearest wall of its room, 10 mm gap, front (-Y) turned into the room; centre_room: centred in the room. wall / centre_room refuse outside a room. Room = box of its Floor / Slab parts (axis-aligned rooms) |
| `object_duplicate` | `offset_mm` [x, y] optional (default: its width + 100 mm along X) | copy in the same parent, keeps name, layer, attributes; the copy becomes the selection and the answer |
| `object_replace` | `asset_id` (`skp:...` library furniture), `fit` keep_size (default) / keep_scale | new model on the old frame (position, turn, tilt, mirror), size fitted to the old size or old scale; old object erased; copy keeps name, layer, paint; selection moves to the new one |
| `object_visibility` | `hide` bool and / or `lock` bool | hide / show, lock / unlock (`lock: false` works on a locked object) |
| `object_delete` | `confirm: true` | erases it; refused without confirm; answer `{selected: false, deleted: true}` |

### Registration (actions.rb, main.rb, mcp.rb: not edited here)

actions.rb PUBLIC, and the mutating list, add: `object_flip object_rotate object_align object_duplicate object_replace object_visibility object_delete`
(`object_selected` stays read-only). main.rb:

```ruby
# AppObserver
def onNewModel(model)  = (Inspector.watch(model); Panel.model_changed)
def onOpenModel(model) = (Inspector.watch(model); Panel.model_changed)
# and in when_model_ready { ... }:  Inspector.watch
```

mcp.rb: the same seven names in its whitelist. Optional panel.rb `on_ready`: `Inspector.push_selected` so a reopened panel shows what is selected.
