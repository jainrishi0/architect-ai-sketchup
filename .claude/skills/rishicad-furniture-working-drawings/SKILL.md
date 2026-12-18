---
name: rishicad-furniture-working-drawings
description: Furniture working drawings (FWD) for owner joinery sets - bed BD-01 with hydraulic lift-up gas springs, wardrobe WR-01, TV wall TV-01, coffee table CT-01 with domino joinery - model-driven dimensions, tip-load and spring-balance asserts, bracket stress checks, joinery fit audit, sheet build with build.sh lock, lint, pack.py, and the scoring target of 9.5. Use when drawing or fixing furniture or joinery working drawings, checking joinery can be assembled, or resuming the paused 4-piece furniture set.
---

# rishicad-furniture-working-drawings

Full learnings: `references/LEARNINGS_furniture_working_drawings_4pc.md`. The 4-piece set was PAUSED 17 Dec 2026; the coffee table CT-01 learnings file (when it arrives) is folded into this skill's references.

## Status and resume
- Last independent scores: TV 8.6, WR 8.3, CT 8.2, BD 7.3. The 9.5 target was NOT reached.
- On "resume": check bed_model.py imports (restore bed_model_pre_R44.py if broken); then BD resize to Wakefit 8 in 72 x 78 in (1829 x 1981 x 203 mm, about 42 kg) with spring re-solve; CT R44 items; TV R44 items; WR 02K socket leader. Rebuild, review, re-run pack.py, then send.

## Owner rules
- "Fix all, score at least 9.5, aim 10." Work autonomously; share only when target met or the time box ends, with honest scores.
- Coffee table is the priority deliverable. Joinery must physically fit: clearances, glue vs dry joints, wood movement, assembly order.
- Keep as drawn when locked. Change only what is asked.
- Mattress for bed: Wakefit memory foam 6'6" x 6' first, then 72 x 78 in 8-inch version.
- Global rules: true arcs, every item a block, DWG editable, black linework, no overlaps, critical check before sharing, never claim an unmeasured score.

## Model-first method (one source of truth)
- `<x>_model.py` holds ALL dimensions, hardware, joint list (glue/dry, clearance, fixing), assembly steps and engineering asserts. Shared text strings live here too (SPRING_TXT pattern).
- Asserts that gate the build:
  - Bed: gas spring SPRING_N 675, F1 540 N; closed ratio 0.882; hold-open 1.267; lid balance band 34-48 kg; struts STRUT_X 115 (band 104-126); max stress over opening sweep: S19 44.6 MPa, S14 56.6 MPa; welds 35.7 and 32.7 MPa. Ball stud M8: confirm side-load rating with supplier. Geometric clash asserts between moving parts (the _segd crossing test was missing once).
  - Coffee table: tip load 79 kg at back-right corner; `assert TIP_GATE_OK`. Marking CT tongues dry dropped tip load to 49 kg: re-run asserts after every model edit. DRY_JOINTS = {("LB-B","SL-L")}. K1 glued in B1 and left rail housing; K2 glued in B2, dry in back-rail housing with one 4x40 screw through slot into R1b, "snug not tight". K tongues 15.0 proud (gauge block). Mortises 70.5x20.2x15.5 (K1), 80.5x20.2x15.5 (K2). Mitre Domino 5x30x19 flat at z 330/352. Leg to rail: face glue plus 2 screws 4x50, counterbore 10x10, teak plug 10. Domino 8x40 = 25/20; 10x50 = 25/28. Leg insert 12x16.
  - Wardrobe: HDHMR 850; loft clearance 244/262; F2 1194/1794; mirror WH34 350x1600; WH40 cleat, WH41 shim, WH42 biscuit, WH43 groove; finishes WN-01 walnut (tall), BWP-01 loft.
  - TV wall: setout scale 12.5; C2 housed and screwed, C2A glued; TH4 nylon anchors; AV riser 1170; VESA 400.
- `<x>_draw.py`: one function per part or view and title block, fwd_common helpers only.
- One `gen.py` per sheet: views with place(), titles with ptitle(), tables built from the model (quantities computed, never typed), notes in panel(), snap_leaders().

## Engine and build
- cadkit at `A:\AUTO CAD\cadkit`. Helpers `fwd_common.py`: ftin, dual, block, rect, rrect4, table (real columns), swatch_fn, frame_info, place, ptitle, iso_pt, snap_leaders (max 6 mm, min 0.4 mm), out_path.
- Text minimums: tables 2.0 mm, notes 2.5 mm (TEXT_MIN).
- Sheets: Bed 01A GA, 01B, 01C, 01D, 01F, 01G (brackets det 14, S18 det 15). Wardrobe 02A..02K (no 02I; int_sheet.py for 02H/02J). TV wall 03A, 03B, 03C, 03E. Coffee table 04A..04E.
- Build one sheet in foreground: `cd "A:/AUTO CAD/projects/furniture_working_drawings" && "C:/Program Files/Git/bin/sh.exe" build.sh 04_coffee_table/FWD-04A`. Pass: `QC 10 {} | AUDIT [0, 0] | DWG True PDF True`.
- Lint: `"A:/AUTO CAD/cadkit/.venv/Scripts/python" fwd_lint.py 04_coffee_table/FWD-04A`. Pass: `LINT TOTAL 0` (off-frame, leader-in-air, empty view).
- build.sh serialises on `.build.lock` (Core Console shares kit_plot.scr). Never run builds in parallel. Retry on PermissionError or DWG False (up to 5 times, 30-40 s sleep). Hung accoreconsole: kill own PIDs only.
- Before editing, back up as `*_pre_R<n>.py`; restore from it if an agent was killed mid-edit.
- Packaging: pack.py copies FWD DWG/PDF into FINAL_<code>/ and merges <code>_FULL_SET.pdf. Re-run after any rebuild; FINAL folders go stale silently.

## Review (QC is not a drawing score)
- Render with PyMuPDF (cadkit venv `import fitz`): full sheet at 110 dpi plus 4 quarters at 200 dpi; look at every quarter.
- Check: view-on-view overlap; dimension text on the wrong span; crowded chains; leaders to wrong part; wrong values; joinery that cannot be assembled; same value differing between sheets (for example det 12 Y291 vs A-A 290; 29 vs 29.5); detail scale mislabelled (2:1 drawn, 1:1 stated); schedule quantity not equal to drawn count; hardware without fixing spec; missing assembly steps; empty bottom band; duplicate leader dot.
- Independent review: one read-only opus-reviewer per set with renders and model files, not your conclusions. Each fresh review finds new real issues; scores move 0.3-0.8 per round. Plan 3+ rounds per set to reach 9+.
- Agents run out of context at about 270-350k tokens: one sheet or small item list per agent.
- Honest per-set score from the latest fresh review only.

## Traps
- Agents flip-flop on text (K1/K2 glue wording changed across 3 rounds): fix the wording once in the model and quote it.
- Wardrobe split-chain helper put dimension text on wrong spans: reverted; do not reuse int_sheet_R42_split.py.
- "cell too wide": shorten the text. Labels pushed off frame: move into ptitle subtitle.
- Python format traps: f-strings or % formatting inside quoted labels; tuples must match % specifiers.
- Air leaders: retarget to a real edge, do not just shorten.
- Small dimensions overprinting at coarse scale: write x ranges into labels (BD 01B det 6 at 1:4).
- Details at 1:2 broke QC: revert to 1:3.
- Editing shared bed_draw.py leaves other sheets broken (AttributeError after constants removed): rebuild all sheets using it.

## Recipe (from scratch)
1. Owner brief and references; fix key inputs (mattress size and weight, wall, loads) as constants in the model.
2. Model: dimensions, hardware, joints, assembly, asserts (tip load, spring band, stress over full sweep, clash).
3. Draw module with true arcs, blocks, black linework, TEXT_MIN.
4. gen.py per sheet; tables from model; leaders snapped.
5. Build each sheet in sequence with retry; lint; target QC 10 / AUDIT [0,0] / LINT 0.
6. Render quarters; self-check overlaps, dimension spans, leader targets, cross-sheet values, assemblability.
7. Opus reviewer per set; fix one file per small agent (backup first); repeat to 9.5 or time box.
8. pack.py; send the coffee table first with honest scores and what is still open.
