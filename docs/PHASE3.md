# Phase 3 — CAD intelligence: architecture and plan (for approval; v2, 2026-11-04)

Status: DXF inventory exists (`engine/architect_engine/cad_inventory.py`). Nothing below §4 is implemented.
Recognition rules are written only after (1) your sample drawings arrive, (2) you review their inventory reports,
and (3) you approve the drawing profile and the rules. No AI in Phase 3.

## 1. Pipeline

```
Original DXF / DWG (never modified; read-only, hashed)
  │ 1 Validate      extension, size, readable, SHA-256 recorded
  │ 2 Adapter       DXF: ezdxf (recover mode)        DWG: ODA File Converter → temporary DXF → ezdxf
  │ 3 Inventory     layers, blocks, entities, units, extents, issues (+ conversion report for DWG)
  │ 4 Units         $INSUNITS / user answer; never guessed (§5)
  │ 5 Normalise     → common CAD model (§3): world coordinates, mm, blocks expanded with provenance
  │ 6 Recognise     rules from the approved drawing profile → elements with confidence + evidence
  │ 7 Review        panel: plan preview, NEEDS REVIEW list, corrections overlay
  │ 8 Preview       temporary SketchUp group (one undo step, discardable)
  │ 9 Build         approved elements only → "AI CAD Model" group; original → locked "AI CAD Source" group
  ▼
Interpretation JSON stored with the project (re-openable, re-buildable)
```
Every stage is an engine job (progress, cancel, error report) using the Phase 2 job system.

## 2. Format adapters (separate) → one common model

| | DXF adapter | DWG adapter |
|-|-------------|-------------|
| Reader | ezdxf 1.4.5 `recover.readfile` | ODA File Converter (DWG → DXF 2018, in a temp folder), then the DXF adapter |
| Units | `$INSUNITS`, `$MEASUREMENT` | same header values, carried through conversion |
| Preserved | all model-space entities, layers, blocks, coordinates | same, as far as the converter preserves them |
| Losses reported | unsupported types, proxies, recovered structure errors | plus: converter log, proxy / custom objects (e.g. AEC walls), entity-count differences the converter reports |
| Claim made | "read from DXF" | "**converted** from DWG with ODA File Converter x.y; not native DWG reading" |

The original DWG/DXF is imported into SketchUp *as is* (SketchUp's own importer) for the locked source group; the
analysis uses the adapter's output. Scale of the SketchUp import is verified against the adapter's extents (§5)
for both formats.

## 3. Common CAD model (engine-internal, JSON-serialisable)

```
Drawing   { source: {path, format, sha256, converter?}, units: {code, name, mm_per_unit, source: file|user},
            extents_mm, layers[], blocks[], entities[], issues[] }
Layer     { name, color, linetype, on, frozen, locked, plot }
Block     { name, xref?, entity_counts, nested_depth, attributes(tag→value) }
Entity    { handle, type, layer, block_path[] (e.g. ["DOOR-900"]), geometry_mm, raw_ref }
           geometry: line {a,b} | polyline {points, bulges, closed} | arc {c,r,start,end} | circle |
                     hatch {boundary_paths, pattern, solid} | text {value, at, height, rotation} |
                     dimension {kind, measured_mm, text_override, def_points} | insert {block, at, scale, rotation}
Element   { id, type, layer, source_handles[], original_coords, dimensions_mm, confidence: high|review,
            evidence[{rule, detail, handles}], review: proposed|approved|corrected|rejected, correction? }
```
Coordinates: original drawing coordinates × mm_per_unit — no translation, so SketchUp positions match the drawing.

## 4. Recognition strategy (rules are parameters from YOUR approved profile — none are invented)

The profile holds, per office: which layers/blocks mean what, wall-thickness range, tolerances. Generic geometric
tests only produce candidates; anything not matching the profile is `review`.

| Element | Candidate evidence | Required for "high" | Otherwise |
|---------|--------------------|---------------------|-----------|
| Wall (ext./int.) | pairs of parallel segments at constant offset; closed outlines; hatched regions | layer in profile + offset in profile range; external = on outer boundary of the polygon union | review |
| Wall thickness | measured offset between faces | consistent along the wall (± tolerance) | review, measured value shown |
| Junctions (L/T/X) | wall centre-lines meeting within tolerance | both walls high | review |
| Opening | gap in a wall with facing wall ends | wall high | review |
| Door + swing | block from profile in an opening; or arc ≈ opening width with leaf line | block/arc evidence + opening | stays "opening", review |
| Window | block from profile; or parallel lines spanning a gap within wall thickness | evidence + opening | review |
| Column | closed small outline / hatched square or circle on a structural layer | layer in profile | review |
| Beam | hidden/dashed linetype pair on a structural layer (plans show beams overhead) | layer + linetype in profile | review |
| Room | closed region of wall faces (Shapely polygonize), openings closed | all bounding walls high | review, gap located |
| Room name / area | TEXT/MTEXT inside region; area computed | text present | unnamed; never guessed |
| Furniture / kitchen / bath fixtures | blocks (by name/layer from profile) | block mapped in profile | listed as "unmapped block", review |
| Stair | repeated parallel equal-spaced segments + arrow/"UP" text | pattern + layer | review |
| Dimension | DIMENSION entities: measured vs override text | — | mismatch reported as drawing issue |
| Text, blocks, hatches | kept as annotations with layer and position | — | — |

Heights, sills, lintels, slab and beam depths are never in a plan: always from the profile or your input.

## 5. Units and scale verification
- Units from `$INSUNITS` (DXF, and DWG through conversion). Missing/unconvertible → ask you; never guessed.
- `$MEASUREMENT` and DIMENSION values are only used to **warn** ("file says inches but dimensions read like mm").
- After SketchUp imports the original: compare imported bounds with the adapter's extents × mm_per_unit.
  Uniform mismatch → corrected inside the import's undo step and reported; non-uniform → refused. (Already
  implemented and tested for DXF; DWG gets the same check once the adapter exists.)
- Project unit vs drawing unit differ → explicit confirmation before import (implemented).

## 6. Original drawing safety
Source file opened read-only, SHA-256 checked before and after every job. Original geometry → locked group on tag
`AI CAD Source`; interpreted model → separate group on tag `AI CAD Model`, same coordinates; each can be hidden,
locked or deleted independently. Nothing in the source group is ever edited, exploded or replaced. All generated
geometry is one undo step per build.

## 7. DWG dependency and licensing (recommendation: ODA File Converter, installed by you)

| Option | Licence / cost | Quality | Verdict |
|--------|----------------|---------|---------|
| **ODA File Converter** (Open Design Alliance) | Free download; proprietary freeware under ODA's own terms, which **you** accept when installing | Reads DWG R12 → current; widely used; ezdxf has an `odafc` add-on that calls it | **Recommended.** Not bundled or redistributed by ARCHITECT AI; the installer (Phase 11) links to it |
| LibreDWG | GPL-3.0, free | Incomplete for newer DWG versions and some entities | Not recommended as primary |
| Autodesk RealDWG | Paid commercial licence | Native | Excluded (cost) |
| SketchUp's own DWG importer | Included with SketchUp Pro | Imports geometry, exposes no layer/block data to us | Used only for the source group |

Limits stated to you in every DWG report: conversion, not native reading; AEC/custom objects may arrive as proxies
or be dropped by the converter; dynamic-block behaviour is lost (geometry kept); what the converter does not report
cannot be detected by us. Install needs your approval (~100 MB).

## 8. Errors and unsupported content
Never silent: every unsupported entity type, proxy, XREF, recovered structure error, duplicate, zero-length,
paper-space content and conversion warning is listed with handles. Unsupported geometry is kept visible in the
source group and excluded from recognition. Blocking issues (missing units, XREF not bound) stop recognition
until you resolve them. Engine errors arrive as readable messages; failed jobs change nothing in the model.

## 9. Testing and acceptance
- **Your real drawings are the acceptance set** (`tests/fixtures/real/`, git-ignored, never pushed). Per drawing you
  confirm a ground-truth sheet: counts of walls / doors / windows / rooms / columns, key room sizes, wall thicknesses.
- Small generated fixtures only for rule edge cases (gaps, mirrored blocks, nested blocks, unit codes, damaged file).
- DXF and DWG copies of the same drawing must give the same common model (or the report must explain the difference).
- In SketchUp (fresh-launch runner): correct position, scale and project unit; source and model groups separate;
  undo/redo; cancel mid-analysis adds nothing; panel stays responsive; all Phase 1–2 and units checks re-run.
- Acceptance: every element in your ground truth is either recognised correctly or flagged review; zero wrong
  high-confidence elements.

## 10. What I need from you
1. 2–5 real drawings: simple plan, typical residential plan, one messy drawing; ideally the same drawing as both
   DXF and DWG. For each: the program and version that exported it.
2. The unit each drawing was drawn in (to check against the file).
3. Approval to install ODA File Converter (you download and accept its licence).
4. After the inventory reports: your confirmation of layer/block meanings and wall thicknesses (the profile).
