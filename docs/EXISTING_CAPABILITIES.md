# Existing capabilities: what the AI4 House Design workspace can already do

Audit date 2026-11-14. Read-only audit; nothing was run in SketchUp. `R:` = `extension/architect_ai/`, `E:` = `engine/architect_engine/`. Status words: **Done** (works end to end in the house build and is covered by a test), **Partial** (works for part of the cases; the gap is stated), **Missing** (nothing in the code). I did not re-verify visual quality; "Done" means the code path exists and has tests, not that a render was judged.

## 1. What a plain-language request can change today

Through `house_instruct` (`R:house.rb:698`, rule parser `E:instructions.py:98-220`), per room, per room type, or for the whole house:

| Change | Example words | Parser line | Status |
|---|---|---|---|
| Whole concept | "make the house japandi" (16 trigger words, 13 concepts) | `E:instructions.py:23-27,132-135` | Done |
| A concept in some rooms only | "luxury in the bedrooms" | `E:instructions.py:136-142` | Done |
| Ceiling type | cove, false/recessed, flat | `E:instructions.py:144-146` | Done |
| Ceiling feature | slatted, beams, baffles, layered, grid, metal, vault; wood species | `E:instructions.py:148-161` | Done (7 features, `E:ceilings.py:21`) |
| Floor finish and pattern | "dark parquet", herringbone, chevron, 100-600 mm border | `E:instructions.py:162-172,190-200` | Done |
| Wall finish | "sage paint", "travertine walls" (best word match in a finish pool) | `E:instructions.py:37-47,192-200` | Done for 21+ wall finishes |
| One feature wall | "walnut feature wall", "paint the north wall sage" | `E:instructions.py:183-189` | Done (side N/S/E/W or longest) |
| Skirting on/off | "no skirting in the kitchen" | `E:instructions.py:173-177` | Done (profile/height only via design spec) |
| Dado / picture rail | "dado rail and picture rail" | `E:instructions.py:178-182` | Done |
| Follow-ups | "make it darker", "same in the bedrooms" | `E:instructions.py:50,114-129` | Partial: copies only floor/walls/ceiling/skirting/style/panels (`EDIT_FIELDS` `:51`) |
| Moods and unknown phrasing | "cosier" | `E:llm.py:153-212` with `ai: true` | Partial: Ollama can set only concept, floor, walls, ceiling (3 presets), skirting, style, panels (`E:llm.py:107`) |

Not expressible by any instruction path today: lighting (field exists, `E:design_spec.py:20`, set only by the photo reader `E:vision.py:261`), panel placement per wall, furniture add/remove/swap in a drawing-built house, curtains, rugs, decor, joinery (built-ins), doors/windows (deliberately untouched: the build keeps the drawing's structure), room use change (only `plan_edit` `op_use` `E:plan_edit.py:574`, drafted plans only).

Unknown clauses are returned as `not_understood`, never guessed (`E:instructions.py:8,205`; `R:house.rb:706`). Every edit passes `design_spec.validate` (`E:instructions.py:206`).

## 2. Other design routes already in the product

| Route | Code | Status |
|---|---|---|
| 13 design concepts, applied to a house | `E:concepts.py:39-144`, `R:house.rb:613` | Done |
| Room alternatives (up to 3, two dimensions must differ) | `E:concepts.py:162-196`, `R:house.rb:623` | Done |
| Photo colours -> palette -> nearest finishes -> ranked concepts | `E:reference.py`, `R:house.rb:640` | Done (colours only) |
| Room photo read by a local vision model -> design edits | `E:vision.py:112-278`, `R:house.rb:658` | Partial: lists what it cannot build in `not_applied` (`E:vision.py:256`, "ceiling: not built yet") |
| Up to 8 reference images -> alternatives A/B/C for the selected room or wall, with roles (ceiling, floor, walls, lighting, furniture) | `E:ai_design.py:42-236`, `R:ai_design.rb:169` | Partial |
| AI Design assistant (explain, suggest, consistency, restyle one piece) | `E:ai_design.py:300-503` (rule-based) | Partial |
| Plan edit by words: grow/shrink a room by moving a wall, move/rotate/add/remove furniture, widen/move doors, change use, open two rooms, balcony, bay, chamfer, roof, stair, partition | `E:plan_edit.py:444-870`; AI fallback `ai_op` `:1234`; preview SVG `:1627`; compare `:1310` | Done for houses drafted from a brief; Missing for houses from a drawing (`R:house.rb:229`) |
| Brief -> programme -> drafted plan -> house | `E:llm.py:229`, `E:programme.py`, `E:layout_solver.py`, `R:house.rb:183` | Done |
| Command bar: words -> up to 8 whitelisted actions, each re-checked, run in order, stops at first failure | `R:ai/command_ai.py`, `R:commander.rb:44-141` | Done; the only multi-action planner |
| Budget by material tier, compare two tiers | `E:budget.py`, `R:house.rb:513` | Done |
| Project record, coherence and impact of a change | `E:project.py`, `R:house.rb:493` | Done |

## 3. Furniture generators

Engine (used by `house.build`): 17 templates in `E:furniture/catalog.py:12`: sofa_straight, armchair, sofa_l, sofa_curved, bed, wardrobe, bedside, dresser, dining_table, dining_chair, tv_unit, kitchen_base, kitchen_wall, desk, office_chair, bookcase, coffee_table. Each has parameters (`FIELDS` `:80`), finish roles (`ROLES` `:119`), up to 3 LOD levels with face budgets 6k/30k/90k (`:32`), variations (`:165`) and styles (7, `E:furniture/styles.py:10`). Casework is panel-built with real boards, edge banding and cut lists (`E:furniture/casework.py:91`); joinery joints and hardware counts come from touching boards (`E:furniture/joinery.py:50`). Fixtures: WC, basin vanity, table/floor lamp, plant, slatted panel, cushions, throw, bench (`E:furniture/fixtures.py`). Soft furnishing: rug and curtains (`E:styling.py:27,66`). Kitchen fit-out: sink, hob, fridge, chimney, backsplash, under-cabinet light (`E:cad_house.py:2123-2245`; `_system` names `:2251`).

Where furniture comes from in a house: blocks recognised in the imported drawing (`E:cad_profile.py:74-180`), placed by `_gen` (`E:cad_house.py:831`) with sizes clamped to the generator's range (`report["adjusted"]`); decor and styling items by `_decor` (`:2532`); pieces for drafted plans by `plan_edit.furnish` (`E:plan_edit.py:585`).

Owner's model library: real `.skp` files in 24 kinds replace the generated tree when one fits (`E:models.py:21-25,230`, `R:builder.rb:195`, catalog appended to every house build `R:jobs.rb:18`). Nothing is downloaded; the library is empty until the owner fills it (docs/MODEL_LIBRARY.md).

Extension-side generators (Ruby, separate code): `R:procedural/furniture.rb` (dining table, chair, sofa, armchair, coffee/side/occasional tables, bench, rug, lamp, decanters), `casework.rb` (cabinet, shutter, drawer, hinge, cut list), `kitchen.rb` (L/straight/island planner + build), `sanitary.rb` (WC, vanity, washer, shower, bed); exposed as `proc_*` tools (`R:procedural/tools.rb`) and used by the Room Generator. Not reachable from `house.build`.

## 4. Materials and finishes

- 79 finishes in 20 categories (`E:furniture/finishes.py:8-66`): Fabric 16, Stone 12, Wood 9, Metal 6, Paint 6, Tile 5, Laminate 3, Masonry 3, Plaster 3, Glass 3, others. Each has colour, a PBR row (79 rows, `:69`), and 51 carry a photo texture set (Poly Haven and ambientCG, `E:textures.json`, `E:textures_acg.json`; sources and licences recorded in `docs/ASSET_SOURCES.md`).
- Wood grain direction and OpenCutList attributes are handled (`E:furniture/finishes.py:112,152-170`; `R:builder.rb:93-99,269-289`).
- SketchUp material creation: once per record signature, tinted textures, PBR on 2025+ (`R:builder.rb:101-142`).
- Missing: a finish synonym/alias table ("greige", "teak look", "marble" with several kinds) beyond word overlap on names (`E:instructions.py:37`); user-added finishes (the table is a Python literal).

## 5. Ceilings, lighting, floors, walls, openings

- Ceilings: flat, false (drop 100-600), cove (`E:detailing.py:136`, `E:design_spec.py:80-98`, cove ring `E:cad_house.py:2084`), GI framing and access panels, 7 features (`E:ceilings.py`). Orthogonal rooms only for features; `report["cove_unsupported"]` lists what could not be built (`R:house.rb:84`).
- Lighting: lumen-method downlight grid per room target (`E:cad_house.py:1486-1530`), pendants over dining tables (`:2399`), track on feature walls (`:2519`), wall lights, linear lights, under-cabinet lights; a `lighting` decision overrides (`:1496`).
- Floors: plank patterns as real geometry (`E:floors.py`), border, screed/fall for wet rooms (`E:cad_house.py:756`).
- Walls: finish per room, split wall (bathroom wainscot), feature wall, panelling (neoclassical, art_deco, wainscot, niche) `E:cad_house.py:2432`, skirting `:2819`, rails; layered wall systems for quantities only (`E:wall_systems.py`).
- Openings: 18 door and window families, 16 with motion (`E:openings.py:141,279`; `docs/ROADMAP_CHECKLIST.md:32`); glass/timber partitions (`E:partitions.py`).
- Stairs: U, straight, L, spiral with rule checks (`E:stairs.py`); roofs: flat, gable, hip (`E:roofs.py`).
- Circulation checks: door swings, doorways, furniture fronts (`E:cad_house.py:2667,2762`).

## 6. Execution, undo, history, QA

| Capability | Code | Status |
|---|---|---|
| One undo step per build, rollback on error | `R:builder.rb:12-39,43-51` | Done |
| Replace one room zone in place | `R:house.rb:759-778`, `R:builder.rb:12` (`root:`, `erase:`) | Done; engine still builds the whole house |
| Replace several rooms in place (furniture-only plan edit) | `R:house.rb:271-284` | Done |
| Whole-house rebuild from a design | `R:house.rb:592-604` | Done |
| Design history (30), keep, restore, one-step undo | `R:house.rb:534,722-746` | Partial: design snapshots only; room rebuilds are not recorded |
| Plan versions with before/after preview | `E:plan_edit.py:1284-1346`, `R:house.rb:227-289,410` | Done (drafted plans) |
| Build QA: 27 rules with evidence | `E:validation.py:90-414`, `R:house.rb:786` | Done; advisory only, never blocks |
| Defect register with safe auto-fixes | `E:validation.py:454-502` | Partial (names, missing materials) |
| Programme minimum-area rules from the knowledge base | `E:validation.py:396-412`, `E:knowledge/` | Done |
| SketchUp geometry facts (manifold, volume, faces) | `R:procedural/core.rb:52-72` | Done for procedural objects; not run on house builds |
| Scenes: room views, axonometrics, walkthrough, RCP | `R:house.rb:315-350,815-838` | Done (viewport previews, not renders) |
| Documents: schedules, BOQ, XLSX, DXF per storey | `R:house.rb:293`, `E:documents.py` | Done |
| Render QC (blank, size, exposure) | `E:render_qc.py` | Done for images; no link to design requests |
| Photo-to-model comparison (Design Reader) | `R:furnimaker/design_reader.py:268` | Partial: measured 13.7-14.8 % against a 90 % pass mark (`docs/TEST_REPORT.md:94,117`) |

## 7. Tests

- Engine: 47 test files, 319 test methods (grep of `def test_`). Command: `cd engine` then `.venv\Scripts\python -m unittest discover -s tests`. Relevant files: `test_instructions.py`, `test_llm.py` (recorded Ollama answers), `test_concepts.py`, `test_design_spec.py`, `test_house.py`, `test_validation.py`, `test_ai_design.py`, `test_plan_edit.py`, `test_vision.py`, `test_furniture*.py`, `test_materials_pbr.py`.
- Engine run for this audit (2026-11-14, `unittest discover -s tests`): **319 tests, 2 failures, 2024.5 s (about 34 minutes)**. Both failures are in `engine/tests/test_house.py`: `test_access_panel_in_a_false_ceiling` (line 151) and `test_clash_ratchet` (line 358); each finds 2 clashes between 'Down pipe' and 'Plinth band' parts that the test expects to be none. These failures are not recorded in `docs/TEST_REPORT.md` or `docs/ROADMAP_CHECKLIST.md`. Probable cause (not verified): the plinth beams added 2026-11-14 (`docs/ROADMAP_CHECKLIST.md:38`) now meet the drainage down pipes. They are in the house compiler, not in any AI4 instruction code.
- SketchUp: `powershell -ExecutionPolicy Bypass -File tools\selftest_sketchup.ps1 -Runs 1` (SketchUp must be closed). Options (`tools/selftest_sketchup.ps1:6`): `-Review`, `-Intake <dxf>`, `-House <dump>`, `-Flow <base>`, `-OneClick`, `-Models`, `-StepLimit`, `-InjectStall`. Instruction flows covered in `R:selftest.rb` at lines 2058, 2360, 2390, 2490, 2529; room rebuild at 1966, 2041.
- Procedural kernel: `R:procedural/tests.rb`, filter with `ARCHITECT_AI_PROCEDURAL_ONLY=<group>` (`docs/TEST_REPORT.md:163`).
- Recorded status: full SketchUp suite 157 of 157 at the last full run (`docs/TEST_REPORT.md:49,121`); several later entries say it was not re-run. No failing test is recorded as known in the docs; this audit's engine run found 2 (above).
- Not tested anywhere: a real Ollama answer (tests replace `llm._post`), instruction quality across paraphrases, and the engine -> Builder step outside SketchUp.

## 8. Gaps relevant to a natural-language interior-design engine

1. No per-room engine entry; every change is a full-house build (`R:house.rb:771`).
2. Ollama vocabulary is a subset of the design spec; no JSON repair; no retry; one chat per clause batch (`E:llm.py:63-212`).
3. No furniture instruction path for houses built from a drawing.
4. No asset-resolution layer: words reach finishes by name-word overlap only (`E:instructions.py:37`), furniture templates not at all.
5. No preview of geometry before it is applied; no blocking validation gate.
6. Room-level history, `rooms` attribute refresh and a record of the instruction that caused each rebuild are missing for `rebuild_room`.
7. Lighting, panelling per wall, decor and built-in joinery have design-spec or generator support but no instruction route.
