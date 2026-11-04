# ARCHITECT AI

AI architectural design assistant for SketchUp 2026 (Windows), powered by a local engine.

- `extension/` — SketchUp Ruby extension (toolbar, panel, builder). Packaged as `.rbz` by `tools/build_rbz.py`.
- `engine/` — local Python engine on `127.0.0.1:8765` (architecture, interiors, materials, BOQ).
- `docs/PLAN.md` — architecture, phased roadmap, dependencies, build and test steps.

Quick start: `cd engine` → `py -m architect_engine.server`, then open SketchUp 2026 → ARCHITECT AI toolbar.
