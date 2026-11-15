# Hand-over: Coohom-style screens (paused 2026-11-15, 5-hour limit)

Nothing since d662dc2 is committed. Installed build (load check passed) contains everything below except floorplan.rb.

## Real state

| Piece | File | State |
| --- | --- | --- |
| Panel shell matching the owner's reference | ui/panel.html, panel.css, panel.js | Browser preview only. Not opened inside SketchUp. Drawn placeholder house removed (owner: cheap). |
| Home model picture, Full / Half panel | studio.rb | Loads in SketchUp. Actions not run. |
| Room references + mood boards (backend) | room_refs.rb | Tested in SketchUp (photo -> room built, mood boards applied). |
| Assets library (backend) | assets.rb | Tested in SketchUp 26/26 on a temp library. |
| Object properties, material replace / adjust, viewport look | inspector.rb, docs/PANEL_ACTIONS_INSPECTOR.md | Loads in SketchUp. Never run: test script is in the doc. |
| Room presets (35 built-in, owner images) | presets.rb, docs/PANEL_ACTIONS_PRESETS.md, engine/tests/test_presets_builtin.py | Loads in SketchUp. Engine test 4/4. Apply never run in SketchUp. |
| Floor plan tools | floorplan.rb, docs/PANEL_ACTIONS_FLOORPLAN.md | Agent was still writing when paused. Not registered. |
| Assets + Room references screens | ui/panel.* | Agent was still writing when paused. |
| Screens for inspector, presets, floor plan | - | Not started. |

Registered in main.rb load list and actions.rb PUBLIC: studio, assets, room_refs, inspector, presets. mcp.rb has no entries for inspector / presets yet.

## Next, in order

1. Check floorplan.rb exists and is complete; register (main.rb before `actions`, actions.rb PUBLIC + mutating list); `py tools\build_rbz.py --install`.
2. Check the Assets + Room references screens landed in ui/panel.* (`node --check panel.js`, screenshots in tmp/ui_preview3).
3. Build panel screens for inspector (properties + material editor), presets (inspiration library), floor plan, from the three docs.
4. SketchUp tests: the snippets in the three docs, panel opens (cqh / color-mix support), model_snapshot, panel_size, then flow test and AI4 test, then the engine suite.
5. Reviewer subagent on inspector.rb, presets.rb, floorplan.rb; fix; commit with explicit paths; push.

## Known risks (from the builders, unverified)

- inspector: nested-edit transforms, floor level found by part name, resize stretches textures, texture rotation direction, shadows darken ceilinged rooms.
- presets: a Room Generator run that changes structure is reported failed but not undone; text presets never add or move furniture.
- assets: partitions have no design edit; category change does not move the file.
