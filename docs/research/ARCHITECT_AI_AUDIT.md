# ARCHITECT AI audit for the FurniMaker manufacturing-engine and SUAPP-absorption directive

Date 2026-11-22. Read-only audit. Evidence is `file:line` relative to `extension/architect_ai/` (Ruby, JS, HTML), `engine/architect_engine/` (Python) or the repo root. Python furniture tests were run (results in section 5). Ruby/SketchUp tests were not run (they need SketchUp).

## 0. Summary

ARCHITECT AI holds **two parallel furniture/casework engines** that do not share code:

- **A. Python generator engine** (`engine/architect_engine/furniture/`, about 5,000 lines): a spec with provenance, panel-built casework, beds, sofas, tables, 71 library templates, a cutting list and BOM, and a joinery count. The tree goes to SketchUp through `builder.rb` as static groups. It is the "Furniture Studio" and Room Generator backend.
- **B. Ruby procedural engine** (`procedural/`): casework with Dynamic Components, a manufacturing module with System-32 drilling, nesting on 2440 x 1220 sheets, edge-banding totals and one DXF per panel, a kitchen, shapes, modifiers, patterns. It is reached only through MCP `proc_*` tools, the Extensions menu test/showcase and benchmarks. **It has no panel or Furniture Studio button.**

FurniMaker (photo to model) is a third path: mesh (TripoSR/TRELLIS.2), design (vision model + `Procedural::Furniture.bench` / `occasional_table`), parametric (route into engine A). Its own doc says the mesh "is a surface, not construction" (`docs/FURNIMAKER.md:~262`).

SUAPP-style modelling tools: **none exist as interactive tools**. There is no `Sketchup::Tool` subclass anywhere (only `ToolsObserver`, `workspace.rb:12`). Everything is a panel button or an AI command that builds a whole object. The recon (`replica/features.csv`, 23 rows) covers only FurniMesh/AIM (photo-to-model), not SUAPP's modelling toolset.

## 1. Existing functionality per module

| Module | What exists (evidence) |
|---|---|
| `furniture/spec.py` | `Spec` with provenance sources user > style > project > standard > design > assumed (`spec.py:13`); `assume()` list (`:84`); standards preset `standards/india.json` only (sheet 2440 x 1220, 15 % wastage `:8`; carcass 18, back 8, drawer side 12, bottom 6 `:6-7`; plinth 100, setback 50, shutter gap 3, max shutter width 600, hinge rule by height `:16-18`). |
| `boards.py` | Board catalogue with Indian standards, moisture class, stock thicknesses and density: BWP/BWR/MR ply, MDF, HMR, HDF, particle, solid wood, veneer, laminate, acrylic, glass (`boards.py:15-38`); `select()` chooses carcass/shutter/back board, wet location defaults to BWP (`:60`). |
| `parts.py` | `board()` makes a panel with cut length/width, thickness, edge banding visible/hidden in metres (`parts.py:53-74`); 1.5 mm eased edge on every board (`:17`); `leg()` 8 styles (`:84`); `handle()` bar/knob/profile/none (`:147`); `cushion()`/`upholstered()` crowned parts (`:114`, `:137`); `key()` dedupes identical parts into one SketchUp definition (`:26`). |
| `casework.py` | One cabinet engine: wardrobe, dresser, bedside, TV unit, kitchen base/wall, bookcase (`:289-391`). Carcass, 8 mm back, plinth with setback (`:116-117`), partitions, adjustable shelves, hanging rod, drawers with side/back/bottom boxes and runner pair (`:249-285`), shutters with 3 mm gap (`:95`, `:209`), hinge count by rule (`:199-211`), hinge plates modelled on the carcass face (`:219`), handles (`:229-233`), `motion` metadata for door swing 95 degrees and drawer slide (`:237`, `:285`). Section types: hanging, hanging_drawers, shelves, drawers, open (`:12`). |
| `joinery.py` | Touching boards become joints by role: cam-lock (minifix) + dowel per 400 mm, shelf pins, back screwed at 150 mm, drawer-box dowels per 150 mm (`joinery.py:8-13`, `:71-78`); `exploded()` static exploded tree (`:88`). |
| `schedule.py` | Cutting list grouped by part/material/size, material totals, edge-band totals, hardware, upholstery foam/fabric (`schedule.py:13-58`). Sheets = area x (1+waste) / sheet area, "nesting not optimised" (`:46-49`). |
| `table.py`, `bed.py`, `sofa.py` | Dining table (rect/round/oval), desk, coffee table, office chair, dining chair (`table.py:20-226`); beds platform/upholstered/storage/shelf with 8 headboards (`bed.py:10-11`); straight, L, curved sofas (`sofa.py:63-99`). |
| `lib_a..lib_d`, `library.py`, `lib_core.py` | 71 templates (docs/TODO_OWNER_2026-11-15.md:53) across living, bedroom, kids, dining, kitchen, bathroom, office, hallway, prayer, outdoor, entertainment, lighting; template x style x 3 variants x size presets = 3,759 items; registry in `lib_core.py:24-49`. |
| `brief.py` | Text brief to spec ("2400 wide wardrobe with three shutters...") with questions, assumptions, 3 alternatives; refuses unsound values (`brief.py:1-30`, `:105`). |
| `catalog.py` | Single `generate()` entry (`:181`); `_validate()` checks watertight closed meshes, size, face budget per LOD (`:63`); `variations()` (`:171`). |
| `fixtures.py`, `styles.py`, `finishes.py` | Toilet, vanity, lamps, plants, mouldings, niche wall, wainscot (`fixtures.py`); styles as construction rules per group (`styles.py:1-10`); flat colour + PBR finishes, OpenCutList dictionary (`finishes.py:128-193`). |
| `furniture_studio.rb` | Actions: catalog, brief (with exploded view beside the item, `:101`), design, variations, selected-load, update (regenerates and replaces, one undo, `:157-176`), schedule table and CSV export (`:185-234`). Items carry `spec` and `schedule` attributes (`:62`). |
| `builder.rb` | Applies operations in one `start_operation` (`:13`); writes `motion` JSON attribute (`:249`); OpenCutList material dictionary (`:91-98`); PBR (`:132`). |
| `procedural/casework.rb` | 18 mm carcass, 6 mm back in an 8 mm groove, plinth, drawer boxes on runners, shutters on 35 mm cups; every part is a group with `ai_part` record (part, board, thickness, length, width, grain, band) (`casework.rb:1-18`); **real Dynamic Components** for hinge and slide (`:14`, `:27-44`); `cut_list` (`:216`); `explode` (`:232`). |
| `procedural/manufacturing.rb` | Panels from the model, machining from the assembly: hinge cup bores, mounting plates, shelf-pin holes at System 32 (37 mm from front, 32 pitch), cam/dowel at joints, back grooves, handle and runner holes (`:3-8`, `:65`); **guillotine nesting with kerf 4 mm, trim 10 mm, grain kept** (`:16-17`, `:168`); banding (`:211`); DXF per panel with layers by diameter/depth (`:231`) read back (`:252`). |
| `procedural/kitchen.rb` | Modular kitchen: layout runs, worktop with booleans, sink/hob/hood/tap, LED, splashback, NKBA check (`kitchen.rb:1-10`, `:511`). |
| `procedural/furniture.rb` | Dining table/chair, sofa, armchair, coffee/side table, lamp, rug, bench (scroll arm, lofted body), occasional table, decanter set (`furniture.rb:58-473`). Used by FurniMaker design route and Room Generator (35 call sites). |
| `procedural/shapes.rb`, `mesh.rb`, `modify.rb`, `patterns.rb` | Extrude, revolve, sweep with miter, skin (`shapes.rb:30-78`); mesh class; subdivide, bend, twist, taper, displace, array linear/grid/radial/along, solidify, boolean (`modify.rb:12-228`); moulding, fluted panel, channel tufting, herringbone, slat screen, coffered ceiling (`patterns.rb`). |
| `procedural/exchange.rb`, `drawings.rb`, `tools.rb` | Export IFC/DAE/OBJ/FBX/STL/DWG/DXF/3DS with validation (`tests.rb:503`); section slice/hatch/dimension/sheets (`drawings.rb`); 10 allow-listed MCP tools: cabinet, shape, pattern, moulding, stair, opening, furniture, kitchen, cut_list, check (`tools.rb:147-286`). |
| FurniMaker (`furnimaker.rb`, `furnimaker/*.py`, `ui/furnimaker.html`) | Mesh route: border/SAM cut-out, TripoSR (20 s) or TRELLIS.2 textured (6-7 min), Taubin smoothing, decimation, Lab-cluster material regions, resize by stretch (`furnimaker_mesh.py:25-485`, `furnimaker.rb:371`). Design route: qwen2.5vl chooses style from fixed options, Lab colours from pixels, rebuild with edits (`furnimaker_design.py:218`); covers **benches and side tables only**. Parametric route into engine A. Save to model library by kind (`models.rb:18`, `:178-191`). Render and compare (`tools/photo_match/`, score gate). |
| Library (`models.rb`, `assets.rb`) | Folder per kind (`KINDS` 24 kinds, `models.rb:18`), cached index of w/d/h/faces by mtime and bytes with `INDEX_V = 6` (`:59`, `:329`); asset panel with rooms/categories; owner `.skp` models. |
| Docs state | `FURNIMAKER.md` (264 lines) current; `COOHOM_GAP_ANALYSIS.md:164,273` lists "Custom furniture shop drawings: plan, front, side, section, cut list for FurniMaker and joinery items" as **missing**; `TODO_OWNER_2026-11-15.md:67-69` lists drawing intelligence incl. joinery details as open; `HANDOVER_ROADMAP.md:59` "AI9 joinery elevations" open. No "Soon" label found in `ui/*.html`; `panel.js:3379-3524` tracks tool tiles that report "Not built yet" at runtime (`G.soon`). |

## 2. FurniMaker and Furniture Studio in depth

### Categories (engine A, `catalog.py:11`, `styles.py:5-7`)
sofa_straight, armchair, sofa_l, sofa_curved, bed, wardrobe, bedside, dresser, tv_unit, kitchen_base, kitchen_wall, dining_table, dining_chair, desk, coffee_table, bookcase, office_chair; plus library templates (`lib_a..d`) and fixtures. Catalog is called with 4 keys: templates, styles, finishes, lods.

### Construction features: real, partial, absent

| Feature | Verdict | Evidence |
|---|---|---|
| Panels with cut size | Real (engine A and B) | `parts.py:53-74`, `casework.rb:18` |
| Board thickness / material system | Real catalogue and selection by role; only India standard | `boards.py:15-60`; `india.json` only file in `standards/` |
| Joinery (cam/dowel/screw) | Counted from touching geometry, **not modelled**, no drilling in engine A | `joinery.py:71-78`; schedule line is "not modelled" (`casework.py:241`) |
| Dowels, screws | Counted. Real **hole positions** exist only in engine B | `manufacturing.rb:65-168` |
| Hinges | A: 12 x 50 x 45 mm plate boxes, count by height rule, skipped when no clear spot (`casework.py:26-28`, `:219`); no cup, no overlay/inset type, no hinge-edge model. B: cup bores 35 x 13 and plates | `manufacturing.rb:4` |
| Drawer slides | A: chrome box runner pair, length rounded to 50 mm (`casework.py:275-279`). B: runner holes | `manufacturing.rb:4-6` |
| Edge banding | Real metres, visible vs hidden, per edge (`parts.py:67-70`; `schedule.py:36-50`); no banding thickness, no per-edge material, no 0.8/2 mm distinction. Wardrobe test shows hidden = 0.0 m (generated 2400 x 2400 x 600) | run, section 5 |
| Shutter gaps | Real (3 mm, `casework.py:95`, `:209`), hard-coded per preset; no inset vs overlay |
| Plinths | Real recessed plinth (`casework.py:116-117`), adjustable legs only scheduled |
| Handles | bar/knob/profile/none (`parts.py:147`); no handle catalogue with hole spacing, no jig/drill data in A |
| Profiles | Eased 1.5 mm edge on boards only (`parts.py:17`); mouldings/sweeps in B (`patterns.rb:19`, `shapes.rb:78`) |
| Curved parts | Curved sofa and curved headboard, lofted bench (`sofa.py:99`, `bed.py:11`, `furniture.rb:209-300`). Curved **panels** (bent ply, kerf-cut, radius edge banding) absent |
| Grain direction | A: none in BOM (`parts.py:67` has no grain). B: `grain` on parts and nesting respects it (`manufacturing.rb:166`) |
| Solid-wood joinery (mortise/tenon, dovetail) | Text assumption only (`table.py:3`, `:86-94`, `:126`) |

### Parametric resize
- **A:** parameters live in the spec; "update" re-runs the generator and replaces the group, one undo (`furniture_studio.rb:157-176`). Real regeneration (proportions re-derived), not scaling. Edits to an individual part in SketchUp are lost on update. No selection of a single panel to change its thickness or material that re-cascades.
- **B:** `cabinet(... bays:, plinth:, t:, gap:)` rebuilds from arguments (`casework.rb:89`); DC attributes only animate doors/drawers, not resize.
- **FurniMaker:** design route rebuilds at new size (re-proportioned), mesh route stretches (`FURNIMAKER.md:32`, `furnimaker.rb:371`). `keep_sides` keeps untouched dimensions exact (`furnimaker.rb:349`).
- Generation speed is not a problem: wardrobe LOD 1 0.04 s, bed LOD 3 0.28 s / 20,452 faces, sofa LOD 3 0.41 s / 17,928 faces (timed, section 5).

### Cut list / BOM / optimisation / hardware schedule
- A: cut list and BOM per tree (`schedule.py`), CSV export in the panel (`furniture_studio.rb:225-234`). Sheet count is area-based with 15 % wastage; **no nesting** (`schedule.py:46-49`).
- B: real guillotine nesting with kerf/trim/grain (`manufacturing.rb:168`) and banding totals (`:211`); not connected to A's panel or CSV.
- Hardware schedule is free text strings ("Concealed hinge 35 mm, soft-close") with qty and basis (`parts.py:77`). No hardware catalogue (brand, SKU, drilling pattern, load rating, price).
- **Double counting risk:** `casework.py:241` schedules "Cam-lock + dowel set" as an estimate (4 per joint; 52 on the test wardrobe) while `joinery.py:78` calculates a different count from real joint lengths.

### CNC / DXF
- A: none. B: per-panel DXF with drill layers by diameter and depth, grooves, edge bores, read back (`manufacturing.rb:231-269`). No G-code, no CNC post-processors, no Biesse/Homag/ISO/CIX output, no labels, no QR, no DXF nested sheets.

### Drawings and exploded views
- A: static exploded tree beside the item (`joinery.py:88`, `furniture_studio.rb:101`), only for the brief route.
- General drawings: `drawings_ai.rb` (room plan/elevation/section from model, furniture only as bounds `:29-35`) and `procedural/drawings.rb` (slice, hatch, dimension, marker). **No per-piece shop drawing** (plan, front, side, section, hardware table). Confirmed missing in `COOHOM_GAP_ANALYSIS.md:164`.
- `motion` attribute stores door/drawer kinematics (`builder.rb:249`), read by `motion.rb:11`; real DC attributes only in B (`casework.rb:27-44`).

### Library structure and versioning
- Model library: folders by kind, cached index with schema version `INDEX_V = 6` (`models.rb:329`). No per-model metadata (author, licence, version, parametric source, units), no semantic versioning of templates, no migration of saved specs when a generator changes (the spec stores `template` and params only, `furniture_studio.rb:62`).
- Generated template library: static registry in code (`lib_core.py:24`), not user-extendable at runtime.
- "Save to the model library" stores the SketchUp component, **not its spec**, so a saved FurniMaker piece loses parametric editing (`furnimaker.rb`, `models.rb:178-191`).

### Photo-to-model routes
Mesh (TripoSR/TRELLIS.2), design (vision options, bench and side table only), parametric. Cut-out by SAM or border walker, never downloads (`FURNIMAKER.md:36`). The owner's own scores for the design route are 6.5 / 10 bench, 5.5 / 10 table (`FURNIMAKER.md`, "Reviews (2026-11-13)"). The mesh route is a surface with no parts, thickness or joinery.

### Tests (see section 5)
Python: `test_furniture.py` 11 tests (59 s), `test_furniture_geom.py` 3, `test_furniture_library.py`, `test_ai8.py` 14 (boards, brief, joinery), `test_casework_motion.py`. Ruby inside SketchUp: `procedural/tests.rb` (benchmark F manufacturing at `:1095-1139`), `selftest.rb` (3,010 lines). FurniMaker has `furnimaker_checks` in the procedural self-test and `tools/photo_match/test_photo_match.py`.

## 3. Missing or weak

### Missing modules
1. **Interactive modelling tools (SUAPP-style).** No `Sketchup::Tool`: no "make panel from selected face", draw-a-panel-with-thickness, pull panel, drill/dado/rabbet on a selected edge, mirror/align/array of parts by click, drag-a-door-open, hinge/slide place-on-selection, face-to-board conversion, connector tool. Only whole-object generators.
2. **Per-piece shop drawing generator** (plan, front, side, sections, joinery detail, dimension, cut list table on one sheet).
3. **CNC output** beyond DXF: no machining CIX/G-code, no labels, no nested-sheet DXF, no operation order.
4. **Hardware database** (hinge types, slides with length/load, cams, handles with pitch, drilling patterns).
5. **Materials/board system** beyond India: only `standards/india.json`; no thickness-per-material override UI, no grain, no veneer/lipping rules.
6. **Costing** (BOM has no price; `boq.py` is 37 lines of room BOQ).
7. **Spec-preserving library** (components saved with their spec).

### Weak implementations
- Hinge = plate box, not a cup hinge (`casework.py:219`). Drawer slide = box (`:276`).
- Board nesting absent in the engine that drives the panel (`schedule.py:49`).
- Grain missing in engine A.
- Wardrobe test: edge_band_hidden = 0.0 m on every material (no hidden-edge banding rule), so total banding under-counts for workshops that band all edges.
- Design route supports two kinds only; mesh route output is not editable.
- Solid-wood and upholstery frames are "assumed" text, not modelled (`table.py`, `schedule.py:57` `frames_not_modelled`).
- Curved panels, bent laminations, radius edge banding, veneer matching are absent.
- Shutter style fixed to flush slab at preset gap; no profiled (shaker/raised panel), glass-frame, louvre, sliding or folding doors in engine A (glass doors exist only as library helper `lib_core.py:231`).
- Dynamic Components: only engine B writes `dynamic_attributes`; engine A stores a custom `motion` JSON attribute (`builder.rb:249`), so A's items are not DCs and do not animate in the Interact tool.
- Observers: only app and selection observers (`main.rb:61`, `inspector.rb:872`); no entities/instance observer to keep parametric items in sync when the user edits.
- Undo: operations are wrapped (`builder.rb:13`, `furnimaker.rb` 4 `start_operation`) and replace is merged into one step. Good.
- Update loses manual edits (regeneration).

### Duplicate systems
- **Casework engine twice:** `furniture/casework.py` vs `procedural/casework.rb` (different part naming, different hinge and runner models, different DC/motion approach, different cut lists). Same for sofa, dining table and chair (`furniture/sofa.py`, `table.py` vs `procedural/furniture.rb`), kitchen (`casework.py:330-350` vs `kitchen.rb`), moulding (`fixtures.py:286` vs `patterns.rb:19`).
- Three more furniture generators in Python: `ai4_furniture.py` (439 lines), `bedroom_furn.py` (1,186 lines), `interior.py` (263 lines); all import `furniture` but add their own pieces.
- Two cut lists: `schedule.py` (from tree) vs `Casework.cut_list` (`casework.rb:216`) plus `Manufacturing.panels` (`manufacturing.rb:22`).
- Three geometry kernels: `furniture/geom.py` (`Mesh`, `box`, `lathe`, `extrude`), `procedural/shapes.rb` + `mesh.rb`, and `furnimaker_mesh.py`.
- Photo reading in two Python modules (`design_reader.py`, `room_design.py`) and `ai_design.py`, `vision.py` in the engine.

### Performance
- Not a bottleneck in generation (section 5 timings). `test_furniture.py` takes 59 s for 11 tests, mostly many generations at LOD 3.
- Heavy paths: TRELLIS.2 6-7 min (`FURNIMAKER.md`), `Models.catalog` re-measures on mtime (`models.rb:59`), `Builder` builds groups from Python JSON trees; Python process per job through `Jobs.run`.
- Face counts at LOD 3: bed 20,452, sofa 17,928; no LOD or proxy toggle after placement.

### Geometry weaknesses
- Watertight closed-mesh check exists (`catalog.py:63`, `geom.py:288`) and is enforced; boards have 1.5 mm eased edge (`parts.py:17`).
- No true bevel/radius control per edge, no tapered-edge profiles, no router profiles on solid-wood edges.
- Mesh route clean-up is smoothing and decimation, not reconstruction into planes; quality is TripoSR's.
- Hand-rolled `rounded_box` crowns instead of SketchUp's native curves.

### UI/UX
- No "Soon" string in `ui/*.html` or `panel.js` (only runtime `G.soon` "Not built yet" tooltips for unavailable tool tiles, `panel.js:3392`, `:3524`). No dead "Soon" button found.
- FurniMaker buttons are disabled until a photo exists (`furnimaker.html:76-101`), as intended.
- The Furniture Studio panel (`panel.html` `fs-*` ids) has no manufacturing outputs (no nesting, DXF, drawing, exploded toggle). Manufacturing exists only for tests and AI tools.
- Edit workflow is global (form + regenerate); there is no on-model part editing.

### SketchUp integration
- Attributes: `ai`-style dictionaries on items (`furniture_studio.rb:62`), parts (`builder.rb:156-171`). Engine B writes `ai_part` per part (`casework.rb:13`).
- Dynamic Components: engine B only (`casework.rb:14`, `:27-44`); A uses non-standard `motion` JSON (`builder.rb:249`, `motion.rb:11`).
- Observers: no instance/entity observers on furniture.
- Classifications: `classify!` exists in exchange for IFC (`exchange.rb:29`), not used for furniture BOM.
- OpenCutList: material dictionary written (`builder.rb:91-98`, `docs/integrations/OPENCUTLIST.md`), "material-specific thickness lists" listed as next.

## 4. Shared-service status

| Layer | Status |
|---|---|
| Geometry | **Duplicated** (3 kernels, section 3). |
| Parametric | **Two engines** (spec-driven regeneration in A, argument-driven rebuild in B). |
| Library | **Two plus**: generator registry `lib_core.py`, owner `.skp` library `models.rb`, asset store `assets.rb`. They meet only in Room Generator/assets panel. |
| Materials | `finishes.py` is the declared single list (`materials.py:1` says "ONE list for rooms and furniture"), but Ruby has `style.rb`, `Assets` finishes, `Procedural::Tools.mat` (`tools.rb:131`) and `casework.rb` material slots. |
| Hardware | **No layer.** Strings in `parts.py:77`, quantities in `joinery.py`, drilling in `manufacturing.rb`. |
| Units | Engine is mm throughout; Ruby `Units` module with project unit; mm parsing re-implemented in `brief.py:33`, `piece_edits.py:54`, `plan_edit.py:77`, `coohom_plan.py:36`, `validate.py:6`, `furnimaker.rb:71` (`size_mm`). `docs/UNITS.md` describes the intent. |
| Validation | `catalog.py:63` (meshes, size), `validation.py` (509 lines, plan rules), `validate.py` (input), `Procedural::Validate` (`core.rb:52`) and `Kitchen.check` (`kitchen.rb:511`). Not one layer. |

## 5. Tests

- Python (from `engine/`): `PYTHONPATH=. python tests/<file>.py`. 71 files in `engine/tests/`. Run today, all pass:
  - `test_furniture.py` 11 tests OK (59 s)
  - `test_furniture_geom.py` 3 tests OK
  - `test_furniture_library.py` OK (templates by room: living 11, dining 6, kitchen 6, bedroom 14, any 12, outdoor 4, study 6, bathroom 7)
  - `test_ai8.py` 14 tests OK (boards, brief, joinery)
  - `test_casework_motion.py` 1 test OK
- Timing probe (engine A, LOD 1 / 3): wardrobe 0.04 s / 0.07 s (29 / 45 cut lines, 7 hardware lines); bed 0.02 s / 0.28 s; dining table 0.00 s / 0.02 s; straight sofa 0.01 s / 0.41 s.
- Photo match: `tools/photo_match/test_photo_match.py`, `score.py`; `tests/copilot_eval/`.
- Ruby / SketchUp (not run here): `extension/architect_ai/selftest.rb` (3,010 lines, via `tools/selftest_sketchup.ps1`), `procedural/tests.rb` (1,798 lines, Extensions menu; benchmark F manufacturing `:1095`), `procedural/benchmark_furniture.rb`. `tools/check_load.rb` and `build_rbz.py --install` load-check the extension.
- Coverage gaps: no test that a saved FurniMaker model keeps its spec; no test comparing engine A and B cut lists on the same cabinet; no DXF/CNC output test for A; no regression of the design route against fixture photos beyond the owner's manual scores.

## 6. Top gaps ranked by professional impact

1. Merge the two casework engines (A and B) into one parametric construction kernel.
2. Hardware database and drilling (hinges with cups, slides, cams, dowels, handles) with real machining on every panel in the panel-driven engine.
3. Panel optimisation (nesting) and per-sheet output in the Studio panel.
4. CNC/DXF/CIX output and labels from the Studio, not only from tests.
5. Per-piece shop drawings (plan, front, side, section, details, BOM table).
6. Interactive SUAPP-style tools (`Sketchup::Tool`): panel-from-face, drill, dado/rabbet, connectors, align, mirror.
7. Grain direction, edge-band spec (thickness, per edge) and hidden-edge rules in the BOM.
8. Dynamic Components everywhere, plus entity observers for live parametric edits (resize handles, part edits).
9. Library that stores spec + version + licence + units; migration when generators change.
10. Door and front systems: inset/overlay, shaker/profiled, glass, sliding, folding, louvre.
11. Multi-standard boards (metric EU, imperial US) and per-material thickness/stock in a UI.
12. One shared service layer: geometry, units parsing, materials, validation.
13. Curved panels, bent laminations, radius edge banding, router profiles.
14. FurniMaker design route beyond bench and side table; mesh route to parts (planar segmentation).
15. Costing and BOM pricing, purchase lists.
