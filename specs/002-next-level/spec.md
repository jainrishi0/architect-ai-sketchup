# 002 Next level: ARCHITECT AI across SketchUp, AutoCAD and 3ds Max

Owner order, 2026-12-22: take ARCHITECT AI to the next level in every area, autonomous, and not only for SketchUp: also CAD and 3ds Max.

This is a programme, not one feature. It is cut into slices. Each slice is built, tested, reviewed, installed and pushed on its own before the next starts. Nothing is marked done without a test and a live check.

## What exists today (checked in the repo on 2026-12-22)
- SketchUp extension with panel, FurniMaker (one photo to model, background cut-out with include boxes and add polygons), Room Generator, Library, render studio, drawings, climate sheets, MCP server.
- Engine: furniture generators, BOQ, image-to-CAD v1 (`specs/001-image-to-cad`).
- 3ds Max: `tools/max_bridge.py` and `tools/max_bridge_export.rb` only. Not in the panel.
- AutoCAD: sheets are made by the separate cadkit pipeline (A:\AUTO CAD\cadkit), not from the extension.
- Local models: TripoSR, TRELLIS.2, BiRefNet, SAM.

## Slices, in build order

### S1 Cut-out box tool in the panel
Draw include boxes and add polygons on the photo in the FurniMaker panel; they are passed to `image_remove_background` (`include`, `add`). Removes hand-typed fractions.
Done when: boxes drawn in the panel give the same cut-out as the same numbers on the CLI; test on the bench photo.

### S2 Several photos to one model
FurniMaker accepts 2 to 6 photos of one piece. Each is cut out, then sent to TRELLIS.2 multi-image conditioning. Falls back to the best single photo when the views disagree.
Done when: a two-photo run gives a model whose back differs from the single-photo run and scores higher on the photo-match score for the second view.

### S3 AI part splitting
Split a generated mesh into named parts (legs, top, doors, drawers, cushions) by SAM masks projected from rendered views, joined by connectivity. Each part becomes a SketchUp component with its own material.
Done when: the bench model splits into at least top, legs and rail, each a separate component, with no face left unassigned.

### S4 Texture brush
A panel tool that paints a library material on picked faces or on a whole part, with scale and rotation, and one-step undo.
Done when: painting, rescaling and undo work in the live check.

### S5 LayOut sheet set
One command writes a `.layout` file from the model: plan, elevations, sections and schedules on titled sheets, using the SketchUp LayOut Ruby API and the scenes `model_drawings.rb` already makes.
Done when: the file opens in LayOut with every viewport linked and scaled, checked on the demo room.

### S6 One model, three hosts
A neutral scene file (parts, transforms, materials, cameras, lights) written from SketchUp and read by:
- 3ds Max (extend `max_bridge.py`: materials as Physical Material, cameras, lights);
- AutoCAD (plan, elevations and sections as real blocks, lines and text through cadkit; never an image in a DWG).
Done when: the demo room opens in Max with materials and cameras, and as an editable DWG plan that passes the cadkit plotted check.

### S7 Autonomous design run
One brief ("3BHK, 1200 sq ft, warm modern") runs plan options, the chosen plan in 3D, furniture, materials, lights, renders, sheets and BOQ, with a score gate at each stage and a stop on any failed gate. It uses the existing plan competition, Room Generator, render studio and drawings.
Done when: the run finishes on one brief with every gate passed or a plain list of the gates that failed.

## Rules that hold for every slice
- Owner rules in `docs/rishicad/RISHICAD_KNOWLEDGE.md` and the memory notes apply: match photos in real 3D, no pop-up windows, A: for downloads, never touch the office photo-match files.
- Tests are never weakened. Independent review before push. Scores are reported as measured.
- Not promised: "best in the world" is not a testable claim. Each slice has its own measured result instead.

## Needs the owner
- 3ds Max version installed and whether it may be started on a hidden desktop (S6).
- LayOut is part of SketchUp Pro 2026: confirm it is installed (S5).
