# ARCHITECT AI 1.1.0 (2026-11-14)

1.1.0 follows 0.3.0. It contains the AI4 to AI14 roadmap as built and tested so far. Each item's status is in
[ROADMAP_CHECKLIST.md](ROADMAP_CHECKLIST.md), and nothing there is marked Done without a test or a recorded check.
This version is not the whole roadmap: 37 of its 62 items are done and 25 are partial, and every partial item names what is
still missing.

## Evidence for this version

- **Engine suite:** 377 tests, all passing on the shared tree on 2026-11-14. Two pipeline tests failed on a fault
  found in that run (a split room outline in the electrical layout); they pass after the fix.
- **SketchUp flow self-test:** 73 of 73 checks passed (`tools/selftest_sketchup.ps1 -Flow tmp/synthetic/house`).
  The extension loaded, the engine started, the house was built, and the AI4 to AI13 steps ran. SketchUp quit
  cleanly and the engine stopped.
- **Benchmarks:** 10 projects delivered through the whole pipeline (`docs/PIPELINE_RUNS.md`): 1–4 BHK, a larger
  residence, a duplex, a villa, a narrow-plot house, a reference-image project and a custom-furniture project, with
  times and peak memory.
- **Independent review:** the AI7–AI14 changes were reviewed by a reviewer agent, and its findings were fixed.
  These included the hinge sweep, obstacle outlines, memory tests, tolerances, the PNG reader and test guards.

## What is new since 0.3.0 (roadmap session, 2026-11-14)

- **AI7 modelling**
  - Grid (600 x 600), linear metal and barrel-vault ceilings; lights are fitted to a suspended ceiling.
  - French windows (divided lights) and louvred windows (turning blades).
  - Ramps at 1:12 with landings and handrails.
  - Layered wall systems with U-values and per-layer quantities.
  - Plinth beams.
  - Facade elements: coursed stone or brick cladding cut round openings, fins, louvres in place of chajjas, a
    jaali screen, an entrance canopy and a pergola, with the design's `facade` building them per side.
  - The plan sheet draws the stair type that is built (spiral, L, straight).
- **AI8 furniture**
  - Board materials and stock thicknesses (BWP, BWR, MR, MDF, HMR, HDF, particle board, solid wood and
    finishes), chosen per piece and checked.
  - Every shutter's swing and drawer's pull-out checked against the room (rule CLR-003).
- **AI9 documents**
  - Electrical points and hardware schedules.
  - An electrical layout on each DXF plan.
  - The structural grid, level, north arrow, scale bar and legend on the DXF plans.
- **AI10**
  - Automatic render quality control: blank, size, exposure, highlights, shadows and grain.
  - Detail close-up cameras made into SketchUp scenes.
- **AI11:** every written plan is read back and matched to the model.
- **AI12:** the delivery package includes an IFC4 model.
- **AI13:** a floor and room navigator in the panel.
- **AI14:** engine memory per pipeline task; villa and narrow-plot benchmarks.
- **Interoperability**
  - IFC4 export: spatial structure, spaces, and elements as B-reps; re-read and checked.
  - A LayOut document of the AI scenes: one A3 page per scene.

Other sessions' work also ships in 1.1.0:

- The CI-001 planner, roofs and drainage, construction details, and the site (boundary, gates, drive, steps, lawn).
- The AI4 natural-language design engine (`design_nl`).
- The load check before install.

Their commits describe it.

## Known gaps in 1.1.0 (full list in the checklist)

- **The pipeline still drafts with the old solver.** With the new planner's plans, the builder closed only some
  rooms. A fix by the CI-001 session is pending. After it lands, the pipeline switches back and the benchmark is
  re-run.
- **DWG export** waits for the ODA File Converter, which the owner is installing. LayOut and IFC are done. IFC has
  not been opened in a third-party viewer.
- **Not built yet:**
  - curved, floating and cantilevered stairs;
  - curved roofs;
  - corner windows;
  - irregular plots;
  - irregular-room ceiling features;
  - floor and roof beams.
- **Not built by the house builder yet:** screens and pergolas.
- **Not wired yet:**
  - render quality control is not called by the renderers;
  - sun-study animation;
  - VRAM and SketchUp responsiveness measurement.
- **Values to confirm:** ramp and wall U-values are values to confirm against their sources.
