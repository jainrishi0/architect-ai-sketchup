# SketchUp MCP2

| Item | Value |
|------|-------|
| Repository | `zinin/sketchup-mcp2`, MIT, release v0.4.0 (2026-10-20), pushed 2026-11-08 |
| Architecture (studied 2026-11-09) | Python FastMCP server, TCP JSON-RPC 2.0 with a 4-byte big-endian length prefix, Ruby extension served on SketchUp's UI-thread timer. Tools for geometry, materials, introspection, export and `eval_ruby` |

**What we took:** the transport idea only, re-implemented in our own code (`extension/architect_ai/mcp.rb`, `engine/architect_engine/mcp_stdio.py`):
- 127.0.0.1 only, port 9877;
- a token for each start;
- 22 whitelisted ARCHITECT AI actions;
- **no eval** and no file arguments.

It is tested in SketchUp (`mcp_bridge`, which also proves the refusals).

**Open opportunities:**
- read-only introspection tools: entity tree, bounds, tags;
- camera and scene tools;
- validation-engine output exposed as tools.
