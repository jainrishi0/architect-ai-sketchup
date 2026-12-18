# LEARNINGS: VANA Plan 3 missing drawings (R185 plan, A-201..A-205 sections, plot/civil/proposed, drawing pages)

## 1. Owner rules (owner's words where known)
- R184 is read-only; all edits go to R185 (plan3_sheets\VANA_PLAN3_v3_CAD_R185.dxf, built by make_r185.py). Never move walls, doors, windows or levels.
- ft-in dimensions, CAD blocks only, mark ASSUMED where unsure, minimal professional look.
- Pods: "pods has many broken lines ... not proper trimmed"; "pods and furniture should look clean"; canopy "2 layers still that isn't trimmed" -> one clean canopy; "slim the post of pods"; "table post is seen in the table top, that's wrong"; "sofa is not closed".
- Renumber pods to follow the isometric (old->new 1->1, 6->2, 2->3, 3->4, 5->5, 4->6) on plan, VP3 sheets and sections.
- Sections: "add glazing windows and few plants", "don't forget columns", "different shade of colour for water and glazing", "arch on every glazing", "arch pillar to pillar single arch like reference", "match section a little with the plan, not as deep as plan".
- Plot plan: "remove all the civil work, just external boundaries with exterior tree, inner boundary tree and central tree"; boundary "straight like the civil plan"; then 3 plans: 01 PLOT, 02 CIVIL, 03 PROPOSED, each "with measurements" and an area schedule (sq ft internal, kitchen, external).
- "Even civil plan will have external trees and internal big trees and other boundary trees like plot plan".
- "Fix the tree in sections and add east door"; "add same tree and east door in isometric".
- Portfolio pages: no side part, border, sheet number ("as you have seen in my work").
- Final heights (owner, 18 Dec): slab soffit +25'-0", GRG +22'-0" walls / +24'-0" tree, cove bulkhead U/S +8'-0", pod canopy rim 7'-6" crown 8'-0" above pod floor, pond 2'-0", 6'-0" human figure in every section and the isometric.

## 2. Values and standards
- Section kit colours: WATER_RGB (178,210,234), GLASS_RGB (229,238,233); water and glass must differ.
- Section look = owner's clean FF-01 style (cadkit skill "CLEAN SECTIONS"): solid cut, no level columns, one notes column, two dim chains.
- Paper for drawing pages (245,240,228); Garamond titles.
- R185 wall extents (model mm): 2394,-22720 .. 42539,-47.

## 3. Code map
- plan3_sheets\make_r185.py: builds R185 from R184 (step 21 = pod renumber).
- plan3_sheets\rooms.py (room polygons/areas), plan_dims.py (dimension chains), render_plot_civil.py (01 PLOT / 02 CIVIL PNG via matplotlib; savefig dpi=90 -> pass a PDF name for vector), render_r185.py (proposed plan render).
- plan3_sections_R185\: A201..A205 generators (A201_sections_R185.py, A202_sections_R185.py, A203_sections_R185.py, A204_walk_R185.py, A205 isometric), vana_parts.py (pods, furniture, trees), sec_kit.py (Sec class: depth-keyed hidden-line masks, tree2() tree block, water/glass fills).
- Build: `PYTHONPATH="A:/AUTO CAD/cadkit" "A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" -m cadkit.build <gen.py> crops...` with a private TEMP/TMP (scratchpad) per chat.
- The section sheets were later re-cut into VP3-11C..11P by the sheet chats (sheets_g1..g4.py), reading the A20x generators read-only.
- VANA_PORTFOLIO\drawing_pages\build_pages.py: early portfolio pages (title-block column cut, sheet-number spans redacted, JPG fallback). Superseded by A3_portfolio (see LEARNINGS_portfolio_A3.md).

## 4. Traps and fixes
- cadkit plot: shared kit_plot.scr -> PermissionError when chats plot together: set a private TEMP/TMP.
- PYTHONPATH must include A:/AUTO CAD/cadkit or the build cannot import cadkit.
- Hidden-line sections: banquettes leaked lines through gaps -> mask with a convex-hull solid().
- Level tags struck by lines: place tags after geometry, with leaders, and re-run QC.
- Pod renumber by regex hit partial matches ("P1" inside "P10"/tags): renumber via a mapping on whole tokens, two-step (to temp names, then final).
- Plot outline from tree hulls looked wavy: owner wanted an explicit straight polygon.
- A sheet PDF can be empty while its chat rebuilds: fall back to the last exported JPG.

## 5. QC / review lessons
- Look at every plotted crop; a QC 10 does not mean the drawing is right (owner judged pods, trees, glazing visually).
- Owner rejects multi-layer / untrimmed geometry immediately: trim overlapping lines, close outlines, no visible hidden edges.
- Keep one value per element on every sheet (heights, pod numbers, pond depth); after any owner change, push it to plan, sections, isometric and services the same day.

## 6. One-pass recipe
1. Copy R184 -> R185 with make_r185.py steps (renumber, clean pods, slim posts) and run cadkit QC.
2. Generate sections from one shared parts module (vana_parts + sec_kit) with the owner's final heights as constants at the top; figures 6'-0"; water/glass colours distinct; single arch pillar to pillar on glazing; columns in every section.
3. Plot / civil / proposed: one renderer, three keep-sets, straight boundary, trees on all three, area schedule + dimensions; save as PDF (vector).
4. Build each with cadkit.build, inspect crops, fix, then hand the sheets to the portfolio pipeline.
