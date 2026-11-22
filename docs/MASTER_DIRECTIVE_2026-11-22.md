# Master directive 2026-11-22: FurniMaker × FurniMesh × SUAPP × Replica

This is the owner's master development directive and its live status. The research comes first, then the matrix, the architecture, the roadmap, the build and a final audit. This file is the status tracker.

## D1: research report (done 2026-11-22)

| Study | File | Main finding |
|---|---|---|
| FurniMesh | `docs/research/FURNIMESH.md` | Cloud photo-to-mesh only. No construction, no real W/D/H, parts guessed and paid, files of 12–15 MB, photos stored for 5 years. No public user reviews exist. |
| SUAPP | `docs/research/SUAPP.md` | 501 public library entries, mostly redistributed community plug-ins. Only the Elf series and the AI products are documented. Its AI side is paid by credits. |
| Replica | `docs/research/REPLICA.md` | The replica-skill Claude pack: clean-room clone method plus helpers such as parity and brand sweep. No SketchUp-side Replica plug-in was found. A GUI macro recorder is not possible in SketchUp's Ruby API; JSON recipes are. |
| Architect AI audit | `docs/research/ARCHITECT_AI_AUDIT.md` | Two furniture engines share no code. A (Python, the Studio) is broad but has no machining. B (Ruby `procedural/`) has Dynamic Components, System-32 drilling, nesting and DXF, but no button. There are no interactive tools. |

Limits of the research:
- FurniMesh claims are the vendor's own. No hands-on file was inspected, because that needs a paid month.
- SUAPP's ~490 community tools are covered at category level and marked "inferred".

## D2: master feature matrix

The source of truth is `docs/research/feature_matrix.csv`. It has one row per capability with columns for FurniMesh, SUAPP, Replica, our status, class and wave. Score it with:

`python -I <replica-skill>/replica-diff/parity.py docs/research/feature_matrix.csv`

**Parity on 2026-11-22:** 66.7 / 100 on features the competitors have. 0 of 4 must-haves are complete.

**Where we already lead** (neither competitor has these):
- real construction;
- machining;
- nesting;
- CNC DXF;
- a measured photo-match score;
- local, private processing.

These only count once they reach the Studio. Today, machining, nesting and DXF sit in engine B with no button.

**Priority by impact:**
1. One construction kernel with live resize (wave 1).
2. Shop drawings and the library spec (wave 2).
3. Interactive tools and architecture (wave 3).
4. AI design and photo routes (wave 4).
5. Site and terrain (wave 5).

## D3: technical architecture

The decision is **not** to merge the two engines into one by rewriting. Instead, they share one **part contract** plus shared JSON data.

**What lives where:**
- **Ruby side only:** Dynamic Components, observers, undo, `Sketchup::Tool` and the machining read from the as-built model.
- **Python, headless and testable:** part lists, cut list, nesting, banding and DXF maths.
- **Plain JSON data, read by both sides:** construction rules and hardware.

**1. Part contract (`ai_part` attribute dictionary, already used by `procedural/casework.rb`).** Every board group carries:
- `part`, `board`, `t`, `len`, `wid`;
- `band` (per edge: `L1 L2 W1 W2`, each with thickness);
- `grain`;
- `ops` (machining JSON);
- `hw` (hardware references).

Engine A's `builder.rb` must write this dictionary on the **instance**: A shares definitions between Side L and Side R.

The contract also carries a semantic `kind`: side, partition, top, bottom, back, shelf_fixed, shelf_adj, shutter or drawer_front. Without it, `Manufacturing.machine` silently gives empty machining on Studio pieces, because the name regexes, Group-only greps and hinge, handle and runner structure differ (reviewer 2026-11-22). `machine` matches on `kind`, with the name regexes kept as a fallback for engine B.

**For W1, Manufacturing stays in Ruby.** A Python port is deferred.

The W1 meaning of "A and B agree": `Casework.cut_list` read from A's built piece must equal A's Python schedule, row for row. B's own cabinets follow different construction rules.

**2. Shared data (`engine/architect_engine/furniture/standards/`):**
- `boards.json`: materials, stock thicknesses and sheet sizes, with standards per region (India first).
- `hardware.json`: hinges (cup 35/13, plate, overlay), slides, cams, dowels and handles, each with drilling pattern, clearances and unit price.
- `rules.json`: shutter gaps, offsets, System-32 pitch, banding rules.

**3. Shared services (to consolidate in waves):**
- units: one mm parser, used in place of the 6 copies;
- validation: one solid, quality and clearance checker;
- materials;
- library index with spec and version.

**4. Workspaces (UI):**
- Furniture Studio (FurniMaker joins here);
- Manufacturing (cut list, nesting, CNC, hardware, costing);
- Drawings;
- Modelling Tools (interactive);
- Architecture;
- Geometry Quality;
- Automation (recipes);
- Render;
- Site.

The goal is not hundreds of buttons.

**5. Undo:** each user action runs as one `start_operation` / `commit_operation`, with `abort_operation` on any error.

## D4: roadmap

| Wave | Content | Acceptance test |
|---|---|---|
| **W1 construction kernel** | Part contract written by `builder.rb`; boards.json and hardware.json; fix banding 0.0 m and the double cam count; grain in the BOM; Manufacturing (machining, nesting, DXF, totals) wired to Studio pieces with a Manufacturing button; real hinge and slide geometry from hardware.json | Wardrobe 1800 → 2400 wide: panels, doors, hinge positions, banding metres, cut list and nested sheets all update. A and B cut lists agree. One undo step. The DXF reads back. Load-checked in SketchUp. Tests pass. |
| W2 documentation + library | Per-piece shop sheet (plan, front, side, section, exploded, hardware table); library saves spec, generator version and licence; door systems (inset, overlay, shaker, glass, sliding); costing; Dynamic Component attributes | Sheet passes plotted QC. Library item rebuilds from its spec. |
| W3 modelling tools + architecture | ~20 `Sketchup::Tool` tools in workspaces: panel-from-face, drill, groove/rabbet, align, mirror, array along path, smart offset, round corner, profile sweep, wall/opening/lintel, roof, solid check and repair, cleanup, room areas; JSON recipe automation | Each tool is tested on real scenarios in SketchUp. |
| W4 AI | Photo to parametric construction for every casework kind; natural-language kernel commands; room-aware fit and clearance; TRELLIS mesh route | Photo-match score; owner journey test. |
| W5 site | Terrain from contours, site massing | — |
| D6 | Final competitive audit with parity re-scored, plus independent reviewer and GPT/Gemini review | — |

## Status

| Item | Status |
|---|---|
| D1 | done |
| D2 | done (v1) |
| D3 | done (v1, reviewer check pending) |
| D4 | done (v1) |
| W2 | done 2026-11-22. Door styles (overlay, inset, shaker, glass, sliding), costing, per-piece shop sheet, library record, read-only DC attributes. Tested in SketchUp (waves suite). Open: folding and louvre doors; DC-driven resize. |
| W3 | done 2026-11-22. 19 `Sketchup::Tool` tools (`modelling_tools.rb`) plus JSON recipes (`recipes.rb`), all tested in SketchUp (`selftest_w3.rb`). Open: the roof is a solid mass; no curved panels or moulding sweeps. |
| W4 | done 2026-11-22. Words on a Studio piece (`nl.py`, `furniture_ai.rb`), fit and clearance rules (`fit.py`), reading to piece for 9 casework kinds (`from_reading.py`). Open: TRELLIS route not installed; room fit not yet run against a built room in SketchUp. |
| W5 | done 2026-11-22. Terrain from contours (`site_terrain.py`), site massing (`site_massing.py`), Ruby `site_terrain.rb`, panel buttons. |
| D6 | done 2026-11-22: `docs/research/D6_COMPETITIVE_AUDIT.md`. Parity vs FurniMesh 66.7 → 83.3; vs SUAPP (matrix rows) 87.7. GPT / Gemini review not done (not signed in). |
| W1 | built and tested 2026-11-22, committed b211652. Part contract (`ai_part` + `ai_hw`, kind, band tokens with thickness, grain, floats) written by `builder.rb`; hardware.json; one cam count; one hinge rule (india.json); Manufacturing reads Studio pieces; Manufacturing button; Wardrobe 1800 to 2400 test in `selftest.rb` (`w1_steps`) passes; Python test `test_w1_part_contract.py`. Open: real Ctrl+Z not exercised in the hidden test instance (one-step proven from the operation log); other part families (tables, beds) carry the record but are not machined; boards.json and rules.json not split out (india.json holds them). |
