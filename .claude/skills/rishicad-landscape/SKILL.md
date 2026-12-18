---
name: rishicad-landscape
description: Landscape and water-feature sets for the owner - Aurelia garden (LG-01, LG-02 waterfall, LG-02A pond section), infinity pool terrace, feature fountain FF-01, waterfall FS-01 v2 and fountain FS-02 - sections and build-ups (RCC, PCC, membrane, coping, stone), plans and symbols, levels and datums, pump and overflow services, planting schedules and stone, owner decisions and open items. Use for any garden, pool, pond, fountain or waterfall sheet, section or model.
---

# rishicad-landscape

Full research (every project, level, build-up, service value, planting list, score and open item, with file and line): `references/LANDSCAPE_SOURCE_REPORT.md`. Read only the section you need.
Owner clean-section rules: `rishicad-sections-iso`. Aurelia set conventions: `rishicad-aurelia`. Landscape 3D: `rishicad-sketchup-3d`.

## Projects (status at 2026-12-18)
| Project | Folder | Sheet | Status |
|---|---|---|---|
| LG-01 Aurelia garden layout and sections | `A:\AUTO CAD\projects\aurelia_garden\` (lg01_garden.py) | A0, plan 1:25, sections 1:50, details 1:10 | QC 10; reviewer plateau 8.0 |
| LG-02 waterfall concept (FINAL) | same (lg02_waterfall_garden.py) | A0, plan and elevation 1:25, section C-C 1:20 | owner final 2026-12-08 |
| LG-02A waterfall pond section | same (lg02a_waterfall_section.py) | A1 ISO, section 1:12, details 1:10 | not issued; fresh reviewers 5-6.5 |
| Infinity pool terrace | `A:\AUTO CAD\projects\infinity_pool_terrace\` (FINAL_SET; options; superseded) | A-01 at 1:96, A-05 at 1:24 | 10-AI avg 7.8; 8.5 not reached |
| FF-01 feature fountain, dual bowl | `A:\AUTO CAD\projects\feature_fountain_dual_bowl\` (ff01_section_plan.py) | A2, section 1:25, plan 1:50 | QC 10; reviews 7.5 |
| FS-01 v2 natural waterfall | `A:\AUTO CAD\projects\waterfall_FS-01_v2\` (fs01_waterfall_v2.py) | A1 at 1:20, details 1:5 and 1:10 | reviewer 7.4; not for construction |
| FS-02 landscape fountain S-S | `A:\AUTO CAD\projects\fountain_sections\` (fs02_landscape_fountain_exact.py) | A2 1:10 (traced from owner image) | QC 10 |
| Acrylic light-box ceiling (not water) | `A:\AUTO CAD\projects\acrylic_lightbox_ceiling` | room 14 x 16 ft, 2 ft grid | see memory |

## Owner rules
- Feet-inches for owner work (FS-01 and FS-02 are metric; convert or flag).
- Clean section: bold cut; RCC and stone hatch; earth stipple; pale-blue water; one red or brown membrane line; blue dashed falling water; clean arc jets; one notes column with level leaders; two dim chains; lots of white. Remove background, level columns, valve symbols, planters in the middle, plan and legend on one page.
- Black lines on plans except windows. No keynote numbers or grid bubbles on the infinity A-01 (confirm latest instruction: an earlier draft used 22 keynotes).
- Plants: real sizes from the schedule; never substitute silently (unsourced plants flagged). Aurelia plant symbols are AutoCAD blocks (plantsym), not sticks.
- Client decisions stay OPEN, one line each (see Open items).
- Score gates: sections and plans QC 10 with audit 0/0 plus human review; 3D match 9.5.

## Levels (datum and key values)
- LG garden: FGL +/-0 (garden), building FFL +0'-6" (ASSUMED), terrace +0'-1", gate -0'-4", street -0'-6" (confirm), pond water -75 mm.
- LG-02 falls: main lips +4'-6" (1372), +3'-2" (965), +1'-9" (533), +0'-8" (203); weirs 450, 750, 520, 1150 mm; south lips +2'-0" (610) and +0'-9" (230). Pond 1'-6" deep, 2'-0" at plunge; shelf 9 in at -1'-0".
- LG-02A section (mm, FGL 0): WL -75; pond screed top -685; RCC top -710; RCC bottom -860; PCC bottom -960; sump invert -725; chamber floor -900.
- FF-01 (FWL 0): basin floor -2'-6"; pit floor -4'-0"; coping top +0'-6"; BOWL-01 rim +6'-0" (spray +7'-0", R 4'-0"); BOWL-02 rim +4'-0" (spray +5'-0", R 2'-6"); screen top +8'-6".
- Infinity: pool 9'-0" x 52'-0" x 4'-0" deep; water about flush with deck; catch-basin WL -2'-4" (superseded detail); outer catch wall -1'-2"; glass top +2'-0"; soffit +10'-0" (open).
- FS-01 v2: metres; WL -50 mm; drops +0.50, +1.00, +1.50 m; "DO NOT SCALE".

## Build-ups (mm)
- FF-01 basin: RCC walls 203; RCC slab 203; PCC 1:4:8 102; membrane 5 with 25 protection screed; coping 20 on wall; pump pits 3'x2'x2' with 152 RCC walls (generator; memory note says 2'x1'6" pit: use generator); bowls 152; dish 60; two-coat cementitious in dishes. Column footing 559 in generator (memory 1'-0": verify).
- LG-02A waterfall: RCC M20; wall 150 with T10 @150 both faces; 40 cover; PVC waterstop at kicker; PCC 1:4:8 about 100; screed 25; mortar 18 and 20; stone cladding 30 (pond face 205 total); sandstone ledges 50-100 on 20 mortar with SS dowels @300; granite boulder on lowest lip; two-coat polymer cementitious waterproofing turned up under coping; puddle flange at sleeves; coping box 40; lift-off sandstone lid 40.
- Infinity: 1.5 mm PVC membrane and crystalline coat; deck-side wall mosaic, 3 in brick, tanking, 8 in RCC; deck slab 9 in over 17'-0"; canopy 17'-10" cantilever, 10'-0" backspan; granite coping joints @ 2'-0"; movement joints not yet set.
- FS-01 and FS-02: membrane red line; HDPE grey walls; foam bed; brown mortar; stone coping; no thickness table beyond REPORT stone schedule.

## Services (pump, overflow, drain, make-up)
- FF-01: P1 18,000 LPH at 6 m (bowl 8 ft dia); P2 12,000 LPH at 5 m (bowl 5 ft dia); submersible in pits; valves and union in pit; 40 uPVC discharge in column; 80 sleeve; overflow 50 standpipe sets FWL; drain 50 at 1:50 to chamber; make-up 15 float valve; chamber 2 ft sq, 230 brick.
- LG-02: P1 16,000 LPH at 3 m to MAIN falls; P2 11,000 LPH at 2 m to SOUTH; overflow 75; skimmer 75; drain 50 to storm; make-up 15 CPVC. LG-02A: overflow tee 75 after ball valve; drain 50 from sump at -2'-5"; NRV and balancing valve at pump outlet. Pump power conflict: 130 W (note) vs 400 W (memory): recheck the curve.
- LG-01: storm 100 uPVC at 1:100; gullies; IC 450 x 450 at gate.
- FS-01 v2: supply 50 dia at 3 l/s gives only about 250 mm spill at 12 l/s per m; wider spill needs 75-90 dia and about 2.5 m head.
- Infinity: gravity drain to balance tank; metered balancing valve 2.2 m3/h; fail-closed valve; 4 in edge header and suctions (140 gpm); true overflow about 170 gpm (one 4 in outlet marginal); edge loop about 32 m3/h untreated vs 8.8 m3/h through filter. Flow: tank, edge pump, filtration pump, multiport filter, heat pump, UV, dosing (pH, ORP), IP65 panel. Make-up not found (ASSUMED none).
- Pond safety: optional SS grille 50 (LG-02A) or 150 (FF-01) below water: client decision.

## Planting and stone
- LG-01: plumeria rubra 2 (10-12 ft); dypsis lutescens 2; bambusa ventricosa at 2'-2" c/c; heliconia psittacorum at 2'-0"; philodendron xanadu at 1'-6"; murraya hedge; wedelia plugs at 300; vertical garden ferns (8 ft); lawn selection grass; FRP planter 18 in.
- LG-02: plumeria obtusa 12 ft and rubra white 10 ft; areca, rhapis excelsa, heliconia (4'-5" / 6'-8"); vertical garden 15'-0"; nephrolepis; philodendron selloum, alocasia; ficus pumila; cyperus papyrus, iris, nymphaea (shelf pots); philodendron xanadu, alocasia, calathea at 2'-0"; iris and pennisetum 'Little Bunny' (pond band); ophiopogon and dichondra (joints); ophiopogon japonicus 'Nana' lawn carpet (no mowing).
- Stone: LG-01 6 ft granite walk, 10 x 5 ft landing, WPC terrace, granite kerb 100 x 200. LG-02: dark Kota slabs (two slab sizes in one file: resolve); 2 ft Kota strip at north wall; terrace flamed Kota with 150 lip; sandstone ledges and granite boulders (LG-02A).
- Unsourced: Aurelia plants missing from free sources (areca, rhapis, plumeria, heliconia, philodendron, alocasia, iris, water lily per the 3D note): never substitute silently.

## Open items (OWNER OPEN, one line each)
LG-01: ramp 1:12 at 6 in door step; SS grille below water; boundary wall height; FFL +0'-6"; gate elevation; shrub spacing; LG-01 not yet updated to owner north-wall values (sill 1'-6", head 8'-0") or V1 15 ft.
LG-02A: named pump and curve; structural design (rebar, anchors); scale 1:12 is non-standard.
Infinity: +2'-0" pool-edge glass (authority approval); canopy depth and hold-down; deck-to-pool joint; movement joints; tank levels; vertical-garden panel product, pots per panel, head restraint, anchors and loads.
FS-01 v2: falls plan and elevation; spill widths; stone type and sizes; planting; groundwater; overflow discharge; power and RCD; make-up and drain-down.
Aurelia exterior (3D): chhajja consoles read as wedges; backdrop trees heavy; stone contrast; lawn, bench, boundary wall, creeper.

## Traps
- Stale docstrings and labels (LG-02A header lips): trust code and notes.
- Metric and feet-inches mix (FS-01): convert or flag.
- Reviewers misread the LG-02A pond as having two walls, and 4'-6" as weir width: brief them that it is ONE RCC wall and 4'-6" is fall depth.
- An anchored reviewer plateaued at 8.5 for 8 rounds; a fresh reviewer found the real engineering errors. Use a fresh reviewer each round.
- Plant symbols as sticks were called cheap by the owner: use plantsym blocks.
- Clean-section rule not yet applied to LG-02A and FS-01 (level column, beyond layers).
- Infinity keynote conflict (22 keynotes vs no keynote numbers): confirm.

## One-pass recipe (water-feature sheet set)
1. Read owner values and memory; confirm datum (FGL or FWL) and FFL. Mark assumed values ASSUMED.
2. Take the site from the owner DWG; one generator per sheet; build with `python -m cadkit.build <gen.py>` from `A:\AUTO CAD\cadkit` (feet-inches).
3. Layers: A-SECT-*, L-WATR-*, L-ROCK-*, L-PLNT, L-LINR, P-PIPE, P-EQPM, E-*, A-ANNO-*, G-ANNO-*. Scales: plan 1:25; sections 1:20 to 1:50; details 1:10.
4. Section in clean FF-01 style with the build-up schedule (RCC, PCC, membrane, screed, cladding, coping, ledges); rebar and joints as notes for the engineer.
5. Services: pump with NRV and balancing valve; overflow at WL; drain via valve to chamber; make-up 15; storm 100 at 1:100. Check pump curve against weir flow.
6. Planting: plantsym blocks; schedule with tag, plant, size, where, qty; mark sourcing unknown.
7. QC: 10 and audit 0/0; inspect crops; fix text, leaders, overlaps.
8. Fresh reviewer per round; stop at plateau; report scores honestly with owner items. 3D: photo gate 9.5 and top-view checks.
