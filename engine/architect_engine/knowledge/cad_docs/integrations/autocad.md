# AutoCAD integration status and safety contract

## Current environment

The read-only machine audit found AutoCAD 2025 at `C:\Program Files\Autodesk\AutoCAD 2025`, including `acad.exe` and `accoreconsole.exe`. AEC database modules were present, but that does not establish that the separate AutoCAD Architecture toolset is installed or licensed. AutoCAD 2026 was not found. YQArch files were found under `C:\yqarch\YQArch\sys`; local documentation lists support through AutoCAD 2024, so compatibility with 2025 remains unverified. No configuration, profiles, drawings, or installed applications were changed.

## Candidate MCP

[`U-C4N/Autocad-MCP`](https://github.com/U-C4N/Autocad-MCP) publishes an MIT license and offers a headless `ezdxf` workflow plus a live AutoCAD/COM path. Its documented live checks are on AutoCAD 2026; that is not evidence of AutoCAD 2025 compatibility. The adapter in this project does not install or launch that server. It defines a safe request envelope and serialization boundary, and supports read-only DXF hashing/header checks. Any later transport must be configured separately and tested on synthetic copies.

The server's command/LISP guard is not a security boundary. Treat a live server as code execution with access to AutoCAD and user files. Do not expose it remotely. Keep any bridge local and pass only project-owned copy paths.

## Request and write policy

- The dispatcher serializes all calls and deduplicates `request_id` within the process.
- Paths must resolve inside the project root; accepted formats are DXF/DWG.
- Dry-run is the default. Live writes require an explicit approval flag from the caller.
- Direct DWG mutation is disabled. Create a new DXF or a named copy, convert/export by an approved route, then reopen and independently validate.
- `inspect_dxf` computes SHA-256 and checks only a minimal leading group-code marker. It is not a parser or proof that the drawing is valid.
- Adapter health checks report discovered executables/modules but do not start AutoCAD or assert Architecture toolset availability.

## Deferred work

No MCP process client, AutoCAD COM calls, LISP execution, DWG writer, or Architecture-specific object authoring is implemented. Add each only after source review, a transport threat model, synthetic-copy tests, and a proven AutoCAD 2025 smoke test. AutoCAD 2026 should be a separate matrix target if installed. The proprietary xstaar bridge is outside scope and must not be installed or activated without a separate user decision.

## References

- [U-C4N repository](https://github.com/U-C4N/Autocad-MCP)
- [U-C4N license](https://github.com/U-C4N/Autocad-MCP/blob/main/LICENSE)
- [Autodesk AutoCAD Architecture overview](https://www.autodesk.com/products/autocad/included-toolsets/autocad-architecture)
