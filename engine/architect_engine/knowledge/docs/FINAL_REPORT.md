# Knowledge programme: final report (Phases 1-6)

Date: 2026-11-11. Central repository: architectural-cad-bim-automation (commit e4ecce5 and after).
Architect AI: architect-ai-sketchup (commits cad23ba, 34feec2).

## 1. Accounting

| Item | Status |
|---|---|
| Scribd documents catalogued and kept | 1,333 of 1,464 catalogued |
| Text documents read | 853 (about 10 unreadable: scrambled or blocked text) |
| Drawing-only documents visually inspected | 480 of 480 logged; about 167 every page seen, about 313 seen in part (stated per row); 38 low value |
| Rule base | 158 rules: 43 checked on every building, 51 drive generation, 64 reference (searchable) |
| Knowledge files synced to Architect AI | 12 (rule base + 11 notes), manifest verified on a fresh checkout |

## 2. What was implemented

Phase 1 (rules into the generator): structured rule base (`src/archcad/data/rules.json`, built by
`tools/build_rules.py`); clearance checks for beds, wardrobes, WC and basin fronts, showers, doors, stairs;
placement fixes so generated plans meet them; room-wise gypsum drops and fans on the RCP; wet-room floor steps;
numbered switch boards with a schedule sheet; wardrobe loft and zones on the joinery sheet; eight recommendation
checks reported as advice; `RULE_STATUS.md`.

Phase 2: `SCRIBD_VISUAL_INSPECTION.md`, one row per drawing-only document with ID, pages seen, region, findings.

Phase 3: web cross-check of every open conflict; `GAP_AUDIT.md` conflict register with region split and the
generator default; switch height moved to 1200-1350; two fans in fan rooms longer than 5 m (RCP, schedule, load);
minimum habitable and kitchen areas checked as advice; twelve region-tagged reference rules.

Phases 4-5 (Architect AI): `engine/architect_engine/knowledge` package (rule, value, search, for_room, answer,
verify), engine job `knowledge.query`, validation rule RUL-001 reading its limits from the knowledge base,
`docs/KNOWLEDGE_BASE.md`; `tools/sync_knowledge.py` keeps the two copies identical (`--check` mode).

## 3. Test results

| Suite | Result |
|---|---|
| CAD/BIM generator, full | 193 tests OK (1 skipped), 823 s |
| Architect AI engine, full | 226 tests; 1 failure (validation coverage test did not know RUL-001) fixed; validation + knowledge tests re-run OK |
| Fresh-checkout knowledge verify | ok, 12 files, 149 rules |

End-to-end on real briefs: "3 bhk house on 40x60 plot", "2 bhk flat", "4 bhk house on 50x80 plot",
"1 bhk flat", "20 room hotel", "office for 30 people" all generate full sheet sets at unchanged scales.

## 4. Limits, stated honestly

- BIS primary texts were read on 2026-11-11 (NBC 2016, IS 732, IS 1742, IS 1172, Harmonised Guidelines 2021):
  eight rules corrected or confirmed with clause numbers, five added (GAP_AUDIT.md, "Primary-text check").
  Nothing here is code compliance; local bye-laws can differ from the NBC.
- About 313 drawing-only documents were seen only in part; the 399-page plumbing handbook did not render.
- 57 rules are reference only (no geometry to check yet: point heights, cubicles, kitchen bands, refuge floors).
- Commercial (hotel, restaurant, office, retail) standards are recorded but mostly not enforced.
- The four key books were read through their Scribd text layers earlier; parts not available in the reader
  remain unread.
- Architect AI's own uncommitted work in other files (cad_house, design_spec, floors, instructions, vision,
  test_ai7, selftest) was left untouched.

## 5. Next work

1. Fixture counts for hotels, restaurants, shops (NBC Part 9 Tables 2-15) into the commercial generators; urinals and basins in office toilets.
2. Apply reference rules where geometry exists (electrical point heights on elevations, public toilet cubicles,
   kitchen band heights, wardrobe loft zones).
3. A region flag in the brief to choose IN or INTL values where they conflict.
