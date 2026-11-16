# Getting started: architectural CAD/BIM automation

This is an engineering prototype in your Documents\Codex folder. It does not install/configure AutoCAD, YQArch, Blender, Claude Code, plugins, or MCP servers. It writes generated output to a new run folder under `outputs/`; it does not edit existing or production drawings.

## 1. Open the project in PowerShell

```powershell
Set-Location "$HOME\Documents\Codex\architectural-cad-bim-automation"
```

If you saved the project elsewhere, use that folder instead. Do not start Claude Code from `C:\Windows\System32`; open the project folder if you want Claude Code to work on the repository.

## 2. Check the tools

```powershell
python --version
git --version
```

Python 3.12 or newer is required for the project core. Node.js is not needed for the Python benchmark generator. AutoCAD, Blender and YQArch are optional for the current offline benchmark workflow.

## 3. Run the MVP end to end

```powershell
.\run.ps1
```

This runs the tests, a read-only health command, creates a fresh synthetic benchmark folder, and independently parses each generated DXF. It does not run AutoCAD or generate DWG/PDF/IFC.

To attempt an AutoCAD 2025 DWG export for a run, select its folder and invoke the guarded exporter:

```powershell
$run = Get-ChildItem "outputs\two-bedroom-apartment" -Directory | Sort-Object LastWriteTime -Descending | Select-Object -First 1
.\scripts\export_autocad_dwg.ps1 -RunDirectory $run.FullName -AutoCADVersion 2025
```

The exporter creates AC1032 (AutoCAD 2018) DWGs through AutoCAD Core Console, does not overwrite existing DWGs, saves per-sheet logs, and writes `dwg-export-report.json`. A valid header is only a format preflight; reopen each file in AutoCAD before treating it as verified. If a previous Core Console failure is logged, a deliberate retry uses `-RetryFailures`. This machine currently reports `Problem with setting up current profile` for 15 sheets; the profile and YQArch installation were not changed.

To change the sample brief/output paths, copy `config.example.json` to `config.json` and edit its project-relative paths. The launcher rejects paths outside this project. The sample brief is `benchmark/two-bedroom-apartment/apartment.json`.

For a standalone DXF check after generation:

```powershell
$env:PYTHONPATH = "src"
python -m archcad.cli validate-dxf outputs/two-bedroom-apartment/<run-folder>
```

Independent parsing is separate from AutoCAD GUI/Core Console reopening and must not be reported as such.

Generated sheets include floor plan, furniture plan, dimensions, two room-geometry section cuts, four exterior envelope elevations, room-envelope isometric, electrical, lighting, reflected ceiling, HVAC, plumbing, a clearly labeled detail placeholder, and room schedule. The current DWG export is partial and does not include PDF or IFC. The independent DXF parser is stronger than a header check but is not an AutoCAD reopen; see [the acceptance report](acceptance-report.md) for exact levels and limitations.

## Preserve current installations

- YQArch remains at `C:\yqarch\YQArch\sys`. Local documentation lists support through AutoCAD 2024; compatibility with AutoCAD 2025 is unverified.
- AutoCAD 2025 was found. The separate Architecture toolset is not confirmed by AEC module files alone.
- Blender 5.2.3 LTS was found. Bonsai and IfcOpenShell availability have not been established.
- Do not purchase/activate the proprietary xstaar MCP or let an integration write to an original drawing without separate approval.

See [architecture](architecture.md), [Windows audit](environment-audit.md), [integration decisions](integrations/README.md), and [quality boundaries](quality-assurance.md).
