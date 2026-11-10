# ARCHITECT AI: project status (audit of 2026-11-10)

This is a read-only audit of the repository at commit `f7bb5d4` on `main`. It was written before the AI4-completion and AI5 work in the owner's master command.

The details of each milestone are in [PRO_PROGRESS.md](PRO_PROGRESS.md). This page is the consolidated picture.

**Status labels**

| Label | Meaning |
|---|---|
| **Tested** | Implemented, with automated tests and a run inside SketchUp 2026 that passed. |
| **Unit-tested** | Engine tests pass, but there is no end-to-end run in SketchUp, or only a narrow one. |
| **Partial** | Some of the capability works; the gaps are named. |
| **Planned** | Not implemented. |

## 1. Architecture

```
SketchUp 2026 (Ruby extension, extension/architect_ai/)        Python engine (engine/architect_engine/)
  panel.rb + ui/panel.html|js|css   (HtmlDialog: Design tab)       server.py: job kinds (house.build, ai.*, furniture.*)
  actions.rb  (panel + MCP actions)  --->  jobs.rb --->  engine.rb / bridge.rb  --->  local loopback process
  house.rb    (house build, rebuild, instruct, brief, reference)  <---  JSON results (builder operations)
  builder.rb  (operations -> groups, components, materials, tags; one undo step)
  models.rb   (model library on A:\SKETCHUP\ArchitectAI Models)
  style.rb, package.rb, render_export.rb, selftest.rb, mcp.rb
                                                                   Ollama on 127.0.0.1:11434 (llm.py, vision.py)
```

- **Who does what.**
  - The engine does all the design reasoning and all the geometry. It returns *operations*: solids, furniture trees, materials and tags.
  - Ruby only applies those operations. No AI-generated code runs in SketchUp.
- **Talking to the AI.** The engine reaches Ollama on the loopback address only. A remote host is refused (`llm._base`).
- **Rebuilds.** A house keeps on its SketchUp group:
  - its design, as a `design_spec` JSON;
  - the paths of its plan files;
  - its room inventory;
  - a version history of 30 entries;
  - the conversation, last 8 turns.

  Every rebuild is one undo step.

## 2. Milestones done (from PRO_PROGRESS.md and the git log, 94 commits)

| Milestone | What it delivered | Status |
|---|---|---|
| Phases F0–F3, B, D1, A1 | Furniture generator (16 templates), demo room, units, CAD intake | Tested |
| Q0–Q11 | House integration from a DWG/DXF: walls per element, structure (visual only), trims, stairs and railings, door and window families, functional components, ceilings, furniture, presentation package, photoreal polish | Tested (tags `q7-complete`, `q8-complete`, `q9-complete`) |
| AI0 | Design decisions as data (`design_spec`, validate) | Tested |
| AI1 | House pipeline in the panel; room inventory; rebuild one room | Tested |
| AI2a–c | Ceilings for any room outline; skirting; wall layers at openings | Tested |
| AI3a–b | Design concepts, room alternatives, design studio in the panel | Tested |
| I1 | Coohom plan import and export | Tested; curved walls are listed as "unbuilt" |
| AI4a | Local language model (`qwen3:14b`) for free-text instructions and briefs | Tested (recorded-response unit tests plus a SketchUp flow) |
| AI4b | Conversation history; brief → room programme | Tested |
| AI4c | Layout solver: brief → one drafted single-floor plan, built in SketchUp | Tested (`ai_draft_plan` flow step: 25/25 plan checks) |
| P1–P2 | Premium viewport style, panel styles (neoclassical, art deco, wainscot, niche), island raft ceiling, drapes | Tested; the owner judges it **not yet high-end** |
| P3 (AI5 start) | Reference photo → design edits; furniture photo → a generated piece | Tested (`ai_reference_furniture` flow step) |
| P4 | Model library: 54 real models, 42 used; unit and shape repair | Tested (house 15/15, standard 83/83, engine 165 OK) |

## 3. AI4 in detail

**AI4a: instructions and briefs** (`llm.py`, `instructions.py`)

- A rule parser handles fixed phrasing. The model gets only the clauses the parser leaves over.
- The model answers in a JSON schema whose values are enums of what the engine knows (finishes, room types, fields).
- Code then checks every edit:
  - scope: only the rooms the clause names;
  - field: only what the clause asks about;
  - value type;
  - `design_spec.validate`.
- `extract_brief` turns a client's words into a brief form.
- **Tested:** 16 recorded-response tests (`test_llm.py`), plus a live SketchUp flow.

**AI4b: conversation and the room programme** (`instructions.apply(history)`, `programme.py`)

- Words like "it", "there" and "the same in the living room" resolve against the last turn.
- A brief becomes a room programme: zones, areas scaled to the carpet area, NBC minimums.
- Optional room types are kept only when the client named them.
- **Tested** (unit tests and the flow).

**AI4c: drafted plan** (`rect_plan.py`, `layout_solver.py`)

- **One fixed arrangement only**, with these parts:
  - a west bedroom wing;
  - a public column (living, hall, north row);
  - a service column;
  - the prime façade facing south.
- Up to 4 suites. Rectangular rooms only.
- 25 generic plan checks, covering:
  - NBC sizes, rooms tiling the footprint, door widths, nibs and swings, clear zones;
  - daylight, zoning and privacy;
  - wet-room pairing, ventilation, bed clearances, circulation.
- **Tested:** `test_layout_solver.py` (4 tests) and a SketchUp flow.
- **Known:** the carpet area can overshoot the brief (152.7 m² against 130.1 m² in the flow test), and the report says so.

**Not in AI4 yet** (the work in the master command, AI4-1 to AI4-6):

| Item | Missing capability |
|---|---|
| AI4-1 | No edits to furniture or walls by instruction. |
| AI4-2 | No alternative arrangements and no orientation choice. |
| AI4-3 | No multi-floor drafting. The builder can stack storeys and build a stair from a drawing, but the solver drafts one floor. |
| AI4-4 | No non-rectangular rooms. Coohom ARC walls are not built. |
| AI4-5 | No balconies or terraces in the solver (the roof parapet exists). |
| AI4-6 | A drafted plan cannot be edited by conversation; only the design (finishes, ceilings) can. |

## 4. Local AI setup

| Item | State |
|---|---|
| Ollama | Installed and running on 127.0.0.1:11434 |
| `qwen3:14b` (9.3 GB) | Text only. AI4: instructions, briefs. **Cannot read images.** |
| `qwen3:8b` (5.2 GB) | Fallback text model |
| `qwen2.5vl:7b` (6.0 GB) | **Vision model in use** for AI5 (`vision.py`); `/api/chat` with images |
| `nomic-embed-text` | Installed; not used by the engine |
| GPU | NVIDIA RTX 3080 Ti Laptop, 16 GB VRAM, driver 581.57 |

- **Memory.** `qwen3:14b` and `qwen2.5vl:7b` together are about 15.3 GB of weights. They do not both stay loaded at full context, so Ollama swaps them. The workflow calls them one after the other, never at once.
- **Downloads.** No new download is needed for the AI4 and AI5 work below.

## 5. SketchUp extension, engine, generators, validation

- **Extension:** 19 Ruby files, about 5,400 lines. **Engine:** about 11,500 lines of Python. **Tests:** 165 engine tests in 27 files.
- **Geometry generators:**
  - furniture: 16 templates (sofa, sofa_l, armchair, bed, bedside, wardrobe, dresser, desk, office chair, dining table and chair, coffee table, TV unit, bookcase, kitchen base and wall units);
  - fixtures: niche wall, wainscot, art;
  - architecture: walls, openings, slabs, ceilings, stairs, trims;
  - detailing: downlights, coves, rafts.
- **Validation:**
  - `design_spec.validate` (design edits);
  - `Plan.checks` (plans);
  - engine QA (`validate.py`: DEC, CEL codes);
  - SketchUp self-test suites: house 15 checks, standard 83, flow 22, which cover manifold solids, tags, reopening a saved model, and materials.
- **Materials:** 75 finishes (`furniture/finishes.py`), some from ambientCG textures.

## 6. Planner, programme, furniture and materials

- **Brief parser:** model-based (`extract_brief`) plus pattern fallbacks for areas.
- **Room programme:** `programme.from_brief`.
- **Plan solver:** `layout_solver.solve`.
- **Furniture catalogue:** `furniture/catalog.py`, with standards in `furniture/standards/`.
- **Model library:** 54 real `.skp` models on `A:\SKETCHUP`. These are local only, never in the repository.

## 7. Image understanding (AI5 so far)

**`vision.read(image, kind)`**

- `qwen2.5vl:7b` returns a fixed form: style, floor, walls, ceiling, palette words, furniture pieces.
- Colours are measured from the pixels (`reference.palette`), never taken from the model.

**`room_design(reading, design, target)`**

- Turns the reading into design edits for one room, a room type, or the whole house.
- Colours, floor, walls, panel style and ceiling are covered. Exterior finishes are excluded.

**`furniture_spec(reading)`**

- Gives a generator template and its parameters: arm style, leg style, materials.
- **Sizes come from the standards, not from the photo.** No dimensions are asked for.

**Status**

- Tested: 4 unit tests and the SketchUp flow `ai_reference_furniture`.
- **Partial.** It does not do any of these:
  - several images at once, or mixing them;
  - selecting a room or area in the model;
  - reading the layout from a photo;
  - asking for dimensions;
  - alternatives;
  - documentation per piece;
  - a mini-assistant.

## 8. Design tab and conversation

- **Panel sections:** house build, concepts, room alternatives, instruct (with the "let the local AI read" option and a New conversation button), brief box, draft plan, reference photo, model library.
- **History:** the conversation is kept in the model (last 8 turns), along with version history (30 entries, restore and undo).
- **No mini-assistant:** there is no contextual assistant for reference images, and no selection-aware workflow.

## 9. Documentation and technical output

- Furniture schedule, BOQ basis and presentation package from Q9 and Q10. The house report has a schedule.
- Per-piece technical drawings (views, exploded views, cutting lists) exist only for generated furniture through the furniture studio. There are none for reference-built pieces.

## 10. Tests, reviews, defects

- **Last full run:** house 15/15, standard 83/83, engine 165 tests OK (P4).
- **Visual reviews:** the owner's verdict is "still not good" for the overall premium look; in particular the living room is plain.
- **Known defects and limits:**
  - The built-in Cycles render does not show library models.
  - 12 library models are excluded and need a hand rebuild.
  - There is no slatted ceiling, beam ceiling or herringbone floor.
  - There is no curved-sofa generator.
  - The plan's carpet area can overshoot the brief.
  - Coohom curved walls are not built.
- **Unverified:** professional visual quality against the owner's 13 references. No claim is made.

## 11. Git and backups

- **Branch:** `main` only; the remote is `github.com/jainrishi0/architect-ai-sketchup` (private).
- **Tags:** `q7-complete`, `q8-complete`, `q9-complete`, `quality-audit-baseline`, `runner-fix`.
- **Baseline:** `f7bb5d4`, clean apart from the untracked `graphify-out/`.
- **Backups:** the remote repository plus the tags. The model library on A: is outside Git by design (licences).

## 12. Partial, missing or disconnected

- **Partial:**
  - AI5 photo reading: one image, whole-room or whole-house edits;
  - furniture from a photo: template parameters only.
- **Missing:** everything in AI4-1 to AI4-6 and AI5-1 to AI5-8 that sections 3 and 7 list as not done.
- **Disconnected:** `nomic-embed-text` is installed but unused.

## 13. Sequence for the work that follows

**AI4**

1. **AI4-6 and AI4-1 first:** a plan model saved with every drafted plan, edited by instructions. The rule parser plus the local model choose operations from a fixed set:
   - resize a room by moving a shared wall;
   - move, rotate or remove furniture;
   - change a room's use;
   - move or widen a door;
   - add a balcony or bay.

   Each edit is checked by `Plan.checks` and refused if it adds a failure. Each version is kept, with a before-and-after comparison.
2. **AI4-2:** plan options for each prime façade and each wing side, compared on checks, carpet area, daylight and privacy.
3. **AI4-5 and AI4-4:** balconies (slab and railing) and bays (angled or curved, built as faceted walls) on outer walls.
4. **AI4-3:** a duplex. The ground floor gets the public rooms and a stair; the upper floor is stacked on the same structure with a stair void.

**AI5**

1. Select a room in the model.
2. Read many reference images, each tagged with what it contributes.
3. Merge them with user rules and resolve conflicts.
4. Alternatives A, B and C.
5. Furniture from a photo, with size questions.
6. The mini-assistant over all of this.
7. Design memory across rooms.
