# Live AutoCAD MCP validation

**Date:** 2026-11-07
**Scope:** One generated synthetic floor plan in AutoCAD 2025. This is a bridge and file-format smoke check, not production acceptance.

## What worked

- All three configured bridges connected to the same AutoCAD 2025 session: AutoCAD MCP Pro (live COM), CAD-MCP (live AutoCAD operations), and AutoCAD MCP (File IPC).
- AutoCAD MCP Pro opened the fresh `floor-plan.dxf` from run `Synthetic-Two-Bedroom-Apartment-20261107T115101.134533Z` and wrote an AutoCAD R2018 DWG (18,685 bytes, real AutoCAD COM `SaveAs`).
- CAD-MCP reopened that DWG and reported 55 model-space entities. AutoCAD MCP File IPC also opened it and reported 55 entities on 9 layers. Pro reported the same 55 entities, 9 layers, millimetre units, and AutoCAD 2025.
- The three bridges were used sequentially. They share one live AutoCAD session, so concurrent mutations would be unsafe.
- The source generator now scales narrow room labels to reduce collisions. The focused regression test and all 37 unit tests pass; a second tighter scale adjustment was made after reviewing the live drawing.

## What failed or remains unverified

- Pro's PDF export first wrote 2,201-byte PDFs that rendered as blank pages. After a zoom-to-extents command, a second plot call did not return within 60 seconds. AutoCAD displayed a `Plot Job Progress` window and the drawing showed read-only status. The export is therefore marked **failed/unusable**, and no PDF is accepted or advertised as successful.
- The DWG was reopened and entity-count checked through both alternate bridges, but a full drawing audit, per-sheet GUI reopen, plot-quality review, and semantic geometry review were not completed.
- Only one of the 17 sheets was exported to DWG and checked live. The remaining 16 sheets have DXF structural parsing only.
- The current sheets are synthetic schematic coordination drawings. Wall/opening detail, coordinated construction geometry, properly composed layouts, and professional construction-level annotation are not complete. No IFC was produced.
- AutoCAD loads the existing YQArch startup files when it opens drawings. This work did not run YQArch commands or modify its installation or profile. Existing production drawings were not edited.

## Current sample artifacts

The live-tested run is at `outputs/two-bedroom-apartment/Synthetic-Two-Bedroom-Apartment-20261107T115101.134533Z`; its test DWG is in `autocad-mcp-exports`. Treat its PDF files as failed diagnostics, not deliverables. After tightening the label sizing a second time, the latest generated run is `outputs/two-bedroom-apartment/Synthetic-Two-Bedroom-Apartment-20261107T115936.445915Z`; its `validation-report.json` records 17/17 independent DXF parses. AutoCAD could not reopen this newer run while the plot dialog was stalled, so its labels have not had a second GUI visual check.

## Next safe step

Restart AutoCAD after closing the stalled plot progress window, then resume with a non-destructive plot preflight on a copied synthetic DXF. Do not retry the timed-out export operation in-place: AutoCAD MCP Pro recorded it as `unknown_commit`, so check the output and AutoCAD state first. Keep production drawings and YQArch unchanged.
