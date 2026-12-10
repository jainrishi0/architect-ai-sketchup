# Image to CAD (spec)

Source of the item: SUAPP gap list (docs/research/SUAPP.md, "Image to CAD") and docs/implementation/GAP_ANALYSIS.md row A
(floor plan from JPG / PNG, missing: needs a vectorisation pipeline). Owner backlog 2026-12-10.

## What it is
A raster plan drawing (scan, screenshot, PDF page saved as PNG/JPG) becomes an editable DXF the rest of ARCHITECT AI can
open (cad.inventory, import_cad). Local only: no cloud, no vision model.

## Requirements
- R1 Input: a PNG or JPEG of a black-on-white plan. A wrong file or a blank page is refused in words.
- R2 Scale is never guessed. Given as `mm_per_px`, or `known_mm` with `known_px` (one measured length), or
  `overall_width_mm` (the plan's ink width). Without one the DXF is written in pixel units (INSUNITS 0) and the answer says
  it is unscaled.
- R3 Output is real geometry: walls as closed LWPOLYLINEs on A-WALL (corners merged), thin straight lines as LINEs on A-LINE.
  No picture inside the DXF.
- R4 Nothing is dropped silently: ink that is not a straight horizontal or vertical stroke (curves, door swings, text,
  hatching, diagonals) is counted; its boxes go on A-UNCLASSIFIED; the answer gives the share of ink the geometry explains.
- R5 An overlay PNG (the DXF drawn over the faded original) and a JSON report are written for checking.
- R6 Limits stated in the answer: horizontal and vertical strokes only; arcs not recognised; perspective photos, coloured
  renders and hand sketches are not read.

## Acceptance
- Round trip: a known plan drawn to PNG comes back with the same wall rooms (areas within 3 %) and bounding box (within 1 %)
  once scaled.
- A blank or non-image file is refused; no scale gives an unscaled DXF; the DXF reopens in ezdxf and cad.inventory.
- At least one of the owner's own plan images is run, with measured coverage reported (v1 expected to fail on coloured
  concept plans).
