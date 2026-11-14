# Module dependency map: AI4 House Design

Audit date 2026-11-14. `R:` = `extension/architect_ai/`, `E:` = `engine/architect_engine/`. Evidence is `file:line`. "Lazy" means imported inside a function (so it does not show in a module-level import scan).

## 1. Layers and process boundaries

```
SketchUp process (Ruby)                                   Local engine (Python, 127.0.0.1:8765)           Ollama (127.0.0.1:11434)
------------------------------------------               --------------------------------------------   ----------------------
ui/panel.js  --App.call-->  panel.rb:80                     server.py (HTTP, ThreadingHTTPServer)
                              |                              |  POST /v1/jobs {kind, params}  -> jobs.py JobManager (2 workers)
                              v                              |  GET  /v1/jobs/<id>            -> server.py KINDS table (303-325)
                       actions.rb PUBLIC (904)                v
                              |                          _house / _design(action) / _documents / _pipeline ...
          +-------------------+--------------+               |
          v                   v              v               v
     house.rb            ai_design.rb    commander.rb    cad_house.py, concepts.py, instructions.py,
     (House)             (AIDesign)      (Commander)     llm.py, vision.py, ai_design.py, plan_edit.py ...
          |                   |              |                                   |
          +----> jobs.rb -> bridge.rb -------+---- HTTP ---------------------->  |   llm._post ------------> /api/chat, /api/tags
          |                                  |                                       (llm.py:43)
          v                                  +--> FurniMaker.start_job -> python ai/command_ai.py ---------> /api/chat (command_ai.py:113)
     builder.rb (Builder.apply)                    (separate process, stdlib only)
          |
          v
   SketchUp model (start_operation / commit_operation / abort_operation)
```

Ruby never calls Ollama. Python reaches Ollama from the engine (`llm.py`, `vision.py`, `plan_edit.py`) and from three standalone scripts (`ai/command_ai.py`, `furnimaker/furnimaker_design.py`, `furnimaker/design_reader.py`).

## 2. Ruby side

| Module | File | Calls | Called by |
|---|---|---|---|
| Panel (UI) | `R:ui/panel.js`, `R:panel.rb` | `Actions::PUBLIC` (`panel.rb:80`) | the user |
| Actions | `R:actions.rb` | `House`, `AIDesign`, `Commander`, `RoomGenerator`, `FurniMaker`, `Models`, `Package`, `RenderExport`, `Jobs` | Panel, `MCP.call_tool` (`mcp.rb:190-194`) |
| MCP | `R:mcp.rb` (tool table `:20-75`) | `Actions::PUBLIC` | external MCP clients (via engine `mcp_stdio.py`), `Commander.run` (`commander.rb:115`) |
| Commander (command bar) | `R:commander.rb` | `MCP.call_tool` per step (`:122`), `MCP.model_info` (`:38`), `FurniMaker.start_job` (python `command_ai.py`) | Actions `command_plan`/`command_run` (`actions.rb:720-723`) |
| House | `R:house.rb` | `Jobs.run`, `Builder.apply`/`operation`/`tag`, `Style.apply` (`:568`), `AIDesign.world_box` (`:273`), `Models.catalog` (via Jobs) | Actions, AIDesign, SelfTest |
| AIDesign | `R:ai_design.rb` | `House.find/read/zones/rebuild_room/rebuild_all/plan_edit`, `Jobs.run`, `Builder.operation` | Actions `ai_design_*` |
| Jobs | `R:jobs.rb` | `Bridge`, `Panel.job_update`, `Models.catalog` (`:18`) | House, AIDesign, Actions |
| Bridge | `R:bridge.rb` | `Sketchup::Http::Request` | Jobs |
| Builder | `R:builder.rb` | SketchUp API, `Models.place` (`:195`) | House, AIDesign, RoomGenerator (own path, see below) |
| Units / Style | `R:units.rb`, `R:style.rb` | SketchUp API | `Actions.gated`, `House.place` |
| RoomGenerator | `R:room_generator.rb` | `FurniMaker.run_job` (python `furnimaker/room_design.py`), its own `start_operation` (`:475`) | Actions `room_generator_*`; independent of the engine's `house.build` |
| Procedural | `R:procedural/*.rb` | SketchUp API; `Procedural.operation` (`core.rb:32`) | MCP `proc_*` tools, RoomGenerator, procedural tests |
| SelfTest | `R:selftest.rb` | `Actions::PUBLIC[...]` | `tools/selftest_sketchup.ps1` only |

State that crosses calls: `House` attributes on the SketchUp group (design, rooms, history, plan paths, conversation, ai_memory, validation); `@plan` module variable (`house.rb:12`); `AIDesign` module state `@refs`, `@last`.

## 3. Engine side

Solid arrows are module-level imports; "(lazy)" is an import inside a function.

```
server.py
 |-- _house -> cad_house.job (lazy, server.py:136-139)
 |-- _design("concepts"|"apply"|"alternatives") -> concepts (lazy)
 |-- _design("instruct") -> instructions (lazy) -> concepts, design_spec, furniture.finishes, reference; llm (lazy, instructions.py:209)
 |-- _design("ai_status"|"brief"|"plan") -> llm, programme, layout_solver
 |-- _design("vision") -> reference, vision
 |-- _design("design_refs"|"assistant"|"furniture_ref") -> ai_design -> design_spec, vision (+ furniture.catalog lazy)
 |-- _design("plan_edit") -> plan_edit -> rect_plan, layout_solver (lazy), partitions/roofs/stairs (lazy), llm (lazy, plan_edit.py:1237), project (lazy)
 |-- _design("project"|"budget") -> project, budget, plan_edit
 |-- _documents, _pipeline -> documents, pipeline
 `-- system.health -> health -> llm.status, vision.status

llm.py
 `-- concepts, design_spec, furniture.finishes, furniture.styles; instructions (lazy, llm.py:140,185)   [circular with instructions, resolved by lazy import]

vision.py
 `-- concepts, design_spec, llm (for _post and _chat), furniture.finishes/styles; reference.lab, instructions._set (lazy), furniture.catalog (lazy)

concepts.py -> design_spec, furniture.finishes
design_spec.py -> furniture.finishes, furniture.styles, ceilings (lazy KINDS)

cad_house.py (3019 lines)
 |-- design_spec (lazy in build/job), furniture.{fixtures, geom, parts, finishes, catalog, spec}
 |-- detailing, openings, styling, stairs, partitions, roofs, drainage, floors, ceilings (all imported inside build)
 |-- cad_profile (job, auto_profile), coohom_plan (job + end of build), models (job), validation (end of build, cad_house.py:2016)
 `-- called by: server._house, pipeline.py:93, tests (and the tools scripts)

validation.py -> furniture.geom (rules read operations and report only)
pipeline.py -> cad_house, documents, layout_solver, validation, furniture.brief, joinery, design_spec, instructions (lazy, pipeline.py:144-145)
layout_solver.py -> rect_plan, plan_edit (:385), concepts + programme (lazy :646)
```

Reading rules that matter for the NL upgrade:
- `design_spec` is the leaf everything agrees on (data + validator). `instructions`, `llm`, `concepts`, `vision`, `cad_house`, `project`, `pipeline` all depend on it.
- `llm` <-> `instructions` is a circular pair kept apart by function-level imports. A new intent module should depend on `llm._chat`/`_post` and `design_spec`, and must not be imported by either.
- `cad_house.build` has no dependency on any AI module; AI only changes the design spec it is given. This is the clean seam: Ollama output -> design spec -> build.
- Only `llm._post` touches Ollama in the engine; tests replace it (`E:llm.py:44`).

## 4. Data contracts between modules

| Contract | Producer | Consumer | Shape | Evidence |
|---|---|---|---|---|
| Design specification | `design_spec.complete`, `concepts.apply`, `instructions.apply`, `vision.room_design`, `llm.interpret`, Ruby `rebuild_room` | `cad_house.build` (`DS.room` per room `cad_house.py:1224`), `project`, `budget`, `ai_design` | `{version, style, room_types{type: fields}, rooms{id: fields + sources}, concept}` | `E:design_spec.py:36-47` |
| Room inventory | `cad_house.build` report | Ruby `House.place` -> `rooms` attribute; panel; `instructions.apply(rooms=...)`; `llm.interpret` | `[{id, storey, type, type_source, name, area_m2, vertices, outline}]` | `E:cad_house.py:1229` |
| Operations | `cad_house.build` | `Builder.apply` | list of `solid`/`box`/`furniture`/`paint` dicts with `path` | `R:builder.rb:323`, `E:cad_house.py:2276` |
| Plan files | `House.dump` (Ruby), `cad_profile` (engine) | `house.build` job | `*.sketchup_import.json`, `*.profile.json` paths on disk | `R:house.rb:67-72`, `E:cad_house.py:2322-2350` |
| Job record | `JobManager` | `Jobs.on_poll` | `{id, status, progress, message, result|error}` | `R:jobs.rb:38-59`, `E:jobs.py` |
| Command plan | `command_ai.plan` | `Commander.check/run` | `{reply, steps[{action, args, why}], notes}` | `R:ai/command_ai.py:149-182`, `R:commander.rb:78-141` |
| Validation record | `validation.run` | `House.qa`, panel Check tab, dashboard | `{summary, results[{id, severity, result, evidence}]}` | `E:validation.py:414-441` |
| Conversation turn | `instructions.apply` (`turn`) | Ruby `conversation` attribute, sent back next call | `{said, targets, edits, applied}` max 8 | `E:instructions.py:219`, `R:house.rb:696-713` |

## 5. Where a new module can attach without replacing anything

1. Engine, new file `E:intent.py` (plain-English request -> structured plan), depends on `llm._chat`, `design_spec`, `instructions` helpers; registered by one line in the `KINDS` table (`E:server.py:303-325`) through `_design(...)`. Same pattern as every existing AI job.
2. Engine, new file `E:assets.py` (name -> finish/template/library kind), depends on `furniture.finishes`, `furniture.catalog`, `models`, `reference`. No module depends on it yet.
3. Ruby, new file `R:design_nl.rb` (one module with the apply/inspect steps), depends on `House.find/read/rebuild_room/rebuild_all`, `Builder`, `Jobs`. Registered by two lines: `Actions::PUBLIC` (`R:actions.rb:904`) and `MCP::TOOLS` (`R:mcp.rb:20`). Those two lines are the only edits needed in the files another session is working on.
4. Tests, new files in `engine/tests/` (pattern: `test_llm.py`, `test_instructions.py` replace `_post` with recorded answers).
