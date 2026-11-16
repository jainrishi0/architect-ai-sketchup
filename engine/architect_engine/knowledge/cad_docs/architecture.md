# Platform architecture

## Principles

1. A source-neutral, millimetre-based project model is the single source of truth.
2. CAD and BIM adapters are replaceable; domain geometry does not import AutoCAD, Blender, or IFC packages.
3. A single serialized command queue arbitrates writes to live AutoCAD and suppresses duplicate operation IDs.
4. Every build writes to a new run folder with a manifest, input hashes, adapter versions, logs, and validation results.
5. Default mode is offline/headless and read-only against installed applications. Live writes require a reviewed plan and user confirmation.
6. Deliverables are reopened and independently checked; file existence is not a pass condition.

## Modules

- `archcad.model`: project, storey, room, wall, opening, and metadata types.
- `archcad.geometry`: deterministic plan and view geometry derived from the model.
- `archcad.orchestrator`: one-at-a-time dispatch, idempotency, run state, cancellation, and retry policy.
- `archcad.adapters.autocad`: MCP client/adapter, DXF-first exports, then AutoCAD COM/accoreconsole for DWG validation.
- `archcad.adapters.yqarch`: optional isolated bridge; disabled until license, AutoCAD 2025 compatibility, IPC path, and command allowlist are approved.
- `archcad.adapters.bonsai`: Blender/Bonsai adapter for IFC authoring and validation; only enabled after add-on/API health checks.
- `archcad.outputs`: DXF, SVG, PDF, DWG, IFC, schedules, and sheets.
- `archcad.validation`: geometry, drawing, IFC, file reopen, and cross-output consistency checks.

## Generation flow

`brief/spec -> normalized model -> geometry graph -> view-specific drawables -> adapters/exporters -> reopen/validate -> manifest + report`

The requested sheets are generated as orthographic views from the same model: floor/furniture plans, two sections, four elevations, isometric, electrical/lighting, reflected ceiling, HVAC, plumbing, construction details, schedules, and title sheets. MEP systems remain explicit model layers until their routing rules are validated.

## Adapter policy

- Start with U-C4N's MIT AutoCAD MCP in headless DXF mode. Its AutoCAD 2026 smoke results do not establish AutoCAD 2025 compatibility.
- Do not put U-C4N and xstaar on the same AutoCAD session without a central arbiter. The architecture provides that arbiter before live writes.
- xstaar is proprietary and paid; do not install, activate, or copy its bridge absent a separate purchase/license decision.
- ProfRino's Bonsai skills are GPL-3.0 Claude Code instructions and depend on BlenderMCP. Do not copy those files into this project; implement original Codex skills and a narrow adapter contract.
- BlenderMCP's `execute_blender_code` grants arbitrary Python execution in Blender. Future integration must be local-only, safe-mode, and project-path constrained.

## Version strategy

- Keep AutoCAD 2025 as the current validated target and add AutoCAD 2026 as an independent matrix target when installed.
- Do not upgrade YQArch support paths. Its local documentation ends at AutoCAD 2024.
- Blender 5.2.3 is installed; Bonsai/API compatibility must be smoke-tested before IFC generation is enabled.
