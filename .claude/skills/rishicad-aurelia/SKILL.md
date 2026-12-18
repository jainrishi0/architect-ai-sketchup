---
name: rishicad-aurelia
description: Aurelia reference set and the Aurelia garden and workspace conventions - frame structure of the Aurelia reference PDFs (pdf1, pdf2 under aurelia_ref), what each frame shows (shell, grid, names and dims, furniture, RCP, stipple flooring, lighting, looping, raceway), the LG-01/LG-02/LG-02A generated garden sheets as separate output, owner comments and scores, and the Aurelia portfolio. Use when a task asks for the "Aurelia method" or detail level, when matching Aurelia conventions, or when working on the Aurelia garden or Aurelia portfolio.
---

# rishicad-aurelia

"Aurelia method" = the owner's level of detail. It sets the look and detail level; it never excuses skipped engineering.

## Where things are
- Reference PDFs: `A:\AUTO CAD\projects\aurelia_ref\pdf1\model.pdf` (ws1 model) and `aurelia_ref\pdf2\model.pdf` (ws2 model). Each is ONE A1 landscape page (841 x 594 mm) that is a composite strip of model-space frames, not a sheet set.
- Reference analysis: `aurelia_ref\analysis\AURELIA_DRAWING_METHOD.md`; layer summaries `layers_ws1.json`, `layers_ws2.json`.
- `A:\AUTO CAD\projects\hvac_studio\ref_aurelia_workspace\` holds src.dwg/src.dxf, crop PNG/PKL, run.scr and log.txt (the AutoCAD run failed: "bad argument type: VLA-OBJECT nil"). It is NOT the PDF folder.
- Aurelia garden (our generated output, NOT the reference): `A:\AUTO CAD\projects\aurelia_garden\` (LG-01, LG-02, LG-02A generators, previews, PORTFOLIO_FINAL_2026-12-15).
- Aurelia 3D garden: see `rishicad-sketchup-3d` (landscape method).

## Reference structure (by frame; ASSUMED names from visual read)
- pdf1 (ws1, 9 frames): R1-1 shell walls and columns only; R1-2 same with red structural grid; R1-3 walls with uppercase room names (FEMALE, MALE, PANTRY CHILL, DIRECTION, PRODUCTION, POST PRODUCTION, INFORMAL MEETING AREA, STUDIO, CONFERENCE, RECEPTION AND WAITING, SCREENING ROOM) and ft-in overall dims (70', 68'-3", 104'-2", 75'-9", 22', 30'-5", 37'-5"); R1-4 red dimension chains and room boxes; R1-5 furniture plan; R1-6 RCP grey tile grid with column dots; R1-7..9 furniture and layout variants.
- pdf2 (ws2, 10 frames F01-F10): F01 shell; F02 walls and partitions with openings; F03 furniture and door swings; F04 as F03 with thicker walls and purple outlines; F05 purple/blue zig-zag over the plan (candidate raceway); F06 full plan with stipple (dotted) zone fills, black thick walls, purple zone outlines, grey hatch on atrium stair and planter, red column dots (flooring); F07 blue circle grid over glazed pod with red dots (candidate RCP/lighting); F08 red lines radiating to one point (candidate looping to DB); F09 heavy red looping curves across the plan (candidate lighting looping); F10 purple and blue outlines, sparse fills (candidate services overlay; plumbing not clearly identified).
- Labels such as "F05 RACEWAY" or "F08 LOOPING TO DB" appear only in indexed prior notes, not in the PDFs: unverified.

## Conventions by system (what the reference supports)
- Lighting: EL-LIGHTING is the only services layer with hatches (430 entities in ws2). Fittings are solid hatches in ACI 5, 18, 251 and true colour 6513766. Zone dots use DOTS hatch ACI 251. Downlights on a regular grid (red dots); blue circles for feature or grid lights (meaning from colour only: ASSUMED).
- Looping (lighting and DB): red overlay on the same base plan. F08 fan-in to one point = home runs to a board (ASSUMED). F09 curved runs = switch-to-fitting (ASSUMED). Curves are splines or arcs, not chords.
- Electrical DB: no DB block or layer named; F08 fan-in is the only evidence (ASSUMED).
- Raceway: F05 zig-zag (ASSUMED). No raceway layer name in layers JSON.
- Plumbing: no plumbing layer in the reference. Purple and blue outlines are candidates (ASSUMED). LG-01 generator uses P-SAN, P-CW, P-PIPE, P-EQPM (`aurelia_garden\lg01_garden.py` lines 278-306).
- Flooring: stipple DOTS hatch per zone (F06); grey hatch on atrium stair and planter; purple outlines mark lounge, deck and wet areas.
- Walls: layer "Wall" (ACI 18; 278 LINE in ws2, 122 in ws1). Recommended 0.18 mm weight is a recommendation, not a reference fact.
- Line weights (raw DXF codes): 35 (0.35 mm) on base-geometry splines and arcs (true colour 9672088); 9 on Edges; 5 on ACI 7 lines; 18 on walls; -3 ByLayer.
- Text: ws1 has one text at 18 mm; ws2 has no text after explode. No body text height is stated.
- Scales: none stated in the reference.
- Layout: no title block, revision table, north arrow or notes column in the reference.
- Watermarks in the reference: layers linecad.com (9,470 entities) and freecads.com (120): purge before sharing. PDF_Geometry is an imported underlay, not owner drawing.
- Reference has no legend. Symbols are colour and shape only.

## Owner standards for Aurelia-type sheets
- Clean plans: no tags, markers or section lines; black except windows; feet and inches.
- Clean section aesthetic (owner FF-01 edit 2026-11-24): no level column, no background, no fittings; bold cut; one notes column; two dimension chains.
- Standards in cadkit (`standards.py`): line weights cut 0.50, cut_light 0.35, profile 0.35, medium 0.25, beyond 0.18, far 0.13, hatch 0.09, text 0.18, dim 0.13, leader 0.13, border 0.70, title 0.35. Text: note 2.5 mm, small 1.8, subtitle 3.5, title 5.0, sheet number 10.0 (ISO 3098). Hatch scales paper-factor based.

## Generated garden sheets (our output; not the reference)
- LG-01 Layout and Sections: A0; plan 1:25; sections A-A and B-B 1:50; details D1-D3 1:10; ft-in; levels from garden FGL. Entities: TEXT 407, MTEXT 31, DIMENSION 50, HATCH 190, CIRCLE 147. QC 10, audit 0/0. Legend at `lg01_garden.py` line 789; table titles 2.6 mm. 7 lighting symbols L1-L7.
- LG-02 Concept 2 Waterfall: A0; plan and elevation 1:25; section C-C 1:20. Plant symbols are AutoCAD blocks PLANT-TREE/PALM/FERN/BROADLEAF/GRASS (cadkit plantsym.py); owner said stick symbols looked cheap. CLEAN=True hides services, lights, catch pits and valve chamber on the plan; schedules kept, titled "ON MEP LAYOUT".
- LG-02A Waterfall Pond Section: ISO A1; section 1:12; details 1:10. QC 10, audit 0/0.
- Owner comments: LG-01 first reviewer score 5.5 (fixes: ft-in dims, service strip, tree sizes, light symbols, clean sections); later rounds plateaued at 8.0. LG-02: "so many mistakes" on first draft; P2 "except waterfall change everything"; P3 asked for 9/10 checked by two AIs; P4 "no vibe, feels weird"; P5 clean sheet; P6 owner finalised ("keep as is"); P9 owner changed arecas to 4'-5" and V1 wall to 15'-0". North elevation heights confirmed (15'-0" total, door 8'-0", CEO window head 8'-0", sill 1'-6"). LG-02A: reviewer 9/10 after 5 rounds (2026-11-27); later strict fresh reviewers 5 to 6.5 (2026-11-28); owner "fix all 4".
- Owner said sofa and chairs in the garden are extra: remove.

## Recipe
1. Name the Aurelia frame or sheet the task matches (reference frames above). Mark frame meanings ASSUMED unless a source states them.
2. For a new Aurelia-level sheet: clean plan rules; legend of drawn symbols only; ft-in; 2.5 mm text; one drawing per page.
3. Before a skill or sheet is based on the reference, do the pass-2 check (per-frame layer and lineweight counts) and read frame crops at full resolution. Not yet done.
