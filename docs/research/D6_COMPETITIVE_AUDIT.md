# D6: final competitive audit (2026-11-22)

This is the audit after waves W1 to W5 of the master directive (`docs/MASTER_DIRECTIVE_2026-11-22.md`). Every claim below comes from a test that ran. Nothing is scored that was not run.

## How it was tested

| Check | Result |
|---|---|
| SketchUp 2026, hidden test instance, waves suite (`ARCHITECT_AI_WAVES=1`, own engine on port 8799) | **41 / 41** steps pass |
| Procedural furniture benchmark (manufacturing, nesting, DXF) | **10 / 10** |
| Load check (`tools/build_rbz.py --install`) | every file loads; installed |
| Engine Python tests (W1 contract, W2 doors and costing, W2 shop sheet, W4 AI, W5 site, furniture, library, server, motion) | all pass (full suite result in the Status table) |
| Independent code review (subagent) | 12 findings. 7 fixed, 5 left (listed below). |
| Independent shop-sheet review (subagent, millwork lens) | **Round 1: 5.5 / 10.** In round 2 the sections are at true thickness and hatched, there are datum dimensions, section B-B, a 1:5 joint detail, split exploded views, a banding and grain key, fasteners and a fuller title block. **Builder's own round-2 score: about 7 / 10. Not re-reviewed.** Open items: hinge cups are not drawn when the sheet is made from a SketchUp piece; door gaps are noted, not dimensioned; block order on the sheet is sometimes illogical. |
| Shop sheet round 3 (2026-12-02, independent Opus reviewer) | **6.5 / 10.** The leaves of frame doors (shaker and glass) are now assembled from their parts, so hinge cups, leaf widths, tags and hinge notes are drawn. Fixed after the review: the back-panel note now describes the built construction, the banding thickness and the basis of cut sizes are stated, the part labels are readable, and the plot retries before falling back. Still open: a 1:2 door-corner and hinge-boring detail, depth dimensions on A-A, drawer joinery, a break line on B-B, detail on the plan, and dowel counts tied to joints. |
| GPT / Gemini review | **Not done.** Neither was signed in in the browser, and the owner's rule is never to sign in for him. |

## What each wave delivered, as measured in SketchUp

| Wave | Delivered | Measured |
|---|---|---|
| W1 kernel | shared `ai_part` contract, hardware table, Manufacturing button | width 1800 to 2400 in one undo; as-built cut list equals the engine schedule row for row; 28 of 28 DXF files read back |
| W2 documentation and library | door styles (overlay, inset, shaker, glass, sliding); costing; per-piece shop sheet; library record (spec, generator, version, licence); read-only Dynamic Component attributes | **Shaker wardrobe:** 44 panels, cups on the hinge stiles, indicative cost INR 37,661. **Sliding wardrobe:** no hinges, 1.8 m track and 4 rollers, INR 33,864. **Glass wardrobe:** 16 clips plus a glass cost row, INR 38,536. **Shop sheet:** A2 at 1:20, cadkit QC passes, DXF, DWG and PDF written on A:. **Library record:** written, with generator version 2.0. |
| W3 modelling tools | 19 `Sketchup::Tool` tools in 4 workspaces (Furniture and joinery, Transform, Architecture, Geometry quality), plus a menu, toolbar and panel; JSON recipes with validation, abort on error and one undo | **Chamfer 3 mm:** removes 9,864 mm³ on a closed ring of 4 edges and 8,532 mm³ on an open chain. Both equal the hand values. **Ovolo:** 1,394 mm³. **Corner round R25:** 2,451 mm³. **Recipes:** bookshelf and room-with-door both build; one Ctrl+Z removes everything. |
| W4 AI | natural-language commands on a Studio piece; room fit and clearance rules; photo reading to parametric piece for 9 casework kinds | "make it 2400 wide with shaker doors" gives width 2400 and door style shaker in one undo |
| W5 site | terrain from contours (Delaunay TIN, slope, cut/fill); site massing (setbacks, FAR, coverage, height limit) | **Cone terrain:** 334 triangles, mean slope 16.71°, true value 16.70°. **Massing:** 3 floors at FAR 1.2 and 56 % coverage. |

## Parity, re-scored (`replica-diff/parity.py`)

| Against | Before (W1 start) | Now | Must-haves |
|---|---|---|---|
| FurniMesh (`feature_matrix.csv`) | 66.7 | **83.3** | 2 of 4 |
| SUAPP (`feature_matrix_vs_suapp.csv`, on the rows of our matrix) | not scored | **87.7** | 9 of 11 |

The SUAPP score covers only the top capabilities in our matrix. SUAPP's library holds about 500 community plug-ins, and we do not claim parity with all of them.

## Where we lead (neither competitor has these, all tested)

- real board construction;
- machining, nesting, CNC DXF and costing from the as-built model;
- per-piece shop drawings;
- a measured photo-match score;
- one-undo JSON recipes;
- local, private processing.

## Honest gaps (not done, with the reason)

| Gap | Why it is open |
|---|---|
| Photo to textured mesh at FurniMesh quality | The TRELLIS route was not installed. It needs Linux-oriented CUDA extensions and was not attempted on this PC. TripoSR quality is below FurniMesh v2. |
| Live resize that keeps manual edits | The Studio rebuilds the whole piece, so manual edits inside it are lost. |
| Board standards beyond India | `boards.json` is not split per region. |
| Folding and louvre doors | Not built; 5 of 7 door systems are done. |
| Dynamic Component-driven resize | The DC attributes are read-only labels. |
| Curved panels and moulding sweeps | Only edge profiles and corner rounds exist. |
| Roof | A solid mass over the bounding rectangle, not a framed shell. |
| Room fit in SketchUp | The rules pass engine tests. The SketchUp test model had no room, so the check reported "no room". |
| CNC formats | DXF only. CIX and G-code are not done. |
| Sliding track | A solid block pair, not a modelled U-channel. |
| Prices | Indicative INR placeholders, to be confirmed with suppliers. |

## Review findings left open (from the independent review)

- `models.rb` `add_definition` sets the library record on the live definition outside an operation, which adds one extra undo entry.
- `face_extents` and `round_corner` assume an unscaled, untransformed board. This only affects hand-made boards.
- A closed curve is detected by first vertex == last vertex in `site_terrain.rb`. It worked on the test circles.
- `close_edit` could loop if `close_active` never changes the path. Unlikely.
- In `site_terrain.py`, an ear clip that hits a degenerate pad polygon stops silently.
