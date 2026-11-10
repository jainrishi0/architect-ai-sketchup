# AI6: complete house design intelligence (start-of-stage report, 2026-11-11)

## 1. What exists (verified in code)

**Design decisions as data**

- `design_spec` holds the decisions per room type and per room: floor, walls, ceiling, skirting, style, panels, and (since AI5) lighting. They are validated, and each value records its source.

**Plan model**

- `rect_plan.Plan` and `plan.json` bundles: rooms, doors, passages, windows, columns, shafts, furniture, balconies, bays, chamfers, floors with their origins, stair and terraces.
- `plan_edit` applies a checked edit and versions it, reporting the rooms it changed.

**What the house group carries in SketchUp**

- design;
- plan files;
- the rooms inventory (id, storey, type, area);
- version history and conversation;
- `ai_memory` (approved AI5 designs);
- views, storeys, schedule, stairs, validation;
- the Coohom plan.

**Concepts**

- 8 whole-house concepts: warm contemporary, Japandi, modern Indian, Scandinavian, industrial loft, classic elegance, modern luxury, art deco neoclassical.
- Room alternatives (AI3).

**Validation**

- `validation.py`: 27 rules, each with an ID, category, severity, expected value, fix and source (the start of AI11).
- `Plan.checks`: about 30 planning checks.

**Quantities**

- `boq.py` groups the model's parts by category and material, with the quantities and basis the engine states.
- The builder writes the opening schedule and the lighting report per room.

**AI5**

- `ai_design.consistency` (rooms of one type that differ; drift from approved designs) and `ai_design.suggest`.

## 2. What is missing for AI6

- **No single project record.** The pieces above are spread over house attributes, plan folders and memory.
- **No relationship graph.** Shared walls with their lengths, shared and stacked slabs, wet-stack alignment, balcony access, furniture ownership and shared finishes are not computed together.
- **No impact report** of what a change affects across finishes, ceilings, skirting, drawings and BOQ.
- **Partial regeneration exists only for design changes to one room** (`rebuild_room`). A plan change rebuilds the whole house.
- **Five design languages from the command are missing:** minimalist, traditional Indian, biophilic, Mediterranean, transitional. Mixing languages per room has no coherence rule.
- **No budget layer:** tiers, room-wise budgets, configurable dated rates.
- **Recommendations are per room** (AI5), not project-wide: must-haves missing from the plan, unused space, storage per bedroom, lighting levels against target.

## 3. Dependencies and risks

- AI6 reads the plan bundle, so it covers drafted houses fully. A house imported from a DWG has no `plan.json`; for those it falls back to the build report: rooms, areas, openings, adjacency from the walls.
- **No supplier prices may be invented.** The rates file ships empty, with its source and date fields, and costs appear only where the owner has entered a rate.
- Partial regeneration of walls is limited by the builder's one-hatch-per-storey wall model. Zone-level rebuilds (finishes, ceilings, furniture, lights) are practical now; walls rebuild per storey.

## 4. Milestones

| Milestone | What it delivers |
|---|---|
| AI6-M1 | `project.py`: the project record from house data plus the plan bundle (project, architecture, interior, decisions); the relationship graph (adjacent rooms with shared wall lengths, door and passage links, wet stacks over storeys, balconies, furniture ownership, shared finishes); impact analysis for a set of changed rooms. Engine job, Ruby action, panel summary, tests. |
| AI6-M2 | Design languages: the 5 missing concepts; per-room languages with a coherence check (palette and material distance between neighbouring rooms). |
| AI6-M3 | Project-wide recommendations: must-haves against the plan, unused or oversized space, wardrobe run per bedroom, lux against target from the lighting report, inconsistent language, impractical furniture from the plan checks. |
| AI6-M4 | Budget: tier presets (economy to luxury) as finish palettes, room-wise quantities by trade, a configurable rates file (empty, with source and date fields), and a comparison of two tiers. |
| AI6-M5 | Design memory extended: rejected alternatives, approved finishes, hardware and furniture designs reused by name ("use the approved wardrobe"). |
| AI6-M6 | Partial regeneration: a plan edit rebuilds only the affected storey's zones where possible, reported. |

## 5. Acceptance criteria (from the command)

- Multi-room coordination.
- Multiple styles.
- Shared materials and walls.
- Project-wide and room edits.
- Budget changes.
- Conflicting requirements.
- Design memory.
- Save and reopen.
- Partial regeneration.

Each is proven by engine tests and a SketchUp flow step, with a visual review where there is geometry.
