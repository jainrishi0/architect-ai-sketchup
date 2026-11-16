# Integration decisions

| System | Decision | Main gate |
|---|---|---|
| U-C4N AutoCAD MCP | Candidate general CAD adapter; MIT; begin with headless DXF and read-only checks. | Confirm supported command subset and AutoCAD 2025 behavior; isolate drawing copies. |
| xstaar AutoCAD MCP | Optional YQArch bridge only; proprietary, paid, machine-bound. No purchase or activation. | License approval, source/IPC review, explicit AutoCAD 2025 compatibility test. |
| ProfRino Bonsai BIM skills | Reference only; GPL-3.0 Claude Code repo, not a Blender add-on or MCP. | Keep separate; create original Codex workflow and verify Bonsai APIs. |
| BlenderMCP | Candidate Blender transport, now upstreamed to `ahujasid/mcp-for-blender`. | Localhost only, safe mode, project path allowlist; arbitrary Python risk. |
| Autodesk Architecture | AEC modules exist but full toolset is unconfirmed. | Read-only product inventory/feature check; no separate install without approval. |

Detailed evidence and URLs are recorded in the corresponding adapter notes as those workstreams land.
