# ARCHITECT AI: AI6 to AI14, the owner's master development command (2026-11-11)

This is the long-term instruction. Here it is condensed into what each stage must deliver and how every milestone is accepted; the owner's full wording is in the session record. Progress against it is in [PRO_PROGRESS.md](PRO_PROGRESS.md), and gaps are in [CONTINUOUS_IMPROVEMENT_REGISTER.md](CONTINUOUS_IMPROVEMENT_REGISTER.md).

**The objective.** One intelligent system that understands the whole project: from the client brief through plans, architecture, interiors, furniture and joinery, materials and lighting, drawings, schedules and BOQ, validation, rendering and delivery. It is built on AI interpretation, deterministic geometry, professional design rules and actual visual verification. It must not become a collection of disconnected tools.

## Rules for every stage

- **Autonomy.** AI6 to AI14 are approved for autonomous work once AI4 and AI5 are accepted. Ask only for genuine user decisions, safety-critical ambiguity, purchases, installations, model downloads, new large dependencies, or anything else needing approval.
- **Local first.** Use Ollama and the existing models. Never assume a text model reads images. No cloud APIs, paid services, downloads or new dependencies without approval. A model proposal must state its architecture, VRAM and RAM, quantisation, context, vision support, speed, licence, and Windows and Ollama support.
- **Preserve existing work.**
  - Same private repository.
  - Back up before risky changes.
  - No private CAD drawings or personal images in Git.
  - Keep units, approved designs, undo, rollback and history.
- **No fake completion.** A button or a returned success is not a feature. It must work from the instruction to an editable SketchUp result, with tests and visual inspection.
- **The code path is traced and tested:** UI, Ruby, bridge, engine, AI, data, geometry, SketchUp, validation, output. Test:
  - normal, boundary and invalid inputs;
  - failures: Ollama down, engine disconnected, cancelled, save or export errors;
  - recovery: retry, undo, rollback, restart, reopen.
- **Real SketchUp checks** for each milestone: loading, geometry, materials, tags, components, scenes, undo, save, reopen.
- **Visual review** for each architecture, furniture or interior milestone: front, side, top and perspective, dimensions, proportions, intersections, floating parts, materials, hierarchy.
- **Honest reporting.** State what was run, passed, failed, skipped and left untested. Never inflate counts or scores.
- **Order:** AI6 through AI14, interconnected, in small testable milestones; a critical defect is fixed first.
- **Reporting at the start of each stage:** existing state, baseline, gaps, dependencies, risks, plan, acceptance criteria.
- **Reporting at the end of each milestone:**
  - what was built, the files touched, how it works;
  - tests run, visual review, performance;
  - defects fixed and remaining, limits;
  - the commit, the backup, what comes next.

## Stages

**AI6: Complete house design intelligence**

- **Project context as structured data:**
  - project: brief, plot, orientation, areas, floors, units, budget, constraints;
  - architecture: rooms, walls, openings, structure, stairs, balconies, circulation, vertical relations;
  - interior: functions, styles, furniture, materials, ceilings, lighting, joinery;
  - decisions: approved and rejected alternatives, instructions, references, assumptions, open questions, revisions.
- **A relationship engine:** connected rooms, shared walls, slabs and service walls, balconies, furniture ownership, shared finishes. A change shows what it affects and regenerates only that.
- **Design languages:** contemporary, modern Indian, minimalist, luxury, neoclassical, traditional Indian, Japandi, Scandinavian, biophilic, Mediterranean, industrial, art deco, transitional, and mixes. Different rooms may differ while the whole stays coherent.
- **Recommendations from the actual project:** missing requirements, conflicts, unused space, storage, materials, impractical furniture, lighting, inconsistent language.
- **Budget levels:** economy, standard, premium, luxury, with room-wise budgets. Rates are configurable and regional, with their source and date; nothing is invented.
- **Project-level and room-level design memory.**
- **Acceptance:** multi-room coordination, multiple styles, shared materials and walls, project-wide and room edits, budget changes, conflicts, memory, save and reopen, partial regeneration.

**AI7: Professional architectural modelling**

- Site and ground: boundaries, levels, plinth, foundations, retaining walls, paving, ramps, steps.
- Structure: columns, beams, lintels, slabs, plinth beams, stair structure, parapets. Visual only, not structural certification.
- Layered wall systems: brick, AAC, concrete, gypsum, glass, timber, cavity, insulated, cladding.
- Full door and window families with hardware and real movement.
- Façade: stone, brick, cladding, screens, louvres, fins, pergolas, canopies, chajjas, railings, gates.
- Staircases: straight, L, U, dogleg, spiral, curved, floating, plus ramps, validated against configurable standards.
- Roofs: flat, sloped, gable, hip, curved, terraces, drainage. Ceilings: gypsum, POP, grid, metal, wood, baffle, cove, tray, layered, curved, irregular.
- Every object: accurate dimensions, names, tags, hierarchy, materials, editable parameters, provenance, and a low, medium or high level of detail.

**AI8: Interior and furniture engineering**

- **A full catalogue:** living, bedroom, dining, kitchen, bathroom, office.
- **Manufacturing-level parts:** panels, shelves, backs, shutters, drawers, rods, hinges, runners, plinths, edge banding; bed rails, slats and lift-up storage; sofa frames, seats and piping.
- **Configurable board materials and thicknesses:** plywood (BWP, BWR), MDF, HDF, particle board, solid wood, veneer, laminate, acrylic, glass, metal, stone, upholstery.
- **Working mechanisms** with checks on arcs, collisions and clearances.
- **Custom furniture from a text brief:** specification, questions, alternatives, preview, components, views, schedules, cutting list, BOQ.
- A procedural library and saved approved designs; licence-checked sources only.

**AI9: Technical drawings and documentation**

- **Drawings from the model:**
  - architectural: plans, dimensioned and setting-out plans, elevations, sections, stairs, roof;
  - interior: furniture, flooring, wall finishes, RCP, lighting, electrical, joinery elevations;
  - construction details.
- **Annotation without overlaps:** dimensions, levels, grids, labels, markers, tags, scales, north, legends.
- **Schedules:** rooms, doors, windows, furniture, materials, finishes, lighting, electrical, hardware, joinery, cutting lists.
- **BOQ from geometry** with deductions and wastage. Each quantity is marked measured, calculated, estimated, schedule-only or user-provided.
- **Exports, validated:** PDF, DWG/DXF, CSV, XLSX, images, SKP.

**AI10: Materials, lighting and rendering**

- PBR materials: roughness, metal, normal, bump, scale, rotation, grain, UVs.
- Renderer-supported lights: daylight, sun studies, and every fitting type.
- Composed cameras: eye level, wide, details, axonometric, exploded, exterior, walkthrough.
- Adapters documented for Enscape, V-Ray, D5, Twinmotion and Blender/Cycles; nothing installed without approval.
- Quality control of renders.
- Real renders and viewport previews are always labelled as such.

**AI11: Validation**

- Geometry, architectural, interior and documentation checks.
- A configurable rule engine. Each rule has an ID, category, description, source, project types, parameters, severity, method, result and correction. Indian and international presets; no invented code requirements.
- A defect register: severity, location, evidence, status, regression test.
- **Acceptance:** seeded defects are detected, located and classified.

**AI12: End-to-end production**

- The pipeline: new project, then brief, intake, requirements, layout options, approval, modelling, interiors, references, furniture, materials, lighting, validation, drawings, BOQ, rendering, review, delivery.
- Orchestrated tasks: dependencies, status, retry, cancel, resume.
- Partial regeneration; versioning and rollback; a delivery package.
- **Acceptance:** apartment, a larger house, multi-floor, a reference-image project, a custom furniture project; times and failures recorded.

**AI13: Application, dashboard, automation**

- Dashboard: projects, progress, activity, errors, backups, search.
- Workspace: floor and room navigators, libraries, drawing, BOQ and schedule managers.
- A central AI interface and a contextual assistant: room, wall or furniture selection actions; previews, undo, clear errors.
- Health checks, logs, recovery, backups, and a one-click setup that installs nothing without approval.

**AI14: Continuous improvement, permanent**

- Audit every module.
- An evidence-based scorecard.
- [CONTINUOUS_IMPROVEMENT_REGISTER.md](CONTINUOUS_IMPROVEMENT_REGISTER.md).
- Benchmark projects: 1–4 BHK, villa, duplex, irregular plot, multi-floor, styles, ceilings, joinery.
- Library growth with licences recorded.
- Performance measurement.
- A regression test for every fixed defect.
- The loop: audit, identify, prioritise, plan, implement, test, visual review, fix, regression, document, commit, repeat. It never ends.

## System-wide

- **Indian and international practice profiles:** units, board conventions, NBC-related checks, accessibility, climate.
- **Sustainability:** daylight, ventilation, orientation, shading, material efficiency, water.
- **Ergonomics:** configurable profiles.
- **Collaboration-ready, offline:** revisions, approvals, notes, change tracking.
- **Interoperability:** DXF/DWG, IFC, PDF, CSV/XLSX, Blender, LayOut. Each claim is tested with real files.
- **A searchable knowledge library with provenance.**
- **Security:** never run AI-generated code; structured, validated operations only; original files protected.
