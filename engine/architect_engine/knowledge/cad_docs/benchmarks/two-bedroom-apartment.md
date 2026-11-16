# Synthetic two-bedroom apartment benchmark

The source spec lives at `benchmark/two-bedroom-apartment/apartment.json`.

This is a non-code-compliant synthetic benchmark intended to exercise coordinated documentation: floor and furniture plans, dimensions, two sections, four elevations, an isometric, electrical and lighting plans, reflected ceiling plan, HVAC, plumbing, construction details, room schedule, sheet layout, and an IFC4 exchange model.

The known building footprint is 9000 x 12000 mm, with one 3000 mm storey and 2700 mm ceiling datum. Inputs label assumptions explicitly. The benchmark must never be represented as permit-ready or suitable for construction.

## Missing design inputs

The brief currently has room rectangles but no hosted door/window openings, wall-segment graph, actual interior/exterior wall assemblies, structure, façade orientation, site/climate, code profile, accessibility scope, finish schedule, or engineered glazing/door systems. Therefore 100 mm partitions and 200 mm exterior walls are placeholders rather than buildable wall types. No glass thickness or window/door sizes may be inferred from these values. Sections/elevations must not be promoted beyond schematic until they include modeled openings, slabs, roof/ceiling, structural datums, and assembly layers. See [architectural design reference](../architectural-design-reference.md) for the learning base and input checklist.

## Acceptance checks

- Every room has positive extents and lies inside the footprint.
- Doors and windows reference real walls and fit within wall lengths.
- Section/elevation cut planes resolve against the same model used for plan geometry.
- MEP and RCP items use separate, named layers and are checked for coordination conflicts.
- DXF is reopened and audited by a second reader; DWG is reopened by AutoCAD; IFC is reopened by IfcOpenShell/Bonsai.
- Each output set carries a manifest, units, software versions, and validation results.
