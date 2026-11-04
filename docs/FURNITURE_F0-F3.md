# Furniture engine F0–F3 — implementation report (for your visual review)

Status of every item below: **prototype — awaiting your visual approval per category.** Nothing is labelled
professional or production-ready until you approve it. The previous box-only furniture still exists, now
labelled "Placeholder block (space planning only)".

## What was built

| Phase | Delivered | Where |
|-------|-----------|-------|
| F0 | Honest placeholder labels; closed-mesh geometry library (rounded upholstery, tapered/turned/metal legs, lathe, profile extrusion), every mesh verified watertight and outward | `furniture/geom.py` |
| F0 | Spec with provenance: each value is `user`, `style`, `project`, `standard`, `design` or `assumed`; unknown construction listed as assumptions | `furniture/spec.py` |
| F0 | India standards preset (boards, casework, beds, seating, dining, kitchen) — editable JSON, overridable per project or item, never hard-coded in generators | `furniture/standards/india.json` |
| F0 | SketchUp `furniture` op: nested components, identical parts share one definition, smooth upholstery, `AI Furniture` tag, spec + schedule stored on the item, one undo step | `builder.rb` |
| F1 | Sofa (1–6 seats / armchair), L-shaped sofa with corner back; bed (single–king, custom size) platform / upholstered / storage, panel / upholstered / curved headboard, mattress, pillows, duvet | `furniture/sofa.py`, `bed.py` |
| F1/F2 | Panel-built casework engine: sides, top, bottom, grooved back, plinth, partitions, shelves, hanging rods, drawers (front, sides, back, bottom, runners), hinged shutters with hinge count rule, handles, edge banding, cam-lock estimate | `furniture/casework.py` |
| F2 | Wardrobe, dresser, bedside, TV unit (floating), kitchen base (countertop, toe kick, drawers) and wall cabinets; dining table (rect / round / oval, by seats, pedestal / legs + aprons) and dining chair (raked back legs, rails, stretchers, upholstered or slatted) | `casework.py`, `table.py` |
| F2 | Furniture BOQ: cutting list, material areas, sheet estimate, edge band, hardware, fabric/foam; every line marked fabrication or estimate; project schedule + CSV | `furniture/schedule.py`, `furniture_studio.rb` |
| F3 | Seven styles as construction rules (modern, contemporary, scandinavian, japandi, industrial, mid-century, neoclassical) and variations that keep your dimensions | `furniture/styles.py` |
| F3 | Furniture Studio panel: category + search, form per type (units-aware), style, LOD 1–3, finish per component role, design & insert, 3 variations, edit/update selected (one undo), spec with sources and assumptions, furniture schedule | `panel.html/js`, `furniture_studio.rb` |

## Honest limits (what this is not yet)
- Flat colours only; textures need CC0 downloads (F6, your approval).
- No piping, stitching, tufting, mouldings or carved detail yet (LOD 3 = smoother geometry, not extra detailing).
- Upholstery frames are not modelled inside; they are scheduled as assumptions.
- Cutting lists are exact for modelled panels; sheet counts are estimates (no nesting optimisation).
- Kitchen: base/wall modules only; no corner units, appliances, sinks or tall units yet.
- Styles change construction choices and finishes, not proportions-from-scratch; neoclassical is approximated.
- Variations come from each style's rules; some differ only in one secondary choice.

## Review
Contact sheet: `tmp/visual/index.html` (16 items × front, side, perspective). Please approve, or list changes,
per category: sofas, beds, wardrobes/casework, dining tables, dining chairs, TV unit, kitchen modules.
