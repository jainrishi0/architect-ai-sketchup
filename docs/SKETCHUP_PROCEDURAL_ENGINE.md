# Architect AI Procedural Design Engine (SketchUp native)

`extension/architect_ai/procedural/`, namespace `ArchitectAI::Procedural`, version 0.1.0.
- **Loading:** ARCHITECT AI's `main.rb` loads it; it has its own menu, *Extensions > Architect AI Procedural Design Engine* (run the geometry checks, build the showcase).
- **Origin:** the matrix in `docs/BLENDER_TO_SKETCHUP_REVERSE_ENGINEERING.md`.

## Design

1. **Geometry is data first.** Generators and modifiers return a `Procedural::Mesh` (points in mm, polygon index lists), like a bmesh. Modifiers are pure functions, so a result re-runs from the same parameters (non-destructive stacking). The mesh is written to SketchUp once through `Geom::PolygonMesh` with auto-soften and smooth edges: fast, one entity group, organic forms shaded smooth.
2. **Model edits are transactions.** `Procedural.operation(name) { |ents| ... }` wraps a call in one undoable operation and aborts it, leaving the model exactly as it was, if anything raises. Every call is timed into `Procedural::LOG`, and errors are logged with class, message and frames.
3. **Results are measured, never assumed.** `Procedural::Validate.report(group)` reports size (mm), faces, edges, whether the group is a solid, and its volume (m3). `Validate.solid!` refuses a boolean on an open mesh.
4. **Real dimensions.** Every argument is in millimetres. Exact-size primitives (`rounded_box`) keep the outer size, unlike scale-to-fit approximations.

## API (all sizes in mm)

| Module | Function | What it makes |
|---|---|---|
| `Mesh` | `Mesh.grid(nu, nv, closed_u:, closed_v:) { \|u, v\| [x, y, z] }` | any parametric surface |
|  | `#to_group(entities, material:, name:, smooth:)`, `#weld!`, `#translate`, `#transform!`, `#bounds` | write, merge by distance, move, map points, extents |
| `Shapes` | `extrude(profile2d, h)` | prism |
|  | `revolve(profile_rz, segments:, angle:)` | lathe solids (vases, columns, balusters) |
|  | `sweep(profile2d, path3d, up:, cap:, miter:)` | mouldings, handrails, piping; parallel-transport frames, true mitres |
|  | `skin(sections, cap:, closed_path:)` | loft between equal-count sections |
|  | `superellipsoid(a, b, c, e1:, e2:)` | cushions, mattresses, pebbles, soft upholstery |
|  | `rounded_box(w, d, h, r_plan:, r_top:)` | joinery and upholstery blocks with exact size |
|  | `rounded_rect(w, d, r)`, `circle(r)`, `torus(R, r)` | profiles, rings |
| `Modify` | `subdivide(mesh, levels)` | Catmull-Clark (boundary crease rule) |
|  | `bend(mesh, deg, length)`, `twist(mesh, deg, h)`, `taper(mesh, top, h)` | simple deforms |
|  | `displace(mesh, amount, scale, seed:)`, `noise3` | stone, plaster relief, organic surfaces |
|  | `array_linear / array_grid / array_radial / array_along` | instances of one definition |
|  | `boolean(:union / :subtract / :intersect, a, b)` | solid CSG, checked |
| `Patterns` | `moulding(entities, path, 'cornice_classic' \| 'cornice_cove' \| 'skirting_ogee' \| 'dado_rail' \| profile)` | cornices, skirtings, dado rails |
|  | `fluted_panel(w, h, pitch:, depth:, t:)` | reeded joinery panels |
|  | `channel_tufted(w, h, n, depth:)` | upholstered channel headboards and benches |
|  | `herringbone(x0, y0, x1, y1, len:, wid:, t:)` | parquet planks (whole planks; edge trimming is open) |
|  | `slat_screen(w, h, sw:, sd:, gap:)` | slatted partitions (instanced) |
|  | `coffered_ceiling(w, d, z, nx, ny, bw:, bd:)` | coffered ceilings |

## Casework (`procedural/casework.rb`)

`Casework.cabinet(entities, x0, y0, w, h, d, bays: [...], plinth:, t:, back_t:, gap:, materials:, name:)` builds a cabinet the way a joinery shop does:
- an 18 mm board carcass: sides full height, top and bottom between them;
- a 6 mm back let into an 8 mm groove;
- a recessed plinth and full-depth partitions;
- per bay: shelves, a hanging rail, and drawer boxes (15 mm sides, 6 mm bottom) on full-extension runners behind 18 mm fronts;
- shutters (`:flat`, `:fluted` reeded, `:glass` aluminium-framed fluted glass) on 35 mm cup hinges, with bar handles. Shutters fully overlay the sides and half-overlay shared partitions.

Every part is a group carrying `ai_part` attributes (part, board, thickness, length, width, edge banding, grain):
- `Casework.cut_list(cabinet)` reads them back;
- `Casework.explode(entities, cabinet, factor:)` makes an exploded copy;
- every door and drawer is a Dynamic Component that opens on click (custom `swing` / `slide` attributes drive the `_rotz` / `_y` formulas).

## Tests

`Procedural::Tests.run(model, showcase:, out_dir:)` builds every generator and modifier in a fresh model. It compares the result with the exact answer (volume, size, counts, solidity) and writes `procedural_test_result.json`; with `showcase` it also writes a picture and a `.skp`. The checks run in real SketchUp 2026; there is no standalone Ruby on this machine.

Latest run (2026-11-12): **24/24 checks, 2.6 s.** The numbers are in `docs/TEST_REPORT.md`. The showcase is `A:\SKETCHUP\ProceduralEngine\procedural_showcase.png`, outside the repository.

How to run, while no other test SketchUp is open:
- **SketchUp menu:** *Extensions > Architect AI Procedural Design Engine > Run engine tests*.
- **Unattended:** the hook used for these runs lives at `%APPDATA%\SketchUp\SketchUp 2026\SketchUp\Plugins\zz_procedural_hook.rb`. It does nothing unless `ARCHITECT_AI_PROCEDURAL_TEST` points at this folder, and quits when `ARCHITECT_AI_PROCEDURAL_QUIT` is set.

## Next (engine roadmap)

1. **UVs** for procedural meshes (box, cylindrical and spherical projection written into the PolygonMesh), so textures sit correctly on generated forms.
2. **Solidify** (shell offset); trimming herringbone edge planks to the room (boolean trim); swept profiles with holes.
3. **Parametric furniture assemblies** built on these primitives:
   - real carcasses (18 mm boards, 6 mm backs, edge banding);
   - hinges, runners and handles as components;
   - the existing Dynamic Component pattern for opening shutters and drawers, proved on the bedroom benchmark (`swing / slide / lift` attributes driving `_rotz / _x / _rotx` formulas).
4. **Drawing engine** (master command section 4) on native SketchUp:
   - section planes with fills and lineweights through styles;
   - dimension chains;
   - elevation and section markers;
   - title blocks through the LayOut API (`Layout::Document`), with no screenshots presented as drawings.
