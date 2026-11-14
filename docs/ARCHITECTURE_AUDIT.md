# Architecture audit: the AI4 "House Design" workspace

Audit date 2026-11-14. Read-only: no code was changed, SketchUp was not run. Paths are relative to the repository root; `R:` is `extension/architect_ai/`, `E:` is `engine/architect_engine/`. Evidence is `file:line`. Lines in `house.rb`, `actions.rb` and the panel were read while another session was editing them; re-check line numbers before relying on them.

Companion files: `MODULE_DEPENDENCY_MAP.md` (who calls whom), `EXISTING_CAPABILITIES.md` (what can already be built), `IMPLEMENTATION_ROADMAP.md` (the natural-language upgrade). A different, older `docs/implementation/IMPLEMENTATION_ROADMAP.md` exists and is not touched.

## 1. How a house-design instruction flows today

Shape of every call: panel button -> `App.call(action, args)` -> `Actions::PUBLIC[action]` (Ruby) -> `House.*` -> `Jobs.run(kind, params)` -> HTTP to the local engine -> engine job -> result back on the SketchUp thread -> `Builder.apply` (one undo step).

- Panel JS: `R:ui/panel.js:433` (`house_instruct`), `:442` (`house_reference`), `:335` (`house_concepts`), `:363` (`house_apply_concept`), `:371` (`house_alternatives`), `:387` and `:296` (`house_rebuild_room`), `:399-421` (`house_keep`, `house_undo`, `house_restore`), `:492` (`plan_edit`), `:615` (`ai_design_chat`), `:674` (`ai_reference`), `:959`/`:974` (`command_plan`/`command_run`).
- Dispatch: `R:panel.rb:80` looks the name up in `Actions::PUBLIC`. The same table is the MCP tool surface (`R:mcp.rb:190-194`) and the command bar's whitelist (`R:commander.rb:200`). `PUBLIC` is a frozen hash (`R:actions.rb:904-913`), so a new action needs one line there. Actions that build geometry are wrapped by `gated` (units must be chosen, `R:actions.rb:882-902`); the wrapper `guard` (`R:actions.rb:17-21`) only catches errors raised synchronously, not errors in the async job callback.

### The entry points

| Action | Ruby | Engine job -> function | What it does |
|---|---|---|---|
| `house_instruct` | `R:actions.rb:677` -> `House.instruct` `R:house.rb:698-719` | `design.instruct` `E:server.py:153` -> `instructions.apply` `E:instructions.py:98` (+ `llm.interpret` when `ai: true`, `E:instructions.py:208-212`) | Rule parser turns clauses into design-spec edits; the Ollama model gets only the clauses the parser could not read. Then `rebuild_all` rebuilds the whole house. Conversation turns (max 8) stored on the house (`R:house.rb:696,709-713`). |
| `house_reference` | `R:actions.rb:653` -> `House.reference` `R:house.rb:640-652` | `design.reference` `E:server.py:150` -> `reference.match` | Photo colours only (80x60 samples read in Ruby with `ImageRep`); returns closest concept and palette. Does not change the house. |
| `ai_reference` (the Ollama vision path) | `R:actions.rb:801` -> `House.reference_ai` `R:house.rb:658-692` | `ai.vision` `E:server.py:185-192` -> `vision.read` + `vision.room_design` | Photo read by a local vision model into design edits for a target (`house`, `type:<t>`, `room:<id>`), then `rebuild_all`. Furniture photos go to `design_furniture`. |
| `house_concepts` | `R:actions.rb:621` -> `House.concepts` `R:house.rb:607` | `design.concepts` -> `concepts.catalog` `E:concepts.py:120` | Lists the 13 concepts. |
| `house_apply_concept` | `R:actions.rb:625` -> `House.apply_concept` `R:house.rb:613` | `design.concept` -> `concepts.apply` `E:concepts.py:124` | Writes a concept into the design, keeping user-sourced room decisions, then `rebuild_all`. |
| `house_alternatives` | `R:actions.rb:629` -> `House.alternatives` `R:house.rb:623` | `design.alternatives` -> `concepts.room_alternatives` `E:concepts.py:176` | Up to 3 alternatives for one room; each must differ in two or more dimensions. |
| `house_rebuild_room` | `R:actions.rb:649` -> `House.rebuild_room` `R:house.rb:759-778` | `house.build` (the whole house) | Merges `changes` into `design.rooms[rid]`, runs the full build, keeps only that room's operations, erases and replaces that one zone. |
| `ai_design_*` | `R:actions.rb:832-874` -> `AIDesign.*` `R:ai_design.rb` | `ai.design`, `ai.assistant`, `ai.furniture_ref` -> `E:ai_design.py` | Reference images (up to 8) read by the vision model, composed into alternatives A/B/C for the selected room or wall; applied through `House.rebuild_room` (`R:ai_design.rb:206,288`) or `rebuild_all` (`:229`). The assistant (`E:ai_design.py:300`) is rule-based; it does not call Ollama. |
| `plan_edit` / `plan_use` | `R:actions.rb:810-816` -> `House.plan_edit` `R:house.rb:227-252` | `ai.plan_edit` -> `plan_edit.run` `E:plan_edit.py:1810` | Words that change the *floor plan* of a house drafted from a brief (walls, furniture position, doors, stairs). Writes the next plan version beside the old one and returns a before/after preview; building it is a separate step (`plan_use`, `R:house.rb:254-289`). Only works for houses with a `plan_folder`. |
| `ai_plan` | `R:actions.rb:805` -> `House.from_brief` `R:house.rb:183-213` | `ai.plan` -> `llm.extract_brief` + `layout_solver.from_brief` `E:server.py:166-176` | Client brief -> programme -> drafted plan -> house. |
| `command_plan` / `command_run` | `R:actions.rb:720-723` -> `Commander` `R:commander.rb` | separate Python process `R:ai/command_ai.py` (not the engine) | Plain words -> up to 8 whitelisted action steps, each re-checked in Ruby (`R:commander.rb:78-100`). The only layer that can chain actions. |

Whole-house build entry points: `house_analyse` (`R:house.rb:96`), `house_build` (`:117`), `house_from_drawing` (`:131`), `house_import_and_build` (`:749`), `house_coohom_import` (`:162`). All run the single engine job `house.build` (`E:server.py:303` -> `E:cad_house.py:2322 job`).

### The "design" is data: the one contract

Every interior decision is a JSON design specification, `E:design_spec.py`. It travels with the house as a SketchUp attribute (`design`, set in `House.place`, `R:house.rb:553-566`) and is validated at one trust boundary, `DS.validate` (`E:design_spec.py:136`), called by `cad_house.job` (`E:cad_house.py:2367-2368`), `instructions.apply` (`E:instructions.py:206`), `llm.interpret` (`E:llm.py:205`) and `concepts.apply` (`E:concepts.py:143`). Unknown keys are errors (`E:design_spec.py:141-143`). Anything the NL upgrade wants to change on a room should be a design-spec field, not a new code path.

### Fixed vocabularies and where they live

| Vocabulary | Size / content | Defined |
|---|---|---|
| Room types | 15: living, dining, kitchen, bedroom, bathroom, study, hall, landing, garage, shaft, room, wardrobe, theatre, utility, pantry | `E:design_spec.py:17-18` |
| Per-room fields | 13: type, name, floor, walls, ceiling, skirting, style, panels, lighting, floor_pattern, floor_border, wall_feature, rails | `E:design_spec.py:19` |
| Finishes | 79 ids (Fabric 16, Stone 12, Wood 9, Metal 6, Paint 6, Tile 5, ...), 51 with a photo texture, one PBR row each (79) | `E:furniture/finishes.py:8-66` (table), `:69` (PBR), textures `E:textures.json`, `E:textures_acg.json` |
| Floor pool (rule parser) | `reference.FLOORS` (17) + Tile/Concrete finishes | `E:reference.py`, `E:instructions.py:30` |
| Wall pool (rule parser) | `reference.WALLS` (21) + Paint/Plaster/Wallpaper/Masonry | `E:instructions.py:28` |
| Feature-wall pool | wall pool + Wood/Stone/Tile | `E:instructions.py:29` |
| Wall pool (Ollama path) | Paint, Plaster, Wallpaper, Masonry, Stone, Wood, Fabric (different from the rule parser's) | `E:llm.py:78-83` |
| Ceiling base types | flat, false (drop 100-600), cove (width 200-900, drop 180-400) | `E:design_spec.py:80-98` |
| Ceiling features | 7: slats, baffles, beams, layered, grid, metal, vault | `E:ceilings.py:21` |
| Panels | 4: neoclassical, art_deco, wainscot, niche | `E:design_spec.py:24` |
| Furniture styles | 7: contemporary, industrial, japandi, mid_century, modern, neoclassical, scandinavian | `E:furniture/styles.py:10` |
| Concepts | 13 (warm_contemporary ... art_deco_neoclassical), each = style + per-room-type finishes (+ panels) | `E:concepts.py:39-117` |
| Concept words | 16 words -> 13 concepts ("japandi", "deco", "luxury"...) | `E:instructions.py:23-27` |
| Lighting | downlights grid/few/none, pendants, track, wall_lights | `E:design_spec.py:20` |
| Floor patterns | herringbone, chevron; border 100-600 mm | `E:design_spec.py:109-125` |
| Furniture templates | 17 (sofa_straight ... coffee_table) | `E:furniture/catalog.py:12` |
| Library model kinds | 24 (sofa ... mirror) | `E:models.py:21` |
| Validation rules | 27 registered rules | `E:validation.py` (`@rule` decorators) |
| Ollama schema enums (edit item) | field enum: concept, floor, walls, ceiling, skirting, style, panels; value enum is every pool joined | `E:llm.py:102-109` |

Gap in the vocabulary, found while reading: the rule parser understands `floor_pattern`, `floor_border`, `wall_feature`, `rails` and ceiling features (`E:instructions.py:144-189`), but the Ollama path cannot set any of them (`E:llm.py:107`), nothing sets `lighting` except the vision path (`E:vision.py:261`), and `EDIT_FIELDS` (`E:instructions.py:51`) omits the newer fields so "the same in the bedrooms" does not copy them.

## 2. The Ollama layer: every call site

| # | File:line | Purpose | Model | Timeout | JSON handling | Retry |
|---|---|---|---|---|---|---|
| 1 | `E:llm.py:43-48` `_post` (all engine calls go through it); `_chat` `:63-75` | Structured edits (`interpret` `:153`) and client brief (`extract_brief` `:229`) | `PREFERRED = ("qwen3:14b","qwen3:8b")` (`:29`); first installed wins (`status` `:51-60`) | 180 s (`:30`); `/api/version` 3 s, `/api/tags` 5 s | Ollama structured outputs: `format` = JSON schema with enums; `temperature 0`, `seed 7`, `think false`, `stream false`; `json.loads`, failure -> `ValueError` (`:72-75`) | None. `_chat` calls `status()` (2 HTTP calls) each time (`:65`) |
| 2 | `E:llm.py:35-40` `_base` | Host guard | n/a | n/a | Only loopback hosts allowed; `ARCHITECT_AI_OLLAMA` may change the port | n/a |
| 3 | `E:vision.py:112-128` `read` | Room/furniture photo reading | `VISION_MODELS = qwen2.5vl:7b, qwen2.5vl:3b, llava:13b, llava:7b` (`:25`) | 180 s (via `llm._post`) | Schema in `format`; image as base64 in `messages[].images`; `clean()` re-checks every enum | None |
| 4 | `E:plan_edit.py:1234-1260` `ai_op` | One floor-plan operation from a clause the rule parser failed on | same as #1 (`llm._chat`) | 180 s | Schema of enums built from this plan's rooms and pieces; `None` if op `none` | None |
| 5 | `E:server.py:160-176` | Engine job entry for status, brief, plan | via #1 | via #1 | n/a | n/a |
| 6 | `R:ai/command_ai.py:108-132` `chat`, `:35-56` `salvage`, `:89-105` `local_model` | Command bar planner. Local Ollama by default; OpenAI-compatible, Gemini, Anthropic (`claude-sonnet-5-5`) only when the owner sets a key (`:25-30`) | Picks the first installed of `qwen2.5, qwen3, llama3, mistral, gemma` that is not a vision model (`:31`, `:99-105`) | 600 s local, 300 s others (`:80`) | `format: "json"` (not a schema), `num_predict 1500`; `salvage` strips fences and repairs a truncated step list; `check` (`:149`) drops unknown actions and photos not attached | OpenAI path retries once without `response_format` on HTTP 400 (`:119-124`); local none |
| 7 | `R:furnimaker/furnimaker_design.py:203-207` | Furniture photo reading (FurniMaker) | `qwen2.5vl:7b` default (`:218`) | 600 s | `format: "json"` | None |
| 8 | `R:furnimaker/design_reader.py:54,65-81,148,268` | Design Reader: element-by-element photo reading and compare; local, plus OpenAI/Gemini/Anthropic variants | `qwen2.5vl:7b` default; `qwen3-vl` handled (`:154`) | 10 s tags; chat via `command_ai.post` | JSON | None |
| 9 | `R:furnimaker/room_design.py` (423 lines) | Room Generator reading; calls the Design Reader | as #8 | as #8 | JSON | None |
| 10 | `R:commander.rb:149,169`, `R:actions.rb:681-690` | Provider settings UI and `ai_status`/`ai_brief` jobs | n/a | n/a | n/a | n/a |

There is no Ruby code that talks to Ollama directly. Python is launched either as the engine (HTTP server on 127.0.0.1:8765, `E:server.py:14-15`) or as a one-shot script through `FurniMaker.start_job` (`R:commander.rb`). Three different model-selection policies exist (#1, #3, #6). Tests replace `llm._post` (`E:llm.py:44` docstring; `engine/tests/test_llm.py`).

## 3. Room data structures

- The House is a top-level SketchUp group found by attribute `type == 'house'` (`R:house.rb:18-20`). Its attributes are written once in `House.place` (`R:house.rb:553-566`): `design`, `dump_path`, `profile_path`, `rooms`, `history`, `views`, `storeys`, `views_extra`, `schedule`, `stairs`, `validation`, `coohom`; later `plan_folder`, `plan_root`, `ai_memory`, `budget_tier`, `conversation`.
- `rooms` attribute = the build report's room list (`E:cad_house.py:1229-1231`): `{id, storey, type, type_source, name, area_m2, vertices, outline}` (+ `opening_zone: true` for passage zones, `:1274`). Read in Ruby with `House.read(house, 'rooms', [])` (`R:house.rb:577-580`).
- Room ids: `"<storey initial>-R<n>"` such as `G-R1`, numbered in the order the engine finds room loops (`E:cad_house.py:1226`, `E:design_spec.py:26` regex). Because the order can change after a plan edit, each room's design carries an `anchor` point `[x, y, storey]` and the engine remaps decisions to whichever room now holds that point (`E:cad_house.py:1204-1218`, CI-016). The remap is reported in `report["room_remap"]`.
- Storeys: named "Ground", "First", ... (`E:cad_profile.py:20`, `STOREY_NAMES`); stored with z and top (`E:cad_house.py:2021`). Geometry nests `House group > storey group (type=storey) > zone group (type=zone, room_id)` (`E:cad_house.py:2276-2320 _organise`, `R:builder.rb:66-79 container`). Shell and Roof zones exist beside room zones.
- `House.zones(house)` returns all room zones (`R:house.rb:780-783`); `AIDesign.world_box` gives a zone's world bounds (`R:ai_design.rb:97`).
- Every part is a typed group/instance: `type=part|zone|storey|house`, `category`, `role`, optional `quantity` and `face_finish` attributes (`R:builder.rb:153-169,238`).

### How one room is rebuilt alone (`house_rebuild_room`)

`R:house.rb:759-778`: (1) merge `changes` into `design.rooms[rid]`; (2) find the room's old zone group; (3) run the engine job `house.build` for the WHOLE house with the new design; (4) keep only operations whose `path[1].room_id == rid`; (5) `Builder.apply(..., root: house, erase: [old], attributes: {'design' => ...})` inside one undo step. The same select-and-replace is repeated for furniture-only plan edits (`R:house.rb:271-284`).

Facts to know before building on it: the engine has no per-room build, so a one-room change costs a full-house build; `rebuild_room` does not add a `history` entry and does not refresh the `rooms` attribute, so `house_history` / `house_restore` do not list it (Ctrl+Z does undo it); `args['changes']` is not checked in Ruby, but the engine job validates the whole design (`E:cad_house.py:2367`).

### CAD import and the drawing-profile / room-analysis engine

1. `import_cad` (`R:actions.rb:271-330`): file dialog, units from the DXF header via engine job `cad.inventory` (`E:cad_inventory.py`), DWG asks the user, then `model.import`; checks true size against the drawing extents.
2. `House.dump` (`R:house.rb:25-64`) flattens the imported drawing to JSON (edges, wall-hatch face loops, block inserts with world bounds, texts), skipping anything with our own `type` attribute, and writes `<model>.sketchup_import.json` (`:67-72`).
3. `House.build_from_drawing` (`R:house.rb:131-156`) runs `house.build` with `auto_profile: true`; `cad_profile.auto_profile` (`E:cad_profile.py:185`) works out storeys (blocks holding wall hatch, ordered left to right, aligned by shared wall corners), stairs, room types from texts (`ROOM_WORDS` `:21-25`), and furniture blocks by name then by footprint (`_classify` `:74`). Everything is reported with its basis; unrecognised blocks are listed, never guessed.
4. `cad_house.build(dump, profile, lod, design)` (`E:cad_house.py:915`) is the single compiler (about 1100 lines in one function, to `:2021`): wall triangles, openings, rooms, then per-room floor, wall finish, ceiling, skirting, lights, panelling, decor, kitchen fit-out, stairs, roof; then `_organise` tags and nests every operation, `validation.run` (`:2016-2017`) and the Coohom export.
5. Other ways in: Coohom JSON (`R:house.rb:162`, `E:coohom_plan.py`), a brief (`R:house.rb:183`, `E:layout_solver.py`), the AI12 pipeline (`R:house.rb:356`, `E:pipeline.py`). All end in the same `house.build`.

## 4. How engine operations become geometry

Operation format (the engine's output, `E:cad_house.py:2020` `{operations, report, views, coohom, design, storeys}`), executed by `Builder.OPS` (`R:builder.rb:323`):

| `op` | Fields | Builder | Notes |
|---|---|---|---|
| `solid` | `name, at[x,y,z], rot, mesh{v,f}, material{...}, category, tag, merge, quantity, face_finish, note` | `R:builder.rb:245-259` | Walls, slabs, floor finishes, ceilings, trim. Mesh in mm. |
| `box` | `name, origin, size, material, category, tag` | `R:builder.rb:144-157` | Simple pushpull box. |
| `furniture` | `name, at, rot, tree{name,key,meshes,children,at,rot,tilt,material,motion,role}`, `item{...}`, optional `model{path,scale,rot}` | `R:builder.rb:183-201`, `build_node` `:214-241` | Component tree; nodes with the same `key` share one definition; a library `.skp` replaces the tree if present (`models.apply` marks it, `E:models.py:230`). |
| `paint` | `target, material` | `R:builder.rb:172-177` | Paints a named sub-group. |
| all | `path[storey, zone]` (name, tag, folder, type, room_id), `tag`, `tag_folder` | `container` `R:builder.rb:66-79` | Created once per build, one tag per storey and per room. |

Materials: `Builder.material` (`R:builder.rb:101-126`) creates a SketchUp material from the engine's finish record (colour, alpha, roughness, metallic, texture maps + real tile size, tint) once per record signature; PBR on SketchUp 2025+ (`:129-142`); wood grain placed per part (`:269-289`).

Undo / rollback:
- `Builder.apply` (`R:builder.rb:12-39`): `start_operation("ARCHITECT AI: ...", true)`, erase/replace, container seeding from existing groups (`seed` `:54-62`, used for `root:`), run every op, `commit_operation`; any `StandardError` -> `abort_operation` and re-raise. An unknown op raises `ArgumentError` before any geometry exists for it (`:30`). One user-visible undo step per build.
- `Builder.operation` (`R:builder.rb:43-51`): same pattern for small changes; `transparent: true` merges into the previous step (used for tagging, `conversation`, `ai_memory`).
- Direct operations: `House.scenes` (`R:house.rb:319,347`) and `House.navigator_show` (`:459-474`) use start/commit with abort in a rescue; `House.rcp` goes through `Builder.operation`.
- The procedural engine has its own wrapper `Procedural.operation` (`R:procedural/core.rb:32-49`) and `Validate.report` / `solid!` (`:52-72`: manifold, volume, face counts).
- The result of a job is thrown away if the active model changed while it ran (`R:jobs.rb:75-78`).

History, restore, undo (`R:house.rb`): `place` appends `{label, time, design}` to the `history` attribute, capped at 30 (`HISTORY_MAX` `:534`, `:553-555`). `keep` (`:722`) adds a version; `history` (`:731`) lists; `restore` (`:737`) calls `rebuild_all` with the stored design (so restoring regenerates geometry from a design snapshot; it does not store geometry); `undo` (`:743`) is `Sketchup.undo`, one step. Plan versions are separate: folders `plan.json` per version, listed by `plan_versions` (`:410`).

Validation and QA:
- Design trust boundary: `design_spec.validate` (above). Request-size guard `validate.py` (`E:validate.py:3`, 100 m limit).
- Build QA: `validation.run` (`E:validation.py:414-440`): 27 rules over operations + report (geometry closed meshes, hierarchy, walls, rooms, openings, clearances, lighting, stairs, kitchen, bathroom, materials, ceilings, knowledge-base minimum areas) with evidence and a stable id; a rule that crashes becomes a finding. Results are stored on the house (`validation` attribute) and read by `house_qa` (`R:house.rb:786-793`), the Check tab, and the dashboard list (`R:house.rb:539-551`). QA is advisory: no code path refuses to build on a failing rule. `validation.defects` / `autofix` exist (`E:validation.py:454,481`) and fix only names and missing materials.
- SketchUp-side rules (solids after import, reopen fidelity) run in the self-test, not at build time (`E:validation.py:7-8` docstring).

Job transport: `Jobs.run` (`R:jobs.rb:16-28`) posts `/v1/jobs`, polls every 0.25 s (`:5`), gives up after 600 s (`:7`), tolerates 3 poll failures; for `house.build` it appends the owner's model library (`:18`). `Bridge` has a 20 s limit per HTTP request (`R:bridge.rb:9`) and a protocol check (`:47`). Engine side: `JobManager(KINDS, workers=2)` (`E:jobs.py:46`), job table at `E:server.py:303-325`.

## 5. Libraries (summary; see EXISTING_CAPABILITIES.md)

- Engine furniture: 17 templates (`E:furniture/catalog.py:12`), casework engine (`E:furniture/casework.py`), sofa, table, bed, boards, fixtures (WC, vanity, lamps, plant), joinery (`E:furniture/joinery.py:50`), 7 styles, standards (`E:furniture/standards/india.json`).
- Extension (Ruby, separate code): `R:procedural/furniture.rb` (dining table, chair, sofa, armchair, coffee/side/occasional tables, bench, rug, lamp, decanters), `casework.rb` (cabinet, shutter, drawer, hinges, cut list), `kitchen.rb` (planner + builder), `sanitary.rb` (WC, vanity, washer, shower, bed). These build straight into the model from the procedural tools (`proc_*`, `R:procedural/tools.rb`) and the Room Generator; they are NOT reachable from `house.build`.
- Ceilings and lights: `E:detailing.py` (false/cove ceilings, downlights, framing), `E:ceilings.py` (7 features), lumen-method light grid in `cad_house.build` (`E:cad_house.py:1486-1530`).
- Floors: `E:floors.py` (herringbone, chevron, border as real planks). Walls/openings: `E:openings.py` (door and window families), `E:partitions.py`, `E:wall_systems.py`.
- Materials: 79 finishes with PBR (`E:furniture/finishes.py`); Builder side `R:builder.rb:101`.

## 6. Tests

- Engine: `cd engine` then `.venv\Scripts\python -m unittest discover -s tests` (README line 36). 47 test files under `engine/tests`, 319 `def test_` methods by grep. Result of the run done for this audit: **319 tests, 2 failures, 2024.5 s**; both failures are in `engine/tests/test_house.py` (`test_access_panel_in_a_false_ceiling` line 151, `test_clash_ratchet` line 358): 2 clashes between 'Down pipe' and 'Plinth band' parts. Not recorded in the docs; probable cause (unverified) is the plinth beams added 2026-11-14.
- SketchUp: `powershell -ExecutionPolicy Bypass -File tools\selftest_sketchup.ps1 -Runs 1` (README line 37). The runner needs SketchUp closed, launches it, sets `ARCHITECT_AI_SELFTEST`, and the installed extension tests itself in the fresh startup model only (`R:selftest.rb:1-30`; `selftest_sketchup.ps1:1-40`). House instructions are exercised at `R:selftest.rb:2058,2360,2390,2490,2529`; room rebuild at `:1966,2041`; concept at `:2014,2070`; plan edit at `:2322-2328,2759-2780`. Procedural kernel checks: `R:procedural/tests.rb` (about 187 `check(` calls; filter with `ARCHITECT_AI_PROCEDURAL_ONLY=<group>`, per `docs/TEST_REPORT.md` lines 163 and 713).
- Recorded status: last full SketchUp suite 157 of 157 (`docs/TEST_REPORT.md:49,121`), but later entries say "full suite not re-run" (lines 19, 28, 39, 49). No failing test is recorded as a known failure in the docs, but the run for this audit found the 2 above. The honest open failure on record is not a test: the photo-to-room comparison (Design Reader) scored 13.7 to 14.8 % against a 90 % pass mark (`docs/TEST_REPORT.md:94,117`). `docs/ROADMAP_CHECKLIST.md` lists V-Ray scripted renders as blocked (line 144) and many items as "Partial".
- Not covered by any engine test that I found: a live Ollama call (tests replace `_post`), and a round trip engine -> Ruby Builder outside SketchUp.

## 7. Duplicated functionality and bottlenecks

Duplication (each is a place where the NL work could drift into a third copy):
1. Two rebuild paths: `House.rebuild_room` (`R:house.rb:759`) and the partial path in `plan_use` (`:271-284`); and `RoomGenerator.build` (`R:room_generator.rb:467-477`), which has its own `start_operation` and its own room geometry from a photo (`R:room_generator.rb`, 1559 lines), independent of the engine.
2. Two furniture generator sets: engine `furniture/*` (used by the house build) and `procedural/*.rb` (used by proc tools and the Room Generator). Same piece types (sofa, table, chair, casework, kitchen), different code, different parameter names.
3. Three Ollama model-selection policies and three call styles (schema `format`, `format: "json"` plus `salvage`, and per-script scripts): `E:llm.py:29`, `E:vision.py:25`, `R:ai/command_ai.py:31`.
4. Finish pools defined four times: `E:instructions.py:28-30`, `E:llm.py:78-83`, `E:reference.py` (FLOORS, WALLS), `E:vision.py:185-205`.
5. "Dry rooms" list defined twice: `E:instructions.py:20` and `E:llm.py:201`. Ceiling presets twice: `E:llm.py:32` and `E:concepts.py:18-21`.
6. Two ways to turn words into edits for the design: rule parser (`instructions.py`) and `llm.interpret`; plus the floor-plan parser `plan_edit.parse` (`E:plan_edit.py:871`) with its own clause splitter (`:1040`) and `ai_op` (`:1234`). Clause splitting differs between `instructions.apply` (`E:instructions.py:109`) and `plan_edit.split`.
7. History: `house.history` (design snapshots, 30) vs plan versions (folders) vs `ai_memory` vs `conversation`. Not unified.
8. Two QA channels: engine `validation.run` and SketchUp selftest rules, in the same record format but never merged for the user.

Bottlenecks and gaps:
1. Every change, including one room's floor, runs the full house build (`R:house.rb:771`, `E:cad_house.py:915-2021`) and then filters. The engine has no per-room entry. The Jobs wait cap is 600 s (`R:jobs.rb:7`); a big house build takes minutes by the repository's own notes (`E:mcp_stdio.py:20`).
2. Engine has 2 workers (`E:jobs.py:46`): two Ollama calls plus a build can queue behind each other. An Ollama call has 180 s and no retry; `status()` runs 2 extra HTTP calls per chat (`E:llm.py:65`).
3. No Ollama JSON repair path for the schema route: a bad answer fails the job (`E:llm.py:72-75`); `salvage` exists only in `command_ai.py`.
4. The AI path can only express 7 fields (`E:llm.py:107`); the engine can express 13. Furniture cannot be added or swapped by an instruction in a house from a drawing: only drawing blocks are furnished, and `plan_edit` furniture works only for houses drafted from a brief (`R:house.rb:229`).
5. There is no preview of geometry before it is applied (the design returns, the house is rebuilt, undo is the only way back); QA does not gate a build.
6. `rebuild_room` leaves `history` and `rooms` stale (see section 3).
7. `house.rb` and `actions.rb` are large and being edited by another session; any new action has to add a line to the frozen `PUBLIC` table (`R:actions.rb:904-913`) and, to be callable by the command bar and MCP, to `MCP::TOOLS` (`R:mcp.rb:20-75`) which `Commander.catalog` merges (`R:commander.rb:33`).
8. No evidence for end-to-end quality of local-model edits: tests use recorded answers.
