# Project baseline (Phase 0)

**Recorded:** 2026-11-09, from the live checkout. Nothing was modified before
this audit.

## Location and version control

| Item | Value |
|---|---|
| Project root | `C:\Users\RISHI JAIN\Documents\Codex\architectural-cad-bim-automation` |
| Checked-out branch | `codex/dwg-export-mvp` at `1af54a1` (7 commits ahead of `main` at `62e0579`, 0 behind) |
| Working tree | Clean: no uncommitted changes |
| Other branches | `main`, `codex/production-readiness`, `claude/autocad-pipeline` (merged), `agents/*` |
| Worktrees | 11 more worktrees, under `...-worktrees\` and `~/.codex/worktrees`: role branches from the first Codex build. None hold work newer than `codex/dwg-export-mvp`. |

## Languages and size

| Language | Files | Use |
|---|---|---|
| Python 3.12 | 30 | Core model, drawing generation, DXF, IFC, CLI, tests |
| PowerShell | 4 | `run.ps1` launcher; AutoCAD DWG export, reopen/plot, IFC install |
| AutoLISP | 1 | `scripts/autocad/archcad_verify_plot.lsp`: reopen counts and scaled plotting inside AutoCAD |
| Markdown / JSON / TOML | 25 / 2 / 1 | Docs, benchmark spec, config |

About 4,600 tracked lines in total. No web frontend and no Node.js code.

## Dependencies

- **Core:** none. `pyproject.toml` declares `dependencies = []`, and
  `src/archcad` imports only the standard library (dataclasses, pathlib, math,
  json, hashlib, zlib, struct, argparse, html, re).
- **Optional IFC:** `.venv-ifc` (git-ignored) holds IfcOpenShell `0.9.0.post1`,
  installed by `scripts/install_ifc.ps1`.
- **External applications:**
  - AutoCAD 2025 (`accoreconsole.exe` for DWG and PDF; the GUI for the MCPs).
  - YQArch, which is preserved and never loaded by this code.
- **AutoCAD MCP servers:** registered in Claude Code local scope for this
  folder only:
  - `autocad-mcp` 1.26.0 (file IPC)
  - AutoCAD MCP Pro 3.4.11, package 1.8.0 (COM; limited to `outputs\`;
    `system_run_command` denied)
  - CAD-MCP 1.30.0

  All three passed read-only checks on 2026-11-09.

## Modules (`src/archcad`)

| Module | Lines | Responsibility |
|---|---|---|
| `building.py` | 315 | Validated single-storey model: rooms as clear rectangles; walls derived as footprint minus rooms; openings resolved to wall rectangles; section queries; wall decomposition for IFC |
| `drawing.py` | 1013 | 17 true-scale sheets (plans, sections, elevations, isometric, MEP layers, details, schedules), A3 title block, DXF R12 and SVG writers |
| `dxf.py` | 177 | Independent structural DXF R12 validator (LINE, ARC, CIRCLE, TEXT) |
| `ifc_export.py` | 222 | IFC4 export and validation through IfcOpenShell (schema, relationships, tessellation, wall volume) |
| `plotcheck.py` | 101 | Standard-library PNG decoder; fails blank plots |
| `cli.py` | 231 | `health`, `benchmark`, `validate-dxf`, `check-png`, `export-ifc` |
| `run.py`, `validation.py` | 69, 134 | Run folders, manifests, hashes, inventory checks |
| `model.py` | 101 | Earlier source-neutral dataclasses (Room, Wall, Opening, Storey) |
| `orchestrator.py` | 39 | Serialised, idempotent command dispatch primitives |
| `windows.py` | 81 | Read-only host discovery |
| `adapters/autocad`, `adapters/bim`, `adapters/yqarch` | 146, 99, 113 | Read-only discovery and request planning; no live writes |

## Drawing generation pipeline

`run.ps1 -AutoCAD` runs these steps in order:

1. Unit tests.
2. Generate 17 DXF and 17 SVG sheets from
   `benchmark\two-bedroom-apartment\apartment.json`.
3. Parse every DXF with the independent parser.
4. Export and validate IFC4.
5. Save 17 DWGs through Core Console.
6. Reopen each DWG in AutoCAD, check counts against the DXF, and plot a scaled
   A3 PDF.

The last full run passed every stage in 66 seconds.

## Tests and documentation

- **Tests:** 52 standard-library `unittest` tests in `tests/` (13 files). The
  IFC tests run only where IfcOpenShell is installed.
- **Docs:** `docs/` contains the architecture, acceptance report, environment
  audit, Windows compatibility, QA, live MCP validation, an architectural
  design reference and integration notes.
- **Agent roles:** `.agents/agents/` (8 role prompts) and
  `.agents/skills/architectural-project/SKILL.md`.

## Known capability limits

- One storey only.
- Rectangular rooms only.
- No parametric constraint solver.
- No curved walls.
- No stairs.
- No image or sketch input.
- No AI layout generation.
- MEP elements are placed by rule, with no sizing.
- Not construction or code-compliance documentation.
