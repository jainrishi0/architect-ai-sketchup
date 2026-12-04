# Ecosystem audit — Phase 1 of the unified platform directive

Date: 2026-12-04. Read-only audit by four parallel agents plus direct checks. Nothing was installed, registered or committed.
Status words: **WORKING-tested** (a test or run proves it), **PARTIAL**, **STUB** (discovery only), **PLANNED** (doc only),
**NOT VERIFIED** (exists, never run in this audit). MCP *connectivity* (a server is configured) is never counted as *integration*.

## 1. Project inventory

| # | Project | Path | Stack | Size | Role in the platform |
|---|---|---|---|---|---|
| P1 | ARCHITECT AI (SketchUp extension + engine) | `Videos\raw & rested\architect-ai-sketchup` | Ruby 30k lines (55 files) + procedural kernel 9.2k + UI 6.6k JS/HTML; Python engine ~44k; tools ~11.7k | 278 commits, 49 dirty paths | **Hub candidate**: engine HTTP server, MCP stdio server, drawings, furniture, AI Studio |
| P2 | CAD automation (archcad) | `Documents\Codex\architectural-cad-bim-automation` | Python 3.12 stdlib core, 22.4k lines; PS1/LISP for accoreconsole | 4.7 GB (4.4 GB outputs) | Drawing-set generator, rules, IFC4, knowledge base |
| P3 | archcad worktrees | `Documents\Codex\architectural-cad-bim-automation-worktrees\` (9) + `-production-readiness` | Python | 196 MB | 8 `agents/*` branches **not merged**, stale since 2026-11-07, diffs not read |
| P4 | Data pack | `Videos\raw & rested\CARBON_DATA_PACK_2026-11-27` | JSON/JSONL/MD/CSV | 4.1 MB, 177 files | Knowledge chunks, 351 rules, India standards, PBR index, competitor research, Master Bible RAG |
| P5 | Build prompts | `Videos\raw & rested\GEMINI_PROMPT_*.md` (5) | Markdown | 331 KB | Build briefs for ARCHITECT AI, CAD, Vastu, roadmap |
| P6 | Client projects | `3bhk-interior`, `SECOND_HOUSE_LUXURY_INTERIORS`, `BEDROOM_16x15_LUXURY`, `VANA_DWG`, `VANA_3D` | Python scripts, Blender/V-Ray, DWG | ~9 GB | Reference deliverable sets, test fixtures (possibly confidential) |
| P7 | 3ds Max MCP | `A:\3DSMAX\mcp\3dsmax-mcp` | Python + MaxScript, 33 local patches | — | Max bridge, registered only in P1 `.mcp.json` |
| P8 | Revit MCPs | `AppData\Roaming\pyRevit-Master\extensions\revit-mcp-python.extension`; `AppData\Local\RevitMCP-build` (C#/TS) | 3rd-party | — | Two servers integrated, Autodesk read-only server fails to connect |
| P9 | AutoCAD MCPs | `~\.claude-arch\{autocad-mcp, cad-mcp, autocad-mcp-pro}` | Python | — | Registered for P2 project only |
| P10 | Blender MCP | uvx package + `blender_mcp.py` addon | Python | — | Global; duplicated by blender-skills plugin |
| P11 | Studio Nova | `Documents\ECC-check\studio-nova` | Node 22, zero deps, Ollama, ComfyUI | 19 tests | Marketing agency app, not CAD; no git |
| P12 | OpenMontage | `Videos\OpenMontage` | clone of calesthio/OpenMontage | ~680 files | Video pipeline |
| P13 | open-higgsfield | `Videos\raw & rested\open-higgsfield` | Next.js | 161 MB | Multi-model image/video prompt UI |
| P14 | OmniRoute | npm global `omniroute` 3.8.52, `~\.omniroute` | Node | — | LLM router, **disabled** (autostart moved to backup) |
| P15 | ComfyUI + local models | `C:\ai-studio\ComfyUI`, `A:\AI_MODELS` | Python | — | No MCP; reached via Studio Nova / cli-anything / P1 runners |
| P16 | Skills | `~\.claude\skills` (70), 29 marketplaces (archaiflow 489 SKILL.md, interior-studio-ai 138, blender-skills ~95) | Markdown | — | Claude Code only; not usable by an independent app as-is |
| P17 | JARVIS (owner's chosen repo) | github.com/adewaskar/jarvis (MIT, read in scratch, not installed) | Node 20 + React/three.js HUD + Node bridge on Claude Agent SDK | 15.8k lines | Voice/HUD front end; **depends on Claude Code** |
| P18 | OpenJarvis (evaluated, not chosen) | github.com/open-jarvis/OpenJarvis (Apache-2.0) | Python ≥3.11, Ollama, Tauri desktop, MCP client | 181k lines | Local-first agent framework; reference for memory/learning/registry |
| — | Ultron | owner to share the repo | — | — | Slot reserved; nothing chosen |
| — | Archeform | `Downloads\archeform_bim_1.1.1.rbz` (13 MB, not opened) | SketchUp plugin | — | Competitor; **no 36-feature comparison exists** on this PC |

Installed apps: SketchUp 2026 (+2022/2025 data), AutoCAD 2023/2025, Revit 2027, 3ds Max 2023/2026/2027, Rhino 9, Blender 5.2,
D5 Render (2.6.1), Chaos V-Ray/Corona/Cosmos/Scatter, Enscape, Ollama, Coohom. OpenCutList: **not installed**. SUAPP AIM: installed in SketchUp 2026.

## 2. Existing-functionality matrix

| Capability | Where | Status | Evidence |
|---|---|---|---|
| NL brief → programme → plan → house (SketchUp) | P1 engine `planner.py`, `layout_solver` | WORKING-tested | `engine/tests/test_planner.py` |
| Plan edit by words | P1 `plan_edit.py` | WORKING-tested | `test_plan_edit.py` |
| Furniture: 17 engine templates + Ruby procedural + FurniMaker | P1 | WORKING-tested | FurniMaker 6/6, procedural 138/138 |
| Modular kitchen / casework | P1 | WORKING-tested | IMPLEMENTATION_STATUS P5 |
| Drawings of any SketchUp model (plans, sections, elevations, DXF, hatches) | P1 `model_drawings.rb`, `drawings_ai.rb` | WORKING-tested | `test_model_drawings.rb` 28/28, `test_hatches.rb` 43/43, runtime 49/49 (md24) |
| Drawing detail (room names/areas/CH, door-window marks + schedule, furniture labels) | P1 `model_detail.rb` | WORKING-tested in unit tests (17/17); runtime check md25 running | this round |
| LayOut construction set | P1 | PARTIAL | P6: circuit schedules, 1:5/1:10 details open |
| AI Studio (render, concept, edit, video, upscale) | P1 + `tools/ai_models` | WORKING-tested (GPU) | runtime 49/49 |
| Photo → design (Design Reader) | P1 | PARTIAL | 13.7–14.8 % vs 90 % target |
| Photo → mesh | P1 | PARTIAL | below FurniMesh; TRELLIS not installed |
| DXF drawing sets (plans, sections, RCC, ceilings, interiors, wardrobe kit) | P2 | WORKING-tested (wardrobe kit and ceiling details uncommitted) | 252 test methods; full suite NOT VERIFIED (>280 s) |
| IFC4 export | P2 (IfcOpenShell) and P1 (own writer) | WORKING-tested in P2 | `test_ifc` |
| Native DWG via accoreconsole | P2 | WORKING-tested offline (script generation) | `test_native` |
| BOQ | P1, P2 | PARTIAL: quantities only, rates blank | `test_fire_boq_lighting` |
| Rules / design checks / city bye-laws / Vastu | P2 (vendored into P1) | WORKING-tested (advisory) | `test_rules` 19 |
| Local LLM (Ollama qwen3, qwen2.5vl) | P1, P2 | PARTIAL: real Ollama never tested end-to-end | `llm._post` mocked |
| Cloud LLMs (OpenAI/Anthropic/Gemini) | P1 `ai/key_connect.py` | WORKING code, opt-in consent | `ai/test_*` |
| Voice assistant + holographic HUD | P17 | NOT VERIFIED here (not installed) | repo tests exist |

## 3. Duplicate matrix

| Duplicate | Copies | Risk | Resolution |
|---|---|---|---|
| archcad source | P2 `src/archcad` ≡ P1 `engine/vendor/archcad` (byte-identical, pinned to 1518477 **plus 13 uncommitted files**) | silent drift; vendor ships uncommitted code | commit P2 first, re-vendor by hash only |
| Knowledge docs | P2 `docs/knowledge` (32) ≡ P1 `knowledge/docs` (31) ≡ data pack; `INTERIOR_DESIGN_EXPERT.md` only in P2 | drift | one source (P2), generated copies |
| Rules JSON | `standards/rules/city_rules/block_catalog.json` in P2, P1, data pack | drift | same |
| BOQ, IFC, ceilings, details, interiors | P1 `architect_engine/{boq,ifc_export,ceilings,details,interior}.py` re-implement P2 modules, bypassing `cad_bridge.py` | two behaviours for one feature | route through `cad_bridge.py` |
| IFC export | P1 engine writer vs `tools/ifc_export.py` (IfcOpenShell) vs P2 | hand-written IFC breaks AGENTS rule | keep IfcOpenShell path only |
| Photo match | 3 copies (`photo_match.rb`, `furnimaker/photo_match.py`, `tools/photo_match`) | drift | one module |
| Upscale, vision | 2–3 copies each | drift | one module |
| Furniture generators | Ruby procedural vs Python engine | two catalogues | shared spec |
| Blender MCP | global server + blender-skills plugin server | double tools | keep one |
| DXF writers | P2 own R12 writer, P1 `drawings_ai.rb`, P1 `shop_sheet.py`, P2 project scripts using ezdxf | four formats | keep two (Ruby in-app, P2 Python) |

## 4. Integration compatibility matrix

| Target | Mechanism today | Real code | Connectivity vs integrated | Verified this audit |
|---|---|---|---|---|
| SketchUp | P1 extension + `mcp_stdio.py` → TCP bridge (token, whitelist) | yes | integrated in P1; MCP server **registered nowhere** except docs | server starts + initialize OK; `tools/list` **fails unless SketchUp bridge is on** |
| AutoCAD | 3 MCP servers (P2 project only); P2 accoreconsole scripts; P2 adapter has **no transport** | yes | connectivity (MCP) + scripted (accoreconsole) | not started |
| Revit 2027 | Revit-Connector (pyRevit), mcp-server-for-revit (C#/TS), Autodesk read server | yes (3rd-party) | connectivity; Autodesk server **fails** | failure seen this session |
| 3ds Max | P7 maxmcp via P1 `.mcp.json`; `tools/max_bridge.py` | yes | integrated (P1 only) | not started |
| Blender | blender MCP (global); P1 `blender_link.rb` token socket | yes | integrated | not started |
| Rhino 9 | none | no | — | — |
| D5 Render | vendor ContentScript only; P1 readiness check ("no public API") | no | — | — |
| V-Ray | P1 light placement; scripted render blocked (modal hang) | partial | partial | — |
| Enscape | thumbnail mention | no | — | — |
| ComfyUI | Studio Nova `lib/comfy.js`, cli-anything | yes (outside P1) | not in P1 | — |
| ElevenLabs | MCP (ECC-check project); P17 bridge reads its key | remote | connectivity | — |
| IFC | P2 IfcOpenShell (`.venv-ifc`) | yes | integrated in P2 | — |
| Coohom | P1 plan JSON import/export | yes | file-level | — |
| OmniRoute | installed, disabled | — | — | — |

## 5. Missing-features matrix (directive vs evidence)

| Directive item | Status | Gap |
|---|---|---|
| Independent desktop app | **missing** | P1 lives inside SketchUp; P17 is a browser HUD on Claude Code; no standalone shell |
| Central AI brain / agent not dependent on Claude Code | **PARTIAL** | P1 engine has LLM + whitelisted actions; P17 bridge requires Claude Agent SDK |
| Unified MCP gateway | **missing** | servers scattered over `~/.claude.json`, P1/P2 configs; no single gateway, P1 server unregistered |
| Skill registry usable by the app | **missing** | 1,800+ skills exist only for Claude Code |
| Project / dev / skill memory with error prevention | **PARTIAL** | review logs and docs; no structured store; OpenJarvis traces/learning is a reference design |
| Specialist agents | PARTIAL | archaiflow / interior-studio agents (Claude Code only) |
| Rhino, D5 adapters | missing | no API path for D5; Rhino needs RhinoCommon/rhino3dm |
| Archeform 36-feature comparison | **missing** | `.rbz` unopened; 34-feature SUAPP/FurniMesh matrix exists in data pack |
| Premium UI | PARTIAL | P1 HtmlDialog panels; P17 HUD |
| Versioned self-modification with gates | missing | only git + manual review rounds |

## 6. Dependency map

```
Owner (voice / chat / SketchUp panel)
 ├─ P17 JARVIS HUD (browser) ── bridge (Claude Agent SDK) ── ~/.claude.json MCP servers ─┐
 └─ P1 SketchUp panel ── P1 Ruby extension ── TCP bridge ◄── P1 mcp_stdio.py ◄──────────┤
                              │                                                        │
                              └─ HTTP ── P1 engine (Python) ── cad_bridge ── vendor archcad (=P2)
                                            ├─ Ollama / cloud LLMs (opt-in)            │
                                            ├─ tools/ai_models (SD, SAM, TRELLIS…)     │
                                            └─ Blender link, Max bridge, IfcOpenShell  │
 P2 archcad ── accoreconsole (AutoCAD) ; IfcOpenShell (.venv-ifc)                      │
 AutoCAD MCP x3, Revit MCP x3, Blender MCP, Max MCP ◄─────────────────────────────────┘
```

## 7. Technical-debt report

- Uncommitted work: P2 31 dirty paths (wardrobe kit, ceiling details, Master Bible KB); P1 49 dirty paths (drawing detail round, replica rounds). Build 1.1.0 not installed.
- Hand-synced copies across three places (section 3).
- Large files: P2 `drawing.py` 5,628 lines; P1 `panel.js` 4,879, `cad_house.py` 3,587, `selftest.rb` 3,303, `drawings_ai.rb` 2,641.
- Test friction: P2 suite needs `PYTHONPATH=src` (AGENTS.md command fails without it) and exceeds 280 s; P1 engine suite last recorded 2 failures (2026-11-14, `test_house.py`).
- Clutter: P1 `tmp/`, stray `ACAD*.tmp`, `plot.log`, committed `__pycache__`, ~25 dated graphify snapshots; P2 root zips, `.venv` inside a project, 4.4 GB outputs.
- Stale: 8 unmerged agent branches, 2 detached worktrees, `replica/features.csv` (all "no").
- Security: Downloads holds repacked installers from a third-party crack site; licensing and malware risk (owner informed).

## 8. Reusable-code inventory

| Component | Path | Reuse as |
|---|---|---|
| MCP stdio server (stdlib, token, whitelist) | P1 `engine/architect_engine/mcp_stdio.py`, `extension/architect_ai/mcp.rb` | SketchUp adapter of the gateway |
| Engine HTTP server | P1 `engine/architect_engine/server.py` | core service API |
| archcad drawing/rules/IFC | P2 `src/archcad` | CAD/BIM adapter + rule engine |
| Hatch library (acadiso-matched) | P1 `drawings_ai.rb` PATTERNS/HATCHES | drawing standard |
| Room detection, opening marks, labels | P1 `model_detail.rb` (plain Ruby) | any-model annotation |
| Knowledge JSON + Master Bible RAG | P2 `docs/knowledge`, P1 `interior_kb/data`, data pack `09` | interior-design brain |
| Safe dispatcher (idempotent, live-write off) | P2 `adapters/autocad`, `orchestrator.py` | gateway write queue |
| Voice + HUD + MCP allowlist + tool policy | P17 `bridge/policy.mjs`, `src/lib/voice.ts`, `src/scene/*` | optional front end |
| Registry pattern, memory backends, traces → learning | P18 `core/registry`, `memory`, `learning` | design reference (Apache-2.0) |

## 9. Existing test / validation report

| Suite | Result | Date / source |
|---|---|---|
| P1 `tools/test_model_drawings.rb` | 28/28 | 2026-12-04, this round |
| P1 `tools/test_model_detail.rb` | 17/17 | 2026-12-04 |
| P1 `tools/test_hatches.rb` | 43/43 | this session |
| P1 hidden SketchUp runtime check | 49/49 except the detail check (fixed since; md25 running) | md24, 2026-12-04 |
| P1 `test_site_geometry.rb` | 76/76 | recorded |
| P1 engine `engine/tests` (769 test defs) | last recorded 319 run, **2 failures** | 2026-11-14 — NOT re-run |
| P1 SketchUp selftest | 157/157 | recorded, not re-run since |
| P2 `tests/` (252 methods) | **NOT VERIFIED**: killed at 280 s, 64 passed, no failure seen | 2026-12-04 |
| P1 `mcp_stdio` start | initialize OK; tools/list needs live SketchUp | 2026-12-04 |
| P17, P18 | not installed, not run | — |

## Unverified (said plainly)
P2 full suite; P1 engine suite since 2026-11-14; every MCP server except P1's start and the Autodesk failure; the 8 agent branches;
the Archeform `.rbz` contents; JARVIS and OpenJarvis at runtime; Ultron (repo not yet given).
