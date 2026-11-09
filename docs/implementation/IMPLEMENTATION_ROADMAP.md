# Implementation roadmap (2026-11-09)

Order of work: dependencies first. Each milestone ends with tests in the engine and in SketchUp, a commit and a short report. Major architectural migrations are asked before they start.

| # | Milestone | Depends on | Acceptance |
|---|-----------|------------|------------|
| V1 | Validation rule engine: catalogue (ID, category, severity, method, expected, evidence, fix, human review); existing checks migrated | - | about 60 meaningful rules to start, each tested to fire and to pass |
| DR1 | Dimensioned plan drawings: overall and room dimension chains, opening dimensions, room tags (name, area), north point, title block, in SketchUp scenes | V1 | dimensions measured from the model geometry, checked against the plan data |
| B1 | Room-level BOQ: floor, wall and ceiling areas per finish, paint litres, tiles with wastage, skirting and cornice metres, rates and cost; traceable rows | V1 | each row cites object ids and its formula |
| I1 | Plan interchange JSON (walls, holes, rooms, pillars, beams): import builds a house; export from a built house | - | round-trip test. **Done (2026-11-09)** for straight walls: Coohom-schema export, checked load, and a whole house built from a Coohom plan (`coohom_plan.to_build`, round trip tested). Curved walls, flues and beams remain |
| P5 | Exterior architecture: entrance, cladding, frames, boundary, planting | - | review images |
| DR2 | LayOut sheets from the scenes (plans, RCP, elevations, schedules) | DR1 | `.layout` written and reopened |
| M1 | Electrical layout: switches and sockets per room-type rules, circuit plan symbols | DR1 | counts per room; NBC / IS values flagged for human review |
| E2 | Joinery: material-specific rules (ply / MDF / HDF / particle board), fastener schedule, exploded views | - | cut list vs OpenCutList read-back |
| A2 | Raster / PDF plans: vectorise to I1 JSON with a correction step | I1 | known test drawings reach under 2 % wall-length error; the owner approves before build |
