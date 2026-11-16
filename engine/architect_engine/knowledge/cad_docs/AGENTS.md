# Project guidance

## Safety and preservation
- This project is new and must never edit or load a production drawing by default.
- Keep source drawings read-only. Copy any input into a named benchmark/run directory before an integration test.
- Never overwrite a user drawing. Generated artifacts go under `outputs/` or a run-specific folder.
- Preserve the existing YQArch installation. Do not run its installer, change AutoCAD support paths, or load the bridge until compatibility is proven on a copy.
- Do not purchase, activate, or transmit license data for proprietary tools. In particular, the xstaar YQArch bridge is not approved for activation.
- Before a live AutoCAD write, show the planned operations and require explicit confirmation. Route all writes through the single command queue.
- Blender MCP executes Python inside Blender. Keep any future bridge on localhost, use safe mode, and restrict file paths to this project.

## Engineering
- Windows is the primary platform. Use `pathlib`, explicit encodings, and paths with spaces in tests.
- Keep the core model independent of AutoCAD, Blender, and IFC libraries.
- Use millimetres internally. Exporters must record units and coordinate assumptions.
- Never claim a DWG or IFC export is valid until it has been reopened by an independent reader or target application.
- Do not fabricate IFC with a hand-written partial schema. IFC output requires IfcOpenShell/Bonsai and validation.
- Record adapter versions, AutoCAD/Blender versions, operations, hashes, and validation results in each run manifest.

## Verification
- Run `python -m unittest discover -s tests -v` for the standard-library core suite.
- Use only synthetic benchmark input until each integration passes its own health check.
- Tests that require AutoCAD, Blender, network access, licenses, or GUI confirmation must be marked integration tests and report a clear skip when unavailable.
- Run `git diff --check` before handoff.
