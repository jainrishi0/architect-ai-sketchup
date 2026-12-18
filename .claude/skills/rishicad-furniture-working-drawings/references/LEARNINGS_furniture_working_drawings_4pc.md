# LEARNINGS: furniture working drawings, 4 pieces (BD-01 bed, WR-01 wardrobe, TV-01 TV wall, CT-01 coffee table)
Source chat: furniture sets side session (parent local_3c8ea30f). Project: `A:\AUTO CAD\projects\furniture_working_drawings`.
State on 17 Dec 2026: PAUSED by the owner. Latest independent scores: TV 8.6, WR 8.3, CT 8.2, BD 7.3. The 9.5 target was NOT reached.

## 1) Owner rules
- "MANY MANY THINGS ARE WRONG FIX THOSE". The owner reads every sheet. Small drafting faults count.
- "FIX AL 4 FURNITURE MAKE THEM SCORE ATLEAST 9.5 OUT OF 10 AIM IS 10 ... DO EVERYTHING AUTONOMUSLY SHARED ONLYY AFTER YOU ACHIEVE GOAL". Work without asking and share only when the target is met. Report honest scores.
- "REACH AND TARGET IS 10 OUT OF 10 AND THEN SHARE ALL 4 SPECAILLY COFFEE TABLE". The coffee table is the priority deliverable.
- "max i can give you 60 min for all to score 9-9.5". Time boxes are real: deliver at the deadline with honest scores, even when below target.
- "coffe table i feell is wrong it has joinery to fit". Joinery must physically fit: clearances, glue vs dry joints, wood movement, assembly order.
- Mattress: "WAKEFIT MEMORY FOAM 6,6 INCHES BY 6 FEET". Then: "resize the whole bed to fit a 72 x 78 in, 8-inch Wakefit mattress."
- "Keep as drawn". When the owner locks something, do not redesign it.
- "PAUSE" means stop all agents at once. "WHEN I SAY RESUME FROM HERE" means save a resume memory and the notes.
- Global rules applied to these sets:
  - curves are true arcs;
  - every item is a block;
  - the DWG stays editable;
  - black linework;
  - no overlaps or extra lines;
  - change only what was asked;
  - do a critical check before sharing;
  - never claim an unmeasured score.

## 2) Values and standards
- Units are mm, with ft-in given in dual dimensions (fwd_common.ftin, fwd_common.dual). Workshop: Indian joinery shop.
- Minimum text height: table 2.0 mm, notes 2.5 mm (fwd_common.TEXT_MIN). Leaders: dot at the target, landing within 1.0 mm of ink on their own part.
- Title block status, all sheets: owner sign-off. The wardrobe was REV C FOR CONSTRUCTION, and its 02G list is REV E.
- **Bed BD-01** (bed_model.py, hydraulic lift-up box bed):
  - Old mattress: M_KG 25, MH 152. New target: Wakefit 8 in, 72x78 in = 1829 x 1981 x 203 mm, about 42 kg. The resize was NOT finished.
  - Gas spring: SPRING_N 675, F1 540 N. Closed ratio 0.882; hold-open 1.267. Lid balance band: about 34-48 kg mattress.
  - Struts: STRUT_X 115 (spring band 104-126). STRUT_A (1667, 85), STRUT_B (930, 319). Slats at pitch 70, gap 7.
  - Brackets: S19 angle (horizontal leg 10 thk) and S14 plate (z 287-327), each with 2 vertical edge welds.
  - Stress is taken as the maximum over the opening sweep: S19 44.6 MPa, S14 56.6 MPa; welds 35.7 and 32.7 MPa.
  - Ball stud M8: confirm its side-load rating with the supplier.
- **Coffee table CT-01** (ct_model.py):
  - Tip load is 79 kg at the BACK-RIGHT corner. `assert TIP_GATE_OK` gates the build.
  - DRY_JOINTS = {("LB-B","SL-L")}. K1 is glued in B1 and in the left rail housing R2b (29.5x20x70). K2 is glued in B2, dry in the back-rail housing (88 long), with 1 screw 4x40 pan head + washer up through the K2_SLOT 5x13 slot into R1b, "snug not tight".
  - K tongues are set 15.0 proud with a gauge block. Mortises 70.5x20.2x15.5 (K1) and 80.5x20.2x15.5 (K2).
  - Mitre Domino 5x30x19, laid flat, at z 330/352. Leg to rail: face glue + 2 screws 4x50, counterbore 10x10 + teak plug 10.
  - DF500 Domino depths: 8x40 = 25/20, 10x50 = 25/28. Leg insert Ø12x16, wall 9.
  - S1_GAP 5; SLAB_ROUGH_T 90; CUT_AA_Y 291; hardware CH8/CH9/CH10.
- **Wardrobe WR-01** (wr_model.py):
  - HDHMR 850. Loft clearance LOFT_CLR_LO/HI 244/262. F2_A/F2_B 1194/1794.
  - Mirror WH34 350x1600. WH40 angle cleat, WH41 shim, WH42 biscuit, WH43 groove. DB1 driver box.
  - Finishes: WN-01 walnut on M2 tall; BWP-01 for the loft. Placeholder quantities are accepted as defaults.
- **TV wall TV-01** (tv_model.py):
  - SETOUT_SCALE 12.5. C2 is "HOUSED + SCREWED; C2A GLUED".
  - Battens to brick: TH4 nylon anchor + screw. N1/T7 battens butt, with 2 screws through the batten.
  - AV riser 1170, chased up x 1850 (leg 3). VESA 400.

## 3) Code map and build
- Engine: cadkit (`A:\AUTO CAD\cadkit`, own venv). Shared helpers: `fwd_common.py`
  - drawing helpers: ftin, dual, block, rect, rrect, rrect4, hrect, rot, text;
  - panel(notes), table(rows -> real columns), swatch_fn;
  - frame_info, place(view at scale + paper xy), ptitle(view title bubble);
  - iso_pt/iso_boxes (isometric), texture, mirror_y, out_path;
  - snap_leaders(max 6 mm, min 0.4 mm).
- Per set: `<x>_model.py` (all dimensions, hardware, engineering asserts: ONE source of truth), `<x>_draw.py` (part drawing functions + title block), and `FWD-0XY/gen.py` (one per sheet).
- Wardrobe also has `int_sheet.py`, the shared interior-elevation helper for 02H/02J.
- Sheets:
  - Bed: 01A GA, 01B, 01C, 01D, 01F, 01G (brackets det 14, S18 det 15).
  - Wardrobe: 02A..02K (no 02I).
  - TV wall: 03A, 03B, 03C, 03E.
  - Coffee table: 04A..04E.
- Build ONE sheet in the foreground (Bash timeout 600000):
  `cd "A:/AUTO CAD/projects/furniture_working_drawings" && "C:/Program Files/Git/bin/sh.exe" build.sh 04_coffee_table/FWD-04A`
  Pass when it prints: `QC 10 {} | AUDIT [0, 0] | DWG True PDF True`.
- Lint: `"A:/AUTO CAD/cadkit/.venv/Scripts/python" fwd_lint.py 04_coffee_table/FWD-04A`. Pass = `LINT TOTAL 0`. It checks off-frame, leader-in-air and empty-view, which cadkit QC misses.
- Packaging: scratchpad `pack.py` copies the FWD-* DWG/PDF files into `FINAL_<code>/` and merges `<code>_FULL_SET.pdf`. Re-run it after any rebuild; the FINAL folders go stale silently.
- Before editing, back up as `*_pre_R<n>.py`. Many are already in each set folder; restore from them when an agent is killed mid-edit.

## 4) Traps that cost time
- **build.sh serialises on `.build.lock`** because Core Console shares C:\...\Temp\kit_plot.scr. Parallel builds once plotted FWD-02C into 04A.
  - Never run builds in parallel.
  - Never delete the lock unless it is truly stale.
  - A hung accoreconsole holds the lock: taskkill only your OWN PIDs.
- **Transient failures:** a `PermissionError` on kit_plot.scr, or `DWG False`, is transient. Use a retry loop: up to 5 tries, sleep 30-40 s.
- **Locked PDF:** a `PermissionError` on the sheet PDF (e.g. FWD-01A_bed_GA.pdf) means the PDF is open in a viewer. Close it or skip that sheet.
- **Agent context:** agents run out of context at about 270-350k tokens. Give one sheet or a small item list per agent.
  - The context-mode hook swallows Bash output: use ctx_execute for anything long.
- **Agents flip-flop on text.** K1/K2 glue wording changed across 3 rounds. Fix the wording ONCE in the model as a shared string (SPRING_TXT pattern) and quote it on the sheets.
- **Engineering "fixes" by agents can break gates.** Marking the CT tongues dry dropped the tip load to 49 kg. Re-run model asserts after every model edit.
- **Wardrobe split-chain helper:** it put dimension text on the wrong spans. It was reverted to int_sheet_pre_R39 (02H 7.5 and 02J 7.0 with the split version). Kept as int_sheet_R42_split.py; do not reuse it.
- **Text that will not fit:**
  - a "cell too wide" table error means shorten the text (S17 "STUD ON S19 (01G)", HW1 "GAS SPRING F1 %d N");
  - labels pushed off the frame should move into the view's ptitle subtitle (CT det 21, det 17);
  - small dimensions overprinting at a coarse scale: write the x ranges into the labels instead (BD 01B det 6 at 1:4).
- **Python format traps in gen.py:**
  - f-strings or %-format inside quoted labels cause syntax errors (01G line 31);
  - a tuple must match the %-specifiers (01G line 61).
- **Air leaders:** retarget the leader to a real edge (WR 02D: `H2.label((-T, -300), ...)`). Do not just shorten it.
- **Gas spring side view:** the bed_model `_segd` had no crossing test, so a spring crossing link 1 was missed. Add geometric clash asserts.

## 5) QC and review lessons
- QC 10 + lint 0 is NOT a drawing score. QC misses:
  - view-on-view overlap;
  - dimension text on the wrong span;
  - crowded chains;
  - leaders to the wrong part;
  - wrong values;
  - joinery that cannot be assembled.
- Always render the PDF with pymupdf (cadkit venv, `import fitz`): full sheet at 110 dpi plus 4 quarters at 200 dpi into the scratchpad. Look at every quarter.
- Independent review: read-only `opus-reviewer` agents, one per set, given the renders and model files, not your conclusions.
  - Each fresh review finds NEW real issues, and scores moved only about 0.3-0.8 per round.
  - Plan 3+ rounds per set to reach 9+.
- Recurring reviewer findings:
  - the same value differs between sheets (e.g. det 12 Y291 vs A-A 290; 29 vs 29.5);
  - a detail scale is mislabeled (2:1 drawn, 1:1 stated);
  - schedule quantity ≠ drawn count;
  - hardware has no fixing spec;
  - assembly steps are missing;
  - an empty bottom on a sheet (02G);
  - a duplicate leader dot.
- A joinery fit audit (owner request) found zero-clearance joints and wood-movement errors. Give each joint glue/dry, clearance, and the fixing order.
- Score honestly, per set, from the latest fresh review only.

## 6) One-pass recipe (from scratch)
1. Read the owner brief and any reference images. Fix the key inputs first: mattress size and weight, room wall, loads. Write them in `<x>_model.py` as constants.
2. Put ALL dimensions, hardware schedule, joint list (glue/dry, clearance, fixing), assembly steps and engineering checks in the model, with asserts:
   - tip load;
   - spring balance band;
   - bracket and weld stress over the full sweep;
   - geometric clash between moving parts.
   - Shared text strings live in the model too.
3. `<x>_draw.py`: one function per part/view and a title block, using fwd_common helpers only (blocks, true arcs, black, TEXT_MIN).
4. One gen.py per sheet:
   - views with `place()` and titles with `ptitle()`;
   - one `place_labels` per view;
   - tables built from the model (quantities computed, never typed);
   - notes in `panel()`;
   - `snap_leaders()`.
5. Build each sheet in sequence with the retry loop, then lint. Fix to `QC 10 / AUDIT [0,0] / LINT 0`.
6. Render with fitz (110 dpi + 200 dpi quarters). Self-check for:
   - overlaps;
   - dimension spans;
   - leader targets;
   - cross-sheet value consistency;
   - joinery that can be assembled.
7. Send one opus-reviewer per set, with small fix agents per sheet (one file each, with a backup first). Repeat until 9.5 or the time box.
8. Run pack.py to refresh FINAL_<code>/ and the FULL_SET pdf. SendUserFile with the coffee table first, giving honest scores and what is still open.
