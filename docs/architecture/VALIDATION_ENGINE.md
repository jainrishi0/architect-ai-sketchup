# Validation engine (design, V1)

Each rule is data:

| Field | Meaning |
|-------|---------|
| `id` | for example `GEO-001`, `CLR-012` |
| `category` | one of the categories below |
| `severity` | `info`, `warn`, `error` or `blocker` |
| `description` | what the rule checks |
| `method` | engine data or SketchUp entities |
| `expected` | the condition that should hold |
| `result` | pass, fail or n/a |
| `evidence` | object ids and values |
| `fix` | the suggested correction |
| `human_review` | true for code and safety rules |

Categories: geometry, hierarchy, walls, rooms, dimensions, openings, clearances, collisions, components, materials, joinery, construction, drawings, BOQ, export, performance, missing information, accessibility, code.

**Code rules** carry `human_review: true` and a cited source; compliance is never asserted automatically.

**Implementation plan:**
- engine `validation.py` with a rule registry, run on every house build into `report.validation`;
- SketchUp-side rules (solids, tags, materials, reopen) in Ruby, with the same record format;
- a panel QA tab listing failures with "select evidence".

## Status (2026-11-09)

**Implemented** in `engine/architect_engine/validation.py`:
- 27 rules in 14 categories;
- run on every house build, into `report.validation`;
- the build message in SketchUp shows the QA summary and the failing rules with their evidence;
- the full result is stored on the house group (attribute `validation`).

Each rule is proven by a test to fire on a planted fault.

**Next:**
- migrate the SketchUp-side checks (solids, tags, reopen) into the same record format;
- a QA tab in the panel;
- clash and accessibility rules;
- extend toward the long-term catalogue with meaningful rules only.
