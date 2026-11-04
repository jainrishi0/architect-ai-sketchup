# Project measurement system

| Choice | Lengths shown / typed | Areas | Volumes |
|--------|----------------------|-------|---------|
| Millimetres (mm) | mm, decimal | m² | m³ |
| Centimetres (cm) | cm, 1 decimal | m² | m³ |
| Feet & Inches (ft + in) | 13' 1 1/2" (architectural, 1/16") | ft² | ft³ |
| Metres (m) | m, 3 decimals | m² | m³ |

Areas and volumes use m² / m³ (metric) and ft² / ft³ (imperial), always labelled: mm³ or cm³ quantities are
unreadable in a BOQ.

How it works
- A project is a SketchUp model. The unit is stored where SketchUp keeps it (Model Info → Units, inside the
  `.skp`) plus an ARCHITECT AI marker `architect_ai/project_unit` meaning "chosen by the user".
- New, never-saved model without the marker → panel asks once (mandatory). Until then Architecture, Interiors,
  Furniture, CAD Import, Technical Drawings and BOQ refuse to run.
- Existing (saved) models without the marker keep their current units; nothing is written to them.
- SketchUp stores true lengths, so changing units later (Project Settings) never alters geometry; only how
  measurements are shown and entered.
- Inputs accept suffixes: `3000 mm`, `300 cm`, `3 m`, `10 ft`, `120 in`, `10' 6"`. A bare number uses the
  project unit. The engine still works internally in millimetres.
- CAD import: DXF units are read from `$INSUNITS`; if missing (or DWG) the user is asked. If they differ from the
  project unit, the user confirms an import at true size. SketchUp's importer ignores the requested unit and
  assumes inches when a file has none, so after every DXF import the size is compared with the drawing's
  extents and, if off by one uniform factor, rescaled about the drawing origin in the same undo step; a
  non-uniform mismatch is refused. DWG sizes cannot be verified (stated in the message).
- Changing units clears a calculated BOQ, so old-unit quantities are never shown or exported.

Edge cases and limits
- `3,000 mm` is refused when the decimal separator is `.` (thousands separator or decimal comma is ambiguous).
- Values above 100 m are refused with the limit shown in the project unit.
- A new model saved with File > Save before a unit is chosen counts as an existing project and keeps the
  template's units (it is no longer "new").
- Feet & inches show to 1/16"; SketchUp prefixes `~` when a length is rounded for display. Stored sizes are exact.

Tests (SketchUp 2026, two fresh launches, 32 checks each): unit dialog on a new project, geometry refused until
chosen, existing project untouched, all four systems (suffix parsing, bare numbers, invalid input, formatting,
mixed-unit room build, furniture labels, BOQ unit and conversion, panel badge and fields, oversize and comma
refusal, first room unchanged across unit changes), DXF without units and an inches DXF into a mm project at
true size, plus all Phase 1–2 checks.
