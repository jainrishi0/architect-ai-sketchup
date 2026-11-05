# Quality acceptance criteria (gates for every milestone)

A feature is "done" only when **all applicable gates pass** and you have reviewed it visually. Geometry validity alone
never makes a feature professional-ready.

## 1. Technical gate (automated)
- Every solid part is a closed, outward-oriented mesh (engine `geom.check`) and a SketchUp solid (`manifold?`).
- No interpenetration between parts of different components: exact point-in-mesh test, run on the whole room. The
  checker must catch a deliberately introduced clash, so it is proven live.
- Dimensions:
  - specified sizes hold within 0.5 mm;
  - approved baselines unchanged (size / position regression tests);
  - unit conversion is correct in mm, cm, m and ft + in.
- Component hierarchy:
  - reusable definitions for repeated parts;
  - moving assemblies are single instances;
  - tags assigned.
- Openings align through every wall layer.
- One-step undo for every build or operation. Failed builds roll back.
- BOQ: every line traces to a basis: modelled, calculated, estimate or schedule only.
- Engine unit tests and the SketchUp self-test pass at 100 %. Counts are reported, never trimmed.

## 2. Architectural gate
- Wall build-ups:
  - correct order and thickness;
  - nominal faces where specified;
  - reveals finished (plaster return, sill tile where specified).
- Lintels over every opening not spanned by a beam. Chajjas where specified.
- Door and window frames inside the structural opening with clearances. Leaves inside frames.
- Ceilings:
  - levels as specified;
  - fittings in cut-outs;
  - framing clear of fittings (when modelled).
- Circulation: door swings and drawer / shutter envelopes kept clear. No furniture in keep-clear zones.

## 3. Furniture gate
- Proportions within the standards preset, or user values, with provenance.
- Construction logic: carcass, frame and joinery present; cutting list matches the geometry; boards fit sheets.
- Hardware: every item modelled or listed as schedule-only, with counts matching.
- Material differentiation per component.
- Operable parts open without collision (interactive gate).

## 4. Visual gate (human review against reference images)
- Materials: textures at correct physical scale and grain direction; no flat-colour placeholders in presentation
  scenes.
- Edges: no razor-sharp joinery edges where real furniture has radii or chamfers.
- Lighting:
  - presentation renders only from a tested renderer;
  - viewport previews labelled as such;
  - no illumination claims without a render.
- Composition:
  - eye-level, two-point perspective presentation scenes;
  - curated views per room type;
  - no cut-away walls in presentation views (cut-aways only in technical views, labelled).
- Detailing: no visible faceting on curved trim at presentation distance. Hardware recognisable.
- Each furniture category and each door / window type is reviewed by you before it is labelled professional.

## 5. Interactive gate (per moving assembly type, in SketchUp)
1. Initial state is closed and equals the generated geometry.
2. Open fully: the correct axis and angle or travel; nothing passes through anything.
3. Partial open (e.g. 35 %).
4. Close: the transformation equals `base` within 1e-6.
5. 50 open / close cycles with no drift.
6. Collision: a move toward an obstacle stops at the last free state and reports the obstacle.
7. Undo restores the previous state in one step.
8. Save, reopen: the state is kept and the transformation is consistent.
9. Reset closes everything.
10. Regenerate the parent component: the motion data is kept.

## 6. Reporting
- Every milestone report states the actual counts, failures and limits.
- A failing test is fixed or reported. It is never deleted or weakened.
- Every image in a report says where it came from: viewport preview, review capture, or `<renderer>` render.
