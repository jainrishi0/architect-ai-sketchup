# Landscape and water-feature source report (read-only research, 2026-12-18)

Facts cite the source file. ASSUMED = not verified in source. Owner values first.

## 1. Projects
- Aurelia LG-01 (concept 1, FF-01 placed). Folder `A:\AUTO CAD\projects\aurelia_garden\`. Generator `lg01_garden.py`. Garden 45'-3" x 29'-5" clear (line 32). Plan 1:25, sections 1:50, details 1:10, A0. Status: reviewer plateau about 8.0 after r8 (memory aurelia-garden-lg01). Outputs `LG-01_Aurelia_Garden_Layout_Sections.dwg/.pdf/.dxf`, `_QC.json` (QC 10, audit 0/0). No PLAN.md in folder.
- Aurelia LG-02 (concept 2, waterfall and pond, FINAL). Generator `lg02_waterfall_garden.py`. Owner final 2026-12-08; P6 "keep as is". Outputs `LG-02_Aurelia_Garden_Concept2_Waterfall.dwg/.pdf/_QC.json` (QC 10, audit 0/0). Plant and materials board in `_review` / `board\LG-02_Planting_Materials_Board.png`.
- Aurelia LG-02A (waterfall and pond section C-C with details). Generator `lg02a_waterfall_section.py`. A1 ISO sheet, section 1:12, details 1:10. QC 10, audit 0/0. Not issued: reviewer 6.5 at latest fresh round (2026-11-28).
- Infinity pool terrace. CAD `A:\AUTO CAD\projects\infinity_pool_terrace\`: FINAL_SET (G-00, A-01, A-03..A-12 per REVIEW_10_AI.md), options (OPT-1..4), superseded, ref. Plan `A:\SKETCHUP\projects\infinity_pool_terrace\PLAN.md` (no .skp yet). Status: 10-AI average 7.8 at round 8, peak 8.15 round 6; 8.5 minimum NOT reached. SketchUp model not started.
- Feature fountain FF-01. `A:\AUTO CAD\projects\feature_fountain_dual_bowl\`. Generator `ff01_section_plan.py`. Sheet A2, section 1:25, plan 1:50. QC 10, audit 0 (memory). Reviews P1 6 / 6.5; P5-P8 about 7.5 (memory feature-fountain-ff01). Owner's cleaned edit 2026-11-24 is the target look.
- Waterfall FS-01 v2 (natural rock, cadkit engine). `A:\AUTO CAD\projects\waterfall_FS-01_v2\`. Generator `fs01_waterfall_v2.py`. A1 at true 1:20; details 1:5 and 1:10 (REPORT.md). QC 10, audit 0/0. Final reviewer 7.4/10 at round 10. Title status "FOR REVIEW / NOT FOR CONSTRUCTION".
- Fountain sections (other FS sheets): `A:\AUTO CAD\projects\fountain_sections\`: section_A_natural_waterfall.py (FS-01 OPT-A, 1:20); section_A_cascade_wall_fountain.py (rain-curtain wall, 1:20); section_B_concrete_wheel_fountain.py (FS-02 B-B, inches, 1:8 on A3); fs02_landscape_fountain_exact.py (FS-02 S-S, 1:10 A2, traced from owner reference image; QC 10). Blender scripts and renders in `blender\` (fs01_model.py, fs02_model.py).
- Acrylic light-box ceiling (not water): memory acrylic-lightbox-ceiling; folder `A:\AUTO CAD\projects\acrylic_lightbox_ceiling`; room 14'-0" x 16'-0", field 12'-0" x 14'-0", 2'-0" grid.

## 2. Sections
Convention (owner, memory clean-section-aesthetic, 2026-11-24). Keep: bold cut, RCC hatch, stone or GFRC hatch, earth stipple, pale-blue water, one continuous red or brown membrane line, blue dashed falling water, jets as clean arcs, one notes column with level leaders, two horizontal dim chains, lots of white. Remove: background beyond the cut, level columns, valve and fitting symbols, planters in the middle, plan and legend on the same page.
Compliance: FF-01 follows it. LG-02A still has a left LEVELS column (lg02a lines 516-528) and A-SECT-BYND beyond elements. FS-01 v2 has a beyond layer (A-SECT-BYND, A-SECT-FAR). Not yet clean.

Build-up layers (mm unless noted):
- FF-01 basin (ff01_section_plan.py lines 35-40, 251-300): RCC walls 203; RCC slab 203; PCC 1:4:8, 102; waterproof membrane 5 with 25 protection screed (WP=30); stone coping top +0'-6" (Z_CTOP 152), 20 thick on wall; pump pits 3'-0" x 2'-0" x 2'-0" deep, walls 152 RCC (lines 223-259; pit floor -4'-0"). Column footing: 2'-9" sq (FOOT_H 420 half); FOOT_T 559 in code (about 1'-10") vs memory note 1'-0" (CONFLICT: use generator, verify). Bowls 152 thick (BT). Dish 60 deep. Two-coat cementitious coat in dishes. Rebar note "BARS, TIES, STARTERS AND SCREEN" to engineer (line 75); no bar sizes in CAD.
- LG-02A waterfall (lg02a_waterfall_section.py lines 39-48, 55-62): RCC M20; wall 150 with indicative T10 @150 both faces; 40 cover; PVC waterstop at kicker; PCC 1:4:8 (Z_PCC -960 to RCC bottom -860, about 100); screed 25; mortar layers 18 and 20; stone cladding 30 (CL=205 total pond-side face = 150+25+30); sandstone ledges 50-100 on 20 mortar, SS dowels @300 (note line 541); granite boulder on lowest lip; waterproofing two coats polymer-modified cementitious, turned up under coping; puddle flange at sleeves; bitumen coat and drain board on earth face; stone coping box 40 (line 137); lift-off sandstone lid 40 over header box (line 163). Pond has ONE RCC wall; 4'-6" is fall depth, not weir width.
- FS-01 v2 and FS-02: liner membrane (red), HDPE walls grey with stated thickness, foam bed, brown mortar, stone coping; no thickness table beyond REPORT.md stone schedule.
- Infinity (memory infinity-pool-terrace-project; REVIEW_10_AI.md): 1.5 mm PVC membrane with crystalline coat (A-05); deck-side wall mosaic, 3 in brick, tanking, 8 in RCC; deck slab 9 in spanning 17'-0"; canopy cantilever 17'-10", backspan 10'-0"; outer catch-basin wall -1'-2"; 6 in basin upstand; granite coping joints @ 2'-0"; mosaic tile and PCC to slope (pool-section-references). Owner refs want bars drawn with "Y12 @ 150" notes and waterstops at joints; movement joints not yet set.

Generators: run `python -m cadkit.build <generator.py>` from `A:\AUTO CAD\cadkit` (runs generator, QC, AutoCAD and crops; exits 1 on issue).

## 3. Plans
- Units: feet-inches for owner work (FF-01, LG-01 "ALL DIMENSIONS IN FEET-INCHES"; infinity PLAN.md). FS-01 and FS-02 are metric (mm, levels in m); FS-02 wheel in inches.
- Scales: LG-01 plan 1:25, sections 1:50, details 1:10, A0. LG-02 plan and elevation 1:25, section C-C 1:20. LG-02A section 1:12 (non-standard; 1:10 needs relayout). FF-01 section 1:25, plan 1:50, A2. FS-01 v2 1:20 A1. Infinity A-01 at 1/8 in = 1'-0" (1:96); A-05 at 1:24.
- Text: LG-01 schedule text h=1.8 mm; LG-02A titles 2.4 mm, level labels 2.2 mm; cadkit uses ISO 3098 sizes (note 2.5, small 1.8).
- Layers used: L-HARD, L-PLNT, L-PLNT-PATT, L-GRND-PATT, L-ROCK, L-ROCK-CUT, L-ROCK-DETL, L-ROCK-PATT, L-WATR-SURF, L-WATR-PATT, L-WATR-FALL, L-WATR-STRK, L-LINR (red, lineweight 0.35), L-LINR-UNDR (hidden); A-SECT-PROF, A-SECT-PATT, A-SECT-CUT, A-SECT-BYND, A-SECT-FAR, A-SECT-HIDN; A-ANNO-TEXT, -DIMS, -LDR, -LEVL, -SYMB, -CNTR; P-PIPE, P-CW, P-SAN, P-EQPM, E-LITE, E-POWR; G-ANNO-BORD, G-ANNO-TTLB, G-ANNO-TTLB-THIN.
- Plant symbols: LG-02 uses AutoCAD blocks from `cadkit/plantsym.py` (PLANT-TREE, PALM, FERN, BROADLEAF, GRASS-0..2; `plantsym.insert(view, kind, c, r, seed)`), because the owner called stick symbols "cheap". FF-01 uses blocks PLANT-ELEV-n and PLANT-PLAN-k (ff01 lines 105-190). Infinity plants in muted sage RGB (74,138,70).
- Owner plan rules: black lines except windows (memory clean-plans-ftin-black). Infinity A-01: no keynote numbers, grid bubbles, service symbols or arrows; room names plain text; loungers face the pool. CONFLICT: PLAN.md has 22 keynotes and a legend in the redraft and a later "no keynote numbers" correction: confirm the latest instruction.

## 4. Levels
- Datum: LG projects FGL +/-0'-0" (lg01 line ~89; lg02 notes line 153). FF-01 datum FWL +/-0'-0" (ff01 INFO line 61). Infinity: no stated datum; "T.O. DECK" used (ASSUMED datum deck or water flush).
- LG-01 / LG-02: building FFL +0'-6" (ASSUMED, lg01 FFL=150 line 38). Gate -0'-4" (lg02 ~252). Street -0'-6" (CONFIRM). Terrace +0'-1" (lg02 line 90; lg01 line 307). Deck label "+0'-6"" (lg01 line 308) conflicts with terrace +0'-1": check. Pond water WL -0'-3" (lg02 WL=-75; lg02a WL, FGL = -75, 0).
- CEO window (north wall): sill +3'-6", head +7'-6" ASSUMED in lg01 line 584. Owner (2026-12-08) confirmed sill 1'-6", head 8'-0", elevation 15'-0". Script NOT updated.
- LG-02 falls: main lips +4'-6" (1372), +3'-2" (965), +1'-9" (533), +0'-8" (203); weirs 450 / 750 / 520 / 1150 mm; south lips +2'-0" (610, weir 1000) and +0'-9" (230, weir 1500) (lg02 MAIN/SOUTH dicts lines 51-52). Rock tops +5'-6" / +4'-3" / +3'-2" (line 53). Pond 1'-6" deep, 2'-0" at plunge (PD, PD_PLUNGE line 50); shelf 9 in water at -1'-0" (lg02a note line 61).
- LG-02A section levels (FGL 0, mm): WL -75; pond screed top -685; RCC top -710; RCC bottom -860; PCC bottom -960; sump invert -725 (drain centre -705); chamber floor -900; lip tops 203 / 533 / 965 / 1372 (lg02a lines 39-45, 156-158). The docstring at line 5 quotes older lips (+0'-9"/+2'-0"/+3'-3"/+4'-6"): stale.
- FF-01 (FWL 0): basin floor -2'-6"; pit floor -4'-0"; coping top +0'-6"; BOWL-01 rim +6'-0", spray +7'-0", R 4'-0"; BOWL-02 rim +4'-0", spray +5'-0", R 2'-6"; screen top +8'-6"; overflow standpipe sets FWL; drain 50 from pit floors at 1:50; make-up 15 valved in chamber (ff01 lines 33-70, 567).
- Infinity: pool 9'-0" x 52'-0" x 4'-0" deep (PLAN.md); water about flush with deck; catch-basin WL -2'-4" (superseded A-05 detail SVG); outer catch-basin wall -1'-2"; frameless low-iron glass top +2'-0" (memory); soffit +10'-0" at wall head (REVIEW A-11/A-12 open).
- FS-01 v2: levels in metres; WL -50 mm; "DO NOT SCALE" (fs01 lines 30, 130-141). Drops +0.50 / +1.00 / +1.50 m (REPORT.md, from approved P2).

## 5. Water details
- FF-01 bowls: P1 18,000 LPH at 6 m, 8'-0" dia bowl; P2 12,000 LPH at 5 m, 5'-0" dia (ff01 COLS, notes lines 66-67). Submersible pumps in pits; valves and union in pit; 40 uPVC discharge into column; 80 sleeve (lines 66-70). Overflow 50 standpipe at FWL; drain 50 from pit at 1:50 to chamber; make-up 15 float valve; chamber 2'-0" sq, 230 brick (lines 43-44, 421-470).
- LG-02 pumps: P1 16,000 LPH at 3 m to MAIN falls; P2 11,000 LPH at 2 m to SOUTH. Duty 16 m3/h at 3.0 m TDH; 75 return (lg02a note line 57).
- Pump power CONFLICT: lg02a note ~130 W hydraulic vs memory ~400 W. Recheck pump curve.
- Overflow, drain, make-up: LG-02 overflow 75; skimmer 75; drain 50 to storm (WROWS line 868); make-up 15 CPVC (line 760). LG-01 drain via FF-01 valve; storm 100 uPVC at 1:100; gullies; IC 450 x 450 at gate (lg01 lines 98, 752).
- LG-02A: overflow tee 75 after ball valve; drain 50 from 150 x 40 sump at invert -2'-5" (memory); NRV and balancing valve at pump outlet (lg02a line 495).
- FS-01 v2: supply 50 dia at about 3 l/s and 2 m/s carries only about 250 mm spill at 12 l/s per m; wider spill needs 75-90 dia and about 2.5 m head (fs01 notes 139-141; REPORT.md note 7). Hold point.
- Infinity system: main drains gravity to balance tank; metered balancing valve 2.2 m3/h; fail-closed valve; edge header and suctions 4 in (140 gpm stated); true overflow about 170 gpm, one 4 in outlet marginal; edge loop about 32 m3/h untreated vs 8.8 m3/h through filter (REVIEW_10_AI.md). Flow order: tank, edge pump, filtration pump, multiport filter, heat pump, UV, dosing (pH, ORP), IP65 panel (memory, A-08). Make-up not found (ASSUMED none).
- Pond edge: LG-02A boulder edge and planted shelf 9 in deep; safety shelf 1'-6" wide; optional SS grille 50 below WL (lg02a note 61); FF-01 SS grille option 150 below water (lg01 line 99, client decision B).

## 6. Planting and hardscape
- LG-01 plant schedule (lg01 PLANTS lines 719-729): Plumeria rubra 10'-12" HT, 6-8 in girth, 2 nos (T1-T2); Dypsis lutescens 8'-0" clump (P); Bambusa ventricosa 10'-0" at 2'-2" C/C (B); Heliconia psittacorum 3'-0" at 2'-0" (S1); Philodendron xanadu 2'-0" at 1'-6" (S2); Murraya exotica hedge (S3); Wedelia trilobata plugs at 300 (G1); V1 vertical garden ferns and peperomia 8 ft high (line 727); lawn selection grass sods on 150 soil (LW); FRP planter 18 in dia (POT).
- LG-02 final plant schedule (lg02 PLANTS lines 852-864): T1 Plumeria obtusa 12 ft HT, 8 ft spread; T2 Plumeria rubra white 10 ft, 7 ft spread; A2 areca, rhapis excelsa, heliconia 4'-5" / 6'-8" (east bed and bench clump); V1 vertical garden 15'-0" (lines 856, 494); F1 Nephrolepis; F2 Philodendron selloum, Alocasia; F3 Ficus pumila; A1 Cyperus papyrus, iris, nymphaea (shelf pots); S1 Philodendron xanadu, Alocasia, Calathea 2'-3" at 2'-0"; S2 Iris and Pennisetum 'Little Bunny' (pond band); G1 Ophiopogon and Dichondra (joints); LW Ophiopogon japonicus 'Nana' carpet (no mowing). LG-01 lawn and LG-02 lawn differ.
- LG-02A plants: same list as LG-02, with shelf plants.
- Stone and paving: LG-01 6'-0" granite walk, 10 x 5 ft landing, WPC terrace (lg01 lines 41-44); granite kerb 100 x 200 at beds (D2); PCC haunch at lawn (D1). LG-02: dark Kota stone; line 168 says 4'-6" x 2'-6" Kota slabs on gate-door axis and line 169 says 4 Kota slabs 2'-7" x 1'-6" in a straight row (CONFLICT in one file). 2'-0" Kota strip at north wall (P6). Terrace flamed Kota, 150 lip. Sandstone ledges and granite boulders (LG-02A).
- Unsourced: plant availability and sizes not recorded (ASSUMED); stone sizes "final pieces selected on site" (lg02a line 60). Infinity vertical-garden panel product and pots per panel open (REVIEW A-11/A-14).

## 7. 3D and render links
- Infinity: PLAN.md gate SketchUp matched to photo, score at least 9.5, day and night renders. No .skp yet. NOT STARTED.
- Aurelia: memory says `A:\SKETCHUP\projects\aurelia_garden\` holds Aurelia_Garden_v9.skp (pass 9 exterior, 2026-12-10); owner wants ultra-realistic model and renders (2026-12-08). Details in rishicad-sketchup-3d.
- Render references: Gemini top-view renders of landscape plans approved by owner (LG-02 P4 lg02_approved_render.png, `_review\`); Gemini eye-level renders drift from plan (memory). Use Gemini or ChatGPT for top-view checks; owner drives eye-level in Gemini.
- FS-01 and FS-02: Blender scripts fs01_model.py, fs02_model.py and PNG renders in fountain_sections\blender\. Gate not recorded (UNVERIFIED): checked `A:\AUTO CAD\projects\fountain_sections\` on 18 Dec. FS-02 has a `_QC.json`; FS-01 has none, only PNG renders (`FS01_persp.png`, `FS01_section.png`). No source answers the FS-01 Blender gate.
- FF-01: no 3D model recorded.
- garden_dl (`A:\SKETCHUP\garden_dl\`): reference photos g01..g12 and rambagh.jpg; credits in options\credits.txt. Licences: g01 CC0; g02 CC BY 4.0; g03 CC BY 2.0; g04-g07 CC BY-SA 4.0 (Ooty botanical garden); g08 CC BY-SA 3.0; g09-g10 CC BY-SA 4.0 (Pilikula); g11 CC BY 4.0 (Cooch Behar Palace lawn); g12 CC BY 4.0 (Chambal Garden Kota). Attribution needed if used; share-alike applies to BY-SA.

## 8. Owner comments, scores, open items
- FF-01: owner asked 10/10 "in one go"; P5-P8 reviewers 7.5, 7.6, 7.5, 7.5. Open: D1-D5 details, bowl stem thinner, plants in basin corners.
- LG-01: owner removed sofa and chairs. Reviewer P1 5.5, then r1-r8 6.5 to 8.0 (plateau). Client decisions (lg01 line 99): (A) 1:12 ramp at 6 in door step; (B) SS safety grille 150 below water; (C) boundary wall 9 in x 7'-0" (ASSUMED); (D) FFL +0'-6" (ASSUMED). Also gate elevation, shrub spacing, plant and light pricing, title block client fields.
- LG-02: owner 2026-12-08 final; P9: medium arecas, V1 15'-0". Reviews P3: ChatGPT 8.9, Gemini 9.5, opus 7.5; P4: 9.2 / 9.6 / 8.0. QC 10.
- LG-02A: owner asked at least 9/10 (memory). Reviewer 8.5 with stepped RCC face visible; later fresh strict construction-section reviewers 5, 6, 6, 6.5 (2026-11-28). Open: named pump and curve, structural design (rebar, anchors), scale 1:12.
- Infinity: 10-AI set average 7.8 (round 8); 8.5 not reached. Owner items: +2'-0" pool-edge glass needs authority approval; canopy depth and hold-down; deck slab to pool joint; movement joints; tank levels; vertical-garden panel product, pots per panel, wall head restraint, anchors and loads (REVIEW_10_AI.md).
- FS-01 v2: reviewer 7.4 at round 10. Owner input needed: falls plan and elevation, spill widths, stone type and sizes, planting, groundwater, overflow discharge, power and RCD, make-up and drain-down (REPORT.md).

## 9. Traps and fixes
1. Stale docstrings: lg02a line 5 lips differ from code L=[203,533,965,1372]. Trust code and notes.
2. FF-01 footing and pit size: memory P2/P3 says 2'-0" sq x 1'-6" pit and 1'-0" footing; generator (P4 on) uses pit 3'x2'x2' and footing 559. Use generator; verify.
3. Pump power 130 W vs 400 W: recheck.
4. LG-01 not updated after owner: CEO window sill 3'-6" / head 7'-6" (lg01 line 584); V1 vertical garden 8 ft (line 727) while LG-02 is 15 ft.
5. LG-02 notes conflict on Kota slab sizes (lines 168-169).
6. Metric vs owner feet-inches: FS-01 v2 and FS-02 are metric; owner rule is feet-inches. Convert or flag.
7. Clean-section rule not applied: LG-02A keeps a level column and beyond layers; FS-01 keeps beyond layers and five detail boxes.
8. Scale history: FS-01 A2 at 1:20 printed 1:28 (old); now A1 at 1:20 (approved 21 Nov). LG-02A 1:12 non-standard.
9. Reviewers misread: LG-02A pond has ONE RCC wall; 4'-6" is fall depth. Brief reviewers.
10. Anchored reviewer plateaus at 8.5; a fresh reviewer found the real engineering errors. Use a fresh reviewer each round.
11. Infinity SketchUp gate not started (requires 9.5).
12. Infinity A-01 keynote conflict: confirm latest owner instruction.
13. FS-01 and FS-02 water-wall status: not for construction until owner gives spill widths.

## 10. One-pass recipe for a landscape water-feature sheet set
1. Read owner values and memory note; confirm datum (FGL or FWL) and FFL.
2. Take site from owner DWG (LG 45'-3" x 29'-5"); mark assumed items ASSUMED.
3. One generator per sheet; build via `cadkit.build` from `A:\AUTO CAD\cadkit` in feet-inches.
4. Layers: A-SECT-*, L-WATR-*, L-ROCK-*, L-PLNT, P-PIPE, P-EQPM, E-*, A-ANNO-*, G-ANNO-*. Scales: plan 1:25, sections 1:20 to 1:50, details 1:10.
5. Clean FF-01 section style: bold cut; RCC, PCC, screed, membrane (one red line), coping, stone; water pale blue; blue dashed falling water; one notes column; two dim chains; no background, no level column.
6. Build-up schedule: RCC walls and slab, PCC, two-coat membrane, screed 25, cladding, coping, bowls and ledges; rebar and joints to engineer as notes.
7. Services: pump in pit or plinth with NRV and balancing valve; overflow 50-75 at WL; drain 50 via valve to chamber; make-up 15; storm 100 at 1:100; power conduit 25. Check pump curve and flow per weir (16,000 LPH example).
8. Plants: plantsym blocks; schedule TAG / PLANT / SIZE / WHERE / QTY; mark sourcing unknown.
9. QC: cadkit.build gives QC 10 and AUDIT 0/0; inspect crops; fix text, leaders and overlaps.
10. Review: fresh reviewer each round, briefed with context; stop at plateau; list owner items. Top-view render check in Gemini or ChatGPT; 3D gate 9.5.

## 11. Source files
- `A:\AUTO CAD\projects\aurelia_garden\`: lg01_garden.py; lg02_waterfall_garden.py; lg02a_waterfall_section.py; LG-01/LG-02/LG-02A _QC.json; _sheet.json; board\ and _review\.
- `A:\SKETCHUP\projects\infinity_pool_terrace\PLAN.md`; ref\.
- `A:\AUTO CAD\projects\infinity_pool_terrace\`: FINAL_SET\REVIEW_10_AI.md; superseded\A-05-detail-vanishing-edge.svg; *_R2018_AUDIT.json (A-05 scale 1:24); options\.
- `A:\AUTO CAD\projects\feature_fountain_dual_bowl\`: ff01_section_plan.py; _sheet.json; FF-01_Feature_Fountain_Section_Plan_QC.json.
- `A:\AUTO CAD\projects\waterfall_FS-01_v2\`: REPORT.md; fs01_waterfall_v2.py; _layers.md; FS-01_Natural_Waterfall_v2_QC.json; _sheet.json.
- `A:\AUTO CAD\projects\fountain_sections\`: section_A_natural_waterfall.py; section_A_cascade_wall_fountain.py; section_B_concrete_wheel_fountain.py; fs02_landscape_fountain_exact.py; FS-02 _QC.json; blender\ (fs01_model.py, fs02_model.py).
- `A:\SKETCHUP\garden_dl\`: options\credits.txt; s.json; g01-g12.jpg (names only).
- Memory folder: aurelia-garden-lg01, infinity-pool-terrace-project, feature-fountain-ff01, pool-section-references, clean-section-aesthetic, acrylic-lightbox-ceiling; MEMORY index cites clean-plans-ftin-black (not opened).
- Not read: infinity generators in repo `work/pool_terrace/`; Aurelia SketchUp scene; cadkit source.
