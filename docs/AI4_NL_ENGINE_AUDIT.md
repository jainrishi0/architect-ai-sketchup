# AI4 natural-language interior design engine: technical audit

Date: 2026-11-14. Commits: cee3c01, 61b45ed, 1a31666, 095897d, e13271f, 93e9dc1 (and this document).
Plan and starting audit: `IMPLEMENTATION_ROADMAP.md`, `ARCHITECTURE_AUDIT.md`, `EXISTING_CAPABILITIES.md`, `MODULE_DEPENDENCY_MAP.md`.

The engine is **not fully autonomous**. It reads design requests about finishes, ceilings, lighting, style and colour
palettes and applies them safely. It does not yet add, remove or swap furniture, and the local model's answers are only
spot-checked on a small set of requests.

## Pipeline as built

| Stage | Where | What it does |
|---|---|---|
| Request | `design_nl.rb` `house_design` (MCP tool `house_design`, command bar) | text, `apply`, `option`, `intent`, `room_id`, `new_conversation` |
| Design intent | `engine/architect_engine/intent.py` | Ollama (qwen3:14b here) fills a schema whose scopes, styles and concepts are enums; one repair round; mood/style words filed as materials are moved to mood (`tidy`); "this room" = the selected room |
| Structured plan | `design_plan.py` `make_plan` | design-spec edits (13 fields + concept); each applied to a copy and checked by `design_spec.validate`; refused edits, unresolved words, questions and unsupported asks are listed, never guessed |
| Asset resolution | `assets.py` `resolve` | words to finishes inside each area's pool (synonyms, name words, CIELAB colour distance); moods give candidates (walls: paints and plasters; "neutral" = least saturated) |
| Options | `design_plan.py` `options` | "give me 3 options": alternative plans, one concept each, each at least 2 room settings apart |
| Compilation | unchanged `cad_house.build` through `House.rebuild_all` | the design spec has no structure fields, so walls, openings, columns and beams cannot be planned |
| Validation | engine QA (`validation.run`) plus `design_nl.rb` gate | refused and undone when an error-level check fails where it passed, or fails with more findings; warn-level ones are kept and listed |
| Preview | `apply: false` | room by room before -> after, options, questions; the model is not touched |
| Execution | `House.rebuild_all` | one undo step, a version in the history |
| Inspection | `design_nl.rb` `structure` | structural parts counted by name before and after; any change is undone and refused |
| Commit | conversation turn stored with the house | the next request can say "it", "that room"; undo removes it with the design |

## IMPLEMENTED (tested)

- Natural-language intent through the local model, with validation and one repair round (`test_intent`).
- Room targeting: whole house, a room type, a named room, the selected room ("this room").
- Style, concept (13 concepts), mood words mapped to concepts, combinations (a concept plus the words' own finish asks).
- Floor, walls, feature wall, ceiling type and features, skirting, rails, panels, floor pattern, lighting types.
- Per-room palettes under one shared design language ("each bedroom a different colour palette").
- Preview before execution; apply in one undo step; options with apply-by-number.
- Structure guard (undo and refuse) and QA gate, including checks that already fail and get worse.
- Conversation memory per house.
- Interpretation separated from execution: the model only fills the intent; everything after it is deterministic code.

## PARTIALLY IMPLEMENTED

- Lighting: downlights, pendants, track and wall lights. Light colour and brightness are not design-spec fields, so they become questions.
- Asset sources: finishes come from the engine's 79-finish table. Chaos Cosmos, Architextures and AmbientCG materials reach Room Generator (`floor_material`, `wall_material`, `library_pieces`) but not the house design plan.
- Model quality: qwen3:14b answered the 5 acceptance requests and "this room" correctly in SketchUp. It still adds mood words as asks at times (filtered) and rarely names a concept itself (the mood mapping fills it). Measured on 7 requests only.
- Floor border: not reachable from the intent (floor pattern is).
- "The living room" means every living-type room when a house has two (no "main living room" choice).

## NOT IMPLEMENTED

- Furniture and decor edits (add, remove, swap a piece): reported as "not built yet". Needs a furniture field in `design_spec.py` and a consumer in `cad_house.py`, both under other sessions' edits on 2026-11-14.
- A per-room engine build: every apply rebuilds the whole house (about 590 parts, seconds on the test house).
- A geometry preview: the preview is text (room by room).
- A House Design panel button: the panel files belong to the roadmap session; `house_design` is reachable from MCP and the command bar.

## FAILED TESTS

None open in the AI4 files. Found and fixed on the way:
- The library path check refused models under a Windows short-name folder (fixed in `Models.library_file?`).
- A stale engine served an old build ("unknown job kind: design.plan"); the test now uses its own engine port.
- The test's own assumption: bedroom edits land on the room type, not on per-room entries.

Not run here: the 34-minute full engine suite after these commits (the three AI4 test files: 49 tests pass), and the full SketchUp self-test.

## VERIFIED SKETCHUP RESULTS

SketchUp 2026, 2026-11-14, the 18-room, 2-storey test house from `tests/fixtures/real/_reports/house`
(script `A:\SKETCHUP\FurniMaker\review\design_nl_test.rb`, result `design_nl_result.json`): **14/14**.

- Preview changes nothing; "Make all bedrooms warm and minimalistic" plans the 4 bedrooms only.
- Apply rebuilds; only the 4 bedroom zones differ; structure 69 = 69 parts; undo restores the design and the zones.
- Gate: a newly failing error check (0 -> 1) and a worse one (1 -> 3) are both refused and undone.
- A kept design records the conversation turn.
- "dark walnut floor in this room" with the living room selected changes that room only (live model).
- The 5 acceptance requests read live by qwen3:14b give valid plans in 4-8 s each.

The options step (3 options, option 2 applied) is in the script; its first SketchUp run is pending (SketchUp was in use by
another session's test when it was written). The engine tests for options pass.
