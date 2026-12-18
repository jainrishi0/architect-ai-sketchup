# Coordinator learnings: VANA Plan 3 sheet set (R185), 17–18 Dec 2026

## Owner rules for a drawing set, in the order they came; all still in force

1. **Technically correct first.** Aurelia method = the look and level of detail of the owner's Aurelia PDF. It is not an excuse to skip engineering.
2. **Save tokens, work fast.** No reviewer rounds unless asked. One build per sheet. Edit only the affected sheets.
3. **Heights:**
   - Slab soffit 25'-0" AFFL.
   - GRG false ceiling 3 ft below the slab at the border and 1 ft below near the tree, i.e. +22'-0" / +24'-0" AFFL.
   - Cove: 4'-6" W x 2'-0" D, underside +8'-0".
4. **Pods:** rim 7'-6" and crown 8'-0" above each pod floor. Add the note "verify 7'-6" vs NBC Part 3 (authority)".
5. **HVAC:**
   - Supply air from the GRG edge.
   - 3–4 VRV units, each nearest its indoor units; VRV-1 and VRV-2 on the WC roofs.
   - A separate DB for the kitchen and for the restaurant (KDB / LDB).
6. **Lighting:**
   - Downlights in rows/rhythm, no dark spots.
   - Pod light in 3 layers.
   - Booth downlights.
   - Pendants only over pod tables; hall and booth tables get cordless table lamps.
7. **A 6'-0" human figure in every section, elevation and isometric.** Since 18 Dec: the owner's `casual_people.dwg` figures, solid-filled (`sheetlib.human`).
8. **One drawing per page.** Less write-up. Legends show only the symbols used. Give the combined PDF and the combined DWG of each set.
9. **Plans fill the page.** Delete matrices, schematics and notes the owner marks. Clearances must be real (aisle 10"+ between tables was not enough; furniture sheets were re-planned).
10. **Portfolio = the inner drawing area only.** No border, page number or lines (vector cropbox in `combine.py`).
11. **No title column on any sheet.** No project, scale, notes, revisions or number. Border only, layout centred.
12. **Readable without zoom:**
    - Text at least 2.5 mm on the plot.
    - Whole-site plans at 1:60. The largest scale that fits A1 after the title column was removed: 1:50 = 830 mm, which does not fit the 811 mm width.
    - Legends 2.5–3 mm with swatches of at least 8x5 mm.
13. **Page-by-page approval.** Send batches of JPGs. The owner says OK or fix per page.
14. **Edit, don't rebuild.** Rebuild only the sheets a change touches. A full rebuild only when the change is in shared code (frame, figures, minimum text).
15. **Never decide owner items.** Mark them OWNER OPEN.
    - Open now: D15 width, bridge/gate width, pond barrier, step-free route, 99 vs 100 covers, north arrow, receiving aisle 2'-9", combi oven, DALI vs MCB, roof slab check, WC roof under VRV, 7'-6" headroom with the authority.

## Pipeline (plan3_sheets)

- **Python:** `A:/AUTO CAD/cadkit/.venv/Scripts/python.exe`.
- **Build:** `run.py <keys>` builds sheets.
  - Keys come from `sheets.py`, `sheets_b`, `sheets_c`, `sheets_d`, `sheets_e`, `sheets_f`, and `sheets_g1`–`g5` (auto-imported).
- **QC:** `<code>/<code>_<TITLE>_QC.json`, read `['qc']['score_technical']`.
- **Shared library: `sheetlib.py`.**
  - `configure(scale)` supports 100 and 75. 1:60 placement is a local wrapper: `K.S, K.X0, K.Y0 = 60, 394, -33417` (VP3-06).
  - `sheet()` calls `_frame_clean`: border only, frame at `X0 - TB_SHIFT*S`, `TB_SHIFT = 41`.
  - `t`, `table` and `para` enforce `MIN_TXT = 2.5`.
  - `human(d, x, y, k, label)` cycles 8 owner figures from `A:/AUTO CAD/blocks/library/people/casual_people.dxf` (`PEOPLE_PICK`), scaled to 1829 mm, with a solid hatch under the line detail.
  - `finish()` moves the figure inserts last (draw order), saves, runs `pipeline.finish` (QC, AutoCAD audit, DWG, true-scale PDF, crops) and tints the PDF cream.
- **Sections:** read-only sources are `plan3_sections_R185/A20x_*.py`. The g-files exec that code with the owner constants patched in-process, and never write to the source folder.
- **`combine.py`:**
  - Auto order of `VP3-xx` folders. `SUPERSEDED = {VP3-05B, VP3-11A}`.
  - The FWD sheets (`furniture_wd/FWD-Vxx`) are appended.
  - Writes the set PDF, the per-sheet JPGs (`VANA_PORTFOLIO/plan3_sheets_R185`) and the portfolio PDF cropped to the inner area.
- **`combine_dwg.py`:**
  - Merges all sheet DXFs into one DWG with one layout per sheet plus ALL-SHEETS, about 9 min.
  - Renames clashing linetypes, layers, blocks and **dimstyles** per sheet.
  - The dimstyle fix (18 Dec): a dimstyle named KIT at 1:75 overwrote the 1:15 furniture dims, so the dims came out 5x too big.

## Traps that cost hours

- **Locked DWG builds hang.** A ghost accoreconsole holding a DWG makes `finish()` retry forever. Rename the output title, or kill only your own processes.
- **Parallel builds.** Several `run.py` processes can run in parallel; the per-process `.scr` in `cadkit.output._run` allows it. Five groups rebuilt 43 sheets in about 15 min.
- **Messaging.** `SendMessage` must use the exact ListAgents name `"Title [ref]"`. `local_` ids fail from this session. A session that "holds messages for approval" never acts on them.
- **Shared files.** `sheets_b`, `sheets_c` and `sheets_d` are edited by several chats at once. Use small exact edits only, re-read before each edit, and never rewrite a whole file.
- **Combine runs too early.** If combine runs before a chat finishes, it picks up old PDFs. Compare file mtimes and re-run combine.
- **Large files.** SendUserFile has a 30 MB limit for phone/web. The combined DWG is 65 MB, so send per-sheet DWG zips of 27 MB or less.
- **Scale limits.** The whole site (about 41.5 x 24.6 m plan box) fits A1 only up to 1:60. Owner's open choice: A0 at 1:50.
- **QC is not a design score.** Always look at the plotted preview. Zero-length lines and duplicate entities from the R185 import cost 0.1–0.4 but do not show.

## One-pass recipe for a new restaurant / interior set

1. Freeze the plan DXF (`make_rNNN.py`), the rooms JSON and the owner values (heights, levels, covers) in one constants block.
2. Sheet list: area, dims, kitchen enlarged, zoning, levels, FOH/BOH, adjacency, flows, furniture, furniture schedule, flooring and details, RCP and details, lighting and lux, electrical, raceway, schedules, plumbing and wet areas, sections (one per page), isometric, fire/exit, HVAC, kitchen equipment, pond/water, service workflow, furniture working drawings.
3. Start every sheet from `sheetlib.sheet(...)` (border only, 2.5 mm minimum text, owner figures). Plans at 1:60 on A1. Details at the largest standard scale that fits.
4. Split the sheets across parallel chats by generator file, with one brief per round in the notes folder. Each chat does one build per sheet and reports QC on one line.
5. Run `combine.py`, then `combine_dwg.py`. Send batches for owner approval.
