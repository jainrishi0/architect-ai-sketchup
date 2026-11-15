# Panel actions: building layers

File: `extension/architect_ai/layers.rb` (`ArchitectAI::Layers`, wrappers in `ArchitectAI::Actions`).
All actions take `(args, &done)` and call `done.call(ok, text, data)` once. Every action needs a built house
(`House.find`), else `ok: false, "Build the house first"`.

## Layer keys

A part (a group or instance placed directly in a storey zone) belongs to one layer. Classification reads what the
builder writes: the roof storey, the part `category`, the part name, then its system tag.

| layer | tags / rule | regenerate |
|---|---|---|
| `roof` | every part in the storey group named `Roof` | no |
| `walls` | `AI Walls`, `AI Facade` | no (plan) |
| `structure` | `AI Structure`, `AI Stairs` (not roof, not site) | never |
| `openings` | `AI Doors`, `AI Windows` | no (plan tools) |
| `finishes` | `AI Floor finishes`, `AI Wall finishes`, `AI Trim`, `AI Finishes` | yes |
| `ceilings` | `AI Ceilings`, `AI Ceiling` | yes |
| `furniture` | `AI Furniture`, `AI Joinery`, `AI Sanitary`, `furniture` | yes |
| `decor` | `AI Decor`, `AI Styling`, `AI Soft furnishings` | yes |
| `lighting` | `AI Lighting`, `AI Lighting & Electrical` | yes |
| `landscape` | part named `Site`, category starting `Site`, tags `SITE` / `AI Site` / `AI Landscape` | no (plan) |
| `other` | anything else (listed only when present) | no |

Aliases accepted for `layer`: `floors`, `floor` (finishes), `site` (landscape), `ceiling`, `door(s)`, `window(s)`
(openings), `light` (lighting).

## layers_list `{}`

```json
{"ok": true, "text": "10 layers, 412 parts", "data": {
  "layers": [{"layer": "furniture", "label": "Furniture", "count": 42, "visible_count": 42, "visible": true,
              "tags": ["AI Furniture"], "storeys": {"Ground floor": 42}, "categories": {"...": 3},
              "regenerate": true, "regenerate_note": null}],
  "storeys": [{"name": "Ground floor", "tag": "AI Storey - Ground", "visible": true}],
  "tags": [{"name": "AI Walls", "role": "part|zone|storey|house", "visible": true, "folder": "ARCHITECT AI - Systems", "parts": 17}],
  "isolated": null}}
```
`isolated` is the layer key while a view change is stored, else `null`. `visible_count` counts parts whose own
flag and tag, zone tag and storey tag are all visible.

## layers_isolate `{layer, storey?}`

`storey` = part of the storey name or tag ("Ground", "First"). Shows only that layer (all other tags hidden, the
house tag kept). A part whose tag is shared with another layer (structure, roof and site share `AI Structure`) is
hidden by its own flag. The visibility before the first isolate / toggle is stored in the model attribute
`architect_ai/layers_view` (JSON `{tags, units, isolated}`); isolating another layer starts again from that state.
One undo step. Result data: `{layer, parts}`. Unknown layer or no parts: `ok: false`.

## layers_toggle `{layer, visible}`

`visible` true / false. Uses the tag (or storey tag) when only this layer uses it, else the part flag. Stores the
same snapshot as isolate. Data: `{layer, visible, parts}`.

## layers_show_all `{}`

Restores tag visibility and part flags exactly as stored, then deletes the snapshot. Nothing is deleted or moved.
Data: `{restored: true|false}` (`false`: nothing was isolated).

## layers_select `{layer, storey?, room_id?}`

Replaces the selection with the layer's parts, so the Properties panel and the copilot context pick them up.
Data: `{layer, parts}`.

## layers_regenerate `{layer, room_id?}`

Runs the stored design through the engine job `house.build` (same as `House.rebuild_room`), keeps only the
operations of that layer (and room `room_id`, e.g. `G-R2`, when given), erases the old parts of that layer (that
room) and builds the new ones into the existing storey and room groups. Every other part stays. One undo step.
Allowed: `finishes`, `ceilings`, `furniture`, `decor`, `lighting`. Others return `ok: false` with the reason
(structure: "Structure is never regenerated here"). Data: `{layer, room_id, parts, replaced}`.

## Registration lines (not added: files owned by others)

- `main.rb` file list: add `layers` after `house` (needs `House`, `Builder`, `Jobs`).
- `actions.rb` `PUBLIC`: add `layers_list layers_isolate layers_show_all layers_toggle layers_select layers_regenerate`.
- `mcp.rb`: expose the same six names if the MCP tool list is built by hand.
