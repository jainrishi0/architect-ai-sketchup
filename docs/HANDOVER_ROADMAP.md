# Hand-over: roadmap AI4–AI14 (roadmap session, 2026-11-14)

This session is archived. Work continues in the main chat. ARCHITECT AI is 1.1.0; see
[RELEASE_1_1_0.md](RELEASE_1_1_0.md).

## Checklist state

[ROADMAP_CHECKLIST.md](ROADMAP_CHECKLIST.md) has 62 items: 37 done and 25 partial. Every partial row names what is
missing.

| Section | Done | Partial |
|---|---|---|
| AI4, AI5 | 2 | 0 |
| AI6 | 3 | 0 |
| AI7 modelling | 6 | 9 |
| AI8 furniture | 4 | 3 |
| AI9 drawings | 4 | 3 |
| AI10 rendering | 4 | 1 |
| AI11 validation | 4 | 0 |
| AI12 pipeline | 4 | 0 |
| AI13 app | 3 | 1 |
| AI14 improvement | 2 | 2 |
| System-wide | 1 | 6 |

## Open items and what each needs

### Waiting on the owner

**DWG export**

- Needs the ODA File Converter, which the owner is installing (guest download, ODAFileConverter_QT6_vc16_amd64dll.msi).
- After that, wire `documents.export`:
  - look for `C:\Program Files\ODA\ODAFileConverter*\ODAFileConverter.exe`;
  - convert each checked `plan_*.dxf` to DWG with the command line `ODAFileConverter <in dir> <out dir> ACAD2018 DWG 0 1 *.dxf`;
  - re-check that the files exist and their sizes;
  - report "DWG needs the ODA File Converter" when the converter is missing.
- Add a test that skips when it is absent.

### AI7 modelling

| Item | What it needs |
|---|---|
| Curved, floating and cantilevered stairs | New layouts beside `stairs.plan` (its riser loop belongs to CI-001: keep it) |
| Curved roofs | `roofs.py` (CI-001) |
| Corner windows | A change in `cad_house`'s opening model: two walls meeting at a glazed corner |
| Ceiling features in irregular rooms | Every feature needs an orthogonal room (`_orthogonal`) |
| Floor and roof beams | The wall solids rise to the slab, so the wall top must be split off first |
| Layered wall systems | Draw the layers as separate solids (they are quantities only today) |
| Screens and pergolas | `facade.screen` and `facade.pergola` exist but the builder does not place them (no position in the design yet) |
| Facade in words | Belongs to the main session's NL engine |
| Site | CI-001 (`site.py`) |

### Other sections

| Item | What it needs |
|---|---|
| AI8 catalogue gaps | Per-room gaps are listed in the AI8 docs |
| AI8 board choice in the brief | `brief.py` still estimates with the standard carcass thickness, not the chosen board |
| AI9 joinery elevations | Joinery elevations as plan-set sheets |
| AI9 point positions | AC, appliance and geyser points are scheduled but not positioned |
| AI10 render QC | `render_qc.check` is not yet called after each render (the render adapters belong to the main session) |
| AI10 sun studies | No sun-study animation |
| AI13 central assistant | Main session (AI4 NL) |
| AI14 irregular plots | The planner takes rectangular plots only |
| AI14 performance | VRAM and SketchUp responsiveness are not measured |
| Interoperability | IFC has never been opened in a third-party viewer; uploading the model was not done for privacy |
| Assumptions to confirm | Ramp values (Harmonised Guidelines 2021) and wall conductivities are held as assumptions in `ramps.RAMP` and `wall_systems.SYSTEMS` |

## Evidence

**Engine suite**

- 377 green on 2026-11-14 (`engine\.venv\Scripts\python -m unittest discover -s tests`, from `engine/`).
- New tests:

| Area | Tests |
|---|---|
| AI7 | `test_ai7`: SuspendedAndCurvedCeilings, FrenchAndLouvredWindows, Ramps, WallSystems, PlinthBeams, Facade, FacadeInTheBuild |
| AI8 | `test_ai8`: Boards, FrontClearance |
| AI9 | `test_ai9`: electrical, hardware, DXF annotation, DrawingModelConsistency, ElectricalLayout, IfcExport |
| AI10 | `test_ai10`: RenderQC, DetailViews |
| AI12 | `test_ai12`: Memory |
| Stairs | `test_elevations`: the stair sheet |

**SketchUp flow**

- 73/73 checks, including `ai10_scenes` (detail scenes), `interop_layout` and `ai13_navigator`.
- Run it with `tools\selftest_sketchup.ps1 -Runs 1 -Flow tmp\synthetic\house`.
- Pictures are in `tmp/ai10_review` (Detail_-_*.png), `tmp/ai9_review/layout` and `tmp/ai7_review`.

**Benchmark**

- `tools/pipeline_benchmark.py` writes `docs/PIPELINE_RUNS.md`.
- 10 projects were delivered on the new planner, with every planned room built.

**Commits**

d92e7d4, 7a54cca, 1c6d4d3 (my files inside the main session's commit), ca787d3, c7eb090, 54f5edb (1.1.0), 4171e3b.

## Scripts and scratch files

The scratch files are in the session scratchpad
(`C:\Users\RISHIJ~1\AppData\Local\Temp\claude\89e6b751e6f2b01b\b5f3d085-4d79-4d79-8259-964008f9930e\scratchpad`). They are
not needed to continue:

- benchmark folders `bench*`;
- self-test logs `flow*.txt`;
- the `dxf2svg.py` previewer;
- staging helpers `stage3.py` and `stage4.py`.

## Traps

- **Shared git index.** A plain `git commit` takes everything staged. Commit with `git commit -- <paths>`, or stage
  shared files as HEAD plus your own edits (`git hash-object -w` and `git update-index --cacheinfo`). Zero-context
  (-U0) patches landed in the wrong places.
- **Zombie SketchUp.** pid 47740 is a dead SketchUp that cannot be killed. `selftest_sketchup.ps1` ignores processes
  under 50 MB.
- **Install load check.** `build_rbz --install` runs a load check in its own SketchUp. That SketchUp may still be
  closing when the self-test starts; retry once.
- **Engine edits during a SketchUp run.** Don't edit `engine/architect_engine` while a SketchUp run uses the engine:
  it reloads modules mid-run.
- **Room outlines.** Planner room outlines can split under `buffer(-100)` into a MultiPolygon. Take the largest
  part (as `documents.electrical_points` does).
