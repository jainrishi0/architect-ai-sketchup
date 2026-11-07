# Professional quality audit and roadmap (2026-11-07)

Baseline preserved: tag `quality-audit-baseline` (= 00e8909). Model backups: `Downloads\house_3d_backup_00e8909\`
and `tests/fixtures/real/_reports/backup_00e8909/` (private, git-ignored). No source or model was changed by this
audit. Nothing was installed.

Evidence base: the generated house operations of the private sample house (2 storeys, 22 rooms, 476 operations),
measured mesh by mesh; the engine and extension source; the test suites; the review renders.

## 1. Findings

### 1.1 What is genuinely modelled vs primitive (measured)
| System in the house | Groups | Meshes | Plain 8-vertex boxes | Verdict |
|---------------------|-------:|-------:|---------------------:|---------|
| Walls, lintels, sill walls, slabs, roof, stair | 66 | 66 | 91 % | **primitive**: each storey's walls are ONE extruded solid; no layers, no columns / beams / chajjas; the stair is stacked boxes |
| Finishes (floor, ceiling, wall lining, skirting, cove) | 88 | 311 | 97 % | **primitive**: 6 mm boxes laid on faces; flat skirting slab, no profile; cove = boxes |
| Doors and windows | 31 | 492 | 93 % | **simplified**: frame / shutter / sash are boxes; hardware present (187 parts) but flush only, no profiles, no architraves |
| Furniture (F0-F3 + desk, coffee table, bookcase, office chair, kitchen units) | 54 | 899 | 0-44 % | **genuinely modelled** (boards, rails, legs, cushions, eased edges, hardware) |
| Fixtures (WC, vanity, lamps, plants) | 20 | 129 | 0-26 % | modelled, stylised |
| Lighting (downlights, pendants) | 172 | 519 | 0 % | modelled fittings; no light objects |
| Styling / decor | 47 | 392 | 8 % | modelled, stylised |

A closed solid is not a professional model: the walls pass every solid check and are still one featureless block.

### 1.2 Functional vs static
**Everything is static.** No code rotates a door, slides a window sash, or extends a drawer. Drawers, shutters and
sashes ARE separate nested components with their own hardware (the necessary pre-condition), but there is no pivot /
track data, no open state, no motion, no clearance check. `docs/INTERACTIVE_COMPONENT_ENGINE.md` is a design only.

### 1.3 Architecture generators: built, but bypassed by the house pipeline
The single-room pipeline (milestones D1 / B, `architecture.py`, `detailing.py`, `building.py`) already has layered
walls (core + plaster + finish), plaster returns lining every reveal, RCC columns / beams / lintels / chajjas,
profiled skirting and cornice, cove and flat false ceilings with GI framing, electrical points, junction boxes.
`cad_house.py` uses NONE of these. It uses only the door / window trees, downlight / pendant, styling and the furniture
generators. Root cause: the house pipeline was written as a separate polygon builder, while the room pipeline only
understands rectangular rooms with walls on four sides.

### 1.4 Furniture generators: integrated
Plan furniture is rebuilt by the real generators (bed, sofa, armchair, dining table / chair, desk, office chair,
bookcase, coffee table, bedside, kitchen base / wall) and passes the F0-F3 inspection (224 checks, 0 failed) as
prototypes. Not yet verified in the house: clearance to walls / doors, that each piece stands on the finished floor
(it is placed on the floor finish, but not checked), duplicated definitions per house.

### 1.5 Incomplete openings and construction details (defects)
- Plaster / paint does not wrap into the house openings (reveal returns exist only in the room pipeline).
- No architraves, no door frame-to-wall relationship beyond the frame box, no window head / jamb / sill detail beyond
  the stone sill; windows have no subframe, gaskets, mullions / transoms.
- Wall lining stops at the opening line; skirting is a flat slab, not a profile; no cornice in the house.
- No columns, beams, plinth, chajjas, parapet or coping in the house; the roof is a flat slab.
- Stair: no stringers, nosings, railings or handrails; landing is a slab.
- Cove ceilings only in 4-vertex rooms (L-shaped hall / lounge skipped); no framing, no access panel, no LED channel
  profile; downlights not coordinated with framing.
- Exterior: no plaster / cladding layers, no sills projection detail, no plinth line.

### 1.6 Missing tests
- **No full-house integration test** (engine or SketchUp). The house is verified only by visual review.
- No functional-component tests (nothing moves yet).
- No clearance / circulation test in the house (only in Furnish layouts).
- No hierarchy / naming / tag test; 182 of 476 house groups carry no specific tag.
- No save-close-reopen-rebuild repeatability test for the house.
- BOQ for the house is not checked (quantity basis of linings, skirting, coves).

### 1.7 Why the renders look basic
1. Geometry: primitive walls, openings and trims (1.1) - no profiles, reveals, mouldings or joints to catch light.
2. Material: one material per box; tinted textures at uniform scale; walls without texture or variation.
3. Light: SketchUp's viewport has no bounce light or emitters; the references' warmth is rendered lighting.
4. Composition: generic cameras (65 deg corner-to-corner), no curated views, no styled scene set.
5. Density: rooms read empty at eye level (few accessories, no textiles on walls, no planting groups).

### 1.8 What professional quality requires (measurable)
- Walls as individual layered components (per wall, per storey) with reveal returns at every opening.
- Doors / windows built from profiles (frame, architrave, sash, glazing bead) at real section sizes, configurable families.
- Trims as swept profiles (skirting, cornice, architrave, cove), mitred at corners.
- Functional components with stored kinematics (pivot / track / extension) and tested motion.
- Organised hierarchy: system groups (Architecture, Structure, Openings, Finishes, Ceilings, Electrical, Lighting,
  Furniture, Styling), each with named components and one tag per system.
- A presentation pipeline: curated cameras per room type, SketchUp styles, section views with poche, and (approval
  needed) a real renderer for photoreal output, labelled as such.

## 2. Plugin and API research (nothing installed)
Principle: prefer the native SketchUp Ruby API and our own procedural generators (scriptable, testable, free);
consider an extension only where it does something we cannot do reliably.

| Extension | Developer | Purpose | Price / licence | SU 2026 | Automation from Ruby | Assessment |
|-----------|-----------|---------|-----------------|---------|----------------------|------------|
| Profile Builder 4 | Mind.Sight.Studios | swept parametric profiles, assemblies | paid (PB3 ~US$119 per a third-party 2026 guide; PB4 price to confirm) | yes (vendor page) | no released public API found | not needed: our sweeps can do trims; would add a paid dependency |
| Medeek Wall / Truss / Foundation | Medeek Design | framed walls, doors / windows, trusses | paid (forum: Wall US$190; undated) | not confirmed | own UI; no documented API | timber-frame oriented (US), poor fit for masonry / RCC |
| FlexTools | FlexTools | dynamic doors / windows, wall cutter | subscription (~EUR 99/yr, undated) | not confirmed | Dynamic Components; UI-driven | manual workflow; reported DC breakage after reopen |
| OpenCutList | L'air du Bois | cut lists, parts, BOQ for boards | free, GPLv3, Extension Warehouse | listed (7.1 July 2026; 2026 support to verify) | reads model attributes; no API needed | **worth considering** as an optional cut-list / nesting companion; our schedules stay primary |
| Skalp | Skalp | live section hatching / poche | paid (~US$79 per a third-party guide) | 2026 release status unclear | limited | not needed now: native section fill gives poche |
| 1001bit Tools | 1001bit | stairs, openings, architectural tools | licence unclear; old builds | old (SU 7-era threads) | no | not suitable |
| Dynamic Components (native) | Trimble | attribute-driven components, onClick animate | included | yes | DC onClick needs the Interact tool; Ruby cannot trigger it officially | use only as an OPTIONAL extra so users can click-open; motion itself via our Ruby |
| Live Components (native) | Trimble | configurable parametric objects (3D Warehouse) | included; possibly still Labs | yes (2020+) | no authoring API | not suitable for generated content |
| Renderers (earlier research: RENDERING_AND_MATERIAL_PIPELINE.md) | Blender (free), D5 / Twinmotion (free tiers), V-Ray / Enscape (paid) | photoreal | - | - | Blender scriptable; others manual | **Blender recommended** for photoreal (needs your approval, ~400 MB) |

Recommendation: no extension purchase. Build motion, profiles and the house integration natively. Optional later:
OpenCutList (free) for workshop cut lists; Blender for photoreal output (approval).

## 3. Roadmap (small, independently testable milestones; each ends with a visual review)
Order: correctness and structure first, then detail, then function, then presentation.

| # | Milestone | Scope | Acceptance (measurable) | Depends | Risk |
|---|-----------|-------|-------------------------|---------|------|
| **Q0** | House integration test | engine test on a synthetic 2-storey plan (no private data) + SketchUp `-House` checks | rooms, wall lengths, openings by kind, storey heights, finishes per room, furniture by category, no clash > 1 mm, every op closed, tags per system, save / reopen / rebuild gives identical op hash | - | low |
| **Q1** | Model organisation | system groups and tags (Architecture, Structure, Openings, Finishes, Ceilings, Electrical, Lighting, Furniture, Styling), naming `Storey / Room / Element`, one definition per identical part | 0 untagged groups; hierarchy test; Outliner review image | Q0 | low |
| **Q2** | Walls per element with layers | split each storey's wall union into wall segments (centreline graph); each wall = core + plaster + paint layers; reveal returns at every opening; lintels and sill walls as layered parts | per-wall components; layer thickness test; reveal test at 100 % of openings; no exposed core in renders | Q1 | medium: centreline extraction on angled / T walls |
| **Q3** | Structure | RCC columns at wall junctions per profile, beams over openings / spans, plinth, chajjas on exterior windows, parapet + coping, roof slab with fall | element counts per profile; no structural element intersects an opening; labelled "visual, not structural design" | Q2 | medium |
| **Q4** | Profiled trims | swept profiles: skirting, architraves, cornice, window sill / reveal trim, mitred at corners, terminated at openings | profile cross-section test; mitre test; close-up review | Q2 | low |
| **Q5** | Door and window families (static) | profile-built frames, panelled / glazed / flush leaves, double, sliding, pocket, bi-fold, pivot doors; casement, sliding, fixed, awning / hopper, tilt-turn, double-hung windows; mullions / transoms, glazing beads, gaskets, sub-frames | every family generates; section sizes in range; schedule per opening; close-ups | Q4 | medium (breadth) |
| **Q6** | Functional components | kinematics stored on each moving part (hinge axis, track, extension, limits); Ruby open / close / set angle with undo; clearance check against neighbours; drawers and cabinet shutters in all casework; optional DC attributes for click-to-open | the 9-point functional test suite (create, open / close, geometry moves correctly, hardware attached, no detach, no unexpected collision, dimensions kept, undo, save / reopen) for every family | Q5 | medium |
| **Q7** | Ceilings for any room | cove / perimeter for polygonal rooms (offset of the room outline), GI framing, LED channel profile, access panels, downlights coordinated with framing and junction boxes | cove on L-shaped rooms; framing clear of lights; RCP drawing | Q2 | medium (polygon offset) |
| **Q8** | Stairs and railings | stringers, treads with nosing, risers, landing, balustrade and handrail at code heights | rise / going rules; handrail continuous; close-up | Q2 | low |
| **Q9** | Furniture integration and density | clearance to walls / doors in the house, accessories per room type, wall art / shelves styling, functional casework | circulation report; review images per room | Q6 | low |
| **Q10** | Presentation package | curated cameras per room type, scene set, styles, section and dollhouse views, plans, RCP, lighting layout, door / window schedules, wall sections, exploded views | package generated automatically; checklist per image | Q1-Q9 | low |
| **Q11** | Photoreal (approval) | Blender Cycles adapter: export, materials, emitters, cameras, test renders | renders labelled photoreal only after visual gate | approval | medium |

Visual review stops: after Q2 (walls + reveals), Q5 (door / window close-ups), Q6 (motion demo), Q7 (ceilings), Q10.

Preserved throughout: room dimensions, plan geometry, furniture positions, F0-F3 approval (inspection re-run after each
milestone), privacy of CAD fixtures, existing tests (never weakened).
