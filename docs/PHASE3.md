# Phase 3 — CAD interpretation (plan; no recognition rules until real samples arrive)

Goal: real architectural DXF plan → evidence-based interpretation → reviewed and corrected by the user →
accurate SketchUp walls, openings and rooms. Deterministic geometry only (ezdxf + Shapely). No AI in Phase 3.

## 1. Pipeline

```
DXF file
 │ 1 Read        ezdxf: header ($INSUNITS, $MEASUREMENT), layers, blocks, model-space entities
 │ 2 Inventory   per-layer / per-block entity counts, extents, units  → shown to user FIRST
 │ 3 Normalise   explode INSERTs (keep block name + insert ref), polylines → segments, unit → mm
 │ 4 Clean-up    detect (never silently fix): duplicates, overlaps, zero-length, tiny gaps, near-orthogonal
 │ 5 Recognise   walls → openings → doors / windows → rooms   (each element: confidence + evidence list)
 │ 6 Review      SVG plan preview in the panel; user approves, retypes, deletes, edits parameters
 │ 7 Build       one undoable SketchUp operation; original CAD kept separately
 ▼
Interpretation JSON (versioned) stored in the model, so it can be re-opened, corrected and rebuilt
```
Runs as engine job `cad.analyze` (Phase 2 job system: progress per stage, cancel between stages and
inside long loops). Build is a second step (`cad.build` ops → Builder), never automatic.

## 2. Supported DXF content

| Supported | Not in Phase 3 (reported, never guessed) |
|-----------|------------------------------------------|
| LINE, LWPOLYLINE, POLYLINE (2D), ARC, CIRCLE | SPLINE, ELLIPSE (reported as unsupported curves) |
| INSERT (blocks, nested, scaled, rotated, mirrored) | XREF (asked to bind first), proxy / custom objects |
| HATCH boundaries (as region evidence) | Paper space / layouts (model space only) |
| TEXT, MTEXT (room labels — only if present) | 3D solids, meshes, REGION |
| DIMENSION (measured value vs geometry check) | MLINE (reported; supported later if samples use it) |
| Header units $INSUNITS | DWG (convert with free ODA File Converter first) |

## 3. Recognition rules — evidence first

Rule parameters (layer names, wall thickness range, block names, tolerances) are **not** invented.
They come from (a) the inventory of your samples and (b) your confirmation, and are saved as a
per-office *drawing profile* the user can edit. Generic geometric tests below only produce candidates.

| Element | Evidence required | If evidence is missing |
|---------|-------------------|------------------------|
| Units | `$INSUNITS` set | Ask the user; never assumed. DIMENSION values used only to warn on a mismatch |
| Wall | Two parallel segments, constant offset within profile thickness range, overlapping along their length — or a closed outline / hatch on a wall layer from the profile | Not a wall; left as unclassified linework |
| Opening | A break in a recognised wall whose two wall ends face each other across the gap | Flagged "gap — opening or drawing error?" |
| Door | Opening + door evidence: a door block (profile) or an arc whose radius ≈ the opening width with a leaf line | Stays "opening", needs review |
| Window | Opening + window evidence: a window block (profile) or parallel lines bridging the gap within the wall thickness | Stays "opening", needs review |
| Room | Closed region bounded by wall faces, with openings closed across the wall (Shapely polygonize) | Unclosed boundary reported with its gap location |
| Room name | TEXT/MTEXT inside the region | Unnamed ("Room 3") — never guessed from size |
| Heights, sills | Only from the profile or user input (plans carry no heights) | Asked in the review panel |

Every element carries `confidence` (high / review) and `evidence` (entity handles + rule). Only **high**
elements are pre-selected for building; **review** elements must be confirmed or corrected.

Drawing-error report: duplicate entities, overlapping collinear segments, zero-length entities, endpoint gaps
below tolerance, near-orthogonal lines (e.g. 89.7°), dimension text ≠ measured length, unsupported entities.
Reported with location; the source drawing is never modified.

## 4. Review and correction (panel)

- SVG plan of the interpretation over the faded original linework; colour by type, dashed = needs review.
- Click an element: change type (wall / door / window / opening / ignore), edit thickness, height, sill,
  door/window size; delete. Corrections are stored as an overlay on the interpretation, so re-analysis
  keeps them, and the original analysis stays visible for comparison.
- "Build approved elements" is enabled only when nothing marked *review* is left unresolved.
- Not planned: drawing new walls inside the preview (do it in SketchUp instead); pushback until needed.

## 5. Build in SketchUp

- Original drawing: SketchUp's own DXF import into a locked group on tag `AI CAD Source` — untouched.
- Interpreted model: separate group `AI CAD Model` on its own tag, same coordinates and units, so both overlay.
- Walls built from centreline + thickness, split around openings, with lintel/sill pieces above/below
  openings (no solid booleans: faster and robust). Rooms as floor faces with area attributes.
- One undo step; any error aborts it. Each part keeps attributes (category, source entity handles) so BOQ works.

## 6. Limitations (stated, not hidden)
- Clean vector drawings only; scanned/raster plans and hand sketches are out of scope (that is where AI may help later).
- One storey per drawing. Curved walls only if the samples need them.
- Recognition quality is bounded by drafting consistency; inconsistent layers lower confidence and raise review items.

## 7. Testing strategy
1. **Your real DXF files** are the acceptance tests. For each: I produce the inventory + interpretation report,
   you confirm the ground truth (wall / door / window / room counts, key room sizes); that becomes the expected result.
2. Small synthetic cases only for edge cases of each rule (gap tolerance, mirrored door block, unit conversion).
3. In SketchUp 2026 (fresh-launch runner): analyse → build → compare counts and room areas (±1 %), undo restores
   the model, source group preserved and locked, cancel mid-analysis adds nothing. All Phase 1–2 checks re-run.

## 8. Dependencies (need your approval to install)
- `ezdxf` (MIT, ~5 MB) and `shapely` (BSD, ~3 MB), into a project virtual environment `engine/.venv`
  so the system Python stays untouched. No AI models.

## 9. What I need from you
1. 2–5 real DXF plans (ideally: one simple, one typical, one messy). Exported from which program/version?
2. The unit you draw in (mm?), and whether the files are confidential. If so they stay in a git-ignored folder
   and never go to GitHub.
3. Nothing else up front: the first thing I build is the inventory report on your files, and we agree the
   drawing profile (layers, blocks, wall thicknesses) from that, together.
