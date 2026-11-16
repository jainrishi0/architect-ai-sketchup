# Architectural CAD/BIM Automation Platform

This project turns one validated building description into a coordinated,
true-scale drawing set. It exports DXF, SVG, DWG, PDF and IFC4, and checks
each format independently. The benchmark is a synthetic two-bedroom apartment,
**not a construction or code-compliance design**.

## Quick start

```powershell
.\run.ps1 -AutoCAD
```

One command does all of the following:

1. Runs the test suite.
2. Generates 20 DXF and 20 SVG sheets from `benchmark\two-bedroom-apartment\apartment.json`.
3. Checks every DXF with an independent parser.
4. Exports and validates IFC4.
5. Saves 20 DWGs through AutoCAD 2025 Core Console.
6. Reopens each DWG in AutoCAD, compares its entity and layer counts with the
   DXF, and plots a scaled A3 PDF. A blank plot fails.

It takes about 70 seconds. Each run gets its own folder under
`outputs\two-bedroom-apartment\`, with a `manifest.json`, a report for every
check, and the PDFs in `pdf\`.

- `.\run.ps1` without `-AutoCAD` runs only the AutoCAD-free steps (tests, DXF/SVG, IFC).
- `-Brief benchmark\brief-3bhk.json` generates the plan from a room programme
  (names, uses, target areas) instead of the benchmark spec.
- `-Edit "Living.width_mm=5400","Passage.depth_mm=1500@N"` applies
  dimension-driven edits through the constraint solver before drawing.
  Neighbours follow, exterior walls stay fixed, and impossible edits are
  rejected with the reason.
- Derived specs go to `work\specs\`. See
  `docs\capabilities\OPEN_SOURCE_CAPABILITIES.md`.
- `-AutoCADVersion 2026` targets AutoCAD 2026 once it is installed.
- IFC needs the optional environment. Install it once with
  `.\scripts\install_ifc.ps1` (IfcOpenShell 0.9.0, LGPL, free). Without it the
  run says *IFC skipped*. It never fakes the IFC step.

## What the sheets contain

The sheets are drawn 1:1 in millimetres and plotted at a declared scale on A3.
Each sheet has a title block.

| Sheet | Scale | Content |
|---|---|---|
| A-01 Floor plan | 1:50 | Hatched walls, door swings, 3-line windows, room names and areas, exterior dimension chains, section marks, north arrow |
| A-02 Furniture | 1:50 | Real-size beds, wardrobes, sofa, dining for 6, kitchen counter and appliances, sanitaryware |
| A-03 Dimensions | 1:50 | Dimension chains on all four sides, room clear sizes |
| A-04/05 Sections A-A, B-B | 1:50 | Cut walls, slabs and openings (sill, head, lintel), ceiling line, level markers, height dimensions |
| A-06–09 Elevations N/S/E/W | 1:50 | Windows with frames, sills and lintel bands, levels, dimensions |
| A-10 Isometric | 1:100 | South-west view with the roof removed: wall tops and facade openings |
| A-11–15 Power, lighting, RCP, HVAC, plumbing | 1:50 | Symbols placed from room use and openings, each with a legend |
| A-16 Details | 1:20 | Wall section at a window, and a door-jamb plan, both annotated |
| A-17 Schedules | 1:50 | Room schedule (area, perimeter, finish, ceiling height) and door/window schedule |
| A-18 Electrical | 1:50 | Distribution-board circuit schedule (points, load, breaker, cable, RCCB), demand and main breaker, single-line diagram |
| A-19 Plumbing | 1:50 | Fixture schedule (fixture units, trap and branch sizes), slopes, water demand, tank size, drainage riser |
| A-20 HVAC | 1:50 | Split-AC schedule (area, base and selected tons) and exhaust schedule |
| A-21 Finishes | 1:50 | Room finish schedule (floor, skirting or dado, walls, ceiling) and joinery schedule (J01…, sizes, running length) |
| A-22 onward: interior elevations | 1:50 | One sheet per kitchen and wet room: all four walls seen from inside, with openings, units and sanitaryware from the same fixture model as the plans, tile dado or backsplash, and height chains. |
| Fire safety plan | 1:50 | Smoke and heat detectors, extinguisher, fire blanket, exit sign, longest escape route; checks for travel distance, exit door, corridor and stair widths (NBC 2016 Part 4 summaries). |
| Area statement and BOQ | 1:50 | Carpet and built-up area; measured quantities for masonry, plaster, paint, tiles, skirting, ceilings, doors, windows, joinery, electrical and sanitary items. Also written as `boq.csv`. |
| False-ceiling details | 1:50 | GI framework plan and enlarged section; lumen-method lighting calculation (target lux, fittings, achieved lux). |
| Joinery shop drawings and cutting list | 1:20 / 1:50 | Kitchen base-run elevation with hinges and handles, carcass section, wardrobe internals; finished-size cutting list. |
| Bubble diagram | 1:100 | Room bubbles by zone, door links, entry arrow, adjacency matrix. |
| Plumbing isometric | 1:75 | Traps, graded branches, soil and vent stack, cold-water drops from the tank. |
| Site plan (when the brief has a plot) | 1:200 | Plot, setbacks, road; plot area, ground coverage, FAR/FSI. |
| Stair detail (multi-storey) | 1:50 | Stair plan, section, riser/tread calculation and NBC checks. |

A standard single-storey set has 33 sheets (including a flooring layout and a toilet detail). A multi-storey brief (`"levels": [...]`) produces one set per level (sheet names `l0-`, `l1-` …) plus the stair detail. Describe a project in plain English instead of writing a brief:

```powershell
.un.ps1 -AutoCAD -Describe "3BHK on a 40 by 60 feet plot, east facing, vastu, with a pooja room"
```

Every design-check finding carries a severity (critical, major, moderate, minor, informational). Search the dimension database with `python -m archcad.cli dims door`.

All views read one model (`src\archcad\building.py`). Rooms are clear
rectangles, walls are the footprint minus the rooms, and openings sit on a room
side. Plans, sections, elevations, isometric, schedules and IFC therefore
cannot disagree. The model rejects these layouts before anything is drawn:

- overlapping rooms;
- rooms without space for a partition;
- windows on interior partitions;
- openings that run past their wall;
- heads above the ceiling.

## Verification levels

| Output | How it is checked |
|---|---|
| DXF | An independent structural parser checks sections, layers, entities, finite coordinates and units. |
| DWG | AutoCAD saves it, and the header is checked. AutoCAD then reopens it, and its entity and layer counts must equal the DXF parse. |
| PDF | AutoCAD plots it at the sheet's scale, and the header is checked. A PNG preview must show ink, so a blank plot fails. |
| IFC4 | IfcOpenShell reopens and schema-validates it. Every opening must void a wall, every door and window must fill an opening, every element is tessellated, and the wall volume must match the model. |

## Safety

- Generated files go under `outputs\` only. Nothing writes to an existing drawing.
- AutoCAD steps work on staged copies.
- The YQArch installation and the AutoCAD profile are not modified.
- No paid tool is installed or activated.

## Requirements

- Windows, with Python 3.11 or later on PATH.
- PowerShell 7 (`pwsh`) for the AutoCAD steps.
- AutoCAD 2025 (Core Console) for DWG and PDF.
- `uv` to install the optional IFC environment.

## Known limits

See `docs\acceptance-report.md`.
