# Implementation roadmap: natural-language interior design for AI4

Audit date 2026-11-14. This is a plan, not a record of work. Nothing here has been built or tested. `R:` = `extension/architect_ai/`, `E:` = `engine/architect_engine/`. Evidence in the other three audit files: `ARCHITECTURE_AUDIT.md`, `MODULE_DEPENDENCY_MAP.md`, `EXISTING_CAPABILITIES.md` (a different, older `docs/implementation/IMPLEMENTATION_ROADMAP.md` is unrelated).

Pipeline: request -> design intent (Ollama) -> structured plan -> asset resolution -> operation compilation -> validation -> preview -> SketchUp execution -> inspection -> commit.

## Rules this plan keeps

1. Nothing that works is replaced. The rule parser (`E:instructions.py`), `llm.interpret`, `house_instruct`, concepts, `rebuild_room`, `rebuild_all`, `Builder.apply` all stay and keep their tests. The new path is added beside them and tried first only when a request is richer than the rule parser can read.
2. The seam is the design specification (`E:design_spec.py`). Ollama never writes geometry or operations; it fills a schema of enums and short phrases, and everything it says is resolved and validated into design-spec data before the existing compiler (`cad_house.build`, `E:cad_house.py:915`) sees it. This is how `llm.py` already works (`E:llm.py:8-11`).
3. Structure is never touched. The design spec has no field for walls, openings, columns or beams, so a plan cannot move them; the validation stage still asserts it (stage 5).
4. Unknown words are reported, not guessed (existing convention: `E:instructions.py:8`; `E:design_spec.py:6-7`, the `unresolved` source).
5. Only two lines in the files another session is editing are needed (`R:actions.rb:904` `PUBLIC`, `R:mcp.rb:20` `TOOLS`). Everything else is new files.

## New files (all new; none replaces anything)

| File | Purpose |
|---|---|
| `E:intent.py` | Prompt, schema and validation of the design intent; one repair retry |
| `E:design_plan.py` | Turns an intent into a validated plan of design-spec edits (and later furniture edits) |
| `E:assets.py` | Words -> finish / template / style / concept / library kind, with candidates and a reason |
| `R:design_nl.rb` | Ruby driver: runs the job, gate, preview, apply, inspect, record |
| `engine/tests/test_intent.py`, `test_design_plan.py`, `test_assets.py` | Recorded-answer tests (pattern: `engine/tests/test_llm.py`) |
| `docs/` entry in `TEST_REPORT.md` | Results, written when it is built |

## Stage 1: request

Reuse: the Design tab text box and the `house_instruct` call (`R:ui/panel.js:433`); conversation memory (`R:house.rb:696-713`, `E:instructions.py:67-81`); the command bar for chained actions (`R:commander.rb`).
New (smallest): one Ruby action `house_design` in `R:design_nl.rb` with args `text`, `apply` (false = preview only), `new_conversation`. Two registration lines. No panel change in phase 1: callable from the command bar and MCP; a button can follow later (panel is being edited by another session).
Missing today: a selection-aware request ("this room", "this wall"). `AIDesign.context` already reads the selected room (`R:ai_design.rb:66-95`); reuse it to fill `selected_room`.

## Stage 2: design intent (Ollama)

Reuse: `llm.status`, `llm._chat`, `llm._post` (`E:llm.py:43-75`), loopback guard (`:35-40`), `_named` finish listing with names and rgb (`:86`), scope guard `_out_of_scope` (`:136-150`), history shape (`E:instructions.py:67-81`), brief extraction as the model for a free-text-to-schema call (`:215-270`).
New: `E:intent.py` `read_intent(text, rooms, design, history) -> intent`. Schema (Ollama `format`): `{expressible: bool, scope: [{kind: house|type|room, id}], style: enum STYLES|null, concept: enum CONCEPTS|null, mood: [str], asks: [{area: floor|walls|feature_wall|ceiling|ceiling_feature|panels|skirting|rails|lighting|furniture|decor, phrase: str, action: set|add|remove|change}], avoid: [str], unclear: [str]}`. Targets and areas are enums built from the live room list (`E:llm.py:104`); `phrase` is short free text because finish and furniture names are resolved in stage 4, not by the model (keeps the enum small and the prompt short).
Fix the weaknesses found in the existing layer while here (in the new file only; the old `llm.py` is not edited):
- one repair retry that sends the validation error back (none today, `E:llm.py:72-75`); a `salvage` like `R:ai/command_ai.py:35-56` (copy the idea; the engine cannot import the extension's script);
- set `options.num_ctx` explicitly (unset today, `E:llm.py:68-70`; the finish lists alone are about 1,000 tokens), and call `status()` once per request, not once per chat (`E:llm.py:65`);
- a configurable timeout (fixed 180 s today, `E:llm.py:30`).
Open question for the owner: which model. `PREFERRED = qwen3:14b, qwen3:8b` (`E:llm.py:29`); no answer-quality evidence exists because tests replace `_post`.

## Stage 3: structured plan

Reuse: `design_spec` fields and validator (`E:design_spec.py:19,50-172`), `_set` with `sources[field] = "user"` (`E:instructions.py:88-95`), trial-copy-then-validate pattern (`E:instructions.py:114-125`, `E:llm.py:197-206`), `concepts.apply` (`E:concepts.py:124`), `room_alternatives` for "give me options" requests (`E:concepts.py:176`).
New: `E:design_plan.py` `make_plan(intent, resolved, design, rooms) -> {edits: [{target, field, value, why}], rejected: [...], questions: [...], plan_summary}`. Handles all 13 design-spec fields, not the 7 the Ollama path covers today (`E:llm.py:107`): adds `floor_pattern`, `floor_border`, `wall_feature`, `rails`, `lighting`, ceiling features. Each edit is applied to a copy and checked by `DS.validate`; a failing edit goes to `rejected` with the validator's message (same as `llm.interpret`, `E:llm.py:210-211`).
Furniture edits (add / remove / swap a piece in a room): not representable today for houses from a drawing. Phase 2: add `rooms[rid].furniture = [{template, params, wall|at, rot}]` to `design_spec` (a validator branch beside `E:design_spec.py:112-126`, plus one consumer next to `_decor`, `E:cad_house.py:2532`), reusing the placement helpers in `E:plan_edit.py:186-330,444-545,585`. Until then furniture asks are returned as `questions`/"not supported yet", never silently dropped.

## Stage 4: asset resolution

Reuse: `FINISHES` (79, names, categories, colours: `E:furniture/finishes.py`), `instructions._finish` word-overlap picker (`E:instructions.py:37-47`), `reference.lab` colour distance and `vision._finish` / `_surface_colour` (`E:vision.py:180-205`) for colour words, `catalog.TEMPLATES` (17: `E:furniture/catalog.py:12`), `models.KINDS` (24: `E:models.py:21`) and the model library catalog the extension already sends (`R:jobs.rb:18`), `STYLES` (7), `CONCEPTS` (13, `E:instructions.py:23` words), `ceilings.KINDS`, `DS.PANELS`.
New: `E:assets.py` `resolve(area, phrase, room_type, palette=None) -> {id, score, basis, candidates[3]} | {unresolved, candidates}`. A small synonym JSON ("greige", "teak look", "off-white", "bouclé", "marble" -> several) beside it; scoring = word overlap (existing) + synonym + colour distance. Rules: never return a finish outside the pool for that area (floors vs walls pools exist: `E:instructions.py:28-30`); a tie or score below the threshold returns candidates and becomes a `question`, not a guess. Option: second Ollama call whose enum is exactly those candidates (reuse `llm._chat` with a small schema) when the owner wants the model to choose.
Missing, to decide: a finish the table lacks ("rattan", "green marble"). Answer: report as missing; adding finishes is a data change in `finishes.py` plus textures (docs/ASSET_SOURCES.md), not a code change.

## Stage 5: operation compilation

Reuse: the whole engine compiler, unchanged: `cad_house.job` (`E:cad_house.py:2322`) with `design=<plan applied>`; it validates the design (`:2367-2368`), compiles every part and runs QA (`:2016-2017`). Determinism is a stated property (`E:design_spec.py:3-4`), so the same design gives the same operation names and numbering (`_organise` `:2276-2320`).
New (smallest): nothing in the compiler for phase 1. `design_nl.rb` runs `house.build` through `Jobs.run` exactly as `rebuild_room` does (`R:house.rb:771`) and selects the operations of the changed rooms (`o['path'][1]['room_id']`, `R:house.rb:774`).
Known cost: the engine rebuilds the whole house for one room (`R:house.rb:771`). Phase 3, only after measuring: an `only_rooms` filter in the per-room loop (`E:cad_house.py:1221` onward) so unchanged rooms are skipped. Measure first with a timer around `house.build` on the largest fixture (`tests/fixtures/real`); do not optimise on a guess.
Add a small `diff(before_ops, after_ops)` in the engine job result (names + a hash of mesh/material per op) so stages 6 to 8 can say exactly what changed.

## Stage 6: validation

Reuse: `DS.validate` (done in stage 3), `validation.run` result that every build already returns (`d['report']['validation']`, `E:validation.py:414`; stored on the house, `R:house.rb:565`), `validation.defects(validation, previous)` which already labels each finding `new` / `open` / `fixed` with stable ids (`E:validation.py:454-478`), `autofix` for safe fixes (`:481`).
New (about 40 lines, Ruby or Python): `gate(before, after)`: block the apply when any `error` or `blocker` finding is `new`; warn on new `warn` findings; always report fixed ones. Plus a structure guard: every operation in tags `AI Walls`, `AI Structure`, `AI Doors`, `AI Windows`, `AI Stairs` (`E:cad_house.py:2251`) must be identical before and after (hash compare). A request that would change one is a bug in the plan, and the apply is refused.
Note: today QA never blocks (`R:house.rb:553-575`); this gate is new behaviour and should be opt-out (`force: true`).

## Stage 7: preview

Reuse: `design.alternatives` records (`changes`, `differs`: `E:concepts.py:162-196`) for the "what changes" table; plan-edit's before/after SVG and version folders for drafted plans (`E:plan_edit.py:1310,1627`, `R:house.rb:246`); navigator zoom to a room (`R:house.rb:452-475`); scenes (`R:house.rb:315`).
New: the preview returned by `house_design` (when `apply: false`): per room, field-by-field before -> after (from the two design specs), counts of parts added / removed / changed, QA delta, unresolved assets and questions, plus the same plain-English plan summary. This is a textual and numeric preview.
Honest gap: there is no way to show new geometry without applying it. The cheap equivalent is "apply, look, undo": the whole change is one undo step (`R:builder.rb:12-39`) and `house_undo` exists (`R:house.rb:743`). A hidden-group geometry preview is possible but would be new Builder code; not recommended for phase 1.

## Stage 8: SketchUp execution

Reuse: `Builder.apply(model, ops, name:, root: house, erase: old_zones, attributes: {...})` (`R:builder.rb:12-39`): one operation, aborts and rolls back on any error; `Jobs` discards results if the model changed (`R:jobs.rb:75-78`); partial apply by zone as in `plan_use` (`R:house.rb:271-284`); `rebuild_all` for house-wide plans (`R:house.rb:592`).
New in `R:design_nl.rb`: `rebuild_rooms(ids, design, label)`: the multi-room version of `rebuild_room` (`R:house.rb:759-778`) that, unlike it, (a) records the change in `history` (cap 30, `R:house.rb:534,553-555`), (b) refreshes the `rooms` attribute, (c) writes the request and plan to the `conversation` attribute (`R:house.rb:696-713`). It calls only public `House` helpers (`find`, `read`, `zones`, `plan_of`).

## Stage 9: inspection

Reuse: `House.qa` (`R:house.rb:786`), `Procedural::Validate.report` (manifold, volume, face counts: `R:procedural/core.rb:52-72`), `AIDesign.world_box` and `contains?` (`R:ai_design.rb:97-107`), `AIDesign.consistency` (`E:ai_design.py:450`), room scenes (`R:house.rb:315`), `E:render_qc.py` for an exported view.
New: `inspect(zone_ids, expected_ops)` in `R:design_nl.rb`: for each rebuilt zone, check part count equals the expected op count, every part's bounds sit inside the room outline plus tolerance (outline is in the `rooms` attribute: `E:cad_house.py:1230`), no part has the default material, names unique. Returns `ok` and findings. A hard failure (empty zone, parts outside the building) triggers an automatic `Sketchup.undo` and a message; soft findings are listed.
Limit: this checks geometry facts, not taste. A visual check (scene thumbnail compared with the request) would need the vision model and is out of scope here; the existing Design Reader scored 13.7 to 14.8 % against a 90 % pass mark (`docs/TEST_REPORT.md:94,117`), so it should not be a gate.

## Stage 10: commit

Reuse: history and version mechanics (`R:house.rb:722-746`), `project.json` writer (`R:house.rb:493-506`), dashboard activity (`R:house.rb:387`).
New: `House.keep`-style entry labelled with the request text, and a JSON record next to the model (`request`, `intent`, `plan`, `rejected`, `validation delta`, `inspection`) so a result can be reproduced and a failure studied. No new storage format: reuse `JSON.pretty_generate` to the folder `House.project` already uses.

## Order of work

| Phase | Content | Done when |
|---|---|---|
| 1 | `assets.py`, `intent.py`, `design_plan.py` with recorded-answer tests; `design.plan` job registered in `E:server.py:303-325`; `house_design` action with `apply: false` returning the preview | Engine tests pass; a request such as "calm japandi bedroom 2 with warm light and a walnut slatted ceiling" returns a validated plan and a before/after table; nothing in the model changes |
| 2 | Stage 6 gate, stage 8 `rebuild_rooms`, stage 9 inspection, stage 10 record; a self-test step beside `R:selftest.rb:2058` | SketchUp self-test passes; undo restores the house; a deliberately failing plan is refused |
| 3 | Furniture edits in the design spec and `cad_house`; per-room engine build after a measurement | Furniture instruction works on a house from a drawing; the measured gain is recorded |
| 4 | Panel button for `house_design`; optional Ollama candidate choice in stage 4 | Owner sign-off |

## What stays risky

- The local model's quality is unmeasured; the existing tests use recorded answers. Add a live test that runs only when Ollama is reachable, and record real answers as fixtures.
- Latency: 14B model, 180 s timeout, 2 engine workers (`E:jobs.py:46`): an intent call plus a house build can queue. Keep the intent call off the build worker, or raise the worker count only if measured.
- The table of finishes is small (79); many natural phrases will hit "not in the library".
- Line numbers in `house.rb` and `actions.rb` can drift while the other session edits them; the plan avoids editing those files except the two registration lines.
- Not verified in this audit: any Ollama response, any SketchUp behaviour, and the full engine run time.
