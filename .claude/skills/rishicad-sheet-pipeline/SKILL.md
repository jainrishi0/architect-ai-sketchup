---
name: rishicad-sheet-pipeline
description: Build, combine, crop and deliver CAD sheet sets for the owner - sheetlib API (frame, MIN_TXT 2.5, 1:60 placement, human figures, finish), run.py, combine.py, combine_dwg.py (dimstyle/layer/block rename), QC JSON, AutoCAD Core Console traps, locked DWG, parallel builds, send limits, messaging. Use when running a sheet build, fixing a failed plot, merging sheets into a set PDF or DWG, or planning a parallel build of many sheets.
---

# rishicad-sheet-pipeline

Scope: the mechanics of building and delivering sheets. Design rules live in `rishicad` and the discipline skills.
Full learnings: `references/LEARNINGS_coordinator_set.md` (pipeline, traps, one-pass recipe) and `references/LEARNINGS_autocad_automation.md` (furniture/bed pipeline, locked sheets).

## Locations and tools
- Project folder (VANA Plan 3): `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`.
- Python with ezdxf and cadkit: `A:/AUTO CAD/cadkit/.venv/Scripts/python.exe` (system Python has no ezdxf).
- Engine: `A:\AUTO CAD\cadkit` (run `python -m cadkit.build <gen.py>`; audit `python -m cadkit.audit <dxf>`). Needs `PYTHONPATH="A:/AUTO CAD/cadkit"`.
- Shared library `sheetlib.py`: read-only. Key API: `configure(scale)` (100 and 75 native), `sheet()` (border only, frame at X0 - TB_SHIFT*S), `t`, `tp`, `table`, `para` (all enforce MIN_TXT = 2.5), `tag`, `clear_spot`, `obstacles`, `leader_spot`, `base`, `human(d, x, y, k, label)`, `north`, `scalebar`, `finish()` (QC + AutoCAD audit + DWG + true-scale PDF + crops + cream tint).
- 1:60 placement is a local wrapper: `K.S, K.X0, K.Y0 = 60, 394, -33417` (VP3-06 values); restore `K.configure` afterwards. Use P() for paper coordinates; never hard-code model numbers at non-75 scales.
- `run.py <keys>` builds sheets. Keys come from `sheets.py`, `sheets_b`..`sheets_f`, `sheets_g1`..`g5` (auto-imported).
- `combine.py`: auto order of VP3-xx folders; `SUPERSEDED` set; appends FWD sheets; writes set PDF, per-sheet JPGs, portfolio PDF cropped to inner area.
- `combine_dwg.py`: one DWG, one layout per sheet plus ALL-SHEETS (about 9 min). Renames clashing linetypes, layers, blocks and dimstyles per sheet.

## Build recipe
1. Start every sheet from sheetlib.sheet (border only, 2.5 mm minimum text, figures). Plans at 1:60 on A1; details at the largest standard scale that fits (1:50, 1:20, 1:10, 1:5, 1:2).
2. Put tables, legends and notes in reserved boxes; band y 10-160 mm, right strip x 716-788 mm for legends.
3. Run one build: `run.py <key>` in the background (one sheet 2-10 min depending on AutoCAD plot queue).
4. Read the log: `grep -A8 " QC "` and `QC|Traceback|text-`. Read `<code>/<code>_<NAME>_QC.json` at `['qc']['score_technical']` and its issue list.
5. Look at the preview PNG and zoom crops yourself. QC 10 does not mean the drawing is right.
6. Fix flagged items once (move the label, widen a column, drop a non-essential label) and rebuild only that sheet.
7. Combine, then export JPGs (PIL thumbnail 2400 px, quality 90-92) to `Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`.

## QC weights and codes
- text-overlap 1.0, text-outside-frame 1.0, text-over-outline 0.5, text-struck-by-line 0.3, leader-through-text, self-intersecting outline, layer-without-lineweight (about 0.2), zero-length (about 0.6), duplicate entity (about 0.1).
- Zero-length LINEs in the R185 base (A-FURN near 19425,-8775; A-EQPM near 12371,-9774): delete with `_s60_nozero(d)` (or equivalent) before `K.finish`. They cap QC at about 9.5-9.8; accepted.
- Struck labels: the box used for clear-spot search must match the real text height. Use h = max(h, K.MIN_TXT) everywhere. Garamond bold text measures wider than clear_spot; pad the search string.

## Traps (each cost hours)
- Locked DWG or a ghost accoreconsole: `finish()` retries forever. Rename the output or kill only your own PIDs. Make the TEMP dir first (`mkdir kt_<key>`), or accoreconsole hangs 600 s.
- Parallel plots share kit_plot.scr and Core Console temp files. Use a private TEMP per build (max 2 at a time), or a lock file (build.lock) so one plot runs at once. MemoryError and corrupt .scr came from too many at once.
- Shared files (sheets_b, sheets_c, sheets_d) are edited by several chats. Re-read before each edit, exact unique replacement with count == 1, never rewrite. Check `py_compile` of all sheets*.py before a build; a half-edited file breaks run.py for everyone.
- An edit made during a build gets half-applied: stop the build (TaskStop + kill your runc.py) and rebuild.
- Combine run too early picks up old PDFs. Compare mtimes and re-run combine after the last build.
- A PermissionError on a PDF or *.tmp.pdf means a viewer or another plot holds it: delete *.tmp.pdf, wait about 45 s, rebuild that one sheet.
- Empty PDFs: fall back to the last exported JPG; never send an empty sheet.
- Sheet sources (R185 DXF, plan3_sections_R185 A20x generators) are read-only: exec them with patches in-process; never import A204 as a module (its top level writes a DXF into the source folder).
- Scale limits: whole-site plan fits A1 only to 1:60. 1:50 needs A0 (owner open choice).
- Send limits: SendUserFile 30 MB for phone/web. Combined DWG was 65 MB: send per-sheet DWG zips of 27 MB or less.
- Messaging other chats: SendMessage needs the exact ListAgents name "Title [ref]". local_ ids fail. A chat holding messages for approval never acts on them.
- Bash `&` background launches are blocked; use run_in_background or one run.py with several keys. Long heredoc patches can hang the shell: write the patch file with Write, then run it.

## AutoCAD automation (furniture and interior sets)
- Source DWG/PDF stay read-only. New files go in new folders; never write into another chat's folder.
- Generate from a model file: every size in one model (for example bed_model.py); never hard-code sizes that another edit moves; tie sizes to fixed numbers.
- Builds serialise on a mkdir lock (`.build.lock`). Hung accoreconsole: kill only your own PID.
- Transient PermissionError on kit_plot.scr or DWG False: retry up to 5 times with 30-40 s sleep.
- A helper change (shared bed_draw.py) makes other sheets stale: rebuild every sheet that uses it.
- Lock finished sheets: copy scripts and outputs read-only into FINAL_<code>.
- Independent score stayed 6-7/10 until cross-sheet consistency was fixed. QC 10 plus audit [0,0] means no overlaps only.

## Messaging and delegation
- Give a chat one sheet or a small list of items. Agents run out of context at about 270-350k tokens.
- Use ctx_execute for long outputs; print only the answer.
