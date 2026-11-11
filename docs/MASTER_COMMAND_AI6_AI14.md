# ARCHITECT AI — ULTIMATE MASTER DEVELOPMENT COMMAND (the owner's original wording, 2026-11-11)

This is the owner's command as given, kept here verbatim as the source of truth. The status of every item is in [ROADMAP_CHECKLIST.md](ROADMAP_CHECKLIST.md).

AI6–AI14 | Complete Professional Architectural, Interior Design and Building Production System

Project: "architect-ai-sketchup"
Platform: Windows + SketchUp 2026
Architecture: Existing Ruby extension + Python engine + local AI + SketchUp integration
Development approach: Autonomous, milestone-based, fully tested and continuously improving.

---

## 1. THE ULTIMATE OBJECTIVE

We are building ARCHITECT AI into a complete professional architectural and interior design intelligence and production system.

It should function like an integrated team of:

- Architects.
- Interior designers.
- Space planners.
- Furniture designers.
- Joinery designers.
- CAD technicians.
- Architectural visualisers.
- Material specialists.
- Quantity surveyors.
- Technical drawing specialists.
- Design coordinators.
- Quality-control specialists.

The objective is not to create many disconnected AI tools.

The objective is to create ONE intelligent system that understands the complete project, makes coordinated design decisions, generates actual editable geometry, produces professional documentation, validates its work and continuously improves its capabilities.

The system must eventually handle projects from the initial client brief to the final architectural and interior design delivery.

Most important principle: AI intelligence + deterministic geometry + professional design rules + actual visual verification.

---

## 2. DEVELOPMENT CONTEXT AND EXISTING PROJECT

Continue using the existing private repository:

"https://github.com/jainrishi0/architect-ai-sketchup"

Do not create a separate replacement application.

Existing project context:

- SketchUp 2026.
- Windows environment.
- NVIDIA RTX 3080 Ti Laptop GPU, 16 GB VRAM.
- Intel i9-12900H.
- 32 GB RAM.
- Python 3.12.
- Existing Ruby SketchUp extension.
- Existing Python architecture engine.
- Existing local AI integration through Ollama.
- Existing text model: "qwen3:14b".
- Existing furniture engine and F0–F3 work.
- Existing CAD interpretation and intake infrastructure.
- Existing room planning and geometry systems.
- Existing materials, schedules and BOQ functionality.
- AI4 and AI5 are being completed before this roadmap starts.

These are known project-history details. Verify the current actual code, versions and configuration before relying on them.

### Mandatory first action

After AI4 and AI5 pass acceptance:

1. Audit the complete current codebase.
2. Verify AI4 and AI5 implementation.
3. Identify the actual working modules.
4. Inspect architecture and dependencies.
5. Inspect existing tests.
6. Identify duplicated or disconnected systems.
7. Establish a stable baseline.
8. Prepare the AI6 implementation plan.

Do not rebuild working features unnecessarily.

---

## 3. GLOBAL DEVELOPMENT RULES

### 3.1 Autonomous development

I approve autonomous implementation of AI6–AI14 after AI4 and AI5 are accepted.

Do not repeatedly ask me:

- Should I start the next phase?
- Should I fix this bug?
- Should I continue?
- Should I run the tests?
- Should I improve the existing module?

Make reasonable technical decisions independently.

Continue through the roadmap milestone by milestone.

Stop only for genuine user decisions, safety-critical ambiguity, paid purchases, software installations, new model downloads, new large dependencies or other actions requiring explicit approval.

If one task is blocked, continue independent work.

### 3.2 Local-first AI

Preserve the local-first approach.

Use existing local infrastructure wherever practical.

Investigate:

- Ollama.
- Compatible text models.
- Local vision models.
- Local embedding models.
- Local image-processing systems.
- Local rendering systems.
- GPU and CPU resource management.

Do not assume a text model can understand images.

Before proposing a new model, investigate:

- Architecture.
- VRAM requirements.
- RAM requirements.
- Quantisation.
- Context length.
- Vision capabilities.
- Inference speed.
- Licence.
- Windows compatibility.
- Ollama compatibility.

No cloud AI APIs, paid services, installations, plugins, model downloads, large downloads or new dependencies without my explicit approval.

### 3.3 Preserve existing work

- Maintain the existing private repository.
- Preserve approved baselines.
- Back up before risky changes.
- Do not overwrite existing approved models.
- Do not modify unrelated projects.
- Keep private CAD drawings and personal reference images out of Git.
- Preserve units and dimensions.
- Preserve approved designs.
- Maintain undo and rollback.
- Keep a clear change history.

### 3.4 Professional quality

Do not consider a feature complete merely because:

- A button exists.
- A function exists.
- A model was generated.
- A test returned success.
- A component looks acceptable from one camera angle.

Every important feature must be integrated, tested, dimensionally checked and visually inspected.

---

## AI6 — COMPLETE HOUSE DESIGN INTELLIGENCE

**Objective.** Develop one central intelligence that understands the entire architectural and interior design project. AI6 must connect AI4, AI5, architecture, furniture, materials, lighting, geometry, technical documentation, validation and BOQ. It must understand the complete project rather than treating each room as an unrelated task.

### 6.1 Central project intelligence

Create a structured project context system containing:

- **Project information:** project name and type; client requirements; plot dimensions; site location and orientation, when provided; carpet area and built-up area; number of floors; project units; budget; design brief; project constraints.
- **Architecture:** site geometry; floor plans; rooms; walls; doors; windows; structural elements; staircases; balconies; circulation; vertical relationships.
- **Interior:** room functions; design styles; furniture; materials; finishes; ceiling designs; lighting; joinery; decorative elements.
- **Design decisions:** approved alternatives; rejected alternatives; user instructions; reference images; dimensions; material selections; assumptions; unresolved questions; revision history.

Maintain structured information instead of relying exclusively on chat history.

### 6.2 Whole-house coordination

Develop a project-wide relationship engine. Understand:

- Which rooms are connected.
- Which rooms share walls.
- Which rooms share slabs and ceilings.
- Which rooms share service walls.
- Which rooms connect to balconies.
- Which furniture pieces belong to which spaces.
- Which finishes are shared across rooms.

When a wall or room changes, identify all affected components. Example — if a partition moves:

- Recalculate adjacent room areas.
- Recalculate wall lengths.
- Check doors and windows.
- Check furniture placement.
- Check circulation.
- Update flooring boundaries.
- Update ceiling boundaries.
- Update skirting and wall finishes.
- Update relevant drawings and BOQ.

Regenerate only affected geometry whenever practical.

### 6.3 Design language intelligence

Support: Contemporary; Modern Indian; Minimalist; Luxury; Neo-classical; Traditional Indian; Japandi; Scandinavian; Biophilic; Mediterranean; Industrial; Art Deco; Transitional; user-defined combinations.

Allow different styles in different rooms while maintaining overall design consistency.

Understand: colour palette; material palette; furniture language; architectural detailing; lighting language; texture; proportions; decorative density.

### 6.4 Intelligent design recommendations

The AI should:

- Identify missing design requirements.
- Detect conflicting instructions.
- Recommend practical improvements.
- Suggest alternative layouts.
- Identify unused spaces.
- Recommend storage.
- Suggest material combinations.
- Identify impractical furniture arrangements.
- Suggest better lighting.
- Identify inconsistent design language.

Recommendations must be based on the actual project, not generic suggestions.

### 6.5 Budget-aware design

Support: Economy; Standard; Premium; Luxury.

Create room-wise budgets for: furniture; joinery; materials; finishes; lighting; construction; decorative elements.

Support budget comparisons and alternative material choices. Use configurable regional rates. Never invent current supplier prices. Record the source and date of rates and clearly identify estimates.

### 6.6 Design memory

Maintain project-level and room-level design memory. Examples:

- Reuse approved walnut veneer.
- Apply the same lighting language in two bedrooms.
- Maintain consistent door hardware.
- Reuse an approved wardrobe design.
- Remember rejected design options.
- Preserve previously approved room layouts.

The user should not need to explain the same project context repeatedly.

### 6.7 AI6 acceptance

Test: multi-room coordination; multiple styles; shared materials; shared walls; project-wide modifications; room-specific modifications; budget changes; conflicting requirements; design memory; save and reopen; partial regeneration.

---

## AI7 — PROFESSIONAL ARCHITECTURAL MODELLING ENGINE

**Objective.** Build a complete architectural modelling engine capable of generating detailed buildings, not merely simple rooms and box-shaped objects.

### 7.1 Site and ground development

Support: site boundaries; plot geometry; ground levels; site grading representations; plinths; foundations; footings; foundation walls; retaining walls; external paving; ramps; steps; landscape boundaries.

### 7.2 Structural elements

Support: columns; beams; lintels; RCC slabs; roof slabs; plinth beams; structural walls; stair structures; parapets; structural openings. Support configurable dimensions and material assumptions. Do not present generated visual geometry as certified structural design.

### 7.3 Complete wall systems

Support: brick masonry; AAC block masonry; concrete walls; gypsum partitions; lightweight partitions; glass partitions; timber partitions; cavity walls; insulated walls; cladding systems.

Build actual layered wall assemblies: core; internal plaster; external plaster; insulation; waterproofing when specified; decorative finish; skirting; reveals and junction details. Support different thicknesses for each layer.

### 7.4 Complete door systems

Support: flush doors; panel doors; solid wood doors; sliding doors; pocket doors; folding doors; bi-fold doors; pivot doors; French doors; glass doors; main entrance doors; fire-rated door representations; custom doors.

Generate: frames; shutters; architraves; hinges; handles; locks; stoppers; thresholds; seals; relevant hardware. Implement real opening behaviour and movement constraints.

### 7.5 Complete window systems

Support: sliding; casement; fixed; awning; tilt-and-turn; bay; corner; clerestory; louvered; skylights; custom glazing.

Generate frames, sashes, mullions, transoms, glass, hardware, seals, sills, lintels, surrounds and sunshades. Implement opening behaviour where applicable.

### 7.6 Exterior and façade

Support: stone façades; brick façades; cladding; metal screens; louvers; fins; pergolas; canopies; chajjas; balconies; railings; parapets; entrance features; mouldings; exterior lighting; planters; boundary walls and gates.

### 7.7 Staircases

Support: straight; L-shaped; U-shaped; dog-legged; spiral; curved; floating; cantilevered representations; ramps.

Generate: treads; risers; landings; stringers; handrails; balusters; newel posts; supporting geometry.

Validate risers, treads, landings, headroom and clearances using configurable standards.

### 7.8 Roofs and ceilings

Support: flat roofs; sloped roofs; gable roofs; hip roofs; pitched roofs; curved roofs; pergolas; roof terraces; parapets; drainage elements.

Ceilings: gypsum; POP; grid; metal; wooden; baffle; cove; tray; layered; curved; irregular; L-shaped.

### 7.9 Architectural modelling quality

Every generated object must have: accurate dimensions; meaningful names; appropriate tags; proper component hierarchy; material assignments; editable parameters; provenance; appropriate detail level. Support low, medium and high levels of detail. Avoid excessive polygon counts.

### 7.10 AI7 acceptance

Test all supported families with different dimensions, units, wall systems, room geometries, openings and construction relationships. Test solids, intersections, materials, hierarchy, undo, save/reopen and visual appearance.

---

## AI8 — ADVANCED INTERIOR AND FURNITURE ENGINEERING

**Objective.** Expand the existing F0–F3 furniture system into a comprehensive furniture, joinery and interior construction engine.

### 8.1 Furniture catalogue

- **Living room:** sofas; sectionals; loveseats; lounge chairs; recliners; coffee tables; side tables; console tables; TV units; bookshelves; display units; storage cabinets.
- **Bedroom:** single beds; double beds; queen beds; king beds; platform beds; upholstered beds; storage beds; bedside tables; wardrobes; walk-in wardrobes; dressers; dressing tables; bedroom benches.
- **Dining:** dining tables; chairs; bar stools; benches; sideboards; crockery units; display cabinets.
- **Kitchen:** base cabinets; wall cabinets; tall units; pantry units; island units; breakfast counters; drawers; pull-outs; appliance housings; countertops; backsplashes.
- **Bathroom:** vanities; mirror cabinets; storage units; shelving; shower partitions; niches.
- **Office and study:** desks; workstations; office chairs; filing cabinets; bookshelves; conference tables.

Also support custom furniture from text and reference images.

### 8.2 Manufacturing-level construction

Generate actual components.

- **Example wardrobe:** side panels; top and bottom; partitions; shelves; back panel; shutters; drawers; hanging rods; pull-outs; hinges; handles; runners; adjustable feet; plinth; edge banding.
- **Example bed:** headboard; footboard; side rails; slats; base support; centre supports; mattress; upholstery; storage mechanism; gas struts and hinges when required.
- **Example sofa:** frame; legs; seat structure; back structure; armrests; cushions; upholstery; seams and piping where appropriate.

### 8.3 Material engineering

Support configurable: plywood; BWP plywood; BWR plywood; MDF; HDF; particle board; solid wood; veneer; laminate; acrylic; glass; metal; stone; upholstery. Support configurable thicknesses, tolerances, edge banding and manufacturing details. Do not hard-code a single board thickness for all applications.

### 8.4 Functional furniture

Implement working: hinged doors; sliding doors; drawers; pull-outs; folding components; lift-up storage; storage beds; adjustable components; rotating components. Validate opening arcs, extension, collisions, handles and wall clearances.

### 8.5 Custom furniture generator

Example instruction: "Create a 2400 mm wide, 600 mm deep and 2700 mm high wardrobe with three shutters, two drawers, full-length hanging and adjustable shelves."

The AI should:

1. Understand the brief.
2. Create structured specifications.
3. Ask about missing critical information.
4. Generate alternatives.
5. Create a preview.
6. Build editable components.
7. Generate technical views.
8. Produce material and hardware schedules.
9. Generate cutting lists and BOQ.

### 8.6 Procedural furniture library

Develop reusable furniture recipes and templates. Save approved designs into the project library. Investigate licensed asset sources and supplier catalogues. Do not download or bundle assets without licence checks and approval.

### 8.7 AI8 acceptance

Test furniture families, sizes, materials, opening mechanisms, hardware, collisions, hierarchy, cutting lists, BOQ, save/reopen and visual quality.

---

## AI9 — PROFESSIONAL TECHNICAL DRAWINGS AND DOCUMENTATION

**Objective.** Generate coordinated, professional technical drawings from actual model geometry.

### 9.1 Architectural drawings

Generate: site plans; floor plans; dimensioned plans; setting-out plans; furniture layouts; door and window layouts; elevations; sections; staircase details; roof plans; façade elevations.

### 9.2 Interior drawings

Generate: furniture layouts; flooring layouts; wall-finish layouts; reflected ceiling plans; ceiling details; lighting layouts; electrical layouts; switchboard layouts; joinery elevations; furniture elevations; interior sections.

### 9.3 Construction drawings

Generate: wall sections; wall junctions; door and window details; waterproofing details; ceiling sections; cabinet construction; joinery sections; hardware details; staircase details; typical construction details.

### 9.4 Annotation and dimensions

Support: automatic dimensions; levels; grid references; room labels; area labels; material labels; section markers; elevation markers; detail references; door and window tags; drawing scales; north arrows; legends. Prevent overlapping dimensions and annotations.

### 9.5 Schedules

Generate: room schedules; door schedules; window schedules; furniture schedules; material schedules; finish schedules; lighting schedules; electrical schedules; hardware schedules; joinery schedules; cutting lists; BOQs.

### 9.6 Quantity and BOQ engine

Calculate quantities from actual geometry where possible. Cover: wall areas and volumes; plaster; paint; flooring; skirting; ceilings; concrete; masonry; openings; doors; windows; furniture boards; hardware; lighting; other relevant components.

Account for openings, layers, deductions, overlaps and configurable wastage. Identify each quantity as: measured; calculated; estimated; schedule-only; user-provided. Avoid double-counting.

### 9.7 Export

Support appropriate formats where technically available: PDF; DWG/DXF; CSV; XLSX; images; SketchUp native files; other useful open formats. Validate exports before marking them complete.

### 9.8 AI9 acceptance

Test dimension accuracy, drawing consistency, annotation placement, schedule calculations, BOQ, multiple units, model updates and exported file integrity.

---

## AI10 — PROFESSIONAL MATERIALS, LIGHTING AND RENDERING

**Objective.** Achieve professional architectural visualisation rather than basic coloured geometry.

### 10.1 Material engine

Support: base colour; roughness; metallic properties; reflectivity; transparency; normal maps; bump maps; displacement where supported; texture scale; texture rotation; grain direction; UV mapping.

Materials: wood; veneer; laminate; marble; granite; stone; concrete; microcement; paint; tiles; glass; metal; fabric; leather; upholstery; decorative finishes.

### 10.2 Lighting

Support: natural daylight; sun and shadow studies; ambient lighting; downlights; spotlights; strip lights; cove lights; pendants; chandeliers; wall lights; floor lamps; table lamps; task lighting; decorative lighting. Use actual renderer-supported lights. Do not misrepresent placeholder geometry as functional renderer lighting.

### 10.3 Camera and composition

Support: eye-level interior views; wide room views; detail views; furniture close-ups; elevations; axonometric views; exploded views; exterior views; walkthrough paths. Avoid distorted perspective and poor composition.

### 10.4 Rendering integration

Research technically supported adapters for: Enscape; V-Ray; D5 Render; Twinmotion; Blender/Cycles. For each, document: supported version; API or automation method; licence; compatibility; installation requirements; capabilities; limitations; tested workflows. No installations or paid plugins without approval.

### 10.5 Quality control

Evaluate: texture scale; material realism; light balance; shadows; reflections; noise; camera composition; geometry quality; intersections; floating objects; clipping; gaps; missing elements.

### 10.6 AI10 acceptance

Generate representative rooms and complete house visualisations. Distinguish clearly between actual photorealistic renderer outputs and SketchUp viewport previews.

---

## AI11 — ADVANCED DESIGN AND QUALITY VALIDATION

**Objective.** Create one comprehensive quality-control engine for the entire application.

### 11.1 Geometry validation

Check: open faces; invalid solids; reversed faces; duplicate geometry; floating objects; unintended intersections; disconnected components; incorrect hierarchy; missing tags; incorrect materials; excessive polygon counts.

### 11.2 Architectural validation

Check: room dimensions; room areas; wall thicknesses; opening dimensions; door swings; window positions; structural alignment; stair geometry; headroom; floor levels; vertical coordination; roof and slab intersections.

### 11.3 Interior validation

Check: furniture clearances; bed access; wardrobe access; kitchen work zones; door and drawer operation; sofa and table relationships; circulation; lighting placement; ceiling conflicts; electrical locations; finish continuity; usability.

### 11.4 Technical documentation validation

Check: drawing-to-model consistency; schedule-to-model consistency; BOQ-to-model consistency; missing components; duplicate quantities; incorrect deductions; unit conversion errors; missing material assignments.

### 11.5 Configurable rule engine

Each rule must contain: rule ID; category; description; source or standard; applicable project type; parameters; severity; validation method; result; suggested correction.

Support configurable Indian and international presets. Where regulations are uncertain, request confirmation or disclose the assumption. Do not invent code requirements. Do not present automated design checks as certified structural or engineering calculations.

### 11.6 Defect management

Create a central defect register. Severity: critical; major; moderate; minor; informational. Record: defect ID; location; component; evidence; detection method; suggested correction; status; regression test.

### 11.7 AI11 acceptance

Intentionally introduce defects into test models. Confirm that the system can detect, locate, classify and report them accurately. Test safe automatic corrections, ambiguous defects and user approval requirements.

---

## AI12 — COMPLETE END-TO-END PROJECT PRODUCTION

**Objective.** Connect all previous stages into one complete professional workflow.

### 12.1 Full project pipeline

1. New project.
2. Unit selection.
3. Client brief.
4. Site and plot information.
5. CAD, PDF and image intake.
6. Drawing interpretation.
7. Requirements and room list.
8. Multiple layout alternatives.
9. Layout comparison.
10. User approval.
11. Architectural modelling.
12. Interior design.
13. Reference-image reconstruction.
14. Furniture and joinery.
15. Materials and finishes.
16. Lighting.
17. Technical validation.
18. Technical drawings.
19. BOQ and schedules.
20. Rendering.
21. Final review.
22. Project delivery.

### 12.2 Workflow orchestration

Every task should contain: task ID; status; dependencies; inputs; outputs; validation state; error state; approval requirements; retry strategy.

Support: queued tasks; background processing; progress display; cancellation; failure recovery; resume after restart.

### 12.3 Partial regeneration

- Changing one wall regenerates affected geometry and finishes.
- Changing one furniture item regenerates that component and its schedules.
- Changing one room style does not modify unrelated rooms.
- Changing a floor plan identifies dependent objects and regenerates them safely.
- Changing a material updates relevant instances and schedules.

Never rebuild the entire project unnecessarily.

### 12.4 Versioning

Maintain: plan versions; design alternatives; model versions; material selections; user instructions; change history; rollback points. Allow restoration of previous approved designs.

### 12.5 Project delivery

Generate a complete delivery structure containing: editable SketchUp model; drawings; schedules; BOQ; rendered views; material references; furniture details; cutting lists; project brief; assumptions; outstanding issues; revision history.

### 12.6 AI12 acceptance

Test the entire workflow from a fresh project to final delivery. Include: apartment; larger residential project; multi-floor project; reference-image project; custom furniture project. Record actual processing time, failures, recovery and output quality.

---

## AI13 — PROFESSIONAL APPLICATION, DASHBOARD AND AUTOMATION

**Objective.** Make ARCHITECT AI easy to operate for professional designers without programming knowledge.

### 13.1 Main dashboard

Provide: recent projects; new project; open project; project progress; recent activity; errors and warnings; project backups; search.

### 13.2 Project workspace

Include: floor navigator; room navigator; model view; design workspace; reference-image manager; furniture library; material library; drawing manager; BOQ manager; schedule manager.

### 13.3 Central AI Design interface

Provide: main project AI; contextual mini-assistant; brief editor; reference-image workflow; design alternatives; conversational modifications; approval controls; design history.

### 13.4 Context-aware selection

When the user selects a room, wall, furniture piece, ceiling, floor or component, the AI should understand the selection.

- **Selected room:** redesign room; change style; apply references; change materials; rearrange furniture.
- **Selected furniture:** change dimensions; change material; reconstruct from image; open or close; generate technical drawings.
- **Selected wall:** change finish; add panelling; add cladding; modify dimensions; create feature wall.

### 13.5 User experience

Provide: clear progress; useful errors; loading states; appropriate confirmations; before/after previews; undo; redo where supported; search and filters; consistent terminology. Avoid excessive popups and unnecessary confirmations.

### 13.6 Reliability and installer

Implement: startup checks; extension health checks; engine connectivity; AI runtime checks; error logs; recovery; backups; performance monitoring; safe shutdown.

Prepare a one-click Windows setup experience. Detect existing installations and avoid replacing working dependencies. Do not install or download anything without approval.

### 13.7 AI13 acceptance

Test fresh startup, existing projects, multiple projects, long sessions, disconnections, interrupted generation, recovery, save/reopen and user interaction.

---

## AI14 — PERMANENT CONTINUOUS IMPROVEMENT PROGRAM

**Objective.** AI14 is a permanent development process, not a final feature to build and forget. Every older module must continue improving as new capabilities are developed.

### 14.1 Full-system audit

Regularly audit: AI4; AI5; AI6; AI7; AI8; AI9; AI10; AI11; AI12; AI13; geometry; materials; lighting; CAD; furniture; rendering; drawings; BOQ; interface; performance.

Identify: weak geometry; poor visual quality; duplicated functionality; disconnected modules; hard-coded limitations; incorrect calculations; unreliable workflows; performance bottlenecks; missing tests.

### 14.2 Quality scorecard

Maintain a transparent scorecard for: functional completeness; geometry accuracy; visual quality; dimensional accuracy; material quality; editability; usability; performance; reliability; test coverage; integration quality. Every score must have evidence. Do not inflate scores or use arbitrary pass percentages.

### 14.3 Improvement register

Maintain "docs/CONTINUOUS_IMPROVEMENT_REGISTER.md". Record: issue ID; module; description; severity; reproduction steps; evidence; proposed solution; dependencies; tests; status. Prioritise defects that affect actual professional projects.

### 14.4 Benchmark projects

Create representative synthetic test projects: 1BHK; 2BHK; 3BHK; 4BHK; villa; duplex; irregular plot; multi-floor house; different interior styles; different furniture systems; complex ceiling designs; detailed joinery projects. Use real user drawings only within the approved private testing environment.

### 14.5 Library expansion

Continuously improve procedural libraries for: furniture; doors; windows; architectural components; wall systems; ceiling systems; materials; lighting; joinery; construction details; profiles. Use approved, licence-compliant assets. Record source and licence information. Do not automatically download or install assets without approval.

### 14.6 Performance improvement

Measure: model generation time; RAM; VRAM; CPU and GPU utilisation where available; geometry count; SketchUp responsiveness; AI inference time; rendering time; save/reopen time. Use appropriate levels of detail and optimise large projects without sacrificing accuracy.

### 14.7 Regression protection

Every important defect fixed should receive a regression test. Every new feature must be tested against affected older features. Maintain stable baselines. Do not allow a new improvement to silently break an existing workflow.

### 14.8 Continuous improvement loop

Follow permanently: AUDIT → IDENTIFY → PRIORITISE → PLAN → IMPLEMENT → TEST → VISUAL REVIEW → FIX → REGRESSION TEST → DOCUMENT → COMMIT → REPEAT.

When the current roadmap is complete, identify the next valuable improvements and continue development. Never declare the complete application permanently finished just because AI14 has been reached.

---

## 4. ADDITIONAL ESSENTIAL SYSTEM-WIDE CAPABILITIES

These requirements apply across AI6–AI14.

### 4.1 Indian and international design practices

Support configurable Indian construction and interior design practices. Include: metric and imperial units; Indian material and board conventions; local furniture dimensions; regional construction methods; NBC-related configurable checks; accessibility requirements; climate-responsive design; local building practices. Support international standards as configurable profiles. Never assume a regulation applies without checking the project's location and applicable edition.

### 4.2 Sustainability and environmental design

Develop practical sustainability intelligence. Evaluate: natural daylight; natural ventilation; solar orientation; shading; thermal comfort; material efficiency; reuse of materials; energy-conscious lighting; water-conscious design; low-waste furniture construction. Where information is unavailable, disclose assumptions.

### 4.3 Accessibility and ergonomics

Evaluate: door clearances; circulation; reach ranges; furniture heights; working clearances; kitchen usability; bathroom accessibility; stair dimensions; movement around furniture. Use configurable human dimensions and design standards. Do not assume one ergonomic profile fits every client.

### 4.4 Project collaboration and data integrity

Prepare the architecture for: multiple project revisions; client review; design approvals; alternative proposals; designer notes; change tracking; exportable project packages. Preserve the ability to work offline. Do not introduce cloud collaboration without approval.

### 4.5 Interoperability

Investigate appropriate integration with: DXF/DWG; SketchUp; IFC; PDF; image formats; CSV/XLSX; Blender; LayOut; other architecture and design tools. Prefer documented APIs and supported interchange formats. Do not claim interoperability until tested with real exported and imported files.

### 4.6 Searchable knowledge and design library

Prepare a searchable internal knowledge system for: approved design references; materials; furniture; construction details; joinery; hardware; standard dimensions; project-specific design decisions. Maintain provenance, source and licence metadata.

### 4.7 Security and reliability

Inspect: file access; command execution; user input; AI-generated instructions; external processes; temporary files; logs; project data; plugin communication. Never execute arbitrary AI-generated Ruby or Python code. Use structured, validated operations. Keep original project files protected.

---

## 5. MANDATORY CODE AUDIT AND TESTING PROTOCOL

This applies to EVERY AI6–AI14 milestone.

### 5.1 Trace the complete code path

For every important feature, inspect: user interface → Ruby extension → bridge/API → Python engine → AI interpretation → structured data → geometry generation → SketchUp model → validation → documentation/output.

Inspect: functions; classes; entry points; imports; dependencies; API calls; data structures; error handling; branches; caches; state management.

Identify: dead code; unused functions; duplicate implementations; unreachable branches; hard-coded values; silent failures; incorrect units; race conditions; resource leaks; broken imports; unsafe file handling.

Do not claim complete code coverage when code paths have not been tested.

### 5.2 Test every relevant branch

For every changed function and workflow, test:

- **Normal inputs:** typical input; minimum valid input; maximum supported input; different units; different project types.
- **Boundary inputs:** very small dimensions; very large dimensions; empty collections; single items; many objects; missing optional fields; precision and rounding.
- **Invalid inputs:** invalid geometry; missing dimensions; unsupported formats; corrupted files; incorrect units; invalid references; contradictory instructions.
- **Failure scenarios:** Ollama unavailable; AI model unavailable; Python engine disconnected; SketchUp bridge unavailable; cancelled operations; interrupted operations; insufficient memory; file access errors; save failures; export failures.
- **Recovery:** retry; undo; rollback; restart; reopen; resume.

Do not say every code path has been tested unless evidence exists.

### 5.3 Testing layers

Use: unit tests; integration tests; Ruby tests; Python tests; API tests; geometry tests; UI tests where practical; end-to-end tests; regression tests; import/export tests; performance tests. Avoid meaningless tests that only assert that a function exists or returns a fixed success value.

### 5.4 Real SketchUp verification

Where practical, test actual SketchUp 2026 integration. Check: extension loading; model creation; geometry; materials; tags; components; scenes; dimensions; undo; save; close; reopen. Inspect generated models from multiple views.

### 5.5 Visual verification

For every major architecture, furniture and interior milestone:

1. Generate representative models.
2. Save review images.
3. Inspect front, side, top and perspective views.
4. Check dimensions.
5. Check proportions.
6. Check intersections.
7. Check floating objects.
8. Check material mapping.
9. Check hierarchy.
10. Compare against professional expectations.

Passing geometry tests does not prove visual quality.

### 5.6 Honest test reporting

Report: tests executed; passed; failed; skipped; untested areas; code paths covered; defects discovered; defects fixed; remaining defects. Do not inflate test counts.

---

## 6. DEVELOPMENT ORDER

After AI4 and AI5 are accepted, follow this sequence:

1. AI6 — Complete House Design Intelligence.
2. AI7 — Professional Architectural Modelling.
3. AI8 — Advanced Interior and Furniture Engineering.
4. AI9 — Technical Drawings and Documentation.
5. AI10 — Materials, Lighting and Rendering.
6. AI11 — Advanced Design and Quality Validation.
7. AI12 — Complete End-to-End Project Production.
8. AI13 — Professional Application and Automation.
9. AI14 — Permanent Continuous Improvement.

These stages must be interconnected. Examples:

- AI7 must use AI6's project context.
- AI8 must work with AI5 reference reconstruction.
- AI9 must use actual geometry.
- AI10 must use real material assignments.
- AI11 must validate all modules.
- AI12 must orchestrate the complete workflow.
- AI13 must expose integrated features.
- AI14 must improve everything continuously.

Work in small, testable milestones within each stage. Do not wait for routine approval between milestones. If a critical defect affects the next stage, fix it first.

---

## 7. REQUIRED REPORTING

At the beginning of every major AI stage, report:

1. Existing implementation.
2. Current baseline.
3. Missing features.
4. Dependencies.
5. Risks.
6. Implementation plan.
7. Acceptance criteria.

At the end of every milestone, report:

1. What was actually implemented.
2. Files and modules changed.
3. How the feature works.
4. Automated test results.
5. Integration test results.
6. Visual inspection results.
7. Performance measurements.
8. Defects found and fixed.
9. Remaining defects.
10. Known limitations.
11. Commit ID.
12. Backup location.
13. Next milestone.

Clearly distinguish: completed; partially completed; not implemented; not tested; blocked. Never claim a planned feature is complete.

---

## 8. FINAL ACCEPTANCE VISION

ARCHITECT AI should eventually allow a designer to:

1. Enter a client brief.
2. Import CAD drawings or provide plot information.
3. Generate and compare multiple floor plans.
4. Approve and modify plans conversationally.
5. Generate complete architectural geometry.
6. Select any room, wall, ceiling or furniture object.
7. Upload one or multiple reference images.
8. Combine references into a cohesive design.
9. Reconstruct furniture as editable components.
10. Modify designs through natural conversation.
11. Generate detailed interiors and joinery.
12. Apply realistic materials and lighting.
13. Produce professional technical drawings.
14. Generate accurate schedules and BOQs.
15. Validate the complete project.
16. Produce professional visualisations.
17. Deliver an organised editable SketchUp model and documentation package.

The result should be suitable for serious professional architectural and interior design workflows, with limitations clearly disclosed.

## FINAL INSTRUCTION

Do not stop after implementing a feature.

Do not stop after completing one AI stage.

Do not stop after AI14.

Keep auditing, testing, improving and expanding the complete system.

Start AI6 automatically after AI4 and AI5 pass acceptance. Continue through AI14 autonomously, improve previous modules continuously, inspect actual generated models, test every relevant code path and maintain professional quality throughout development.

The final goal is to build ARCHITECT AI into a genuinely intelligent architectural and interior design production platform — not a collection of basic automation scripts.
