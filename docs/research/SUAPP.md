# SUAPP ecosystem: clean-room competitive inventory (for ARCHITECT AI)

Date: 2026-11-22. Method: public web pages only (no sign-in, no paid content, no downloads, no installers, no decompiling). Pages were read through a page-to-text fetcher whose summaries were produced by a small model, so wording is paraphrased and a few fields (e.g. "Not specified") may reflect the summariser, not the site. Anything marked **(inferred)** is my reasoning, not a published fact.

## 0. Reading guide and honest caveats

- Sources (all public):
  - Plugin library (English): https://www.suapp.com/en/list/1 ... /en/list/51 (51 pages; 50 pages x 10 + 1 = **501 plugin entries**). Category pages https://www.suapp.com/en/category/1..10, /32. Detail pages e.g. https://www.suapp.com/en/plugin/567 (HouseLayout Elf), /568 Road Elf, /569 Makeface Elf, /570 Selection Elf, /571 CleanUp Elf, /572 Material Elf, /574 Sunlight Elf, /551 SUAPP AIM.
  - Home page (Chinese, translated): https://suapp.com ; membership page: https://www.suapp.com/member (no prices shown to logged-out users).
  - AI site: https://suapp.ai (pages /aim, /air, /aia, /ait, /aic, /aif, /member, blog https://suapp.ai/blog/article-32-1.html). Elf site: https://suappelf.com.
  - Listings: https://sketchucation.com/plugin/2807-suapp_aim (HTTP 403 to my fetcher; seen only in search snippets), /2777-suapp_aic, /2918-suapp_ait. Rhino AIM: https://www2.food4rhino.com/en/node/4820 (seen in search only). Third-party write-up: https://dev.to/futureform_lab/suapp-aim-is-one-of-the-most-useful-ai-technologies-for-architecture-landscape-interior-design-3id7 (marketing-style; its statistics are unverified).
  - Not reachable: www.sketchupbbs.com (DNS failure), Bilibili article cv44739816 (captcha page), Extension Warehouse listing (no SUAPP hit found in search). YouTube/Bilibili tutorial descriptions were not retrievable by this fetcher; tutorials are only referenced from plugin pages.
- **Tool count.** The public SUAPP library lists **501** plugins. The "300+ tools" claim was not found on any page; the home/member pages say "over a thousand functions" (Chinese: 上千功能, exact number not given). The 501 entries are a mix of SUAPP-original tools (Elf series, SUAPP AI plug-ins, "SUAPP Dimension Tool", "SUAPP Lines to Lane Lines"), commissioned/bundled-looking sets (NT, MAJ, Curic, T2H, LSS, VBO, 1001bit, CLF, S4U) and a large number of long-standing community plugins by Fredo6, TIG, Eneroth, Sdmitch, Chris Fullmer and others, re-hosted and installed through the SUAPP client. **Whether each is a wrapped copy, a licensed redistribution or a re-implementation is not stated publicly (inferred: wrapped/redistributed, since names, versions and descriptions match the community originals).** I did not verify licences of the originals.
- Per-tool detail. The library publishes one sentence per tool (plus version and category). A detailed manual exists only for the Elf series and AI products. So for the other ~490 tools the fields "individual features / workflow / inputs / outputs / dependencies / limitations / build-better" are given **per category (inferred from the one-line description and from how the same class of tool normally works)** in each category preface, and the tables carry name, version, purpose/features as published, and origin. Per-tool columns that are inferred are marked.
- Version numbers like 2004-2013 dates (e.g. "Dispatchobjects 2004.10.14") are legacy Ruby scripts; whether they still run on SketchUp 2025/2026 is not stated (inferred: some may not; SUAPP's own listing claims "SketchUp 6 to 26" for the Elf tools).
- Star (★) in tables = high professional value for ARCHITECT AI (my judgement). Origin tags: SU = SUAPP original, F6 = Fredo6, TIG, ENE = Eneroth, S4U = s4u (Sdmitch/other), CUR = Curic, CLF = Chris Fullmer, MAJ, NT, T2H, LSS (Lss/Skecthup urban), VBO, RS, "comm." = other community author or unknown.
- Categories: The owner's 24 categories were applied to each of the 501 entries once (a single primary category each). Counts are in section 1.

## 1. Count per category (501 library entries + AI products)

(See the table below; counts were produced by a script over this file and re-checked.)

| # | Category | Tool count |
|---|---|---|
| 1 | Modelling and geometry | 26 |
| 2 | Surface and solid | 7 |
| 3 | Furniture and components | 14 |
| 4 | Architectural (walls, stairs, windows, roofs, structure, analysis) | 51 |
| 5 | Parametric | 9 |
| 6 | Drawing and drafting | 20 |
| 7 | CAD utilities (import repair) | 11 |
| 8 | Dimensions and annotation | 20 |
| 9 | Selection and object management | 41 |
| 10 | Transform and align | 41 |
| 11 | Array and distribute | 21 |
| 12 | Boolean | 9 |
| 13 | Face and edge | 48 |
| 14 | Profile and path (Follow Me variants) | 17 |
| 15 | Terrain and landscape | 28 |
| 16 | Mesh editing | 26 |
| 17 | Material and texture | 22 |
| 18 | Scene and camera | 28 |
| 19 | Rendering utilities | 14 |
| 20 | Cleanup and optimisation | 14 |
| 21 | Batch | 3 |
| 22 | Import and export | 15 |
| 23 | Automation and productivity | 10 |
| 24 | AI features | 6 |
| | **Total library entries** | **501** |

Note: AI features = the 6 AI plug-ins listed in the library (AIT, AIM, AIC, AIA, AIL, AIR). AIF (web only) and AIFlow Elf are not library entries. The 7 Elf tools are counted under D (HouseLayout, Sunlight), G (Makeface), I (Selection), O (Road), Q (Material), T (CleanUp). Batch (3) is small because most batch tools were classed by function. Star count (high value): 78.

## 2. Business model, pricing, licence (public data)

| Item | Finding | Source |
|---|---|---|
| SUAPP library client | Windows and macOS "SUAPP client"; a free edition and a "SUAPP Pro" edition are both offered for download; "SUAPP Pro 2026 launched" banner. No feature comparison of free vs Pro published. | suapp.com home |
| Membership for library | "Buy SUAPP now" and "annual membership" links; **no price visible** to logged-out users; "one authorisation unlocks thousands of plugin functions" (marketing). Some sibling products (Inspiration Render / Animation / Intent) have a "forever" purchase option; main SUAPP term unspecified. | suapp.com/member |
| SUAPP AI plans (suapp.ai/member) | Four paid plans, **no free tier**: Basic 99 (3 months, 5,000 credits/month, 500 HD renders/month, AIR web only), Standard 199 (3 months, 10,000 credits, 1,000 HD, adds AIR plug-ins for SketchUp, Rhino, Revit, 3ds Max, Blender, Photoshop, AutoCAD), Pro 279.3 (1 year, 20,000 credits, 2,000 HD, adds AIF, AIM, AIT, AIC, AIA and web versions), Max 559.3 (1 year, unlimited credits/renders, unlimited use of some third-party models, early access). Currency toggle USD/RMB (the page showed no symbol). A search snippet showed "Pro Plan, 1 year $299" (page text differs slightly: 279.3 vs 299.25; verify at checkout). 1 seat per plan. Credits charged for successful tasks only. | https://suapp.ai/member |
| Credit costs | AIR: HD 10, UHD 20, Banana models 30-50, GPT 20-50, Seedream 40-80, edit tools 10. AIC: 10 per image / 20 per four. AIA: 100 per video. AIM: 20 per model; HY3D engine 150-300. | suapp.ai/member |
| Promotions | Black Friday 2026 (10 Nov - 1 Dec): 30% off annual Pro/Max or buy 2 get 1 free; affiliate/reseller programs ("Inspiration Partner"). | suapp.ai |
| Rights | Users keep ownership and a commercial licence to generated images; SUAPP states it does not train on inputs/outputs (per FAQ summary). | suapp.ai/member |
| Rhino AIM | US$99 on Food4Rhino (search snippet; unverified). | search result |
| Login | WeChat QR login, registration, account binding (China-oriented). | suapp.com home |
| Platform | Windows and Mac for Elf tools; "SketchUp 6 to 26" listed compatibility, 2027 support added in 2026 releases. | plugin pages |
| Interface | AI site in 14 languages. | suapp.ai |

Licence model summary: subscription/credit-based cloud AI (inferred: the AI runs on SUAPP cloud GPUs; local tools run in SketchUp Ruby). Library tools: membership-gated plug-in manager (inferred). Selection Elf's page says "limited-time trial" of an official full-feature release.

## 3. SUAPP-original products (non-library)

### 3.1 AI products (suapp.ai)

| Product | Purpose | Features (published) | Inputs | Output | Dependencies | Limitations | Use in ARCHITECT AI | Build better |
|---|---|---|---|---|---|---|---|---|
| SUAPP AIR (v4.1.7 in library) | AI visualisation from the SketchUp view | Basic mode (preset, ~20 s per image) and Canvas mode (project canvases); five input kinds: detailed model, massing model, linework, sketch, doodle; models: in-house "Lingxi", Nano Banana Pro, GPT Image 2, intelligent routing; hundreds of styles; style/collage/material/atmosphere reference galleries; creativity weight; 50+ AI edit tools (inpainting, magic remover, outpainting, enhancer, space lighting, material replacer, person fixer...); specials: Image to CAD, viewpoint shift, "Roam" (navigable 3D from one image), image layers to PSD/PPT, Plan to 3D, panorama render; 8K output; 15-stage workflow (concept to delivery) | Viewport capture or sketch + text/style presets | Raster images up to 8K, panoramas, CAD (claimed) | Cloud GPU, SUAPP account, credits | Diffusion output is not geometry-accurate (inferred); credits cost; no free tier; no price per image under Max | Optional AI preview next to the real renderer: send view + depth/segmentation, never replace the real model | Keep ARCHITECT AI Render as truth; offer a local-GPU "concept pass" that uses model depth and material IDs (ControlNet-style) so walls/openings stay exact (inferred approach) |
| SUAPP AIM (v1.2.8, 2024-12-23 listing; blog May 2026) | Text/image to 3D | Inputs: text, single image, multi-view set, image+reference; modes Fast / Fine / Part (splits into components); engines: in-house, Tripo, Hy3D; PBR textures (Fast mode) for Enscape/V-Ray/Lumion; mesh optimisation (polygon reduction); colour/material/UV editing; v1.2.6 added Agent-based auto-modelling; v1.2.7 progressive in-place SKP updates; 1.2.8 SketchUp 2027 | Text, images | Textured mesh dropped into SketchUp | Cloud, credits (20/model; HY3D 150-300) | Best for single/irregular objects; complex buildings "lumpy" (user review); results vary | Competes with FurniMaker: your local TripoSR/TRELLIS is the free alternative | Add part segmentation to named components, ergonomic size fix, real library match first, UV/PBR from scanned library (per Real Materials rule) |
| SUAPP AIC | Text to concept image | 1,000+ presets in 14 categories; image reference; aspect ratios 1:1...16:9; modes Lingxi / Extreme / ExtremeV2; 4 variants; HD enhance and lossless upscale; hand-off to AIR/AIA | Brief text + presets | Images | Cloud | Generic imagery, not tied to model | Mood-board hub already exists in Architect AI | Tie moods to room program and palette; export as material/lighting targets |
| SUAPP AIA (v2.0.3) | Image/video to motion | Image to video (~3 min), Video Filter (1,000+ styles), start/end frames, camera presets, motion strength, time-lapse, weather, day-to-night, storyboarded multi-shot | Still image, video, prompt | Video | Cloud, 100 credits/video | Resolution/fps/length not published | Low | Real animation from the 3D scene (scene paths) rather than image-to-video |
| SUAPP AIT (v1.0.7) | Chat/agent hub inside SketchUp | NL orchestration of agents; viewport capture; 10+ agents invoked via @: AIR, AIM, AIC, AIA, Standard Assistant (building-code lookup), Image Interpreter, Banana Assistant, GPT Assistant, PPT Assistant, SU Modeling Assistant | Brief, viewport, images | Images, models, decks, text | Cloud | Code answers unverified; generic LLM | High: copilot already on mandate list | Ground code answers in local-jurisdiction rule tables with citations and a checker that reads the model |
| SUAPP AIL (v1.0.1) | Real-time AI render updating while modelling | one-line only | Live viewport | Image | Cloud | undocumented | Medium | Local low-res live preview |
| SUAPP AIF | Canvas/flow workspace (web) | Combine images, drawings, documents, video, models; models include GPT Image 2, Nano Banana 2, Wan 3.0, Gemini Omni, Trellis 2, HY3D; tools: image/view conversion, design analysis, design board, storyboard; workspaces for image/video/3D/PPT/CAD | Project files | Images, video, 3D, drawings, decks | Cloud | No SketchUp plug-in listed | Medium | Node graph tied to the SKP model |
| SUAPP AI "Agent-based auto-modelling" | Part of AIM 1.2.6+ | Agent builds SketchUp geometry; progressive updates to the SKP | Text/image | Native SketchUp geometry (claimed) | Cloud | Quality not verifiable publicly | High | Generate from a program/plan with constraints (walls, levels) and validate against rules |
| AIFlow Elf | Image/model/video from text inside SketchUp | Listed on suappelf.com only; not in the library list; no detail | Text | Image/model/video | Cloud | undocumented | Low | n/a |

### 3.2 Elf series (SU original, Windows+Mac, v1.0.x 2026)

| Elf | Version | Purpose | Features | Workflow | Inputs | Output geometry | Dependencies | Limitations (as documented/inferred) | Use in ARCHITECT AI | Build better |
|---|---|---|---|---|---|---|---|---|---|---|
| HouseLayout Elf (ID 567) | 1.1.2 (2025-12-05; 2.84 MB) | Wall layout from plans | Straight, rectangle, arc walls; continuous drawing; 2D/3D switch; T/L/cross junction auto-merge; parametric door/window/opening components (width, height, sill, frame width) that cut openings and heal on delete; live dimensions; axis control; wall-thickness picking; bottom elevation for multi-storey; one-click CAD floor-plan import (1.0.3); re-edit walls; replace door/window by picking | Choose mode, set thickness (default 240 mm) and height (3000), click points/type length, place openings with Tab input; 2D mode | Mouse/keyboard, CAD plan | Wall groups with openings, door/window components | SketchUp only | Few door/window styles; no import of external components; no cutting through multiple walls (user requests) | ★ Direct competitor to plan-to-3D walls | Use the owner wall standard (230 external / 150 internal), auto-detect rooms and doors from CAD, never move structure, add schedules |
| Sunlight Elf (574) | 1.0.13 | Sunlight-hours compliance | Plan, elevation, shadow, window analyses; sampling-face picking; batch export of analysis images; live update | Set sampling and location, run | Model, location | Analysis images/colour maps | SketchUp | China sunshine-standard oriented (inferred); manual not published | ★ | Add Indian/NBC and international daylight, with climate data |
| Road Elf (568) | 1.0.7 (1.0.8 adds curved roads, listed) | Parametric roads | Draw path, auto road with kerbs/components, junctions, drag to edit | Set parameters, draw | Path | Road components | SketchUp | Few details | Medium | Add lane/footpath/parking, drainage slope |
| Material Elf (572) | 1.0.9 | Material editor | Custom libraries, colour palette from colour, UV editing, random texture mapping, material statistics, segmentation | Select material/faces | Colours/textures | Updated materials | SketchUp | UI failed on SU2023 (user) | Medium | Scanned library with real-world scale |
| Makeface Elf (569) | 1.0.8 | CAD import cleanup + auto faces | De-duplicate lines, rebuild arcs, close gaps, Smart Tolerance (1.0.7), Smart Hollow (1.0.4), DXF/DWG import optimisation | Import CAD then run | DWG/DXF | Faces | SketchUp | User: stalls at 1% | ★ | Region detection with layer awareness |
| CleanUp Elf (571) | 1.0.5 | Model purge | One-click scan, custom filters, traceable | Scan, clean | Model | Cleaned model | SketchUp | Few details | Medium | Report with diff and undo |
| Selection Elf (570) | 1.0.7 | Selection | Select edges/faces/groups/components/text/images; frame/circle/swipe; saved sets; loop/ring edge; length; step | Pick mode | Mouse | Selection | SketchUp | "Limited-time trial" | Medium | Query-based selection by BIM attributes |

## 4. Library inventory by category

Notes for every category below: "Workflow", "Inputs", "Output", "Deps", "Limits", "Build better" are **category-level, inferred** unless said otherwise. Purpose/features column is the published one-liner (paraphrased).

### 4.1 Modelling and geometry (26 tools)

Primitive/shape generators and one-off form tools. Workflow: pick tool, enter parameters or click points. Inputs: numbers, clicks. Output: edges/faces/groups. Deps: SketchUp Ruby API. Limits: ad-hoc shapes, mostly no BIM data. Use in ARCHITECT AI: low, except as primitives for furniture generators. Better: parameter-driven generators that emit named components with materials and real dimensions.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| Img2Contour | 1.0.0 | Extracts outlines from images into wireframes, faces or face-me components | comm. |  |
| NZ Edge To Polygon | 1.0.4 | Polygon from edge length, count, centre | comm. |  |
| Sketch Master | 1.0.0 | 2D/3D freehand lines and PNG collage inserts | comm. |  |
| Raylectron Tools | 1.2.1 | 20+ utility commands: polyhedra, meshes, images, terrain, materials, axes | comm. |  |
| Emboss | 1.1.0 | Offset/push/scale selected faces for an embossed effect | comm. |  |
| Dome Lozenge | 1.3.1 | Parametric triangle-based dome | comm. |  |
| Tax Engineering | 10.1 | 10+ utilities: mechanical parts, lines, faces, groups, materials | comm. |  |
| Ropefall | 1.0.2 | Simulates ropes/cables falling under gravity | comm. |  |
| Draw Whorl | 1.0.7 | Spiral ramps from radii, height, turns, thickness | comm. |  |
| Cylindrical Coordinates | 1.0.0 | Remaps vertices to cylindrical/spiral forms | comm. |  |
| Draw Ring | 1.3 | Mobius rings and twisted bands | comm. |  |
| Polyhedra | 1.2 | Regular polyhedra with parameters | comm. |  |
| SmartSpherify | n/a | Turns an object sphere-like | comm. |  |
| Group PushPull 2D Faces | 0.4 | Push/pull many 2D faces at once, grouped separately | comm. |  |
| Sphere | 1.1 | Standard sphere from quads | comm. |  |
| Bitmap2Mesh | 1.0.2 | BMP to 3D solids by pixel count and height | comm. |  |
| Extrude Line Tool | 2013 | Raises a line to a height | comm. |  |
| Geodesic | 1.4 | Geodesic sphere | comm. |  |
| JointPushPull | 4.4d | Interactive push/pull with live result | comm. |  |
| Teapot | 1.1.1 | Parametric teapot, cups, dishes (render test objects) | comm. |  |
| Rotated Box | 1.3.0 | Boxes by endpoint, auto group/component | comm. |  |
| Wire Tool | 1.4.1 | Wires and catenary ropes between two points | comm. |  |
| Tours | 1.0 | Torus from parameters | comm. |  |
| SuperEllipsoid | 1.0 | Ellipsoid-like components from parameters | comm. |  |
| Image 2 Model | 1.1 | Batch transparent PNG to face-me components | comm. |  |
| Smart PushPull | 0.27 | Push-pull along edge directions keeping original face | comm. |  |

### 4.2 Surface and solid (7 tools)

Solid validity, repair and thickening. Workflow: select group, run check/fix. Input: groups/components. Output: repaired solid groups. Deps: SketchUp solid tools. Limits: repairs only simple faults. Use: high for export/print/IFC quality gate. Better: run automatically before every export and report in plain language.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| Fredo VisuHole | 1.4b | Double-sided holes, inlays, reliefs on solids from templates | F6 |  |
| Fracture | 4.0 | Cuts solids into random cracked fragments | comm. |  |
| FixIt 101 | 1.5.0 | Repairs non-solid geometry: fills faces, merges duplicates, removes internals | comm. | ★ |
| Center of Gravity | 3.1 | Volume, weight, centre of gravity by density | comm. |  |
| SolidInspector | 2.4.7 | Checks solid validity, marks redundant lines/holes | comm. | ★ |
| SolidSolver | 8.0 | Finds and fixes extra edges/faces, gaps, face direction issues | comm. | ★ |
| Shell | 0.3.0a | Adds thickness to surfaces in a group/component | comm. |  |

### 4.3 Furniture and components (14 tools)

Component/group management and a cabinet/panel maker. Workflow: select, convert/replace/manage. Input: selection. Output: components/definitions. Deps: SketchUp. Limits: no furniture library inside SUAPP library list; only Cab and S4U Panel make furniture (inferred). Use: high for component hygiene. Better: real generators per furniture type (no placeholder blocks), library first (Cosmos), ergonomic sizing.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| Eneroth De-DC-ify | 1.0.1 | Converts dynamic components to regular components | ENE |  |
| Eneroth Component to Group | 1.0.0 | Converts all component instances to groups | ENE |  |
| S4U Attach To Face | 1.0.1 | Attaches components to a face, removes overlaps, stays linked | S4U |  |
| Eneroth Lift Entities | 1.0.1 | Separates entities from shared definitions | ENE |  |
| Eneroth Component Replacer | 1.0.2 | Swaps groups/components for others (windows, plants, lights) | ENE | ★ |
| S4U Panel | 1.4.1 | Thickness-controlled panels (furniture/walls/floors), four modes | S4U | ★ |
| Components Manager | 1.14.9 | Manages components, tracks linked file updates, collaboration | comm. |  |
| Component Comparison | 0.2.0a | Merges identical-shape components into one | comm. |  |
| toComponents | 6.5.0 | Batch converts lines/faces/groups to selected components | comm. |  |
| Uniquify | 1.0 | Makes nested groups/components unique | comm. |  |
| Cab | 1.0 | Parametric cabinets | comm. | ★ |
| Component Dropper | 1.1.0 | Gives a component the properties/boundary of a target component | comm. |  |
| Super Glue | 1.3.0 | Reopens component openings closed by separation/paste | comm. |  |
| Groups To Components | 1.0.0 | Group to component | comm. |  |

### 4.4 Architectural (walls, stairs, windows, roofs, structure, analysis) (51 tools)

BIM-like element drawing. Workflow: set parameters, click path/points, tool cuts openings and assigns material; some export quantities. Input: mouse points, typed dimensions, CAD plan (HouseLayout Elf). Output: wall/door/window/stair/roof groups (generally not IFC-typed except BIM-Tools). Deps: SketchUp; MAJ set shares a style (inferred). Limits: each tool by a different author, no shared building model, few styles (user comments). Use: ARCHITECT AI core. Better: one building model (levels, walls 230/150, openings, rooms) feeding drawings and schedules; never move structure; auto-fit design to measured room.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| NT Stair | 1.1.0 | Straight and curved stairs from project dimensions | NT | ★ |
| Sunlight Elf | 1.0.13 | Sunlight-hours analysis: plan, elevation, shadow, window; batch image export | SU | ★ |
| HouseLayout Elf | 1.1.2 | Walls, doors, windows, beams, columns from plans; CAD plan import | SU | ★ |
| Window Tools | 1.0 | Four commands: glass, panes, frames, full windows | comm. |  |
| HoleEditor | 1.1a | Edits circular openings in double-sided walls in batch | comm. |  |
| MF random buildings generator | 1.0.6 | Random boxes resembling a building cluster | comm. |  |
| Hip Roof Builder | 1.0.1 | Face to pitched roof incl. curved planes | comm. | ★ |
| T2H Building Structure Tools | 2.2.4 | Beams, columns, walls, footings, steel, floors, exportable structure lists | T2H | ★ |
| VBO Piping | 2.0.2 | Water pipes from lines with fittings at nodes | VBO |  |
| Hole Punching Tool | 4.0 | Cuts wall openings from placed components, openings follow | comm. | ★ |
| MAJ Stair | 1.0.5 | Stairs with set step size/type, preview, breakpoints | MAJ | ★ |
| MAJ Rail | 1.2.1 | Railings in 11 styles at set heights | MAJ |  |
| MAJ Column | 1.0.11 | Columns with preview and concrete/reinforcement quantities | MAJ | ★ |
| MAJ Beam | 1.0.11 | Rectangular beams with concrete, reinforcement, stirrup quantities | MAJ | ★ |
| MAJ Interior | 1.0.11 | Indoor wall decoration, floors, ceilings, skirting, gypsum lines | MAJ | ★ |
| MAJ Window | 2.0.1 | Cuts opening and draws a window with auto material | MAJ | ★ |
| MAJ Door | 2.0.1 | Cuts opening and draws a door with auto material | MAJ | ★ |
| MAJ Wall | 1.0.11 | Three-layer sandwich walls with auto material | MAJ | ★ |
| MultiWall Tool | 3.1x | Multi-storey walls up to four layers, saved wall styles | comm. | ★ |
| Door Lintel Window Sill | 3x | Lintels and sills between walls, flags opening/wall errors | comm. | ★ |
| Eneroth Townhouse System | 1.0.2 | Rows of connected buildings from template and path | ENE | ★ |
| Deck Builder | 1.2.0 | Raised terraces/plank paths with rails, platforms, steps | comm. |  |
| S4U Stair | 3.2.0 | Flat plans to stairs/ramps in several styles with railings | S4U | ★ |
| SketchUpBIM | 2.0 | BIM-style grids, levels, walls, columns, beams, slabs, openings | comm. | ★ |
| PomPi | 2016 RC | Straight pipes and fittings (elbows, tees, reducers, flanges) | comm. |  |
| S4U Make Frame | 4.2.1 | Window frames from inner/outer dimensions, merge to solids | S4U | ★ |
| BIM-Tools | 0.14.0 | Walls, floors, roofs with IFC data | comm. | ★ |
| Cantilever Stair | 1.0 | Single/double-run cantilever stairs | comm. |  |
| Spiral Stair | 1.0 | Spiral stairs from height, tread size, railing details | comm. |  |
| RSyokoyamato | 1.0 | Wooden fences with board thickness, height, spacing | RS |  |
| RSfence | 2.0 | Railings in 10 styles from projection lines | RS |  |
| 3 point Window | 2.1 | Windows into wall openings by three clicks | comm. |  |
| LSS Chronolux | 1.3.5 | Sun analysis: cones, SVF hemispheres, isochrone charts | LSS | ★ |
| LSS Zone | 1.2.1 | Room area data, classes, annotations, relation charts, area reports | LSS | ★ |
| Shadow Analysis | 1.0 | Sunlight shadow charts by date/time/precision | comm. |  |
| LSS Arch | 1.0.6 | Batch edit of walls/columns/beams/slabs, component list export | LSS | ★ |
| FloorGenerator | 170406 | Grid floor paving: tiles, wood, partitions, 10+ styles | comm. |  |
| Generate Ceiling Grid | 7 | Standard keel ceiling grid from unit size | comm. | ★ |
| LinesToColumns | 1.1 | Selected lines into square columns | comm. |  |
| 1001bit Tools | 2.2 | 40+ architecture tools: skins, stairs, doors/windows, walls, roofs, columns, terrain, chamfer, array | 1001bit | ★ |
| Lattice Maker | 1.3 | Surfaces to grid frames: windows, curtain walls, trusses | comm. |  |
| Stepped Extrude | 0.1 | Incremental face extrusion for steps/stepped terrain | comm. |  |
| Balustrade | 1.2 | Parametric railing along selected lines | comm. |  |
| Roof | 4.0 | Parametric sloped roofs: gable, cantilever, cusp... | comm. | ★ |
| Rotated Rectangle Hole Tool | 2004 | Rotated rectangular wall openings | comm. |  |
| DoorMaker | 2.1 | Doors from parameters, auto-grouped | comm. |  |
| Opener | 2004 | Cuts through a plane with a custom face | comm. |  |
| Lines2Walls | 1.4 | Planar lines (straight/curved) to walls | comm. | ★ |
| Extrudelines | 2007 | Lines raised into walls/surfaces at a height | comm. |  |
| Dline | 2010 | Sketch walls with adjustable settings | comm. |  |
| Stair Maker | 4.0 | Straight, rotating, U-shaped stairs | comm. |  |

### 4.5 Parametric (9 tools)

Parameter or node driven shapes. Workflow: dialog or node graph, regenerate. Input: parameters. Output: groups. Deps: SketchUp. Limits: Parametric Modeling is 0.0.7. Use: medium. Better: stored parameters on the object so it can be re-edited and fed to schedules.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| Windows Builder | 1.1.0 | Parametric rectangular, polygonal, wall-opening windows | comm. |  |
| Parametric Modeling | 0.0.7 | Node-based parametric editor | comm. | ★ |
| SU Draw Parametric Shapes | 2.65 | Complex parametric shapes from parameters | comm. |  |
| Modelur | 0.4.1 | Parametric urban planning indicators, spacing warnings | comm. | ★ |
| Quick Lathe | 1.2.0 | Parametric lathe with rotation and segments | comm. |  |
| Lsystem | 0.2 | Random new lines on existing segments (L-system) | comm. |  |
| LSS Toolbar | 2.1 | Parametric modelling tools with re-editable settings panel | LSS |  |
| VoronoiXY | 2.3 | Voronoi-cell faces from random points | comm. |  |
| Windowizer | 4.003 | Windows, curtain walls, railings, shelves by parameters | comm. |  |

### 4.6 Drawing and drafting (20 tools)

2D/line drafting aids and drawing generators. Workflow: draw with snaps/expressions or generate views. Input: clicks, numbers, groups. Output: edges, section/plan/elevation geometry. Deps: SketchUp (CADup uses groups). Limits: output is SketchUp geometry, not AutoCAD-standard sheets. Use: high for CAD output. Better: cadkit-style sheets with layers, lineweights, hatches, titleblocks and QC.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| ProLine | rc-2019 | Line tool with protractor, inference, guide aids | comm. |  |
| Guide Toys | 1.1.0 | Finite/infinite auxiliary lines and points | comm. |  |
| Fredo ToolsOnSurface | 2.4a | Draw basic shapes on surfaces | F6 |  |
| Curic Length Snapping | 1.0.1 | Snaps to set lengths/angles (mm default) | CUR |  |
| CADup | 1.3 | Plan, elevation, section, axonometric drawings from groups/components | comm. | ★ |
| 3D Grid Tool | 1.0.1 | Grids with custom X/Y/Z spacing and line styles | comm. |  |
| Arcs Circles + | 3.0.0 | Extended arc, circle, polygon and ellipse drawing | comm. |  |
| ConceptLines | 3.5 | 3D streamline analysis arrows in eight styles | comm. |  |
| S4U Line Tool | 2.0.1 | Line drawing with extra snaps and expression input | S4U |  |
| WorkPlane | 2.7 | Custom work plane from three points, adjustable grid | comm. |  |
| Hatchfaces | 1.8 | Hatch fill on a face at angle/spacing | comm. |  |
| RevCloud | 1.1 | CAD-style revision clouds | comm. |  |
| Point Tool | 1.2 | Draws reference points | comm. |  |
| CLF Vertical Line Tools | 2.2 | Vertical and normal line tools | CLF |  |
| Guide Tools | 1.4.1 | Dimensioning reference points commands | comm. |  |
| Divide Angle | 1.0 | Equal angle division lines | comm. |  |
| 2DTools | 7.7 | 15 utilities for 2D drawing in the XY plane | comm. | ★ |
| Pen Tool | 1.8.0 | Several line types: soft, hidden, auxiliary, weld, edge; auxiliary points | comm. |  |
| Grids | 1.1 | Editable grids | comm. |  |
| Rotated Rectangle Tool | 1.0 | Free-angle rectangles | comm. |  |

### 4.7 CAD utilities (import repair) (11 tools)

Clean imported DWG/DXF linework and make faces. Workflow: import CAD then run, Smart Tolerance. Input: imported edges. Output: faces/clean lines. Deps: SketchUp importer (DWG/DXF). Limits: stalls on large files (user report). Use: high (plan-to-3D). Better: read DWG directly, layer-aware rooms, door/window detection, report of what could not be closed.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| Makeface Elf | 1.0.8 | CAD import cleanup, arc rebuild, gap closing, auto faces | SU | ★ |
| Smart CAD2SU Blox Tool | 1.0.0 | Pastes copied AutoCAD blocks into SketchUp (Windows, SU2020+) | comm. |  |
| Eneroth 2D plane | 1.0.0 | Base plane in a group/component to locate imported 2D sheets | ENE |  |
| S4U ImportDXF | 4.2.0 | Fixes face-coverage after CAD import via segment counts | S4U | ★ |
| Vertices Modular | 1.1 | Snaps vertices to a cm threshold, cleans CAD elevations | comm. |  |
| Auto Face | 1.10 | CAD linework cleanup: extend, delete short/broken lines, close and flatten faces | comm. | ★ |
| Architect Tools | 2.1.3 | Cleans CAD plans, generates blocks, flattens lines, platform terrain | comm. | ★ |
| Repair Add Face DWG | 0.2.0 beta | Thread-head processing, capping, trimming for DWG | comm. |  |
| Edge Tools | 2.2.1 | Cleans imported CAD edges, thread-head processing, curve simplification | comm. |  |
| Z0 | 1.0 | Moves imported CAD lines onto one horizontal plane | comm. | ★ |
| Repair Broken Lines | 2004 | Closes gaps in broken lines | comm. |  |

### 4.8 Dimensions and annotation (20 tools)

Dimensions, labels, area/level tags, text. Workflow: hover/click, tag appears. Input: clicks. Output: dimension/text entities. Deps: SketchUp. Limits: SketchUp text, not LayOut/CAD style. Use: high for drawings. Better: auto-dimension per room chain, consistent text styles, area schedule links.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| OC Position | 1.1.4 | Live height beside cursor; Tab toggles XYZ vs height | comm. |  |
| SUAPP Dimension Tool | 1.0.0 | Real-time object dimensions on hover, adjustable text | SU |  |
| Auto Magic Dimensions | 1.1.1 | One-click dimensions on faces pointing at the viewport | comm. | ★ |
| Trena Laser | 1.0.0 | Live distance between display edges/faces under cursor | comm. |  |
| Dual Dims | 1.6 | Converts dimensions to dual (metric + imperial) format | comm. |  |
| Gradient Tools | 1.3 | Slope labels 1:n or V/H on lines or faces | comm. |  |
| nz Sunshine | 1.1.1 | Annotates solar altitude, solstices, equinoxes, lat/long | comm. |  |
| Numbering Text | 2.0.0 | 2D/3D sequential labels with prefix/suffix/increment | comm. |  |
| Curic Screen Scale | 1.0.2 | True 2D scale in parallel projection via screen size | CUR |  |
| Curic Dim Scale | 1.0.0 | Shows dimensions while zooming | CUR |  |
| CLF OnScreen Display | 0.4.0 | Info on clicked objects and cursor coordinates | CLF |  |
| Angular Dimension | 6.2 | Auto angle dimension from two endpoints and vertex | comm. |  |
| Dimension Tools | 1.0.0 | Insert, edit, rotate, merge, trim dimensions | comm. | ★ |
| Face Centroid and Area Properties | 1.3 | Centroid, area, perimeter, moment of inertia, radius of gyration | comm. |  |
| FlatText FREE | 1.0.4 | Editable 2D vector text annotation | comm. |  |
| AreaTextTag | 4.0 | Area labels with units/precision | comm. | ★ |
| 3D Text Editor | 1.3.1 | Re-editable 3D text | comm. |  |
| Heighttool Datum | 1.31 | Relative elevation marks from a datum | comm. | ★ |
| Coords TextTag From Datum | 3.4 | Auto-updating coordinate dimensions | comm. |  |
| Text Tools | 1.0.3 | Find and replace text in a model | comm. |  |

### 4.9 Selection and object management (41 tools)

Select/filter/hide/layer(tag) management and naming. Workflow: set filter, run. Input: selection/criteria. Output: selection set or changed layers. Deps: SketchUp (tags=layers). Limits: query power limited. Use: medium. Better: query by BIM attributes (type, room, level, material).

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| Selection Elf | 1.0.7 | Select by type, frame/circle/swipe, saved sets, loop/ring, length | SU |  |
| Curic Select++ | 1.0.1 | Visual browse of nested groups, enter level with held key | CUR |  |
| VBO Jump2Levels | 1.0.1 | Select inside nested groups with layer names shown | VBO |  |
| Layers Organizer | 2.7.3 | Groups/sorts layers, saves layer states, applies to scenes | comm. |  |
| Hide Memory | 1.0.0 | Named hide/show sets | comm. |  |
| Curic Split Geometry | 1.0.0 | Groups scattered/edge-connected geometry into groups | CUR |  |
| S4U Layer | 1.2.1 | Layer switching, isolate, toggle, move | S4U |  |
| Curic To Level | 2.0.0 | Step through nested hierarchy levels to select | CUR |  |
| Curic LA | 1.2.6 | Assign objects to layers, search layers | CUR |  |
| Default Layer Geometry | 3.0 | Batch moves objects (incl. nested) to Layer 0 | comm. | ★ |
| CLF Select Outer Edges | 1.1.1 | Selects outer boundary lines of a selection | CLF |  |
| Hide Overlapping Geometry | 0.0.2 | Hides overlapping edges between groups/components | comm. |  |
| Hidden Manager | 1.0.1 | Lists hidden objects of all models, toggle | comm. |  |
| Group ReName | 1.0 | Renames groups/components | comm. |  |
| SelectAllWithSameOrientation | 1.0 | Selects faces with same orientation | comm. |  |
| SelectOnly | 1.0 | Filters selection to edges or faces only | comm. |  |
| S4U Selectool | 4.1.1 | Select vertical/horizontal/bevelled edges/faces, angle/vertex filters | S4U |  |
| Rename by Layer | 1.0.3 | Renames groups/components by layer with numbering | comm. |  |
| Layers Panel | 1.0.3 | Photoshop-style layer panel | comm. |  |
| VisTools | 1.3.4 | Quick hide/show/lock/unlock entities and layers | comm. |  |
| SmartPathSelect | 1.2 | Selects a single line out of tangled crossing lines | comm. |  |
| Layer Manager | 5.0 | Many layer commands, save/restore settings | comm. |  |
| Select by Material & Hide All Unselected | 1.0 | Selects by material ignoring groups, hides others | comm. |  |
| CLF Loose to Groups | 1.3.1 | Groups scattered lines/faces by continuity | CLF |  |
| CLF Select Same Length Lines | 1.2.1 | Selects equal-length lines | CLF |  |
| Hide All | 2004 | Hides all except selection | comm. |  |
| PickIt | 1.0.0 | Lists overlapping objects in right-click menu | comm. |  |
| Dispatchobjects | 2004 | Sorts annotations/dimensions/sections/guides to layers | comm. |  |
| Random Select | 2008 | Random reselection by percentage | comm. |  |
| ISelect | 1.0.1 | Keeps only view-visible parts of a selection | comm. |  |
| Quick Selection | 20250730 | Select by range, type, name, layer, material front/back | comm. | ★ |
| Show All Entities | 2012 | Reveals hidden geometry incl. nested | comm. |  |
| Select Instance | 1.0 | Selects all matching components without entering groups | comm. |  |
| Draw Boundingbox | 1.1.0 | Outline around the outer edge of a group/component | comm. |  |
| Layer Tools | 1.1.0 | Hides layer of a clicked object | comm. |  |
| ESC | 1.0 | Exits all nested levels at once | comm. |  |
| SelectCurve | 1.0.0 | Selects connected lines without welding | comm. |  |
| Invert Selection | 1.0 | Selects everything except the selection | comm. |  |
| Make Named Group | 1.0 | Names and assigns layers to grouped parts | comm. |  |
| Select Faces by Size | 2011 | Selects faces by size range | comm. |  |
| Selection Toys | 2.3.6 | Filters selection by object type, right-click filters | comm. |  |

### 4.10 Transform and align (41 tools)

Move, rotate, scale, align, mirror, origin. Workflow: pick reference then target. Input: points/axes/numbers. Output: transformed entities. Deps: SketchUp. Use: low-medium. Better: numeric-first with undo-safe batch.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| ProScale Tool | 1.0.9 | Scales by length, area or volume, matches reference size | comm. |  |
| Curic Gizmo | 1.0.0 | On-screen axis gizmo to move/scale/rotate/edit | CUR |  |
| Combine Editor | 0.08 | Move/scale/rotate with axis, rulers, protractors | comm. |  |
| SpinUp | 2.1 | Rotates multiple groups/components around own centres | comm. |  |
| LookAt | 1.1 | Rotates objects to face an attractor | comm. |  |
| Throw To | 1.0 | Casts object in a direction to land on a surface | comm. |  |
| Mc AlignEnds | 3.2 | Aligns an edge to nearby element along an axis | comm. |  |
| Align | 1.2.0 | Moves elements from source axes to target axes, optional copy | comm. |  |
| Projections tools | 3.0.0 | Projects/stretches objects onto a plane with guides | comm. |  |
| Curic Axis Tool | 1.1.0 | Sets group/component origin by snapping bbox points | CUR |  |
| Exploded View | 3.0.2 | Moves parts away from a centre for exploded views | comm. |  |
| Eneroth Individual Flip | 1.0.0 | Flips each group/component about its own bbox axis | ENE |  |
| Eneroth Align Face | 1.2.0 | Aligns/moves faces to a plane, exact or picked | ENE |  |
| FredoScale | 3.4a | Scale via control points on a deformation box | F6 | ★ |
| S4U Mirror | 4.2.0 | Mirror/copy across a selected point | S4U |  |
| Curic Rotate | 1.0.1 | In-place rotate with axis arrows and snapped angles | CUR |  |
| Curic Mirror | 1.4.0 | Mirror across face/line/axis with live preview | CUR |  |
| Curic Align | 1.3.0 | Aligns groups/components/sections along faces/axes/box edges | CUR |  |
| Scale | 2.1.1 | Scale lines/faces/groups from a reference point | comm. |  |
| UCS Manager | 1.0.0 | Save/restore user coordinate systems | comm. |  |
| 3D Rotate Tool | 1.0.6 | Rotate around an auxiliary reference line | comm. |  |
| Scale to Surfacearea and Volume | 1.0 | Scales to target area or volume | comm. |  |
| Centering | 1.0 | Moves objects to origin to fix display issues | comm. |  |
| Scale2Face | 1.3 | Stretches a group along Z to a face | comm. |  |
| Combin Editor | 0.08 | Combines move/rotate/scale with scale guides | comm. |  |
| Touchsky | 1.0 | Extends groups/components up to nearest surface | comm. |  |
| AlignTool | 4.1.1 | Aligns edges/faces inside groups without opening | comm. |  |
| CLF Center on Origin | 1.0 | Moves object centre to origin | CLF |  |
| Face Sun | 1.1.0 | Orients faces toward the sun | comm. |  |
| Smart Drop | 1.4 | Drops groups onto a lower surface aligned to normal | comm. |  |
| Scale Face To Target Area | 1.0 | Scales a face to a target area | comm. |  |
| JS Align | 1.0 | Aligns objects along red/green/blue axes | comm. |  |
| RotaScale | 0.4.2 | Rotate+align at once using guides, CAD-style | comm. |  |
| Pivot Around Axis | 1.1.0 | Rotates components around X/Y/Z | comm. |  |
| Axes Tools | 1.1.0 | Moves a component axis origin, default centre | comm. |  |
| Drop | 1.5 | Moves a group down onto a lower face/elevation | comm. |  |
| ScaleTool | 3.1.2 | Resize along axes or to target height | comm. |  |
| ScaleToZ | 1.1 | Stretch top/bottom along Z | comm. |  |
| Mover3 | 2.1.0 | Numeric move/rotate with Ctrl copy | comm. |  |
| Free Rotate | 4.4a | Free rotate with virtual navigation bar and frame ball | comm. |  |
| Mirror | 7.0 | Mirrors across point/axis/plane | comm. |  |

### 4.11 Array and distribute (21 tools)

Arrays along paths, on faces, random scatter. Workflow: select object + path/face, set count/spacing. Output: component copies. Deps: SketchUp. Use: medium (railings, tiles, rows). Better: constraint-based (fit N copies, module snapping) and instance-aware (components, not exploded copies).

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| NT Array | 1.0.0 | Component copies along straight/curved paths in one command | NT | ★ |
| Curic Face Array | 0.7.1 | Distributes objects over faces with edge trimming and nesting rules | CUR |  |
| Component Array | 1.2 | Component arrays across faces with spacing, rotation, mesh shape | comm. |  |
| SpiralTool | 1.0.6 | Spiral copies by rotate+translate along an axis (e.g. spiral stairs) | comm. |  |
| Raytracer | 1.3.1 | Places objects on surfaces by ray tracing, skipping hidden | comm. |  |
| Chaos | 1.0.3 | Random move/scale/rotate in ranges | comm. |  |
| Scale By Tools | 1.1.3 | Scales/moves/rotates by image shading or formulas | comm. |  |
| Random Tools | 1.4 | Random placement, rotation, scale in one action | comm. |  |
| Curic Space | 1.1.0 | Equal spacing of groups along axes/lines/arcs | CUR |  |
| Copy Along Curve | 1.0.4 | Copies along any continuous path with preview | comm. |  |
| CLF Component Stringer | 1.3.2 | Chains components end to end along a path | CLF |  |
| Random Move by Axis | 1.0 | Random moves along axes with distance modulus | comm. |  |
| SmartCurveInterference | 4.0 | Scale/rotate components along a curve for gradients | comm. |  |
| CLF Components onto Faces | 1.2 | Copies components to face centres | CLF |  |
| Canvas | 1.1.3 | Paints a pattern of a group/component into the model by click | comm. |  |
| Memory Copy | 1.0 | Copies/scales components in memory (rotate/mirror copies) | comm. |  |
| Component Spray | 2.0.0 | Spray-scatters components over terrain | comm. |  |
| LSS Matrix | 1.0.3 | Multi-direction arrays, lat/long lines, matrix surfaces | LSS |  |
| Grow | 2.7 | Arrays with displacement, rotation, scaling | comm. |  |
| PathCopy | 2.1a | Component patterns along a curve | comm. |  |
| MatrixProximity | 2.0 | Random placement of components | comm. |  |

### 4.12 Boolean (9 tools)

Union/subtract/intersect/trim/split. Workflow: pick two solids. Input: solids. Output: new solid/groups. Deps: SketchUp solid tools. Limits: needs valid solids. Use: medium. Better: auto-repair before boolean, keep history.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| NT Trim | 1.0.0 | Uses a face as cutter to trim solid and non-solid geometry | NT |  |
| NT Boolean | 1.0.0 | Union, subtract, intersect, split on entities | NT | ★ |
| Curic Face Knife | 1.0.0 | Trims groups/components to a face outline | CUR |  |
| S4U Slice | 4.4.0 | Cut/split objects by two/three point cut lines | S4U |  |
| 2dBoolean | 1.2 beta | Boolean on faces via 2D groups | comm. |  |
| SplitToPlane | 1.0 | Splits a solid in two keeping the cut plane | comm. |  |
| CutToPlane | 1.0 | Cuts a solid, keeps plane, removes unwanted part | comm. |  |
| Bool Tools | 1.0 | Boolean on groups keeping originals, intersection lines kept | comm. |  |
| Zorro | 2.0beta | Cuts geometry with a sword-like tool, section plane cuts | comm. |  |

### 4.13 Face and edge (48 tools)

Face creation, curves, fillet/chamfer, flips, weld, offset, soften. Workflow: select edges/faces, click. Input: edges/faces. Output: edges/faces/curves. Deps: SketchUp (F6 tools need LibFredo6, inferred). Use: medium-high. Better: batch face ops with preview and topology checks.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| NT Face | 1.0.0 | Creates many faces at once from connected edges | NT |  |
| Smart Curves Tool | 1.0.0 | Catmull-Rom curves through clicked control points | comm. |  |
| Smart Blend Curves | 1.0.0 | Smooth transition curve between two curves | comm. |  |
| Fixed Area | 1.0 | Changes rectangle sides while keeping area constant | comm. |  |
| FaceFinder | 1.0 | Auto-covers closed edges incl. in groups, face reversal options | comm. |  |
| Automatic Face Reverser | 1.0x | Flips reversed faces toward view, incl. inside groups | comm. |  |
| Radius Tool | 1.1.0 | Fillet, chamfer, extend, connect coplanar lines | comm. |  |
| FredoSpline | 1.2a | Bezier/spline/polyline control-point curves | F6 |  |
| Eneroth Face Creator | 1.0.0 | All possible faces from selected boundaries | ENE |  |
| Fredo Curvizard | 2.4b | Weld, explode, clean, simplify, smooth curves; dash conversion | F6 |  |
| FredoTools | 4.0a | Small line/face utilities: angle check, auto-flip, convex hull split | F6 |  |
| FredoCorner | 1.8a | Chamfer edges: fillet, straight, bevel, subdivided | F6 | ★ |
| Fredo RoundCorner | 3.3a | Bevels boundary edges of 3D objects | F6 | ★ |
| S4U Make Face | 3.3.0 | Face from a selected edge in a plane | S4U | ★ |
| S4U Hide Line | 3.4.0 | Hide/show lines locally, soften/delete/cut by modifiers | S4U |  |
| S4U Weld | 2.1.1 | Joins connected line segments, batch | S4U |  |
| Curic Edges to Arc | 1.0.2 | Merges broken arc segments with a shared centre | CUR |  |
| Curic Copies | 1.0.0 | Copies edges/faces/curves separately in place | CUR |  |
| S4U Connect | 2.2.0 | Closes connection between coplanar lines or extends to intersection | S4U |  |
| S4U Divide | 3.2.0 | Splits planes/surfaces in two directions | S4U |  |
| AMS Soften Edges | 1.2.0 | Soften edges/normals with extra options | comm. |  |
| Bezier Curve Editor | 3.0 | Edit control points on Bezier curves, arcs, circles, lines | comm. |  |
| Curve Maker | 1.6.4 | Spiral curves and curve info reports (ironwork) | comm. |  |
| FaceSplit | 1.0.3 | Splits faces by a range of values | comm. |  |
| Edges Drive | 2.0 | Edits models by edge length or edge distance | comm. |  |
| Reverse Back Face | 1.9 | Scans screen for inverted faces, flips | comm. |  |
| SetArcSegments | 1.0 | Changes segment count of circles/arcs | comm. |  |
| Extend Trim Faces | 1.0.0 | Extend and trim faces to each other | comm. |  |
| MultiFaceOffset | 3.0 | Offsets selected planes in batch | comm. |  |
| TIG Smart Offset | 3.0 | Batch offsets faces, smooths sharp corners | TIG | ★ |
| UnsoftEdges | 1.1 | Batch converts soft edges from OBJ imports | comm. |  |
| Color Edge | 0.2.3 | Edge colour and linetype options | comm. |  |
| Extend | 1.0 | Extends/trims lines to nearest boundary | comm. |  |
| Hide Edges | 1.0 | Toggle edge borders visible/hidden | comm. |  |
| ScrTool | 1.0 | Flips a face with left click | comm. |  |
| Conic Curve | 1.1 | Conic curve from parameters on a surface | comm. |  |
| Fillet | 1.03 | Rounds a corner of two lines or their extension | comm. |  |
| SplitTools | 2.0 | Subdivides quad/circular/irregular faces keeping topology | comm. |  |
| CurveDeltaZ | 1.0 | Extrudes 2D curve along Z to a 3D curve | comm. |  |
| BezierSpline | 2.1a | Several smooth-curve drawing methods | comm. |  |
| SmartReverseFaces | 1.0 | Flips faces in batch or by click, Tab switch | comm. |  |
| Draw Helix | 1.3 | Spiral curves from parameters | comm. |  |
| Weld | 4.1 | Joins connected segments into continuous curves | comm. |  |
| FrontFace | 1.2 | Flips faces by hovering, incl. in groups | comm. |  |
| XlinemConvert | 1.3 | Toggles lines solid/dotted with colour | comm. |  |
| Arc Offset True | 1.6 | Batch offsets arcs keeping them arcs | comm. |  |
| Make Faces | 1.1 | Faces from closed shapes in selection | comm. |  |
| Multiple Offsets | 4.0 | Offsets faces by several amounts (constant, expression, list) | comm. |  |

### 4.14 Profile and path (Follow Me variants) (17 tools)

Loft/sweep a section along a path. Workflow: select profile and path, preview, apply. Input: profile face + path edges. Output: swept solids (mouldings, rails, pipes). Deps: SketchUp. Limits: twisting on complex 3D paths (stated for Pipe Along Path). Use: high for mouldings/skirting/cornice. Better: profile library tied to material and cost, miters at corners.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| NT UpSweep | 1.0.0 | Sweeps profile along path keeping it vertical, no distortion at turns | NT |  |
| NT FlexPath | 1.0.0 | Bends group geometry along a curve | NT |  |
| Struclab Profiler Tool | 1.03 | Places a surface at a line centre, perpendicular; not for curves | comm. |  |
| MAJ FollowMe | 1.0.11 | Sweep/loft profile along path, reusable sections (mouldings) | MAJ | ★ |
| Eneroth Point Connector | 1.0.0 | Path lines between connection points (handrails) | ENE |  |
| Fredo Curviloft | 1.8a | Loft surfaces through curves, preview and edit | F6 | ★ |
| Faces Followme | 1.0 | Lofts multiple separate faces along a path in one batch | comm. |  |
| Upright Extruder | 1.2.1 | Lofts with Z path kept free of deflection | comm. |  |
| Helix along curve | 0.9 | Spirals along a path, circular pipes | comm. |  |
| Edge Follow Me | 2011 | Follow Me along a line directly | comm. |  |
| Follow And Rotate | 2020 | Loft section along path with rotation/scaling, spatial paths | comm. |  |
| Profile Builder Free | 1.2 | Loft preset section along a path, both editable | comm. | ★ |
| CLF Perpendicular Face Tools | 1.3 | Face perpendicular to a path (square, circle, custom) | CLF |  |
| Pipe Along Path | 2.2 | Round pipe along lines/arcs/curves | comm. |  |
| Lines2Tubes | 2008 | Lines to cylinders | comm. |  |
| ExtrudeTools | 4.0 | Ten surface lofting tools (rotary, dual-rail...) | comm. | ★ |
| Followme And Keep | 0.04 | Keeps section from twisting along a path | comm. |  |

### 4.15 Terrain and landscape (28 tools)

Contours, terrain meshes, roads, trees, plants, slopes. Workflow: contours/points in, mesh out. Input: CAD contours, DEM CSV, points. Output: terrain mesh groups, road components. Deps: Sandbox tools (SketchUp built-in) for some. Limits: Terrain Reshaper beta; some tools legacy. Use: medium (site plans). Better: site model from survey, slope/cut-fill report, plant library.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| Road Elf | 1.0.7 | Parametric roads from a drawn path, junctions, drag edit | SU |  |
| Terrain Reshaper | 1.0_beta | Rebuilds triangular terrain mesh into equilateral triangles | comm. |  |
| Parking | 1.4.1 | Parking lines with adjustable bay width/depth/angle | comm. |  |
| Elevate Contours | 1.0 | Raises flat contours to 3D contours | comm. |  |
| Cut By Altitude | 1.0.2 | Splits group objects by elevation | comm. |  |
| Cloud | 8.0b | Imports/exports DEM point clouds (CSV) and triangulates | comm. |  |
| SUAPP Lines to Lane Lines | 1.0 | Lines/paths to road dividing lines | SU |  |
| Fredo TopoShaper | 2.5c | Contours to 3D terrain with clean UV mesh | F6 | ★ |
| CLF Color by Z | 1.6.1 | Colours terrain by elevation gradient | CLF |  |
| CLF Color by Slope | 1.5.7 | Colours surfaces by slope ranges | CLF |  |
| Street Generator | 0.5.3 | Road networks from centrelines, width, turning radius | comm. |  |
| Sandbox Tools | 2.2.5 | Terrain-like surfaces from CAD contours/grids | comm. | ★ |
| RShedges | 1.0 | Bushes/plants on selected faces | RS |  |
| Fractal Terrain Eroder | 1.1.1 | Subdivides and jitters vertices for natural terrain | comm. |  |
| SmartStep | 1.0 | Push/pull to heights in increments (platform terrain) | comm. |  |
| Draw Slope Normals | 1.4 | Terrain slopes with live vertex elevation and face slope | comm. |  |
| Simplify Contours Tool | 1.1.1 | Reduces complex contours (DWG imports) | comm. |  |
| Tree Maker | 0.93 | Generates 3D trees by parameters | comm. |  |
| SketchupIvy | 0.6.8x | Vine growth simulation | comm. |  |
| Make Fur | 2.1.0 | Random arrays like grass/fur | comm. |  |
| Drape Cpoints | 1.1 | Faces/groups to control-point network, rebuilt with point2mesh | comm. |  |
| Points Cloud Triangulation TIG | 0.1 | Connects reference points into a 3D surface | TIG |  |
| Dashed Roadlines | 0.1 | Dashed lane lines from connected lines | comm. |  |
| Drop Vertices | 2.0 | Sets surface outer edges to an elevation (slopes, roads) | comm. |  |
| SuperDrape | 3.1 | Drops a group onto a lower group surface keeping materials | comm. |  |
| Zbrush | 1.3 | Quick terrain modification | comm. |  |
| Contour Maker | 1.6 | Contour lines from a terrain model | comm. | ★ |
| Randomize Sandbox Tin | 1.1 | Random terrain undulation in a height range | comm. |  |

### 4.16 Mesh editing (26 tools)

Bend, deform, subdivide, sculpt, vertex editing. Workflow: select mesh, drag/brush. Input: groups/vertices. Output: deformed mesh. Deps: SketchUp. Use: low-medium. Better: keep parametric source, not baked mesh.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| NT Flex Stretch | 1.0.0 | Stretches/compresses geometry in a selected zone, stays editable | NT |  |
| NT Axis Bend | 1.1.0 | Interactive bend with axis and range control | NT |  |
| Unfold and Unroll | 1.0 | Flattens surfaces to one plane (laser-cutting prep) | comm. |  |
| AutoSmooth | 1.1.3 | Hides edges created by move/rotate/scale to keep faces smooth | comm. |  |
| True Bend | 1.1.3 | Bends a group/component to an angle keeping length | comm. |  |
| Color N-Gons | 1.1 | Colours faces by side count | comm. |  |
| SUbD | 2.2.2 | Parametric subdivision surfaces, edge sharpness, iterations | comm. | ★ |
| FerrariSketch | 1.2 | Soft membrane-like surfaces with tension/pressure | comm. |  |
| Bezier Surfaces Tool | 1.0 | Editable Bezier surfaces from curves with weights | comm. |  |
| Unwrap and Flatten Faces | 2.6 | Unfolds/flattens non-coplanar faces | comm. |  |
| Flowify | 2.1.0 | Bends groups/components along a target surface | comm. |  |
| Bezier Surface | 0.1.5 | Quad surfaces with control points (pre-release) | comm. |  |
| CLF Greeble | 2.3 | Random offsets/extrusions on faces | CLF |  |
| Vertex Tools | 2.0.11 | Move/rotate/scale vertices, soft selection | comm. | ★ |
| Sculpt Tools | 1.1 | Brush mesh sculpting for organic forms/terrain | comm. |  |
| Artisan Organic Toolset | 1.2.3 | Subdivision methods to smooth organic surfaces | comm. |  |
| T2H Stretch By Area | 1.2.3 | Point-level deform of groups without entering | T2H |  |
| PointMerger Tools | 1.2 | Merges vertices within a range | comm. |  |
| Triangulate Faces | 1.2 | Splits polygon faces into triangles | comm. |  |
| Unfold Tool | 2007 | Unfolds simple shapes | comm. |  |
| Protrude | 1.0 | Random division/push-pull of rectangular faces | comm. |  |
| CLF Shape Bender | 0.6.1 beta | Bends a group along a curve | CLF |  |
| SoapSkin Bubble Tool | 1.0.30 | Editable surface from 3+ closed edges, mesh division, tension | comm. |  |
| QuadFaceTools | 0.16.2 | Selects/edits/organises quad topology, circular edges | comm. | ★ |
| SketchyFFD | 6.0 | Free-form deformation via lattice control points | comm. |  |
| CurviShear | 1.5b | Curved ramp wireframes | comm. |  |

### 4.17 Material and texture (22 tools)

Material editing, randomising, UV and texture position. Workflow: select material/faces. Output: edited materials/UV. Deps: SketchUp materials. Use: high (real material library, scale-correct UV). Better: scanned library with real-world scale, PBR for every renderer.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| Material Elf | 1.0.9 | Material editor, custom libraries, UV edit, random mapping, statistics | SU |  |
| Remove Group/Component Materials | 1.5 | Clears group/component materials and reassigns to inner faces | comm. |  |
| Eneroth Randomize Materials | 1.0.0 | Randomly applies selected materials | ENE |  |
| TIG-Descaler | 1.1 | Restores texture scale after scaling a group/component | TIG |  |
| CLF Normal Map Maker | 1.0.0 | Bakes normal maps from high detail to low poly | CLF |  |
| S4U Paint | 3.2.0 | Paint faces in groups/components without entering | S4U | ★ |
| Material Isolator | 1.01 | Show only faces of selected material | comm. |  |
| Texture Positioning Tools | 1.03 | Align, rotate, randomly move texture placement | comm. |  |
| S4U Material | 1.1.2 | Negative/positive material swap, flip faces forward for rendering | S4U |  |
| GetMaterials | 1.0 | Selected materials into a grid template for editing | comm. |  |
| Animatex | 1.0.6 | Displacement animation of material maps | comm. |  |
| CLF Random Painter | 1.2.0 | Random colours on faces/groups | CLF |  |
| Texture Randomizer | 1.3 | Random texture position/angle/size | comm. |  |
| CLF Extrapolate Colors | 1.2.1 | Random material fill keeping proportions | CLF |  |
| Texture Tools | 1.5 | Fine-tune planar texture maps | comm. |  |
| Material Tools | 2.7.1 | Remove material and related commands | comm. |  |
| Fix Reversed Face Materials | 1.6 | Corrects materials on back faces | comm. |  |
| Divide By Material | 1.0 | Splits faces sharing a material by side length | comm. |  |
| Gradientator | 1.21 | Gradient colours over faces | comm. |  |
| Material Replacer | 1.1.0 | Replaces/samples materials regardless of group level | comm. |  |
| Texture Swapper | 1.1 | Exports all textures for editing and re-applies | comm. |  |
| SketchUV | 1.0.1 | Planar/spherical/cylindrical/box/path/quad mapping, round-trip editing | comm. | ★ |

### 4.18 Scene and camera (28 tools)

Scenes, cameras, sections, views. Workflow: set view, store/apply. Output: scenes/camera states. Deps: SketchUp. Use: medium-high (auto scene sets, section scenes). Better: auto sheet-set of plan/elevation/section scenes.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| SJ SectionBox | 1.0.0 | Box with up to six nested cutting planes for section views | comm. | ★ |
| Sections Manager | 1.1.0 | Manage, flip, display sections and make section scenes | comm. |  |
| Animate Rotation | 4.2 | Orbits view around selected object at set speed | comm. |  |
| Curic Section Lite | 1.0.2 | Section management, tag/material-based fills | CUR |  |
| Curic SE | 1.0.1 | Find scenes by name, shortcut navigation, add scenes | CUR |  |
| Curic Zoom Through | 1.0.0 | Camera passes through solids while zooming | CUR |  |
| Clipping Fix | 1.0.1 | One-click camera clipping repair | comm. |  |
| FredoPortrait | 2.1c | Camera/view/image output control, reusable camera tool | F6 |  |
| Curic Scene Manager | 1.1.0 | Batch create/name/reorder scenes, attribute copy | CUR | ★ |
| Curic Align View | 1.2.1 | Standard ortho views, align to faces, lock view | CUR |  |
| Fix Aspect Ratio | 1.0 | Locks export aspect ratio, shows safe frame | comm. |  |
| Shadow Memory | 1.0.1 | Caches shadow settings across models | comm. |  |
| Camera Memory | 1.0.1 | Caches camera positions across models | comm. |  |
| Animate Sections | 1.1 | Batch section-cut growth animations | comm. |  |
| Axonometric Projection | 1.0.0 | Axonometric view, deforms objects into dimensioned axo drawings | comm. |  |
| Eneroth Viewport Resizer | 1.0.0 | Sets window to exact size for export resolution | ENE |  |
| CameraParameters | 2009 | Camera XYZ, azimuth, elevation controls | comm. |  |
| [Re]Scene | 1.0.7 | Create/edit/reorder/rename scenes, copy page style | comm. | ★ |
| View Parts | 1.2 | Scene page for each selected group/component | comm. |  |
| Axis Cam | 1.0.4 | Keyboard camera locked to selected object on a fixed axis | comm. |  |
| Camera | 1.0 | Opens camera settings panel | comm. |  |
| Rotate Plan View | 1.1 | Rotates view keeping top-down | comm. |  |
| FPSNav | 0.1 | First-person-shooter style navigation | comm. |  |
| View Direction | 1.0.0 | Camera direction, latitude, longitude overlay | comm. |  |
| Section By Camera | 0.1 | Sections from camera views keeping shadows realistic | comm. |  |
| Camera Tools | 0.4.0 | Camera utility commands | comm. |  |
| Camera Key Maker | 1.0 | Smooth Bezier camera paths from keyframes | comm. |  |
| SectionCutFace | 6.2 | Auto-fills section cuts with faces on new layers | comm. | ★ |

### 4.19 Rendering utilities (14 tools)

Animation, sun/shadow, render helpers. Workflow: set keyframes/parameters. Output: animation/states/images. Deps: SketchUp; Enscape window pin. Use: medium. Better: link to the built-in renderer; scene paths to video.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| NT Motion Joint | 1.0.0 | Animates doors, drawers, hinges (rotate/slide) | NT |  |
| Move Rotate Open Close | 3.6 | Click-toggle sliding/hinge motion for groups/components | comm. |  |
| Snip Enscape Window | 1.1 | Pins the Enscape window on top | comm. |  |
| s4u OnOff Shadow | 1.1.1 | Toolbar toggle for shadows | S4U |  |
| FredoGhost | 1.4a | Temporary proxy swap of objects | F6 |  |
| Fredo Animator | 2.6c | Records object/camera motion on a timeline | F6 |  |
| Curic Sun | 1.2.0 | Sun/shadow path simulation by place, season, time | CUR |  |
| Stereo Animation | 1.0 | Stereoscopic 3D scene animation export | comm. |  |
| Keyframe Animation | 2.0.0 | Keyframes for movement/rotation/deformation of groups | comm. |  |
| Mover Animation Tool | 0.6.0 | Component move/rotate across scenes with transitions | comm. |  |
| Solar North | 1.2.5 | Sets sun north azimuth, shadow direction | comm. |  |
| SimpleRays | 1.0.1 | Environment shadow maps, local sunlight energy maps | comm. |  |
| Shadow Projector | 7.0 | Shadow contours/faces cast on a face | comm. |  |
| Blackout | 1.2.0 | Selected materials to black/white for matting masks | comm. |  |

### 4.20 Cleanup and optimisation (14 tools)

Purge, dedupe, lonely edges, reports. Workflow: scan then clean. Input: model. Output: smaller model. Deps: SketchUp. Use: high. Better: reversible with diff report and size before/after.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| CleanUp Elf | 1.0.5 | One-click scan and removal of unneeded model data | SU |  |
| CG Impact Report | 1.0.0 | Reports which groups/components most affect model size/performance | comm. |  |
| Curic SafeClean | 1.0.0 | Finds and removes unneeded elements to slim the model | CUR |  |
| Purge Tool | 1.0.1 | Removes unused components, materials, layers, styles, attributes | comm. |  |
| Material Resizer | 1.0.0 | Reduces texture image size to shrink the model | comm. |  |
| Delete Instances Overlap | 3.0.3 | Deletes duplicate instances at the same position | comm. |  |
| Delete Coplanar Edges | 1.2 | Removes redundant lines on the same face | comm. |  |
| Erase Lonely Edges | 1.0 | Removes loose edges in selection | comm. |  |
| Stray Lines | 1.0 | Finds/selects/deletes dangling segments | comm. | ★ |
| Cleanup Model | 2005 | Removes redundant lines | comm. |  |
| Delete ConPoints Only | 2005 | Removes construction points | comm. |  |
| Purge All | 1.8 | Cleans components, layers, materials, styles; reports | comm. | ★ |
| CleanUp | 3.4.4 | Removes unused items, hides entities, merges duplicate faces/layers/materials | TIG | ★ |
| Explode in Group & Component | 3.0.1 | Explodes all nested subgroups at once | comm. |  |

### 4.21 Batch (3 tools)

Batch transform/export. Workflow: select many, run once. Use: medium. Better: scripted batch with a manifest.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| S4U Transformer | 1.1.1 | Batch scale/move/rotate/recolour groups and components | S4U |  |
| CLF Scale and Rotate Multiple | 2.6.1 | Uniform or random scale/rotate of many groups | CLF |  |
| [SU]Ch | 1.02 | Batch exports nine image modes per scene (alpha, depth, wireframe...) | comm. |  |

### 4.22 Import and export (15 tools)

OBJ, STL, KML, WebGL, layers lists, component export, coordinate import. Workflow: choose file/option. Output: files. Deps: SketchUp. Use: high for IFC/DWG/OBJ. Better: IFC with correct types, DWG with layers, glTF.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| Import OBJ with Materials | 2.2 | OBJ import with textures, units, YZ-axis options | comm. |  |
| s4u Draw Boundary | 1.0.0 | Imports 2D coordinate text files as boundary lines | S4U |  |
| CG Adjust-N-Export | 1.1 | Saves selected groups/components as separate SKP files | comm. |  |
| S4U Export Scenes | 4.0.0 | Batch rename/sort/export scenes as JPG/PNG | S4U |  |
| T2H Export WebGL | 0.9.9 | Exports models to HTML viewable in browsers | T2H |  |
| Layers To List | 1.0 | Exports layer names/colours to a list file | comm. |  |
| SketchUp STL | 2.1.5 | STL import/export for 3D printing | comm. |  |
| Layers From List | 1.2 | Adds/changes layers and colours from a list file | comm. |  |
| WebGL Cubic Panorama | 0.36 | Exports interactive browser panoramas | comm. |  |
| Save All Components | 1.0 | Exports all components to a same-named folder | comm. |  |
| SmartSaveAs | 2.0 | Save as lower SketchUp versions | comm. |  |
| Slicer | 6.0 | Slice, number, flatten objects; export slices PNG/DXF | comm. |  |
| OBJexporter | 3.0 | OBJ with MTL/textures export | comm. |  |
| Export 2D With Alpha | 1.0.1 | PNG with transparent background | comm. |  |
| KML Tools | 1.4.12 | KML import/export for SketchUp and Google Earth | comm. |  |

### 4.23 Automation and productivity (10 tools)

Toolbars, collaboration, schedules, locks. Workflow: run once or toggle. Use: medium (Bill of material high). Better: auto BOQ from component attributes.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| Dark Mode SKP | 0.5 | Dark theme for SketchUp UI | comm. |  |
| Cross Reference Organizer | 2.7.4.5 | External model references synced for multi-user modelling | comm. |  |
| MrHide | 1.6a | Toolbar for hidden basics (axes, sky, ground) | F6 |  |
| Team Edit | 0.1.6 | Several people edit one model, real-time updates | comm. |  |
| Bill of material | 3.8.3 | Counts components, attributes, weight, price, exports list | comm. | ★ |
| SmartLock | 1.2 | Password-locks a model | comm. |  |
| Xref Manager | 6.1 | Links SKP and DWG/DXF as external references (Windows settings) | comm. |  |
| Calc | 1.0 | Opens system calculator | comm. |  |
| Repeat Undo Tool | 1.2 | Free undo/redo traversal | comm. |  |
| OnScreen Rolling Reel | 1.1 | Shows current command and shortcut on screen (tutorials) | comm. |  |

### 4.24 AI features (6 tools)

See section 3.1 for detail. Cloud-based, credit-gated.

| Tool | Ver | Published purpose / features | Origin | Value |
|---|---|---|---|---|
| SUAPP AIT | 1.0.7 | AI assistant platform: agents, viewport capture, code lookup | SU | ★ |
| SUAPP AIM | 1.2.8 | Text/image to 3D models, one-click into SketchUp | SU | ★ |
| SUAPP AIC | 1.1.3 | AI concept images from text and presets | SU |  |
| SUAPP AIA | 2.0.3 | Image/video to animated scenes | SU |  |
| SUAPP AIL | 1.0.1 | Real-time AI rendering that updates as you model | SU |  |
| SUAPP AIR | 4.1.7 | AI rendering from model view, many styles and edit tools | SU | ★ |



## 5. Tools unavailable, discontinued, paid, restricted, undocumented

| Item | Status | Basis |
|---|---|---|
| All SUAPP AI products (AIR, AIM, AIC, AIA, AIT, AIF, AIL) | Paid, credit-gated; no free tier | suapp.ai/member |
| SUAPP library (all 501) | Membership-gated; price not public (Pro vs free edition difference not published) | suapp.com/member |
| Selection Elf | "limited-time trial" of full release | plugin/570 |
| AIFlow Elf | Appears only on suappelf.com, not in the library list; undocumented | suappelf.com |
| Road Elf 1.0.8 (curved roads) | Listed in version history but download offers 1.0.7 | plugin/568 |
| SUAPP AIL | One-line description only | list/4 |
| Beta/pre-release: Terrain Reshaper (1.0_beta), Bezier Surface (0.1.5, "some functions unavailable"), CLF Shape Bender (0.6.1 beta), Repair Add Face DWG (0.2.0 beta), Zorro (2.0beta), 2dBoolean (1.2 beta), Cloud (8.0b), Parametric Modeling (0.0.7), Sphere/other 0.x | Unfinished | list pages |
| Legacy scripts dated 2004-2013 (e.g. Dispatchobjects, Opener, Rotated Rectangle Hole Tool, Hide All, Unfold Tool, Random Select, Extrude Line Tool, Zorro, Cleanup Model 2005, Delete ConPoints Only, Lines2Tubes 2008, Repair Broken Lines 2004, Dline 2010) | Likely outdated on current SketchUp (inferred); SUAPP claims blanket "6 to 26" compatibility for its own tools only | list pages |
| Windows-only: Smart CAD2SU Blox Tool (SU2020+), Xref Manager reference settings | Platform limit | list pages |
| "FREE"/Lite builds: FlatText FREE, Profile Builder Free, Curic Section Lite | Paid parent products exist (inferred from names; not verified) | list pages |
| SmartLock | Password-locks a model: security feature, restricted | list/27 |
| Sketchucation/Extension Warehouse presence of SUAPP library | Not found; only AIM/AIC/AIT on SketchUcation (403 to fetcher) | search |
| Bilibili/YouTube tutorial text | Not retrievable; no per-tool manual for non-Elf tools | fetch failures |
| Totally undocumented beyond one line | All ~490 non-Elf library tools | list pages |

## 6. Findings for ARCHITECT AI

1. Real overlap with ARCHITECT AI: HouseLayout Elf (walls, openings, CAD import), MAJ/MultiWall/T2H/BIM-Tools/SketchUpBIM/LSS Arch (BIM-style building elements with quantities), CAD cleanup (Makeface/Auto Face/S4U Make Face/Architect Tools), AIM (image to 3D), AIR (render), AIT (copilot, building-code lookup), Sunlight Elf/LSS Chronolux/Shadow Analysis (sun studies).
2. SUAPP's moat is breadth by redistribution plus a China-first cloud AI stack, not depth: per-tool docs are one line, no unified data model (walls, rooms, levels are separate plug-ins by different authors, inferred).
3. Build better: one shared building model (levels, walls 230/150, openings, rooms, schedules) so every tool reads the same data; plan-first generators with validation; no placeholder blocks; local AI (TripoSR/TRELLIS) as a free tier; honest per-tool manuals.
4. Clean-room note: nothing here is derived from decompiled or downloaded code. Ruby-level behaviour is inferred from public descriptions only.
5. Open questions for a later pass (needs sign-in or purchase, so not done): Pro vs free edition difference; the "300+" claim; licence of redistributed community tools; exact price of the library membership.

## 7. Source list

- https://suapp.ai , /aim , /air , /aia , /ait , /aic , /aif , /member , /blog/article-32-1.html
- https://suapp.com , https://www.suapp.com/member , https://www.suapp.com/en/list/1 to /en/list/51 , /en/category/32 , /en/plugin/1, 551, 567-572, 574
- https://suappelf.com
- https://sketchucation.com/plugin/2807-suapp_aim , /2777-suapp_aic , /2918-suapp_ait (search snippets only)
- https://www2.food4rhino.com/en/node/4820
- https://dev.to/futureform_lab/suapp-aim-is-one-of-the-most-useful-ai-technologies-for-architecture-landscape-interior-design-3id7
