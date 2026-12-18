---
name: rishicad-residential-interiors
description: Residential interior projects for the owner - Kuch Bhi apartment elevations (locked master bedroom P2-5/6/7, wardrobe walls P2-2/P2-4, kitchen-dining P3a/b), the 3BHK Blender interior (wall programme, versioning, appliance rules, room-by-room QC) and the furniture resume point. Covers locked-sheet rules, Art Deco theme, joinery sizes, RCC and wall hatch conventions and what must not be resent. Use when working on Kuch Bhi or 3BHK sheets, resuming furniture sets, or deciding whether a residential sheet is locked.
---

# rishicad-residential-interiors

Sources (read-only): owner memory files `kuch-bhi-master-bedroom-finalized`, `kuch-bhi-wardrobe-walls-finalized`, `kuch-bhi-kitchen-dining-p3`, `3bhk-interior-project`, `furniture-sets-resume-point`; project folder `A:\AUTO CAD\projects\kuch_bhi_plan\` (read-only except its own generators). The Kuch Bhi folder's clean_elev generators are the build source.

## Locked sheets (do not redo or resend)
- Master bedroom P2-5 (bed wall and north window view), P2-6 (walk-in wardrobe wall), P2-7 (arch wall): FINAL 2026-12-14. Copies: `clean_elev\out\`. Section A-A' is the same bedroom and is not redone.
- Wardrobe walls P2-2 (Bed 1) and P2-4 (Bed 2): locked 2026-12-14. Copies: `clean_elev\FINAL_wardrobe_walls_2026-12-14\` (read-only, with source_scripts). P2-2 centre wardrobe = 2 shutters of 2'-0" with centre line, glass hatch, one handle pair. P2-4 top storage reaches F.C. 10'-0"; all lofts same height.
- Kitchen-dining P3a/P3b: finished 2026-12-14. Copies: `FINAL_kitchen_dining_2026-12-14\`. Not compared to the owner's originals (never supplied). P3a: hood behind 2 dashed shutters; laundry niche (2 washers, 4 shutters); owner portrait in dining frame; wall lines floor-to-F.C. in 60% grey. P3b: F.C. line added; dining set moved 12 in off the door.
- Rule: change only what is asked (see rishicad rule 15). Restore locked copies if a rebuild breaks them.

## Kuch Bhi values
- FFL 0; F.C. +10'-0"; soffit +12'-0"; slab top +12'-6". Pelmet 2'-0" (8'-0" to 10'-0").
- Window 10'-1" wide, 1'-0" clear each side, sill 1'-6" (3'-0" ASSUMED on P2-6/7), head 7'-6".
- Plot 1:25 on A2 for P2 elevations; originals 1:50 on A0/A1.
- Shutters every 1'-3" wide (rounded to whole inches; dims in ft-in).
- Art Deco theme for Kuch Bhi interiors. Clean, minimal, professional. No invented extra measurements (mark unknowns ASSUMED, or leave them out).
- RCC beam, column and slab: light grey solid fill with closed outline (hand-drawn triangle hatch and sparse hatch were rejected). Walls: brick hatch ANSI31 plus outline. Window glass blue. Font Arial everywhere.
- Walls 230 external / 150 internal. Blocks for every item. Curves as true arcs. DWG editable. Doors swing inward.
- Furniture: bed as seamless upholstered box like the owner photo (no beading, grooves, skirt or gaps). Bed base from a model file (bed_model.py), not hardcoded sizes.
- Open points the owner never settled: bed set overlaps the column on P2-5; window sill and head heights assumed (3'-0" / 7'-6").

## Build (cadkit)
- Engine `A:\AUTO CAD\cadkit` (venv Scripts\python). `python -m cadkit.build <gen.py>`; audit `python -m cadkit.audit <dxf>`.
- Kuch Bhi generators: `clean_elev\clean_elev.py` (P2-5); `clean_gen.py` for others: `python -I clean_gen.py P2-6 P2-7`; plotted through AutoCAD; output in `out\`.
- Furniture sets: `A:\AUTO CAD\projects\furniture_working_drawings` (see `rishicad-furniture-working-drawings`).
- Serialise AutoCAD plots (one build at a time). Editing a shared helper (bed_draw.py) requires rebuilding every sheet that uses it.
- Details at 1:2 broke QC: use 1:3.
- A size tied to bay width widened the curtain when the bed moved: use fixed numbers.
- Generators once re-sent the finished bedroom (SEC-A): check the locked list first.

## Quality bar
- QC 10 and audit [0,0] plus leader check only mean no overlaps. Independent score stayed 6-7/10 until cross-sheet consistency was fixed: model-driven numbers, dimension chains that close, no hidden-line show-through.
- Check against the owner's own sections and elevations before drawing; render-only checks missed errors.
- Invented items (sofa, sconces) must go or be labelled "Proposal"; auto-generated dimension chains must close.
- Lock finished sheets read-only with a copy of the scripts.

## 3BHK Blender interior (`C:\Users\RISHI JAIN\Videos\raw & rested\3bhk-interior\`)
- Live Blender 5.2 via blender MCP; BlenderKit installed and logged in.
- Floor plan, walls, openings and dimensions are FIXED; ask before any change.
- Never overwrite earlier versions (3bhk_pro, v02, v03...). Each milestone = new `renders/3bhk_vNN.blend`. Never delete assets: archive to an excluded collection.
- Work room by room. A room must pass functional and visual QC (clearances, door swings, intersections, renders, self-critique) before the next room.
- No BlenderKit furniture and no box furniture for finished pieces: bespoke modelled (dining "Reed" set in v04).
- WALL_PROGRAMME.md governs ALL remaining phases: whole-apartment wall design, reusable wall_lib.py, technical build-ups, wet-area waterproofing, per-room deliverables (render, elevation, close-up, lighting detail, dimensioned schedule).
- Stage 1 (v06 kitchen and utility) must be fully rendered, fresh-process verified, hashes checked and reported before Stage 2 (a separate second house, Modern Contemporary x Neo-Classical, in its own folder SECOND_HOUSE_MODERN_NEOCLASSICAL/). Never mix the projects.
- Washer-dryer: large front-load with real drying, steam, heater (candidate LG FHD1508STB; design used 645 x 940 x 770). Never shrink appliances below maker dimensions. Never label a failed clearance as passed.
- QC lesson (v06): check door and drawer swing zones, corner units and appliance door arcs, not only overlaps.
- Run one GPU render at a time (concurrent renders crashed Blender).

## Furniture resume point (paused 17 Dec 2026)
- On "resume": check bed_model.py imports (restore bed_model_pre_R44.py if broken); then BD resize to Wakefit 8 in 72 x 78 in (1829 x 1981 x 203 mm, about 42 kg) with spring re-solve; CT R44 items; TV R44 items; WR 02K socket leader. Rebuild, review, re-run pack.py, then send.
- Last scores: TV 8.6, WR 8.3, CT 8.2, BD 7.3.
- Resume notes: side-session `furniture_R31_status.md` (folder local_3c8ea30f...), if still present.

## Recipe
1. Check the locked list. If a sheet is locked, do not touch it unless the owner names it.
2. Read the owner's latest instruction for the sheet; change only that.
3. Build with cadkit, one at a time; check QC, look at the preview, cross-check values against the owner's sections.
4. Lock the result read-only with a copy of the scripts; update the memory note.
