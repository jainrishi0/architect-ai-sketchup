# SUAPP AI: public feature research (clean-room, public pages only)

Scope: six SUAPP product pages (AIR, AIC, AIA, AIM, AIT, AIF), the member/pricing page, the blog, the help center and release notes. About 40 page fetches plus 1 web search. No login, no installers, no private APIs. All text is paraphrased. Dates on the site run to 2026-12-01.

Short URL keys: S=https://suapp.ai, B=https://suapp.ai/blog/article-N-1.html, H=https://suapp.ai/help?catid=N.

## 0. Cross-tool facts

| Capability | Detail | Source URL | Confidence |
|---|---|---|---|
| Suite composition | Five core tools: AIR (image-to-image render), AIC (text-to-image), AIM (3D from image/text), AIA (image-to-video), AIT (design assistant/agent). AIF (AI Flow, infinite canvas) is a sixth product page. The suite is cloud-GPU based and also works in a browser. | S/blog/article-49-1.html ; S/aif | high |
| Platform availability | AIR plugin: SketchUp, Rhino 7/8, Revit, 3ds Max, Blender, Photoshop, AutoCAD, Archicad. Desktop app: Windows, Windows ARM, macOS Apple/Intel. AIM plugin: SketchUp, Rhino 7/8, 3ds Max, Blender. AIC plugin: SketchUp, Photoshop. AIA plugin: SketchUp. AIT plugin: SketchUp. | S/aim (download panel) | high |
| Third-party listings | SketchUcation lists SUAPP AIM (v1.0.1, subscription), AIT ("AI Talk") and AIC (v1.0.0). No AIR listing and no Extension Warehouse listing turned up in one search. | https://sketchucation.com/plugin/2807-suapp_aim ; https://sketchucation.com/plugin/2918-suapp_ait ; https://sketchucation.com/plugin/2777-suapp_aic | medium |
| Plans | Basic $99/3 mo: 5000 credits/mo, web AIR only. Standard $199/3 mo: 10000 credits/mo, adds AIR plugins for SketchUp, Rhino, Revit, 3ds Max, Blender, Photoshop, AutoCAD. Pro $399 list ($299.25 shown)/yr: 20000 credits/mo, adds AIF, AIM, AIT, AIC, AIA and web AIM/AIC/AIA. Max $799 list ($599.25 shown)/yr: unlimited credits and renders, plus unlimited Nano Banana Pro/2/2.1 and GPT Image 2/2.5. | S/member | high |
| Credit costs | AIR HD 10 per image. AIR UHD 20. AIR Banana 30-50. AIR GPT 20-50. AIR Seedream 40-80. AIR Edit tools 10 per image. AIC 1 image 10, 4 images 20, UHD 20. AIA image-to-video 100 per video. AIM default 20 per model. AIM HY3D 150-300 per model. | S/member | high |
| Credit rules / data | Credits are deducted only for successful tasks. User keeps ownership and commercial license of outputs. The site says inputs and outputs are not used for training. Typical output in under 20 s, fastest 5 s. Editing or animation can take 1-2 min. | S/member (FAQ) | high |
| Plan feature matrix | Per month on Basic/Standard/Pro: 500/1000/2000 HD renders. Cloud storage 1 mo / 1 mo / 1 yr / unlimited. 1 seat per plan. Control methods listed: Lock Style, Lock Massing, Lock Material, Batch Generation, Iteration Generation, Smart Object Detection, Prompt Template, Upscale Before Download. | S/member | high |
| Sizes are brand claims | Blog posts repeatedly flag speed and model-name claims as vendor material to verify against the live interface. | B/53, B/55, B/56 | high |

## 1. AIT (design agent / "AI Talk")

| Capability | Detail | Source URL | Confidence |
|---|---|---|---|
| Positioning | Conversational hub and agent workspace. One chat calls rendering, modeling, concept, animation and building-code agents. Claims: 2 capability areas, 4 input modes, 10+ specialist agents, 8 design stages. | S/ait | high |
| SketchUp viewport input | Page says it "reads SketchUp scenes" and captures the active viewport in real time so the AI sees the model as it stands (example: "generate an aerial view of the business center"). | S/ait | high |
| Other inputs | Natural-language brief; sketches, photos or renders (reads spatial relations; "colorize the site plan"); still image to video ("turn it into a night scene"). Uploads of DWG, DXF, PDF and SKP for the SU Modeling and CAD assistants, with cloud preview. | S/ait ; H14 (20261113) | high |
| Agent routing by @mention | Typing @ calls an agent: SUAPP AIR (visualization), AIM (3D), AIC (concept images), AIA (video), Standard Assistant (building-code lookup), Image Interpreter (image analysis), Banana Assistant (Nano Banana Pro), PPT Assistant, GPT Assistant (GPT Image 2), SU Modeling Assistant. | S/ait | high |
| Automatic orchestration | Splits a compound brief into subtasks (e.g. render, edit, model), dispatches agents in sequence, and feeds each output into the next step. | S/ait | high |
| Planning | Release notes list "multi-step planning" with an improved output display, and an upgrade to automated multi-step workflows. | H14 (20260430, 20260409) | high |
| Memory / history | "Profile and User Memory" added 2026-04. Blog describes memory that keeps area targets, setbacks and style rules across turns. | H14 (20260409) ; B/52 | medium-high |
| Confirmation / undo | Nothing found on confirmation prompts, undo or rollback of model edits. | none | not found |
| Design reasoning | Gives design reasoning, option comparison reports, technical guidance from a design knowledge base, critique, and decision records. Example: a 500 m2 villa brief gives a concept, colour floor plans and four exterior views. | S/ait | high |
| Building-code assistant | Looks up regulations such as fire, daylight and building spacing. Can rebuild a code-analysis sheet from an image with tables kept. The blog says to verify, as a chat cannot certify compliance. | S/ait ; B/49 ; B/52 | high |
| SU Modeling Assistant | Agent mode: natural-language prompts drive generation and successive edits of a 3D model. Text-to-3D and image-to-3D, cloud-based. Released 2026-09-15. | H14 (20260915) | high |
| CAD / Drawing Assistant | Image, SKP, PDF or CAD to layered editable DWG in the cloud, with browser preview, basic geometry edits and export. Examples: image to CAD, product photo to a full set of detail drawings, rendering to elevations and details, typical floor from a ground-floor plan, furniture layout on a CAD base. Released 2026-11-13. | B/47 ; B/52 ; H14 | high |
| PPT Assistant | Builds native editable PPTX from a text outline or images. Up to 5 key images per batch and a user-set slide count. Text boxes and frames stay movable. | B/52 ; H14 (20260915) | high |
| GPT / Banana assistants | GPT Assistant runs GPT-Image-2 (added 2026-04-30). Banana Assistant accepts up to 5 uploaded images. | H14 (20260430, 20260409) | high |
| Other controls | AIA and GPT assistants gained "additional generation parameters" (not specified). Mobile H5 interface. | H14 | medium |
| Limits stated | Chat is not a replacement for CAD/BIM. The generated DWG is a starting draft. Format claims should be tested per release. Model scale, envelope and coplanar faces need checking. | B/52 | high |

## 2. AIA (image to video)

| Capability | Detail | Source URL | Confidence |
|---|---|---|---|
| Core | Image to Video and Video Filter. Still image to motion in about 3 min. | S/aia | high |
| Inputs | One image (render, visualization, site photo, sketch, massing capture). Start and end frames for transitions. Text-to-video mode added 2026-11. | S/aia ; B/49 ; H14 | high |
| Models | Four motion engines named: SenseMotion (V3 since 2026-09), ViewMotion, Flow Motion, World Motion. UI shows "Animation Model: FlowMotion". | B/54 ; B/50 ; H14 ; S/aia | high |
| Settings | Animation model, Style (e.g. Preserve Source), Preset (e.g. Lift), camera move (e.g. slow push-in), motion strength, prompt. These are tunable independently. | S/aia | high |
| Presets | 83 image-to-video presets in 5 domains: architecture, residential interior, landscape, product, digital. Examples: Season Timelapse, Day to Night, Build Progress, Day-Light Shift, Fit-out Stages, Fountain Pulse, Plant Growth, Exploded View, Scene Switch, Wireframe Build. Prompt field reads "None, the preset writes it for you". | B/54 | high |
| Custom presets | Users can save custom prompts as presets (2026-11). | H14 | high |
| Video Filter | 1,000+ style presets restyle existing footage. Day/night switch. Source composition preserved. | S/aia | high |
| Camera | Push-in, orbit, cutaway, day-to-night, camera transitions between start/end frames (exterior to interior), multi-view generation (elevation, aerial, eye level), automatic storyboarding into a shot sequence. Direction, arc and speed controls are mentioned. | S/aia ; B/54 | high |
| Effects | Rain, snow, fireworks, particles, neon. Weather studies (sun, rain, fog, snow). Lighting studies. Foliage, water and cloud motion. | S/aia | high |
| Audio | Sound-effect presets and custom audio input (Flow Motion, 2026-04). Sound presets shown in the preset board. | H14 (20260409) ; B/54 | medium-high |
| Aspect ratio | The board shows aspect-ratio options. The list is not given. | B/54 | low |
| Duration / fps / resolution | Not stated. Page says "longer sequences", and the UI mockup shows a 00:08 timer. | S/aia | low |
| Cost / plan | 100 credits per video. Pro plan or above (web AIA is in Pro). The page says membership gives "unlimited generations", but the credit table contradicts this for non-Max plans. | S/aia ; S/member | medium (conflict) |
| Workflows | (1) Final image to video. (2) Sketch or massing capture to AIR render (50+ render types) to video. | S/aia | high |
| SketchUp integration | AIA plugin exists for SketchUp. Details of viewport capture or scene sync are not described. AIT can call AIA from chat. | S/aia ; S/ait | medium |
| Limits | Geometry can warp or invent floors. The blog advises short travel, naming fixed elements, and treating clips as conceptual only. | B/54 | high |

## 3. AIC (text to image)

| Capability | Detail | Source URL | Confidence |
|---|---|---|---|
| Core | Text brief to concept image. 1000+ curated presets in 14 categories. | S/aic | high |
| Categories | Image Style, Environment & Weather, Light & Tone, Composition & View, Atmosphere & Mood, Cultural Activities, Architectural Design, Landscape Design, Plant Design, Interior Design, Planning Design, Art Design, Architectural Masters, Master Design. Presets combine freely. | S/aic | high |
| Input modes | Text only, or text plus reference image (image slot beside the prompt). Reference carries visual language and the words say what to keep or change. | B/56 | high |
| Prompt helpers | Recommend and Refinement helpers tidy a rough prompt. Large prompt box. | B/56 | high |
| Panel tools on page | Preset Library, Image Reference, Idea Variations, HD Enhance. "Explore More" makes four options from one input. | S/aic | high |
| Models | Landing page: Lingxi (fast), Extreme (precise understanding), ExtremeV2 (upgraded 2026-03). Current workspace per blog: Free Creative (default), Free Banana, GPT Image. | S/aic ; B/56 ; H14 | high |
| Output | Quality 1K or 2K. Quantity 4 or 1. Aspect ratios 1:1, 2:3, 3:4, 9:16, 16:9, 4:3, 3:2, 2:1. HD enhancement and lossless upscaling. UHD option costs 20 credits. | B/56 ; S/aic ; S/member | high |
| Negative prompt / seed | Not found. | none | not found |
| Handoff | Send chosen concept to AIR (materials, lighting) or AIA (animation) with one click. | S/aic | high |
| Plugins | SketchUp and Photoshop. | S/aic | high |
| Limits | Not a model or drawing. A higher resolution does not make it more accurate. | B/56 | high |

## 4. AIM (image or text to 3D)

| Capability | Detail | Source URL | Confidence |
|---|---|---|---|
| Inputs | Text, single image, multi-view image set, and source image plus visual reference. CAD linework is used as a dimensional base in agent mode. | S/aim ; B/51 | high |
| Modes | Fast (lightweight; upgraded with PBR textures 2026-05). Fine (high-fidelity, multi-angle image support). Part (splits an object into independently editable components such as seat, back, arms, legs). | S/aim ; B/32 ; B/51 | high |
| Backends / engines | Default, SEED 3D, HY3D, Tripo, Hunyuan. Tripo and Hunyuan added 2026-03. Tripo and HY3D modes added 2026-04. Trellis 2 and HY3D appear in AIF. | B/51 ; H14 ; S/aif | high |
| Agent Mode | Conversation-driven generation and repeated edits (also exposed as AIT SU Modeling Assistant). Handles text, image and CAD inputs. Supports PBR mode, walk mode, explosion animation, build animation and cloud browsing (2026-11). Section views are also mentioned. | B/51 ; H14 ; H14 (20260915) | high |
| Auto-modeling (GPT-6 era) | The post says scene auto-modeling takes 10-40 min. File sizes 100 KB to 15 MB, mostly 3-8 MB over 100+ test models. Inputs: sketch, photo, render, interior floor plan, annotated analysis diagram, massing plus reference image. It can include structure and floor-by-floor rooms. The post claims up to 95%+ similarity in some renovation tests. Treat as vendor claims. | B/46 | medium |
| Speed / cost | Complex standalone form in about 2 min. 20 credits per model by default. 150-300 credits for HY3D. | B/49 ; S/member | high |
| Editing in tool | Colour and opacity adjustment. Material editing (texture maps, scale, UV placement, preset library, custom textures). Mesh optimization (reduce polygon count, keep silhouette). | S/aim | high |
| PBR | Fast mode outputs PBR (reflectivity, roughness) said to work in Enscape, V-Ray and Lumion without UV remapping. | B/32 | high |
| Mesh vs editable | Generated assets are meshes. The SKP export keeps component grouping so users can measure, section, push-pull and apply V-Ray or Enscape PBR materials. Part mode gives separable components. The blog advises checking for non-manifold faces. This is not parametric. | B/51 ; B/50 | medium-high |
| Formats | SKP (SketchUp) and GLB (glTF) stated. One-click send to SketchUp, 3ds Max, Rhino, Blender or web app. | B/51 ; S/aim | high |
| Scale | Models arrive at arbitrary scale. The post tells users to check absolute scale and alignment to project datums. | B/52 ; B/51 | medium |
| Use cases | Furniture, fixtures, landscape entourage, product concepts, architectural components, art toys. | S/aim ; B/32 | high |
| Limits | Single image gives no back or interior information. Check non-manifold faces. Open in a blank file first. | B/51 | high |

## 5. AIR (AI render)

| Capability | Detail | Source URL | Confidence |
|---|---|---|---|
| Positioning | Inspiration tool, not a photoreal renderer. About 20 s per image, 5 s for light studies. | https://suapp.ai/help?catid=4 ; S/air ; B/53 | high |
| Input methods | Screenshot of the current SketchUp view (button top-left), file upload, drag-and-drop, Ctrl+V paste. | H5 | high |
| Input types | Five modes: detailed model, massing model, linework, sketch, doodle. Also site photos, floor plans, site boundary. Camera advice: human-eye perspective, two-point, central subject, remove text and guides. | S/air ; H5 | high |
| Scene sync | A SketchUp Scene saved as a fixed camera is recommended. No live scene sync or geometry export from SketchUp is described. Only a viewport image is used. | B/53 ; H5 | medium |
| Styles | Page says 1,000+ styles, 370-400+ Lingxi V2 presets. The older help page says 600+ styles in 12 categories. Plan table: Architecture 150+, Interior 120+, Public 140+, Landscape 30+, Hand-painted 40+, Lingxi smart 50+. | S/air ; H14 ; H5 ; S/member | high |
| Creativity | "Creativity Weight" slider, default 0.5. Lower gives freer results and higher stays closer to the input. | H6 | high |
| Prompt | Free text with per-keyword weights. Creative presets, custom presets, Prompt Refinement and Free mode. | H6 | high |
| Reference | Style Reference (a reference image has more influence than the chosen style). Up to 4 reference images for Lingxi V2 Banana style. Consistent generation from 2-4 input images in Project Canvas. | H6 ; H14 | high |
| Models | Lingxi, Nano Banana Pro/2/2.1, GPT Image 2/2.5/2.6, Seedream 5.0 Pro/5.5, Omni Creative 2.0. The page says it routes models automatically. Native 4K for Banana Pro and GPT Image. | S/air ; H14 | high |
| Resolution / aspect | 8K output claimed. The Image Enhancer lossless mode is up to 8K. GPT Image gives 1K/2K/4K. Custom aspect ratios for Banana and GPT-Image-2 styles. | S/air ; H14 | high |
| Control | Lock Style, Lock Massing, Lock Material. Batch generation and iterative generation. The Smart Object Detection option is listed. | S/member ; B/49 | medium-high |
| Editing tools (50+ claimed, 12+ in plan list) | Inpainting, Outpainting, Collage (transparent PNG assets, with scale/rotation), Sketch (doodle new elements), Implanting, Material Replacer (library or uploaded texture on a mask), Magic Remover, Person Fixer, Background Remover, Space Lighting, Transfer Ambiance (atmosphere gallery), Style Reference, Image Enhancer, Upscaler, Cropper. | H7 ; S/air ; S/member | high |
| Selection tools | Brush, Lasso, Quick, Precise (colour blocks), Instant (right-click excludes), Reset. | H7 | high |
| Creative Editing | Prompt-based edits for day/night, season, viewpoint, adding or removing objects, local materials, with optional masks. Presets or a custom prompt mode. | H6 | high |
| Viewpoint Shift | Target View (turntable-like) and Roam mode (point-cloud navigation). Includes outpainting. | B/38 ; H14 | high |
| Specialised | Image to CAD (DWG preview, basic edit, export), Plan to 3D (aerial and perspective from a plan), Roam (navigable 3D from one image), Image Layer (separate text/objects, PSD or PPT export), Panorama Render (360, uploaded panoramas, stitching), 3D model to image. | S/air ; H14 | high |
| Project Canvas | Projects, history import, annotation tools, compare, group, auto layout, batch import/download, Scale Up, Crop, Split, Compare with Input, Mark and Lock Image. | S/air ; H14 | high |
| Modes | Basic Mode (preset plus a few controls). Canvas Mode (all tools plus project canvas and asset management). | S/air | high |
| Galleries | Collage, Material, Style Reference (with facade references), Atmosphere Reference. | S/air ; H14 | high |
| Use cases | Site analysis, design direction, site planning, rendered plan, sketch development, massing studies, photo-based studies, precision rendering, targeted edits. | S/air | high |
| Import to model | Output is an image. AIR does not push geometry back into the SketchUp model. | B/53 | medium |
| Limits | Can change geometry. Check corners, mullions and joints. Not for permits or final physical accuracy. | B/49 ; B/53 | high |

## 6. AIF (design workflow / AI Flow)

| Capability | Detail | Source URL | Confidence |
|---|---|---|---|
| Core | An infinite canvas holding images, drawings, documents, video and 3D, with relations between source materials, tasks, outputs and versions. | S/aif ; B/55 | high |
| Launch | Released 2026-09-15 as "AI Flow". | H14 (20260915) | high |
| Models | GPT Image 2/2.5/2.6, Nano Banana 2/2.1/Pro, Seedream 5/5.5, Wan 3.0, Flux.2 Klein, Gemini Omni, Seedance 2.5, Trellis 2, MiniMax, HY3D. | S/aif ; B/55 | high |
| Workspaces | Image (materials, local edits), Video (camera, pace, colour), 3D (furniture, spatial relations, viewpoints), PPT (page structure), CAD (floor plans, layers, annotation). | S/aif ; B/55 | high |
| Parallel options | Branch several directions side by side, compare versions, and keep rejected ones. | S/aif ; B/55 | high |
| Tools | Packaged tasks for site analysis, ideation, image processing, diagrams and presentation generation. | S/aif | medium |
| Video effects / 3D | Video effect presets. The 3D preview supports real-time rendering. | H14 | high |
| Process | A six-stage frame: understanding, ideation, refinement, scene modeling, presentation, analysis. | B/55 | high |
| SketchUp link | No plugin or SketchUp-specific integration listed for AIF. It is a web workflow. | S/aif | medium |

## Not found / unverified

- Exact AIA duration, fps, resolution, aspect-ratio list, and number of selectable camera moves.
- AIC negative prompt, seed, batch beyond 1 or 4, any inpainting inside AIC.
- AIT: confirmation prompts, undo, and which edits write into the open SketchUp model. Whether scene changes are applied in place or imported as new components.
- AIM: units and scale handling, face-count numbers, whether SKP output is components or one group, UV and texture format details, API.
- AIR: exact render time in a plugin vs the web version, and any live link from SketchUp scenes or styles to AIR.
- Extension Warehouse listings, YouTube and Bilibili descriptions, and the 2023-2025 changelogs were not opened (YouTube channel and playlist links exist at https://www.youtube.com/@sketchupbar3762).
- Unreached blog articles (about 8 AIR tutorials such as articles 4, 11, 20, 23, 25, 31, 37, 40) and the other product-page pricing detail.
- Some claims are marketing (3M+ users, 95% similarity, "unlimited generations"). Credit table and plan limits conflict with "unlimited" on AIA.
- Page text came through a headless text dump. Videos and images were not seen, so on-screen controls beyond text are unverified.
