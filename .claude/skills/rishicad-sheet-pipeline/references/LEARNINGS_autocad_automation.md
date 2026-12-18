# LEARNINGS: AutoCAD automation (coordinator chat; facts relayed from side sessions, second-hand)

## 1) Owner rules
- Supplied DWG/PDF = read-only source. Build new files/folders; never write into another chat's folder.
- "never change other things when told something to change ... rest lock them until told always" (one change = only that; tie sizes to fixed numbers, not to a value another edit moves).
- Finished sheets get locked: Kuch Bhi master bedroom P2-5/P2-6/P2-7 = FINAL (clean_elev/FINAL_master_bedroom_2026-12-14, read-only). Do not resend.
- Clean, minimal, professional; Art Deco theme for Kuch Bhi interiors; no invented extra measurements ("extra unknown measurements").
- Dimensions in feet-inches, rounded to whole inches; every shutter 1'-3".
- RCC beam/column/slab = light grey solid fill with closed outline (hand-drawn triangle hatch rejected). Walls = brick hatch ANSI31 + outline. Window glass blue. Font Arial everywhere.
- Walls 230 ext / 150 int; blocks for every item; curves as true arcs; DWG editable; doors swing inward.
- Furniture sheets: base on a model (bed_model.py), not hardcoded sizes; aim >=9.5/10 independent score; never claim a score not measured.
- Bed look = seamless upholstered box like the owner photo: no beading, grooves, skirt, gaps.

## 2) Values / standards
- Kuch Bhi: FFL 0, F.C. +10'-0", soffit +12'-0", slab top +12'-6". Pelmet 2'-0" (8'-0" to 10'-0"). Window 10'-1" wide, 1'-0" clear each side, sill 1'-6" (3'-0" assumed on P2-6/7), head 7'-6".
- Plot 1:25 on A2 for P2 elevations; originals are 1:50 A0/A1.
- cadkit: ISO 128 line hierarchy; ISO 3098 text (2.5 notes, min 1.8).

## 3) Code map
- cadkit: A:\AUTO CAD\cadkit (venv Scripts\python). Run `python -m cadkit.build <gen.py>`; audit `python -m cadkit.audit <dxf>`.
- Furniture: A:\AUTO CAD\projects\furniture_working_drawings (bed_model.py, fwd_common.py, fwd_lint.py, build.sh). Run `sh build.sh 01_bed/FWD-01A`; build.sh uses a mkdir lock, so builds run one at a time.
- Kuch Bhi elevations: A:\AUTO CAD\projects\kuch_bhi_plan\clean_elev (clean_elev.py = P2-5; clean_gen.py = other sheets, `python -I clean_gen.py P2-6 P2-7`; plotted via AutoCAD; output in out\).

## 4) Traps
- Parallel builds overwrote each other's PDFs/PNGs (Core Console plot shares temp files): serialize builds.
- Details at 1:2 broke QC: revert to 1:3.
- Editing a shared helper (bed_draw.py) leaves other sheets stale/broken (AttributeError BEAD_H after constants removed): rebuild every sheet after a helper change.
- A size tied to bay width widened the curtain when the bed shifted: use fixed numbers.
- AR-CONC hatch reads sparse on a 6" strip; owner rejected hand-drawn and sparse hatch: use solid light grey.
- Generators ran on sheets the owner had not settled (SEC-A resent the finished bedroom): check the locked list first.

## 5) QC / review
- QC 10 + audit [0,0] + leader check only means no overlaps; independent score stayed 6-7/10 until cross-sheet consistency was fixed (model-driven numbers, dimension chains closing, no hidden-line show-through).
- Auto-generated dimension chains and invented items (sofa, sconces) must go or be labelled "Proposal".
- Check against the owner's own sections/elevations before drawing; render-only checks missed errors.

## 6) One-pass recipe
1. Read owner sources and the locked list. 2. List what must not change. 3. Keep every size in one model file. 4. Generate with cadkit, one build at a time. 5. Plot via AutoCAD and view PNG crops. 6. Run QC, audit, lint. 7. Independent review; fix; report an honest score. 8. Lock finished sheets read-only with a copy of the scripts.
