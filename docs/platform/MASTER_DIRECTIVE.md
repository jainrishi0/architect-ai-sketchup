# ARCHITECT AI — permanent master directive (owner, 2026-12-04)

The owner gave this directive in the Archeform chat on 2026-12-04 and asked that everything in it be kept while the final
app is built. It supersedes nothing that is already decided: it adds to the earlier MASTER DIRECTIVE (see
`ARCHITECTURE_AND_ROADMAP.md`) and to the standing rules in `AGENTS.md`. Where it and a standing safety rule disagree, the
stricter rule applies, and the owner decides.

How it maps onto the work so far, and what is done, is tracked in `ARCHITECTURE_AND_ROADMAP.md` (section "Directive v2")
and in the scoreboard there. Nothing in this file is a claim that it is built.

---

## Product

- Working name ARCHITECT AI; the final brand is researched and decided separately.
- Primary orchestration platform: Paperclip AI (https://github.com/paperclipai/paperclip). It is the organisational
  control plane only. It must stay replaceable and must not own the design intelligence. Basic operation must continue
  without it, using local queues and an execution fallback. Use its supported extension mechanisms; do not fork it
  unnecessarily.
- Three connected systems, sharing permission-controlled intelligence:
  - **A. The independent application.** It has its own desktop app, UI, design workspace, 2D drafting, 3D modelling,
    geometry engine, parametric engine, architectural and interior intelligence, project management, project memory,
    rendering and visualisation, CAD/BIM automation, documentation, quality validation and exports. It runs without
    SketchUp, AutoCAD or Revit installed. External software extends it and never defines it.
  - **B. The autonomous development organisation.** It develops, researches, tests, secures, maintains and improves the
    app.
  - **C. The autonomous design organisation.** It handles briefs, precedent research, alternative proposals by several
    independent designers, competitions, critique, synthesis, execution in real software, professional deliverables and
    independent verification.
- "One independent application. One central intelligence. One AI development company. One global design organisation.
  Multiple expert studios. Continuously improving capabilities."

## Part 2 — ecosystem audit (before building)

Audit, and do not start from scratch unnecessarily:

- **A. ARCHITECT AI.** App architecture, desktop UI, backend and frontend, UI/UX, AI integration, local and cloud
  models, geometry, CAD, rendering, materials, project management, automation, and unfinished functionality.
- **B. Archeform / Archform.** Feature research and matrices; roofs (straight skeleton, complex intersections,
  openings); stairs (switchbacks, curved); accessibility; furniture, cabinetry, drawers, shutters, hardware and
  millwork; BIM; geometry validation; regression tests. Preserve the research and complete the unfinished functionality.
- **C. SUAPP ecosystem.** Replica, Furniture Studio, FurniMesh, FurniMaker, SketchUp MCP2, OpenCutList, OpenPlan3D,
  geometry libraries, plugin development and automation. The aim is a stronger unified system, not copies of plugins.
- **D. AutoCAD automation.** Drawing interpretation, 2D drafting, dimensions, layers, blocks, sections, elevations,
  details, furniture layouts, documentation, CAD-to-3D, CAD-to-BIM and drawing validation.
- **E. Other software and projects.** Revit, Rhino, Grasshopper, 3ds Max, Blender, D5, V-Ray/Chaos, GitHub MCPs,
  Claude Code skills, ComfyUI, ElevenLabs, OmniRoute, Studio Nova, other architectural AI projects, installed tools,
  marketplace skills and local configuration.
- **Deliverables:**
  1. Inventory.
  2. Code reuse matrix.
  3. Feature matrix.
  4. Dependency graph.
  5. Integration compatibility matrix.
  6. Duplicate functionality report.
  7. Technical debt report.
  8. Missing functionality report.
  9. Test coverage report.
  10. Consolidation roadmap.
- Never claim to have inspected something that was inaccessible.

## Part 3 — executive AI company

The owner remains the final authority. The executive roles are:

| Role | Responsible for |
|---|---|
| CEO | Strategy, coordination, product vision, resources, prioritisation, long-term roadmap. Delegates; does not do all the work itself. |
| CTO | Technical architecture, engineering standards, integration, scalability, performance, technical debt. |
| CPO | Product roadmap, feature priorities, user requirements, acceptance criteria, UX coordination. |
| CAIO | AI architecture, agent orchestration, model selection, autonomous execution, evaluation, tool selection, multimodal work. |
| CDO | Design intelligence, interior and architectural quality, studio coordination, creative direction. |
| COO | Task coordination, planning, monitoring, workload, dependencies, schedules. |
| CQO | Independent QA, testing, verification, regression prevention, completion evidence, scorecards. |
| CISO | Permissions, security, credentials, data separation, agent access, risk, backup and recovery. |
| Chief Research Officer | Technology, architecture, trend, open-source and competitive research. |
| Chief Knowledge and Learning Officer | Knowledge architecture, permanent memory, learning, error prevention, skill evaluation. |

## Part 4 — engineering organisation

Each department has a director and specialists, with defined responsibilities, tools, reporting lines, deliverables,
acceptance criteria and metrics.

1. **Core application.** Desktop architect, frontend, backend, database, API, auth, performance, deployment.
2. **AI and agents.** Systems architect, orchestration, LLM, multimodal, vision, local models, retrieval, context,
   evaluation, autonomous execution.
3. **Architectural geometry.** Parametric, architectural geometry, roofs, stairs, furniture, cabinetry, structure,
   validation, computational design. Completes Archeform functionality. Never primitive boxes for real furniture, joinery
   or assemblies.
4. **CAD.** AutoCAD automation, 2D drafting, dimensioning, documentation, sections/elevations, details,
   interoperability, CAD QA.
5. **BIM.** Revit, BIM architect, families, data, IFC, documentation, BIM QA.
6. **Integrations.** SketchUp, AutoCAD, Revit, Rhino, Grasshopper, 3ds Max, Blender, D5, V-Ray, MCP gateway, plugin
   architecture.
7. **Furniture and joinery.** Furniture modelling, cabinetry, kitchens, wardrobes, joinery, hardware, library,
   manufacturing/assembly.
8. **Rendering and visualisation.** Pipeline, shaders, lighting, photorealism, AI enhancement, 360, animation, camera
   paths.
9. **UI/UX.** UX architect, desktop UI, design system, interaction, accessibility, workflow.
10. **Independent QA.** Unit, integration, geometry, CAD, BIM, agent evaluation, regression, performance, security.
11. **Research and innovation.** AI, architectural technology, open source, plugins, computational design, competitors.
12. **Documentation and knowledge.** Technical docs, API docs, skill docs, knowledge base, project memory, history
    archive.

## Part 5 — global design organisation (expandable capability categories, not always-on agents)

Targets: at least 40 interior, 35 architectural, 35 space-planning/experience and 25 technical/specialist categories.

- **Interior studios (60 listed):**
  - Historical and classical: Classical; Greek/Roman; Renaissance; Baroque; Rococo; Victorian; Edwardian; Georgian;
    Neoclassical; Gothic Revival; Art Nouveau; Art Deco; Colonial; Heritage and Conservation.
  - Modern and contemporary: Bauhaus; International Style; Mid-Century Modern; Modernist; Contemporary Luxury;
    Minimalist; Scandinavian; Japandi; Wabi-Sabi; Industrial; Brutalist; Postmodern; Memphis; High-Tech; Transitional;
    Eclectic; Maximalist.
  - Regional and cultural: Mediterranean; Italian Contemporary; French Contemporary; French Country; English Country;
    Japanese; Chinese Contemporary; Korean Contemporary; Indian Traditional; Indian Contemporary; Mughal-Inspired;
    Rajasthani; Moroccan; Arabian; African Contemporary; Tropical; Coastal.
  - Experimental and sector: Organic Modern; Biophilic; Parametric; Sculptural; Experimental; Futuristic; Wellness/Spa;
    Sustainable; Adaptive Reuse; Luxury Hospitality; Retail; Workplace.
  - Research further styles and hybrids.
- **Architectural studios (40):** Classical; Greek/Roman; Renaissance; Baroque; Gothic; Romanesque; Neoclassical;
  Victorian; Art Nouveau; Art Deco; Bauhaus; Modernist; International Style; Mid-Century Modern; Brutalist;
  Postmodern; Deconstructivist; High-Tech; Organic; Parametric; Metabolist; Contemporary; Experimental; Critical
  Regionalism; Vernacular; Indian; Japanese; Mediterranean; Tropical; Desert; Climate-Responsive; Sustainable;
  Regenerative; Timber; Earthen; Adaptive Reuse; Landscape; Pavilion; Urban; Computational.
- **Space-planning studios (35):** Residential; Luxury Residential; Apartment; Villa; Hospitality; Restaurant; Hotel;
  Resort; Retail; Office; Healthcare; Educational; Exhibition; Museum; Gallery; Event; Stage and Set; Scenography;
  Experience Design; Visitor Journey; Circulation Optimisation; Ergonomic; Universal Accessibility; Furniture; Kitchen;
  Storage; Workplace Strategy; Landscape; Public Space; Acoustic; Lighting; Wayfinding; Biophilic; Service Flow;
  Emergency Egress.
- **Specialist studios:** Furniture; bespoke joinery; cabinetry; kitchens; wardrobes; material research; surface design;
  lighting; landscape; water features; acoustics; HVAC, electrical and plumbing coordination; construction detailing;
  facade; roof engineering; staircase engineering; BIM coordination; parametric modelling; computational design; digital
  fabrication; sustainable materials; building performance; fire and life safety; conservation and restoration; cost
  estimation; BOQ.

## Part 6 — independent designers in every studio

- **Staffing.** Each studio has a Studio Director, Senior Designers A, B and C (plus specialists), an Independent Critic
  and a Technical Reviewer.
- **Distinct designers.** Each designer has a different philosophy, strengths and expertise, with no duplicated prompts.
  For example, in Contemporary Luxury: A restrained architectural luxury; B sculptural forms with rich materials and
  dramatic light; C functional luxury with efficient space and detailed joinery.
- **Shared constraints.** All designers work from the same approved brief and constraints.
- **Registry.** An agent capability registry selects the designers suited to a project.

## Part 7 — global research organisation

- **Executive.** A Chief Global Architectural Intelligence Officer.
- **Departments:** history/theory of architecture; history/theory of interiors; global contemporary architecture;
  international interiors; regional/vernacular; materials and finishes; furniture and products; construction
  technology; computational design; sustainability; precedents; regulations and standards; research verification;
  knowledge engineering and indexing.
- **Browser access.** Test the browsers, including Obscura where available, before relying on them: availability, auth,
  search, navigation, extraction, downloads, automation, site restrictions and rate limits.
- **Research adapter.** Build a reusable browser research adapter that runs parallel searches when useful.
- **Speed is not verification.** A fast browser does not prove knowledge.
- **Lawful use.** Respect copyright, licences, robots rules and terms. Never scrape restricted databases or train on
  copyrighted material without authorisation.
- **Sources:** ArchDaily, Dezeen, Designboom, Domus, AD, Interior Design, Wallpaper*, WAC, Divisare, Detail, MoMA,
  Getty, RIBA, Architizer, Google Scholar, JSTOR, manufacturers, building authorities, academic and standards bodies,
  plus regional sources discovered per topic.
- **Every knowledge entry records:**
  - source URL;
  - author or publisher;
  - publication date and retrieval date;
  - licence;
  - facts;
  - verification status and confidence;
  - related categories.
- **Reliability.** Prefer primary sources, cross-check technical claims, and keep facts apart from opinion and
  speculation.

## Part 8 — global design knowledge graph

- **Scope.** A permanent graph relating styles, movements, architects, designers, projects, buildings, typologies,
  materials, furniture, finishes, lighting, construction, geometry, spatial arrangements, culture, regions, regulations
  and standards.
- **Styles as design systems.** Each style has its influences, related movements, materials, spatial principles,
  furniture language, lighting and precedents (the Japandi example), not just visual keywords.
- **Hybrid and original directions.** Support hybrids (Contemporary + Neoclassical, Japandi + Organic Modern, Brutalism
  + Biophilic, Art Deco + Contemporary Luxury, Mediterranean + Minimalist, Parametric + Vernacular, Industrial + Luxury,
  Indian Traditional + Modernist) and original design directions.
- **Retrieval.** Structured database + full-text + semantic retrieval + graph together. Never a vector DB alone.

## Parts 9–12 — competition, peer review, jury, synthesis (core feature)

- **Competition (Part 9).**
  - Studios work independently and blind, with no sight of each other's work before peer review.
  - Each proposal gives:
    - concept and philosophy;
    - space plan, floor plan and circulation;
    - furniture, materials and lighting;
    - architectural language;
    - feasibility and cost;
    - precedents;
    - strengths and weaknesses.
  - Real model and drawing artefacts are required when the project needs them; text alone is never proof.
  - Each team works on its own version branch, and no team overwrites another's.
- **Peer review (Part 10).**
  - Each team reviews at least two others. Agents may agree, disagree, challenge, ask for evidence, propose
    alternatives, defend and revise.
  - Rounds:
    1. Proposals.
    2. Critique.
    3. Rebuttal.
    4. Revision.
    5. Jury.
    6. Synthesis.
    7. Final verification.
  - Two or three substantive rounds by default, more only for significant open issues; no endless debate.
  - Every criticism states:
    - the issue;
    - the drawing or model it affects;
    - the reason;
    - severity;
    - the constraint involved;
    - the improvement;
    - how to verify it.
- **Jury (Part 11).**
  - Fifteen independent critics: chief design, senior interior, principal architecture, space planning, circulation,
    exhibition, furniture/joinery, materials, lighting, ergonomics, construction feasibility, accessibility,
    sustainability, visual quality, brief compliance.
  - The jury may reject every proposal, and favours no senior agent and no studio.
  - Default weights: aesthetics 20, space planning 20, circulation/ergonomics 15, feasibility 15, materials/lighting 10,
    originality 10, brief 10. Weights adapt per project.
  - Mandatory gates (safety, compliance, dimensional accuracy, feasibility) apply whatever the score.
  - The reasoning behind every score is recorded.
- **Synthesis (Part 12).**
  - Combine only compatible strengths: geometry, dimensions, clearances, spatial consistency, structure, materials,
    services, lighting, construction, budget and design language are all checked.
  - The result must be one coordinated design.
  - The jury then judges the actual combined result.

## Part 13 — quality control (the producer is never the only approver; evidence required)

- **Design:**
  - brief;
  - planning and function;
  - circulation, ergonomics and accessibility;
  - visual quality;
  - materials and lighting;
  - feasibility and constructability.
- **Geometry:** dimensions, intersections, faces, solids, validity, relationships, clearances, tolerances.
- **CAD:** units, dimensions, layers, blocks, annotation, linework, scale, consistency, file integrity.
- **BIM:** families, parameters, object data, schedules, coordination, IFC, completeness.
- **Visualisation:** approved geometry, materials, lighting, camera, proportions, consistency, image quality.

## Part 14 — dynamic team assembly

Activate only the team a task needs. The router separates design work from product development.

| Task | Team |
|---|---|
| Furniture edit | Furniture designer, joinery, software agent, dimensional QA |
| Luxury residence | Principal interior architect, several designers, planners, joinery, materials, lighting, CAD, visualisation, jury |
| Complex restaurant | Hospitality director, several restaurant designers and planners, circulation, landscape, lighting, furniture, HVAC/electrical, CAD/BIM, visualisation, jury |
| Exhibition | Exhibition director, several designers, visitor-journey and circulation specialists, lighting, vitrines, graphics/wayfinding, fabrication, accessibility, jury |
| Software development | Engineering organisation |

## Part 15 — software integration

- **Coverage.** One intelligence across SketchUp, AutoCAD, Revit, Rhino, Grasshopper, 3ds Max, Blender, D5 and V-Ray.
- **Components:**
  - a central MCP gateway;
  - an adapter for each application, with native plugins where needed;
  - two-way sync;
  - project identity mapping;
  - consistent units and coordinates;
  - object identity;
  - file locking, versioning and conflict resolution.
- **Example request.** "Modify this wardrobe, update the SketchUp model, revise the CAD elevation, sync the BIM and
  re-render." The system:
  1. Understands the request.
  2. Identifies the affected objects.
  3. Assembles the team.
  4. Plans.
  5. Assigns the work.
  6. Checks permissions.
  7. Branches or locks the files.
  8. Executes the change.
  9. Syncs the dependent outputs.
  10. Validates dimensions.
  11. Runs independent review.
  12. Delivers verified results.
- **Real tests.** MCP connectivity is not functionality; test inside the real applications.

## Part 16 — unified skill and MCP registry

- **Fields:** identity, capabilities, dependencies, software compatibility, inputs, outputs, permissions, version,
  validation, limitations and performance history.
- **Automatic selection:**
  - roof → roof geometry skill;
  - wardrobe → furniture/joinery;
  - CAD docs → CAD automation;
  - restaurant → hospitality and circulation;
  - parametric → geometry;
  - research → research skills.
- **Sharing.** Validated skills are shared, with no duplicates.

## Part 17 — Paperclip integration

- **Investigate and use what Paperclip supports:** hierarchy, agents, adapters, tasks, delegation, heartbeats,
  routines, permissions, approvals, budgets, workspaces, history, skills, plugins and integrations.
- **Bridge.** Build an ARCHITECT AI bridge to Paperclip.
- **Custom modules where Paperclip has none:** competition, critique, rebuttal, jury, synthesis, technical validation
  and design memory.
- **Constraints.** No unnecessary fork. Paperclip stays replaceable, and the app keeps working without it.

## Part 18 — permanent memory and learning

- **Separate domains:**
  1. Product development.
  2. Architecture.
  3. Interior design.
  4. Project.
  5. Approved user preferences.
  6. Technical.
  7. Errors and corrections.
  8. Agent performance.
  9. Skill performance.
  10. Design evaluations.
- **Error loop:**
  1. Detect.
  2. Record.
  3. Reproduce.
  4. Find the root cause.
  5. Correct.
  6. Test.
  7. Add a regression test.
  8. Update the skill.
  9. Make the fix available to future agents.
- **Rules:**
  - Unverified suggestions are never promoted automatically.
  - Knowledge keeps versioning, provenance, access control and rollback.
  - One client's data is never exposed to another client.

## Part 19 — user experience

- **Screens:**
  - dashboard and AI workspace;
  - 2D, 3D and rendering;
  - materials and the furniture library;
  - studios, team and agent activity;
  - competition, proposal comparison, critique and rebuttals, jury and synthesis;
  - memory;
  - skill, MCP and integration managers;
  - quality dashboard;
  - docs and exports.
- **Two modes.** A simple mode (brief in, coordinated results out) and an advanced studio mode (inspect agents,
  proposals, reviews, scores, revisions and verification).
- **The user is the final creative director** and can approve, reject, revise, freeze decisions, ask for alternatives,
  change direction and give feedback to the whole team.

## Parts 20–21 — continuous operation and governance

- **Continuous work.**
  - Development monitors bugs, software versions, API changes, plugins, MCPs, research, performance, security, geometry
    quality and gaps.
  - Design improves skills, reviews projects, updates knowledge and evaluates techniques.
- **Scheduled tasks** run where they add value.
- **No unrestricted production changes.** Every change goes through branches, backups, tests, owner approval and
  rollback.
- **Every agent has:**
  - role and responsibilities;
  - manager;
  - skills, tools and permissions;
  - inputs and outputs;
  - acceptance criteria and metrics;
  - an escalation policy.
- **Agents are measured on** correctness, design and technical quality, completion, regressions, repeated mistakes,
  time, cost, docs and collaboration.
  - Only verified outcomes are rewarded, never task counts or conversation length.
  - Agents disclose uncertainty and escalate when they lack something.
  - Access is least-privilege, and credentials are never in prompts or artefacts.

## Part 22 — phases

1. Audit.
2. Architecture.
3. Paperclip install and validation.
4. Executives.
5. Engineering departments.
6. Studio taxonomy.
7. Specialist agents.
8. Research and knowledge infrastructure.
9. Competition and peer review.
10. Jury and synthesis.
11. Integrate the existing ARCHITECT AI projects.
12. MCPs, plugins and skills.
13. Dynamic team assembly.
14. Software adapters.
15. Memory and validated learning.
16. Organisation inside the app.
17. Security and QA.
18. End-to-end demonstration.

Never deploy hundreds of agents at once. First make runtimes, permissions, budgets, delegation and test workflows
reliable, then grow the workforce.

## Part 23 — mandatory end-to-end tests (each with real evidence)

| Test | What it proves |
|---|---|
| A | A missing geometry feature is engineered, tested and independently reviewed |
| B | An interior competition produces several independent proposals |
| C | An architectural competition produces several independent proposals |
| D | A space-planning competition produces several independent proposals |
| E | Cross-disciplinary critique and rebuttal |
| F | Synthesis |
| G | The jury judges the synthesis |
| H | A real CAD or 3D model is modified and its export verified |
| I | Error learning with a regression test |
| J | Restart continuity of memory and tasks |
| K | Dynamic team assembly |
| L | Security and approval boundaries hold |

## Part 24 — non-negotiable principles

1. Preserve working systems.
2. Never reduce the app to a plugin.
3. Paperclip never owns the design intelligence.
4. No isolated agents without shared context.
5. No duplicate skills.
6. No single dominant design philosophy.
7. No premature copying between proposals.
8. No blind combination of ideas.
9. Nothing untested is marked complete.
10. No primitive boxes standing in for real geometry.
11. Accuracy before visual appeal.
12. Browser speed is not verification.
13. No unlawful scraping or copying.
14. No uncontrolled self-modification.
15. No exposure of confidential data.
16. No overwriting of another agent's files.
17. No endless debate.
18. No deployment without tests.
19. No self-approval of critical work.
20. Backups, versioning and rollback.
21. A real feature scoreboard.
22. A decision log.
23. Concurrency and cost control.
24. Owner approval for consequential operations.
25. Approved constraints and decisions are preserved.

## Part 25 — deliverables

1. Audit.
2. Architecture.
3. Executive organisation.
4. Departments.
5. Studio taxonomy.
6. Agent capability registry.
7. Agent instructions.
8. Skill registry.
9. MCP registry.
10. Browser research system.
11. Knowledge graph.
12. Paperclip integration.
13. Team assembly.
14. Competition engine.
15. Peer-review engine.
16. Jury.
17. Synthesis.
18. Technical validation.
19. Learning system.
20. App integration.
21. Test suites.
22. Deployment docs.
23. Operational roadmap.
24. End-to-end evidence.

A central scoreboard records each item as Planned, In progress, Implemented, Tested, Verified or Blocked. Planned work is
never marked complete.

## Owner's implementation decisions (same message)

1. **A scalable workforce.**
   - Executives are always available.
   - Department directors are activated as needed.
   - Specialists are on demand.
   - Critics and QA act as required review gates.
2. **Three intelligences, never collapsed into one self-approving agent:**
   - creative (concepts and alternatives);
   - technical (dimensional, construction and software correctness);
   - critical (challenge, compare, find failures).
3. **Knowledge is a first-class product feature.** It is structured, searchable and connected, with source attribution
   and confidentiality controls, and shared across teams. It is not a pile of PDFs or links.
4. **Controlled autonomy.**
   - Agents may research, plan, implement, test and propose on their own.
   - Approval is required for production deploys, destructive file changes, purchases, sensitive account access,
     security permission changes and irreversible project changes.
   - Version control, backups, staged releases and rollback are used throughout.

**First real milestone, and how completion is judged.** An org chart or a screenshot is not proof. The milestone is
done when one working demonstration shows all of this:

1. Several interior designers each create one of three different concepts.
2. Several space planners create alternative layouts.
3. Architects review the plans.
4. Designers challenge one another.
5. The jury scores the proposals.
6. A synthesis agent combines compatible ideas.
7. Technical specialists validate the result.
8. A real model or drawing is generated.
9. QA verifies it.
10. The approved result and its lessons are remembered.

"The goal is not the largest number of agents; it is the strongest coordinated architectural intelligence."
