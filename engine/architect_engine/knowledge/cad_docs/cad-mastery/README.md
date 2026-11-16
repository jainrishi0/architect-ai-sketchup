# CAD mastery: roadmap, progress tracker and knowledge-base index

Read [HONEST_GAP_ASSESSMENT.md](HONEST_GAP_ASSESSMENT.md) first: it lists where the work is still far from professional standard.

This page is the persistent tracker for the "complete architectural CAD, interior, BIM and engineering mastery" programme. Knowledge is stored where the tool uses it, so a rule is never written down without being checked:

| Kind of knowledge | Where it lives |
|---|---|
| Machine-readable rules: codes, ergonomics, zoning, Vastu, fire, lighting, false ceiling, joinery, MEP, accessibility, the dimension database. Each rule has a source and a confidence level. | [`src/archcad/data/standards.json`](../../src/archcad/data/standards.json) |
| Rules explained for people | [`docs/knowledge/DESIGN_AND_DRAFTING_STANDARDS.md`](../knowledge/DESIGN_AND_DRAFTING_STANDARDS.md) |
| Installed software inventory | [`docs/environment-audit.md`](../environment-audit.md) |
| YQArch command reference and test results | [`docs/cad-mastery/yqarch/`](yqarch/README.md) |
| Proof that a capability works | `tests/` (129 tests), plus the `.\run.ps1 -AutoCAD` chain: DXF, then DWG, then AutoCAD reopen, then a scaled PDF plot |

The 28 folders suggested in the brief (`01_CAD_FUNDAMENTALS` … `28_API_DOCUMENTATION`) are the topic index below. A folder is only created when it has verified content.

**Status key:**
- **Done:** built and verified (tests and AutoCAD).
- **Partial:** part of the topic works and is verified; the gaps are listed.
- **Not started**

## Phase tracker (updated 2026-11-09)

| # | Phase | Status | What works and is verified | Next verifiable step |
|---|---|---|---|---|
| 0 | Environment audit | Done (read-only) | AutoCAD 2023 and 2025, Core Console, 3ds Max, SketchUp, Blender, IfcOpenShell, three AutoCAD MCPs, Ollama (`qwen3:8b`), YQArch 6.7.4c. | — |
| 1 | Architecture and interior fundamentals | Partial | Room minimums, daylight, zoning, Vastu, wall assemblies. | Style catalogue (finish palettes per style) feeding the finish schedule. |
| 2 | Ergonomics | Partial | NKBA kitchen triangle and aisle, bedroom use zones (600 clear), searchable dimension database (`archcad dims <term>`) with min/standard/comfortable/premium/accessible tiers. | More items (sofa, dining, office workstation). |
| 3 | Zoning and space planning | Partial (honest: see HONEST_GAP_ASSESSMENT.md) | Public, semi-private, service and private zones; service rooms never through private rooms; wet rooms clustered; circulation share; adjacency matrix; intimacy gradient; bubble diagram sheet; carpet and built-up area; site plan with ground coverage and FAR/FSI. | Cross-ventilation check. |
| 4 | CAD fundamentals | Partial | DWGs now carry native AutoCAD objects: DIMLINEAR dimensions in an ARCHCAD dimension style at the sheet scale, ANSI31 HATCH objects, and block references with attributes (ROOMTAG: name and area; ROOMNUM; GRID). AutoCAD's own counts of each type are checked against the generator's prediction on every sheet. The portable DXF R12 keeps plain lines for independent validation. | Door/window and furniture blocks; a layer template with line weights; LWPOLYLINE walls. |
| 5 | Technical drawings | Partial (35 sheet types) | Site plan, bubble diagram, plans, furniture, dimensions, flooring layout, sections, elevations, isometric, RCP, MEP plans and schedules, plumbing isometric, fire plan, BOQ, false-ceiling details, joinery shop drawings and cutting list, interior elevations, toilet detail, finishes, stair detail, Vastu. | Door/window details, wall setting-out plan. |
| 6 | Interior technicality | Partial | Shared fixture model; kitchen, bath, bedroom furniture placed by search; joinery modules, hinges, cutting lists. | Laminate/veneer and hardware schedules. |
| 7 | False ceiling and lighting | Partial | GI framework plan and section; lumen-method fittings per room with achieved lux. | Ceiling types (cove, tray) and access panels. |
| 8 | Electrical | Partial | Circuits, load, main breaker, RCCB, single-line diagram, voltage drop per circuit with cable upsizing. | Earthing and conduit routes. |
| 9 | Plumbing | Partial | Fixture units, traps, slopes, water demand, riser, plumbing isometric. | Hot water and inspection chambers. |
| 10 | HVAC | Partial | Split-AC tonnage by area chart and by a simplified peak heat-load calculation (flagged when the calculation exceeds the selection); exhaust. | Duct sizing for ducted systems. |
| 11 | Fire and life safety | Partial | Escape routes and travel distance, exit door, corridor and stair widths, detectors, extinguisher, fire blanket, fire plan sheet. Upper floors exit by the stair. | Fire-rated doors and compartments for larger buildings. |
| 12 | Isometric and projections | Partial | Building isometric, plumbing isometric. | Exploded axonometric. |
| 13 | 3D modelling | Partial | IFC4 export, one storey per level. | Blender/Bonsai smoke test. |
| 14 | YQArch | Partial (tested, kept manual) | 477 commands inventoried; loads in full AutoCAD 2025 (685 commands), not in Core Console. Decision: manual by default, automate on request with `scripts\yqarch_probe.ps1`. | — |
| 15 | BIM and IFC | Partial | IFC4 walls, slabs, spaces, openings, doors, windows, storeys; Pset_WallCommon, Pset_SpaceCommon, Qto_WallBaseQuantities, Qto_SpaceBaseQuantities (space area checked against the model). | Classification (Uniclass / OmniClass) and COBie. |
| 16 | Indian codes | Partial | NBC 2016 Parts 3, 4 (summaries), 8 (lighting summaries), 9; CPWD / IS 732; HGSUA 2021. | Edition and date on every rule. |
| 17 | Quantities and BOQ | Partial | Measured BOQ, area statement, `boq.csv`. | Rates (needs local data). |
| 18 | Drawing set and presentation | Partial | Title blocks with revision and issue status, sheet numbering, A3 PDFs to scale. | Revision history table. |
| 19 | AI CAD automation | Partial | Plain English to brief (Ollama, rules fallback), brief to plan, parametric edits, multi-storey, Vastu briefs, accessible briefs, studio to 4BHK. | More room types (office, retail). |
| 20 | Automated QA | Partial | Severity levels (critical to informational) on every finding; DXF validator; AutoCAD reopen check; PNG ink check; duplicate and zero-length lines. | Clash checks between MEP layers. |
| 21 | Research method | In use | Every rule records source, confidence and type (code, recommendation, tradition, assumption). | — |
| 22 | Practical projects | Partial | Studio, 1BHK, 2BHK, 3BHK, 3BHK Vastu, accessible 2BHK, duplex, restaurant (sibling session). | Office, retail. |
| 23 | Knowledge system | Done | This tracker, `standards.json`, the docs above. | — |
| 24 | Final acceptance | Not reached | 17 of 20 criteria have partial or full evidence. | Close the "next steps" above. |
| Vastu | Vastu Shastra | Done (single storey) | 3 × 3 mandala with true north, room zones, entrance padas, Brahmasthan, glazing; Vastu briefs score layouts; analysis sheet. | Multi-storey Vastu, pooja placement. |

## Verified demonstrations

| Run | Command | Result |
|---|---|---|
| 3BHK | `.\run.ps1 -AutoCAD -Brief benchmark\brief-3bhk.json` | Entrance into the living room, master deepest; all sheets reopened and plotted. |
| 3BHK Vastu | `.\run.ps1 -AutoCAD -Brief benchmark\brief-3bhk-vastu.json` | Kitchen SE, master SW, living NE, entrance E. |
| Duplex | `.\run.ps1 -AutoCAD -Brief benchmark\brief-duplex.json` | 57/57 DWGs; IFC with 2 storeys. |
| Plain English | `.\run.ps1 -AutoCAD -Describe "3 bhk house on a 40 by 60 feet plot, east facing, with a study"` | 32/32 DWGs including the site plan. |

| 4BHK on a 50 × 70 ft plot (spine plan) | `.un.ps1 -AutoCAD -Describe "4 bhk house on 50 by 70 feet plot with utility and store"` | 35/35 DWGs; spine typology, no privacy failures. |

## Known open findings (reported by the checks, not hidden)

- 3BHK on a 40 × 60 ft plot: the plot is too narrow for a two-sided spine, so the corridor plan wins with Bedroom 3 reached through Bedroom 2 (a one-sided spine is the next step).

- Duplex: the first-floor Family Lounge is reached through Bedroom 2 (the upper band holds too many rooms for every one to meet the corridor).
- Vastu 3BHK with a pooja room: the pooja is now in the NE; Bedroom 3 lands in the SE (minor).
- Small plots (studio on 20 × 40 ft) leave less buildable area than the programme.

## Rules for this programme

- Read-only first; experiments use copies under `outputs\`; YQArch and user drawings stay untouched unless you approve a test.
- Every rule carries its source, confidence and type.
- Advisory findings never claim code compliance. Final design needs a licensed architect and engineers.
