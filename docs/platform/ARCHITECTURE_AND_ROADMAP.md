# Unified platform — architecture and roadmap

Built on the audit in `ECOSYSTEM_AUDIT.md`. Rule: reuse first, one owner per concern, nothing marked done without a test.

## Shape

```
 Front ends (replaceable)          Core (ours, independent of Claude Code)            Adapters (one per app)
 ─────────────────────────         ────────────────────────────────────────           ─────────────────────────
 SketchUp panel (P1 UI)    ─┐      ARCHITECT ENGINE (P1 engine/, Python)         ┌─ SketchUp: P1 extension bridge
 JARVIS voice/HUD (P17)    ─┼──►   • brain: planner, rules, interior KB, LLM      ├─ AutoCAD: archcad (P2) + autocad MCPs
 Desktop shell (planned)   ─┤      • GATEWAY: one MCP server in front of every ───┼─ Revit: Revit MCPs
 Claude Code / Desktop     ─┘        adapter, from one registry file              ├─ 3ds Max: maxmcp
                                   • memory: project / dev / skill (planned)      ├─ Blender: blender MCP + P1 link
                                   • job queue + approvals for writes             ├─ IFC: IfcOpenShell (P2)
                                                                                  └─ Rhino, D5: none yet
```

- **Core = P1 engine.** It already has the HTTP server, the MCP server and `cad_bridge` into archcad.
- **Gateway.** A single stdio MCP server (`architect_engine/gateway.py`). It reads `platform/registry.json`, starts the enabled
  adapter servers, prefixes their tools (`sketchup__…`, `autocad__…`) and filters them by include/exclude. It has no
  Claude Code dependency. Any MCP client can use it: JARVIS, OpenJarvis, Claude Desktop/Code, or a future desktop app.
- **JARVIS (adewaskar/jarvis).** A voice front end only. Its bridge needs the Claude Agent SDK, so it is never the core.
  Hand it the gateway through `JARVIS_MCP_SERVERS=architect-gateway`, and leave its writes off.
- **OpenJarvis.** A design reference (Apache-2.0) for memory backends, traces→learning and the registry pattern. Not adopted.
- **Ultron.** Reserved until the owner names the repo.
- **Writes.** Each adapter keeps its own guard, for example P1's whitelist plus consent and P2's `allow_live_write=False`.
  The gateway adds a second gate: write tools stay hidden unless the registry lists them.
- **Self-modification.** It happens only through git branches, test gates (the suites in audit §9), an independent review and an
  owner yes before install or commit. No production code is changed at runtime.

## Roadmap (each milestone ends with tests + review + honest report)

| M | Deliverable | Reuses | Done when |
|---|---|---|---|
| **M1** | Gateway + registry + `--check` health report | P1 `mcp_stdio` protocol code | unit tests with a fake child server pass; `--check` lists this machine's adapters truthfully |
| M2 | SketchUp tool catalogue served without SketchUp running (static list, calls fail clearly) — **Tested** (`tools/mcp_catalog.rb`, `platform/sketchup_tools.json`, drift test) | P1 action whitelist | `tools/list` works with SketchUp closed |
| M3 | Single source of knowledge (P2 → generated copies, hash check) | P2 docs/JSON, `import_cad_automation.py` | drift test fails on any hand edit |
| M4 | Project memory store (SQLite FTS; decisions, errors, fixes; read before acting) | OpenJarvis memory design | an error logged once is surfaced on the next similar task |
| M5 | Route P1 duplicates through `cad_bridge` (BOQ, IFC, ceilings, interiors) | P2 modules | one implementation per feature, tests green |
| M6 | JARVIS voice front end wired to the gateway (owner yes for `npm install`) | P17 | "Hey Jarvis, draw the plan of the selection" works end to end |
| M7 | Desktop shell (Tauri/Electron decision) | P17 HUD, P1 panels | owner review |
| M8 | Rhino (rhino3dm/RhinoCommon), D5 (file-based handoff) adapters | — | each passes its own health check |
| M9 | Archeform benchmark (open `.rbz` read-only in a copy, feature matrix) | data-pack 34-feature matrix | matrix with evidence per row |

Owner decisions pending: install or commit (always), `npm install` for JARVIS, registering the gateway in `~/.claude.json`, the Ultron repo.

## Directive v2 (owner, 2026-12-04) — kept in full in `MASTER_DIRECTIVE.md`

Everything in it is kept for the final app. The Archeform chat is carrying out its Phase 1 (audit) and Phase 2 decisions
in parallel. This repo keeps building the parts it already owns. Below, each directive item is matched to what exists
here. Status words follow the directive: Planned, In progress, Implemented, Tested, Verified, Blocked.

| Directive item | Here | Status |
|---|---|---|
| Central MCP gateway (Part 15) | `engine/architect_engine/gateway.py` + `platform/registry.json`. Read-only allow-lists for third-party apps. Three independent reviews (last: 7/10), defects fixed | Tested (13 unit tests). Not verified through a live AutoCAD/Revit/Max/Blender child |
| Unified skill + MCP registry (Part 16) | `platform/registry.json` covers MCP adapters only. Skills are not registered yet | In progress |
| SketchUp adapter, real execution (Part 15, Test H) | P1 extension + hidden-SketchUp runtime check | Verified for the drawing set (md30 50/50, renders inspected). Not checked in the owner's own SketchUp (not installed) |
| CAD documentation: plans/sections/elevations, room data, opening marks (Team 04) | `model_drawings.rb`, `drawings_ai.rb` | Tested (41 + 17 unit tests) + runtime-checked |
| Paperclip control plane (Parts 3, 17) | None here. Must stay replaceable; the gateway is its tool front door | Planned. Installing needs the owner's yes |
| Competition / critique / jury / synthesis engines (Parts 9–12) | `engine/architect_engine/competition.py`: studios = genuinely different planner plans; measured peer critique, rebuttal and revision from own variants; 15 critics (aesthetics and originality not scored: plans carry no renders); each studio proposes a material palette (`material_spec.py`) checked against the owner's wet-room tile, matte floor and granite/quartz counter rules with mandatory gates; synthesis = winner's zoning at another's proportion, adopted only if it passes every gate and scores higher | In progress: tested on plans (13 unit tests); independent review 5 -> 7/10, round-2 findings fixed, not re-scored. Material palettes in (3 palettes, rule-checked; slip ratings not in the library, so anti-skid is a matte proxy to confirm with suppliers). Engine job `design.competition` (style sentence, lumen-method lighting, floor m2 per finish) tested; SketchUp action/MCP tool `plan_competition` added but not yet run inside SketchUp. Text/LLM studios and renders not yet in |
| Knowledge graph + research adapter (Parts 7–8) | Interior KB (`engine/architect_engine/interior_kb`). No graph and no provenance store | Planned (M3/M4 extend) |
| Memory and error learning (Part 18) | Roadmap M4 | Planned |
| Independent desktop app (System A) | Roadmap M7 | Planned |
| Rhino, D5, V-Ray adapters | Roadmap M8 | Planned |
| Archeform completion (Part 2B) | Owned by the Archeform chat; M9 here | In progress there; not verified here |

Rules carried into every milestone here: no item moves past Tested without evidence from the real application. Nothing
is installed or committed without the owner's yes. Paperclip never owns design intelligence.
