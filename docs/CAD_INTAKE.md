# CAD sample intake — how to supply your drawings

Your drawings stay private: `tests/fixtures/real/` is excluded from Git (`.gitignore`) and is never pushed.
Nothing in your files is modified; every file is fingerprinted (SHA-256) before and after processing.

## 1. Put the files in place
1. Copy (don't move) 2–5 drawings into
   `C:\Users\RISHI JAIN\Videos\raw & rested\architect-ai-sketchup\tests\fixtures\real\`
   - one simple floor plan, one typical residential plan, one complicated or messy drawing;
   - if possible the **same drawing as both DXF and DWG**, with the same file name: `house.dxf` + `house.dwg`.
2. Keep each file's original name; avoid spaces only if your CAD program has trouble with them.
3. Tell me in chat, for each file: exporting program and version (e.g. "AutoCAD 2024", "BricsCAD V24",
   "ArchiCAD 27 export"), and the unit you drew in.

## 2. What the intake produces (run by me, or by you)
```
engine\.venv\Scripts\python tools\cad_intake.py
```
Into `tests/fixtures/real/_reports/` (also private):

| File | Contents |
|------|----------|
| `<drawing>.inventory.json` / `.inventory.txt` | release, units, extents, layers (on/off/frozen/locked/plot), blocks (inserts, nesting, attribute tags, XREF path), entity counts, texts, dimensions (kind, measured, override), block attributes, hatches, structure errors, SHA-256 |
| `<drawing>.quality.json` | duplicates, open polylines and nearly-closed outlines, line ends that almost meet, overlapping lines, stray far-away entities, huge coordinates, empty layers, missing XREF files, unreadable entities, missing units |
| `<drawing>.preview.svg` | the drawing, one colour per layer, with a legend (open in any browser) — inspection only |
| `<drawing>.truth.json` | your ground-truth sheet (template, filled in by you; never overwritten) |
| `compare_<a>_vs_<b>.json` | two files with the same name, e.g. DXF in two versions: extents, units, layers, entities, blocks, dimensions, texts, unsupported, scale and coordinate differences |
| `INDEX.json` | summary of every file and whether all originals are unchanged |

DWG today: only the release is read from the file header. The full DWG inventory and the DXF↔DWG comparison run
after you approve installing the ODA File Converter (see `PHASE3.md` §7).

Tolerances in the quality report are relative: 0.01 % of the size of the main drawing area (outliers excluded),
so no unit is assumed. The report lists problems; it never repairs them.

## 3. Then we review together
1. I present each inventory: layers, blocks, units and quality issues, with the preview.
2. You fill in `_reports/<drawing>.truth.json` (example below). This becomes the acceptance test.
3. I propose the drawing profile (which layer / block means what) and the recognition rules **from your files**;
   nothing is built until you approve them.

## 4. Ground-truth sheet — example
Values below are **illustrative placeholders only**; use what is true for your drawing.

```json
{
  "drawing": "house.dxf",
  "exported_by": "AutoCAD 2024",
  "drawn_in_unit": "mm",
  "storeys_in_file": 1,
  "counts": { "external_walls": 4, "internal_walls": 6, "doors": 5, "windows": 7, "openings": 1,
              "columns": 0, "beams": 0, "rooms": 5, "staircases": 0 },
  "wall_thicknesses": [ { "value": 230, "unit": "mm", "where": "external walls" },
                        { "value": 115, "unit": "mm", "where": "internal walls" } ],
  "verified_dimensions": [ { "what": "Living room width", "value": 4200, "unit": "mm", "between": "inner wall faces" } ],
  "rooms": [ { "name": "Living", "area": 18.5, "unit": "m2" } ],
  "layer_meanings": { "<exact layer name from the inventory>": "wall" },
  "block_meanings": { "<exact block name from the inventory>": "door" },
  "notes": "Kitchen fixtures are on the furniture layer."
}
```
Leave a value `null` if you do not know it; never guess — an unknown is better than a wrong target.

## 5. Drawing profile (format only — built after your review, not before)
Per office/drafting convention: `layers` (exact names or patterns → element type), `blocks` (names → element
type), `wall_thickness_range` (from your sheet), `tolerances`, `ignore` (layers/blocks to skip). Several profiles
can exist (e.g. per consultant). Every rule cites the profile entry it used, so each recognised element is
traceable to evidence.

## 6. Accuracy report (after recognition exists)
For each verified dimension and count in your sheet: expected, detected, difference, pass/fail, and the source
entities used. Acceptance: zero wrong high-confidence elements; everything else recognised or marked NEEDS REVIEW.
