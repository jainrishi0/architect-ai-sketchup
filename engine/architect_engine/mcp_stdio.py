"""MCP server (stdio) for ARCHITECT AI: an AI assistant drives the SketchUp extension's whitelisted actions.

    py -m architect_engine.mcp_stdio        (configure this as the MCP server command in Claude Desktop / Claude Code)

Standard library only. MCP messages arrive as one JSON-RPC 2.0 object per line on stdin; each tool call is forwarded
to the extension's bridge (extension/architect_ai/mcp.rb) on 127.0.0.1 with the token SketchUp wrote to
%LOCALAPPDATA%/ArchitectAI/mcp.json. The bridge, not this file, decides what is allowed: whitelisted actions, no
eval, no file arguments. Turn it on in SketchUp: Extensions > ARCHITECT AI > MCP Bridge.
"""

import json
import os
import socket
import struct
import sys
from pathlib import Path

PROTOCOL = "2025-06-18"
INFO = Path(os.environ.get("LOCALAPPDATA", "")) / "ArchitectAI" / "mcp.json"
# the bridge's tool list as the extension's code defines it (tools/mcp_catalog.rb writes it; a unit test checks drift)
CATALOGUE = Path(__file__).resolve().parents[2] / "platform" / "sketchup_tools.json"
OFFLINE = " (SketchUp is closed: open it with Extensions > ARCHITECT AI > MCP Bridge on to run this)"
TIMEOUT_S = 600  # a whole-house build can take minutes
LIST_S = 20  # listing is instant when SketchUp answers; a stale port another program reused must not hold us 10 minutes


class BridgeError(Exception):
    pass


def call(method, params=None, info=INFO, timeout=TIMEOUT_S):
    """One request to SketchUp's bridge; returns its result or raises BridgeError."""
    try:
        cfg = json.loads(Path(info).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise BridgeError("SketchUp is not running with the ARCHITECT AI MCP bridge on "
                          "(Extensions > ARCHITECT AI > MCP Bridge)") from None
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": {**(params or {}), "token": cfg["token"]}}).encode()
    try:
        with socket.create_connection(("127.0.0.1", cfg["port"]), timeout=timeout) as s:
            s.sendall(struct.pack(">I", len(body)) + body)
            head = _recv(s, 4)
            reply = json.loads(_recv(s, struct.unpack(">I", head)[0]))
    except OSError as e:
        raise BridgeError(f"SketchUp bridge not reachable: {e}") from None
    if "error" in reply:
        raise BridgeError(reply["error"]["message"])
    return reply["result"]


def _recv(s, n):
    out = b""
    while len(out) < n:
        chunk = s.recv(n - len(out))
        if not chunk:
            raise OSError("connection closed")
        out += chunk
    return out


def handle(msg, info=INFO):
    """One MCP message -> the reply dict, or None for notifications."""
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:  # notification (notifications/initialized, cancelled, ...)
        return None
    try:
        if method == "initialize":
            result = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                      "serverInfo": {"name": "architect-ai", "version": "1.0"}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            try:
                tools, note = call("tools/list", info=info, timeout=LIST_S)["tools"], ""
            except BridgeError as e:  # SketchUp closed: the client still sees what it can ask for; each call says why it fails
                try:
                    tools, note = json.loads(CATALOGUE.read_text(encoding="utf-8"))["tools"], OFFLINE
                except (OSError, ValueError, KeyError, TypeError):
                    raise e from None  # no usable catalogue: the honest error
            result = {"tools": [{"name": t["name"],
                                 "description": t["description"] + (" (changes the model; Ctrl+Z undoes it)" if t["changes_model"] else "") + note,
                                 "inputSchema": t.get("schema") or {"type": "object", "additionalProperties": True}} for t in tools]}
            if note:
                result["_meta"] = {"offline": True}  # read by the gateway's --check
        elif method == "tools/call":
            try:
                r = call("tools/call", {"name": params.get("name"), "arguments": params.get("arguments") or {}}, info=info)
                text = r["text"] + ("\n" + json.dumps(r["data"], indent=1) if r.get("data") else "")
                result = {"content": [{"type": "text", "text": text}], "isError": not r["ok"]}
            except BridgeError as e:  # a refused or failed tool is a tool result, not a protocol error (MCP spec)
                result = {"content": [{"type": "text", "text": str(e)}], "isError": True}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method: {method}"}}
    except BridgeError as e:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32000, "message": str(e)}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main(stdin=sys.stdin, stdout=sys.stdout, info=INFO):
    for line in stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
            if not isinstance(msg, dict):
                raise ValueError("batch")  # shortcut: JSON-RPC batches are not used by MCP clients; refused
            reply = handle(msg, info)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "not JSON"}}
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()


if __name__ == "__main__":
    main()
