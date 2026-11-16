# BIM and IFC integration boundary

## What the adapter does today

`archcad.adapters.bim` performs read-only discovery for Blender (PATH and standard Windows Program Files), Bonsai (standard per-user Blender add-on/extension locations), and IfcOpenShell in the active Python environment. Discovery does not launch Blender, execute embedded Python, change preferences, or install packages. A missing result is not proof that software is absent from every custom location.

`preflight_ifc()` checks readability and the STEP/IFC header. `validate_ifc()` currently reports that preflight is not full schema or model validation. It does not claim IFC validity and does not create or export IFC. Full validation still needs an explicitly selected IfcOpenShell/Bonsai version and checks for schema, units, spatial containment, placements, and independent reopen.

## Upstream and licensing notes

- [ProfRino/bonsai-bim-skills](https://github.com/ProfRino/bonsai-bim-skills) is a GPL-3.0 skills repository aimed at Claude Code and expects BlenderMCP's `execute_blender_code`; it is not Bonsai itself or an IFC engine. This project does not copy its skill files.
- Bonsai is the Blender BIM authoring add-on; [IfcOpenShell documentation](https://docs.ifcopenshell.org/) is the primary API/documentation source for IFC processing.
- BlenderMCP runs Python in Blender. Any future connection must be local-only, scoped to this project, and reviewed for its code execution and safe-mode boundaries before enablement.

## Current capabilities and limits

No Bonsai/IfcOpenShell installation, IFC authoring, round-trip, or schema validation has been verified by this module. Optional dependencies are deliberately not installed. Once approved and available, add a separately testable exporter that consumes the source-neutral model, records tool/schema versions and units, writes only to a run output directory, then reopens the IFC with an independent reader and validates project-specific invariants.
