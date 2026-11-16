# Capabilities built from open sources

These replace the Synaps reverse-engineering plan, which its Terms of Service
forbid (see `docs/reverse-engineering/SYNAPS_ACCESS_AND_TERMS.md`). Every
capability here is an independent implementation of published methods. No
Synaps code, data, output or observation was used, and no third-party source
code was copied.

## 1. Geometric constraint solver (`src/archcad/constraints.py`)

**What it does:** solves 2D sketch constraints. It also reports the degrees of
freedom, counts redundant constraints, and lists conflicts.

**Constraints:** fix, equal/offset, coincident, horizontal, vertical,
distance, perpendicular, parallel, angle, point-on-line.

**Method:**
- Each constraint is a residual function.
- Solving uses minimum-norm Gauss–Newton steps,
  `dx = Jᵀ (J Jᵀ + εI)⁻¹ (−g)`, with a numerical Jacobian, Gaussian
  elimination with partial pivoting, and backtracking on nonlinear steps.
- The minimum-norm step changes existing geometry as little as possible. That
  is the behaviour a drafter expects when one dimension is edited.

**Diagnostics:**
- Degrees of freedom = variables − rank(J).
- Redundant constraints = constraints − rank.
- Conflicts are the residuals left above tolerance. On a conflict the geometry
  is left unchanged.

**Provenance:** textbook numerical methods (Gauss–Newton and minimum-norm
least squares, as covered in Nocedal & Wright, *Numerical Optimization*). The
residual-per-constraint formulation is the standard approach in published
geometric constraint solving literature. FreeCAD PlaneGCS (LGPL) and
SolveSpace (GPL) were not read or copied; they are named only as examples of
the same family of solvers.

**Tests:** 7 in `tests/test_constraints.py`:
- a rectangle from dimensions and orthogonality;
- a triangle, checked against the law of cosines;
- perpendicular, parallel, angle and point-on-line;
- the minimum-change property;
- redundancy counting;
- conflict reporting with geometry left unchanged;
- invalid input.

## 2. Parametric plan editing (`src/archcad/parametric.py`)

**What it does:** dimension-driven edits of a plan, such as
`archcad edit --spec plan.json --set "Living.width_mm=5400" --out new.json`,
or `.\run.ps1 -Edit "Living.width_mm=5400"`.

**How:**
1. The plan's topology becomes constraints. Faces on exterior walls are
   fixed, rooms either side of a partition keep the partition gap, and aligned
   edges stay aligned.
2. The edit adds one constraint, plus an anchor: the west or south side stays
   unless `@E` or `@N` is given, as when dragging one dimension handle in CAD.
3. The minimum-norm solve moves only what the topology forces.
4. Doors and windows keep their offsets, or slide back inside a shortened wall.
5. The result is re-validated as a whole building.

**Rejections, each with a reason:**
- a room below 900 mm;
- an edit that would shrink a neighbour to a negative or sub-minimum size;
- a window that no longer fits;
- an opening pushed across a partition;
- an unknown room;
- malformed syntax.

**Tests:** 5 in `tests/test_parametric.py`.

## 3. Brief-to-plan generator (`src/archcad/layout.py`)

**What it does:** a room programme (names, uses, target areas) becomes a
valid plan spec. That spec drives the whole existing pipeline: 17 sheets, IFC,
DWG and PDF. Run it with
`archcad layout --brief brief.json --out plan.json` or
`.\run.ps1 -Brief benchmark\brief-3bhk.json`.

**Method:**
1. **Footprint:** taken from the brief, or sized from the programme: net area
   × 1.12, rounded up to a 300 mm module.
2. **Zoning:**
   - A day zone (living, dining, kitchen), a corridor, and a night zone
     (bedrooms, baths).
   - A programme with less than 20% of its area in one zone becomes a single
     zone.
   - Each zone is at least 2.7 m deep.
3. **Tiling:** each zone is split with the squarified treemap algorithm (Bruls,
   Huizing & van Wijk, *Squarified Treemaps*, 2000), which keeps rooms close to
   square. Tile edges snap to a 100 mm grid. Partitions are centred on tile
   edges, so neighbours are exactly one partition apart by construction.
4. **Doors:**
   - Phase 1: rooms open onto the corridor or a preferred host (kitchen via
     dining, WC via a bedroom).
   - Phase 2: rooms fall back to any connected neighbour.
5. **Windows:** on the longest exterior side, sized so glazing is at least 10%
   of the floor area, a common daylight rule of thumb. Wet rooms get high-level
   600 × 600 windows.
6. **Generate and evaluate:**
   - Candidates: 4 room orderings × transposed/not × mirrored/not, and 3
     footprint proportions when none is given (48 deterministic candidates).
   - Each candidate is scored on habitable rooms without windows, private
     rooms reached through other private rooms, elongated rooms, and area
     deviation. The best one is kept.
   - The same brief always gives the same plan.

**Checks on every output:**
- full `building.py` validation;
- reachability from the entrance (door graph);
- daylight for habitable rooms;
- aspect ratio;
- area against target.

**Tests:** 7 in `tests/test_layout.py`, including 60 seeded random programmes.
At least 50 must yield valid, fully reachable plans; the rest fail with a
clear reason. All of them run, and none may produce an invalid building.

**Measured result** (`benchmark/brief-3bhk.json`, 8 rooms):
- **Plan:** a 10.5 × 12.0 m footprint with no warnings, in 0.03 s.
- **Rooms:** all three bedrooms open onto the corridor; Bath 2 is an attached
  bath.
- **AutoCAD run:** 75 s for the full chain, with DWG reopen and PDF plots at
  1:75, chosen automatically.

## 4. Automatic sheet scale (`src/archcad/drawing.py`)

A sheet whose content does not fit A3 at its preferred scale is rebuilt at the
next standard scale: 1:50, 1:75, 1:100, and so on. Text sizes follow the scale.
AutoCAD's own plot step then independently chooses the same scale.

Section cuts adapt to the building. They sit at a third of the width and
0.717 of the depth, moved off any wall, which gives exactly x = 3000 and
y = 8600 on the original benchmark.

## Gap matrix against Synaps' advertised capabilities

The Synaps column comes from its public marketing page only. Nothing there is
verified.

| Capability | Synaps (advertised) | This project now | Gap | Next step | Priority |
|---|---|---|---|---|---|
| Plan from a text prompt | "type a prompt" | Plan from a structured room programme (JSON) | Free-text understanding | Add an optional local LLM step (Ollama is installed) that turns prose into the brief JSON. The deterministic generator stays the source of truth. | High |
| Plan from a sketch or uploaded plan | "upload a floor plan or sketch" | None | Raster or PDF tracing | Vectorise walls from images with OpenCV (Hough lines, morphology) into the spec format | Medium |
| Connected views | Plans, sections, elevations, 3D synced | Yes: one model drives 17 sheets and IFC | None for one storey | Add multiple storeys | High |
| Parametric editing | "configurable elements" | Constraint solver plus dimension edits with validation | No interactive UI | Expose edits through the AutoCAD MCPs (edit, regenerate, reload the DWG) | Medium |
| Hatches, materials, blocks | Native | Hatch by lines; furniture as plain geometry | No DXF BLOCK/INSERT, no HATCH entities | Emit furniture and fixtures as DXF blocks, so they are editable as units in AutoCAD | Medium |
| Snapping windows into walls | Yes | Openings resolved to wall rectangles and validated | — | — | Done |
| IFC / DWG / DXF / PDF export | Yes | Yes, each independently verified | — | — | Done |
| Floor-plan generation model ("Vecy-2") | Proprietary machine-learning model | Deterministic zoning, treemap and evaluation | No learned layouts | Optionally train on open datasets (RPLAN, MSD), honouring their licence terms | Low |
| Site plans | Yes | None | Site context | Add site boundary, setbacks and north to the spec | Low |
| Multi-user editing in the browser | Yes | Not in scope (local, file-based) | — | — | — |

## Limits

- One storey, rectangular rooms, orthogonal walls only.
- Generated plans follow planning rules of thumb (zoning, daylight, access).
  They are not code-compliance checks.
- The constraint solver is dense and pure Python. That is fine for plans of
  hundreds of variables, but not for very large sketches.
