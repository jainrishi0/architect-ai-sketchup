# Acceptance report

**Date:** 2026-11-07
**Branch:** `claude/autocad-pipeline`, based on `codex/dwg-export-mvp` at `808865e`
**Command:** `.\run.ps1 -AutoCAD` (Windows PowerShell 5 launcher; AutoCAD steps run in PowerShell 7)
**Scope:** a synthetic two-bedroom apartment benchmark. This is not production
or construction acceptance.

## Result

The latest full run passed every stage in 66 seconds:

| Stage | Result |
|---|---|
| Automated tests | 52 run, all passing. The IfcOpenShell test is skipped under system Python and passes in `.venv-ifc`. |
| DXF generation | 17 sheets, plus 17 SVGs |
| Independent DXF parse | 17 of 17 passed |
| IFC4 export and validation | Passed: 19 walls, 2 slabs, 8 spaces, 19 openings, 6 doors, 10 windows. No schema errors, 37 elements tessellated, wall volume 28.391 m³ in the file against 28.390 m³ in the model. |
| DWG export (AutoCAD 2025 Core Console) | 17 of 17 saved (AC1032 / AutoCAD 2018 format) |
| DWG reopen in AutoCAD | 17 of 17 reopened; every entity count and layer count equals the independent DXF parse |
| PDF plot | 17 of 17 scaled A3 PDFs, none blank. AutoCAD chose exactly each sheet's declared scale (1:50, 1:20, 1:100). |

## What changed in this increment

1. **The Core Console "profile" failure was environmental.** It happened only
   inside Codex's sandbox, which blocks AutoCAD's registry access. Run from a
   normal session, all 17 sheets convert. No AutoCAD or YQArch setting was
   changed.
2. **AutoCAD reopen and PDF plotting.** `scripts\verify_plot_autocad.ps1`
   works on staged copies:
   - It compares the entity and layer counts AutoCAD reports with the DXF parse.
   - It plots A3 PDFs at the largest standard scale that fits.
   - It plots a PNG preview whose ink coverage is measured with the standard
     library (`archcad check-png`), so a blank plot fails.
   - Bug found and fixed: AutoCAD's plotter fails silently when the output path
     is longer than 260 characters, so staged paths are kept short.
3. **True-scale drawings.**
   - Problem: the old generator shrank each plan to about half size in model
     space, so neither the DWGs nor the "1:50" plots were at true scale.
   - Fix: everything is now drawn 1:1 in millimetres, inside an A3 frame sized
     for the sheet's scale.
4. **A valid benchmark and one model.**
   - Problem: the v1 spec overlapped Bedroom 02 with the bath and WC by 1.7 m,
     put no partition between the bedrooms, left an unassigned gap, and had no
     walls or openings.
   - Fix: v2 has 8 rooms that tile the interior with 100 mm partitions, plus
     19 doors, openings and windows.
   - `building.py` validates the layout, and every sheet and the IFC derive
     from it.
5. **Professional sheet content.** Each sheet now carries the hatched walls,
   door swings, windows, dimension chains, sections, elevations, isometric,
   MEP layers, 1:20 details, schedules and title block described in the
   README.
6. **IFC4.**
   - It is built through the IfcOpenShell API: walls, slabs, spaces, openings
     voiding walls, and doors and windows filling them.
   - It is then validated by reopening the file, checking the schema,
     checking relationships, tessellating every element and checking volume.

## Not claimed

- **Construction or code compliance.** There is no structural, fire,
  accessibility, waterproofing or MEP sizing design. The MEP symbols are
  placed by rule.
- **Visual drafting review.** It was done by eye on AutoCAD's own plots for the
  plan, sections, elevations, isometric, detail, plumbing and schedules. No
  automated check covers drafting quality or label clashes.
- **Bonsai / Blender.** The IFC is not yet opened in Bonsai. Opening it there
  is the next independent check.
- **YQArch and live MCP editing.** These are not part of this pipeline. YQArch
  loads automatically when Core Console starts; it prints a harmless LISP
  error (`bad argument type: VLA-OBJECT nil`) and is otherwise untouched.
- **Multiple storeys and non-rectangular rooms.** The model handles one storey
  of rectangular rooms only.

## Next steps

1. Open `model.ifc` in Bonsai (Blender) for an independent BIM viewer check.
2. Add a second benchmark (different layout) to show the generator is not tuned to one plan.
3. Add AutoCAD 2026 once installed: `.\run.ps1 -AutoCAD -AutoCADVersion 2026`.
