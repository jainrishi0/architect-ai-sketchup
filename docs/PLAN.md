# ARCHITECT AI — Architecture and Roadmap

Target: SketchUp 2026 on Windows 11, NVIDIA RTX 3080 Ti Laptop (16 GB VRAM), 32 GB RAM.
Principle: local, free, open-source first. Paid or large downloads only after explicit approval.

## 1. Architecture

```
┌──────────────────────── SketchUp 2026 ────────────────────────┐
│  Ruby extension  (extension/)                                  │
│   • menus, toolbars, HtmlDialog panels (approval UI)           │
│   • Bridge  — async JSON over HTTP to 127.0.0.1:8765           │
│   • Builder — executes engine "operations" as one undo step    │
│   • Readers — exports model state (selection, tags, materials) │
└───────────────────────────────┬───────────────────────────────┘
                                │ versioned JSON protocol (v1)
┌───────────────────────────────▼───────────────────────────────┐
│  Local AI engine  (engine/, Python 3.12)                       │
│   cad/        DXF/DWG reading, layer + symbol interpretation   │
│   plan/       floor-plan generation, options, approval state   │
│   geometry/   walls, openings, slabs, roofs, stairs → ops      │
│   interior/   furniture, joinery, kitchen/wardrobe automation  │
│   materials/  finishes, lighting, material libraries           │
│   drawings/   plans/sections/elevations, BOQ (xlsx/pdf)        │
│   render/     adapters: Blender Cycles, ComfyUI, V-Ray, ...    │
│   rules/      data-driven rule packs + evaluator (10,000+)     │
│   models/     model manager: one GPU model loaded at a time    │
└───────────────────────────────┬───────────────────────────────┘
                                │
┌───────────────────────────────▼───────────────────────────────┐
│  Local runtimes: Ollama (LLM + vision), ComfyUI (images),      │
│  Blender (render). Installed only after approval.              │
└───────────────────────────────────────────────────────────────┘
Windows installer (Inno Setup) + dashboard: installs extension, engine, runtimes.
```

Key decisions:
- **Ruby stays thin.** SketchUp's Ruby is single-threaded and blocks the UI. All reasoning, CAD parsing,
  AI calls and rule checks run in the Python engine. Ruby only reads the model and applies operations.
- **Engine returns operations, not code.** e.g. `{"op":"box","name":"Wall","origin":[x,y,z],"size":[w,d,h]}`
  in millimetres. Ruby whitelists operation types. Every build is one undoable SketchUp operation.
- **Security:** engine listens on 127.0.0.1 only, rejects non-local `Host` headers and non-JSON requests
  (blocks web pages from driving it).
- **Rules are data, not code.** YAML rule packs (codes, ergonomics, clearances, joinery standards) run by one
  evaluator. 10,000+ rules scale by adding data, with each rule carrying its own test fixture.
- **GPU budget (16 GB VRAM).** Model manager loads one heavy model at a time:
  LLM/vision 7–14B quantised ≈ 5–10 GB; image diffusion + ControlNet ≈ 8–12 GB; Blender uses GPU only while rendering.
  32 GB RAM allows CPU offload for larger models at lower speed.

## 2. Phases (each ends with tests passing, a commit and a push)

| # | Phase | Working result | Test gate |
|---|-------|----------------|-----------|
| 0 | Foundation | Engine + extension talk; test room built in SketchUp | `engine/tests`, SketchUp self-test |
| 1 | Native extension | Toolbar, HtmlDialog panel, settings, `.rbz` packaging | self-test loads `.rbz` |
| 2 | Reliable bridge | Job queue, progress, cancel, engine auto-start, reconnect | engine kill/restart test |
| 3 | CAD interpretation | DXF import → walls/doors/windows/rooms detected (ezdxf, Shapely) | sample DXF fixtures |
| 4 | Plan generation + approval | Brief → plan options → approve/reject in panel | plan validity tests |
| 5 | Geometry generation | Approved plan → walls with openings, slabs, roof, stairs | geometry checks in SketchUp |
| 6 | Interior + joinery | Furniture layout, kitchen/wardrobe/joinery components | clearance rule tests |
| 7 | Materials + lighting | Material library, finishes schedule, light placement | scene checks |
| 8 | Drawings + BOQ | LayOut/PDF sheets, quantities to Excel | quantity tests vs known model |
| 9 | Rendering | Blender Cycles + ComfyUI (free); V-Ray/Enscape/D5/Twinmotion via your licences | render smoke tests |
| 10 | Rule framework | Rule packs, evaluator, report UI, 10,000+ rules | per-rule fixtures |
| 11 | Installer + dashboard | One-click Windows installer, engine/model dashboard | clean-machine install test |

## 3. Dependencies (approval needed before each download)

| Dependency | Phase | Cost | Approx. size |
|------------|-------|------|--------------|
| Python 3.12 (installed), Git (installed) | 0 | free | — |
| ezdxf, Shapely, NumPy, OpenCV (pip) | 3 | free, open source | < 200 MB |
| ODA File Converter (DWG → DXF) | 3 | free (freeware, not open source) | ~ 100 MB |
| Ollama + LLM/vision model (7–14B, quantised) | 4 | free | 5–10 GB per model |
| openpyxl / reportlab (BOQ, PDF) | 8 | free | small |
| Blender (Cycles render) | 9 | free, open source | ~ 400 MB |
| ComfyUI + SDXL/ControlNet weights | 9 | free (check each model licence) | 8–15 GB |
| V-Ray / Enscape / D5 / Twinmotion | 9 | **paid, your licence** — integration only where their APIs allow | — |
| Inno Setup (installer) | 11 | free | small |

Exact model choices are verified (licence, VRAM fit, quality) at the start of their phase.

## 4. Status

| Phase | Status |
|-------|--------|
| 0 Foundation | Done 2026-11-04 |
| 1 Native extension | Done 2026-11-04 — `.rbz`, toolbar, panel, 17/17 in-SketchUp checks |
| 2 Reliable bridge | Done 2026-11-04 — jobs, progress, cancel, engine supervisor; 24/24 checks × 2 fresh launches (see PHASE2.md) |
| Units | Done 2026-11-04 — per-project measurement system (mm, cm, ft + in, m); see UNITS.md |
| 3 CAD interpretation | In progress — inventory report done; recognition waits for real sample DXF files |
| Furniture F0–F3 | Built; reviewed (REVIEW_F0-F3.md); correction milestone done (REVIEW_F0-F3_CORRECTIONS.md); **approved 2026-11-05 as LOD 2 prototypes** (tag `furniture-f0-f3-approved`); known limits in that report §5 |
| Furniture F5 core | Image + dimensions + dedicated per-component materials → complete furniture (FURNITURE_REFERENCE.md); defining capability; phases R1–R7 after the F0–F3 review (baseline tag `furniture-f0-f3-review` = 42b6b84) |
| I1 Integration | Done 2026-11-05 — Furnish room builds F0–F3 furniture in rooms; one materials library; BOQ includes furniture (I1.md) |
| A1 Architecture | Done 2026-11-05 — RCC frame (visual), walls with real openings, flush door, sliding + casement windows, lintels, chajjas; layouts keep openings clear (A1.md) |
| Demo room | Done 2026-11-05 — integrated demonstration room: 3 wall types, door + 3 window types, RCC frame (visual), false ceiling, roof slab, F0–F3 furniture (DEMO_ROOM.md) |
| D1 Demo detailing | Done 2026-11-05 — wall layers + finishes, per-wall thickness, partition door, door/window detailing, skirting, cornice, cove/flat ceilings, GI framing, lighting + electrical, stated BOQ quantities (DEMO_D1.md); awaiting visual review |
| B Room pipeline | Done 2026-11-05 — universal RoomSpec pipeline, Build Room presets (plain / finished), D1 limits fixed, Upgrade room; engine 57/57, SketchUp 77/77, review 28/28 (MILESTONE_B.md, tag `milestone-b-review`); **approved 2026-11-05** (tag `milestone-b-approved`) |
| Library (permanent) | Architected (LIBRARY.md): self-expanding furniture / material / board / hardware / architecture library with a daily safe-update system; phases L1–L7 after furniture review |

## 5. Build, install, test

1. Engine unit tests: `cd engine` then `py -m unittest discover -s tests -v`
2. Engine: started automatically by the extension (config from step 3). Manual: `cd engine` then `py -m architect_engine.server`
3. Build + install extension: `py tools/build_rbz.py --install` (or install `dist/architect_ai-<version>.rbz`
   with SketchUp **Extensions → Extension Manager → Install Extension**)
4. Close SketchUp, then: `powershell -ExecutionPolicy Bypass -File tools\selftest_sketchup.ps1`
   — starts SketchUp with `ARCHITECT_AI_SELFTEST` set; the installed extension tests itself in the fresh
   startup model only (never a saved or edited one) and writes `tmp\selftest_result.json`.

Daily launch: desktop shortcut **SketchUp 2026 + ARCHITECT AI** runs `tools/launch_sketchup.ps1`, which opens SketchUp on `%LOCALAPPDATA%\ArchitectAI\starter.skp`, and the extension replaces it with File > New
(default template), so there is no Welcome screen. SketchUp 2026 shows the Welcome screen on every plain start and
loads Ruby extensions only after it closes; `ShowWelcomeWindowOnStart` and `-template` were tested and do not skip it.

Notes: SketchUp 2026 ignores `-RubyStartup`, hence the environment-variable hook.
AI Design stays disabled until a local model is approved and installed (Phase 4).
