# AI4 natural-language interior design engine: technical audit

Date: 2026-11-14 (second revision, after the room-level work, an independent review and three SketchUp runs).
Commits: cee3c01, 61b45ed, 1a31666, 095897d, e13271f, 93e9dc1, c8dadd0, 1c6d4d3 (load check), and the commit that carries this
document. Plan and starting audit: `IMPLEMENTATION_ROADMAP.md`, `ARCHITECTURE_AUDIT.md`, `EXISTING_CAPABILITIES.md`,
`MODULE_DEPENDENCY_MAP.md`.

The engine is **not fully autonomous**. It reads design requests about finishes, ceilings, lighting (types, colour, level),
style, colour palettes, decor and removing furniture, and applies them safely. It cannot yet add or swap main furniture
(sofa, bed, table), and the local model's answers are measured on 13 requests, not more.

## Pipeline as built

| Stage | Where | What it does |
|---|---|---|
| Request | `design_nl.rb` `house_design`; panel "Design it in your own words" (Preview / Apply / Apply option n); MCP tool `house_design` | text, `apply`, `option`, `intent`, `room_id`, `new_conversation` |
| Design intent | `engine/architect_engine/intent.py` | Ollama (qwen3:14b here) fills a schema of enums; one repair round; mood and style words filed as materials go to mood (`tidy`); asks whose words the owner never said are dropped (`ground`); "this room" = the selected room; per-room palettes only when the words ask rooms to differ |
| Structured plan | `design_plan.py` `make_plan` | design-spec edits, each on a copy checked by `design_spec.validate`; "without changing X" kept; darker / lighter / warmer / cooler from each room's own finish; floor borders; lamp colour and level; decor added, pieces removed by name (two pieces named = a question); materials the owner imported, by name; refused, unresolved, questions and not-supported asks listed, never guessed |
| Asset resolution | `assets.py` | words to finishes inside each area's pool; moods give candidates (walls: paints and plasters; "neutral" = least saturated); relative steps stay in the same category and hue (10 AI4 paint shades in `finishes.py` give paints a step either way) |
| Options | `design_plan.py` `options` | "give me 3 options": one concept each, each at least 2 room settings apart; a request about moving walls is never turned into a restyle |
| Compilation | unchanged `cad_house.build`; AI4 block `_ai4_rooms` after the panels | removes named pieces, places added plant / art / mirror where they fit, gives every lamp the asked kelvin (read by the V-Ray and Blender light rigs), dims by scaling the room's target lux, paints the floor, wall lining and feature wall with a model material; anything that cannot be applied is listed in `report.ai4_rooms[rid].not_applied` |
| Validation | engine QA plus the `design_nl.rb` gate | refused and undone when an error-level check fails where it passed, or fails with more findings; warn-level ones are kept and listed |
| Preview | `apply: false` | room by room before -> after, options, questions; the model is not touched; the panel's Apply only builds what was previewed |
| Execution | `House.rebuild_all` | one undo step, a version in the history |
| Inspection | `design_nl.rb` `structure` | structural parts counted by name before and after (walls, openings, columns, beams, stairs, roof, plinth; wall art, wall lights, rails and panels are dressing); any change is undone and refused |
| Commit | conversation turn stored with the house | the next request can say "it", "that room"; undo removes it with the design |

## IMPLEMENTED (tested)

- Natural-language intent through the local model, with validation, one repair round, and filters for the model's known mistakes (moods filed as materials, invented asks, "every room" read as "each room different").
- Room targeting: house, room type, named room, selected room.
- Style, 13 concepts, mood-to-concept mapping, combinations (a concept plus the words' own asks).
- Floor, walls, feature wall, ceiling type and features, skirting, rails, panels, floor pattern, floor border, lighting types, lamp colour (2200-6500 K) and level (dim / bright).
- Relative changes (darker, lighter, warmer, cooler), "without changing X".
- Decor added (plant, art, mirror), any piece removed by name.
- Materials the owner brought in (Architextures, AmbientCG, Cosmos) on floor, walls, feature wall.
- Per-room palettes under one shared design language; options with apply-by-number.
- Preview before execution; apply in one undo step; structure guard; QA gate (new and worse failures); conversation memory.
- Install safety: `tools/build_rbz.py --install` loads every file in a separate SketchUp first and refuses on any error; a broken file no longer takes the extension down.

## PARTIALLY IMPLEMENTED

- Model quality: qwen3:14b answered 13 requests in SketchUp; each wrong reading found was turned into a filter with a recorded-answer test. More phrasings will find more.
- Asset sources: imported model materials by name, and the 79 + 10 finish table. A material not yet in the model must be brought in first (Cosmos / Architextures / AmbientCG windows).
- Relative changes: steps exist only where the library has a shade in the same category and hue (otherwise a question).
- "The living room" means every living-type room when a house has two.

## NOT IMPLEMENTED

- Main furniture (2026-11-15, done): AI4 adds, swaps and removes bed, sofa, armchair, wardrobe, desk, TV unit, bedside, dressing table, console, shoe rack, bookcase, coffee / side / dining table (with its chairs). `ai4_furniture.py` places a piece through the house build's own generators (`_gen`, `place`) on a free wall or floor spot: inside the room, clear of every door swing, of windows (tall pieces), of furniture (50 mm) and of its working space; a piece that does not fit, or does not belong in that room type, is refused with the reason (`report.ai4_rooms[rid].refused`, shown in the apply message). A swap is a remove and an add. Not done: restyling or resizing an existing piece by words ('a bigger sofa'): said, never guessed.
- The owner's own library (done): Ruby sends names only (`design_nl.rb` library: skp furniture by model-library kind, mat: materials); the engine matches 'my grey sofa' / 'my marble' by name words, writes `furniture.use {piece: kind/file.skp}` and `materials`, and `models.apply` places that file (scaled into the planned footprint, refused with the reason if it still overruns). Library materials are loaded into the model before the rebuild. Only files in a model-library kind folder can stand in for a piece.
- A per-room build: every apply still rebuilds the whole house (about 590 parts, seconds). `house_rebuild_room` exists but replaces only one zone, does not refresh the stored checks (the QA gate) or the version history, so AI4 does not use it.
- A 3D preview: the preview is text.
- The panel's "Draft a plan from a brief" on the new planner: still on the old solver (8 SketchUp flow checks are written for its plans).

## FAILED TESTS

None open in the AI4 files. Found and fixed on the way (each now has a test):
- the extension failed to load twice from an apostrophe in a single-quoted Ruby string (now refused before install);
- the Ruby structure guard counted wall art and wall lights as structure (would refuse their removal);
- feature-wall and patterned-floor materials, and track-light colour, never applied (the step ran before those parts existed);
- options for "the master bedroom" refused, and later pinned by invented asks; "every room" read as "each room different";
- darker walls found nothing (no darker paint of the same hue);
- "warm dim light" restyled the room instead of only the light;
- the panel's Apply could build without a preview;
- the library path check refused Windows short-name folders.

## VERIFIED SKETCHUP RESULTS

SketchUp 2026, 2026-11-14, the 18-room, 2-storey test house (`tests/fixtures/real/_reports/house`), script
`A:\SKETCHUP\FurniMaker\review\design_nl_test.rb`, result `design_nl_result.json`.

Last full run (after commit 5cf4159): **23/23**. The run before it was 22/23; its one failure (invented asks on "Give me 3
options for the master bedroom") is fixed (`intent.ground`) and passed live in this run.

- preview changes nothing; "make all bedrooms warm and minimalistic" plans the 4 bedrooms only;
- apply rebuilds only the 4 bedroom zones; structure 69 = 69 parts; undo restores;
- the gate refuses and undoes a newly failing error check (0 -> 1) and a worse one (1 -> 3);
- the conversation turn is recorded; "this room" with the living room selected changes that room only;
- 3 options preview for one room, and option 2 applied builds exactly that option;
- room level in one request: the sofas and wall art removed, a plant added, every lamp 2700 K, the imported Architextures material on the floor, other rooms and structure unchanged;
- the 5 acceptance requests and 6 more phrasings read live by qwen3:14b: valid plans in 3-8 s each.
