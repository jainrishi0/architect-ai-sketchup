"""Client half of the SketchUp selftest step `mcp_bridge` (extension/architect_ai/selftest.rb).

    python tools/mcp_selftest.py <result.json>

SketchUp has started its MCP bridge. This drives it two ways and writes what happened to <result.json>:
1. as an AI assistant would: the stdio MCP server (architect_engine.mcp_stdio) as a child process;
2. as an attacker on this machine would: raw TCP with a wrong token, an oversized frame, garbage.
"""

import json
import os
import socket
import struct
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1] / "engine"
INFO = Path(os.environ["LOCALAPPDATA"]) / "ArchitectAI" / "mcp.json"


def raw(payload: bytes, length=None):
    cfg = json.loads(INFO.read_text(encoding="utf-8"))
    with socket.create_connection(("127.0.0.1", cfg["port"]), timeout=30) as s:
        s.sendall(struct.pack(">I", len(payload) if length is None else length) + payload)
        head = s.recv(4)
        n = struct.unpack(">I", head)[0]
        data = b""
        while len(data) < n:
            data += s.recv(n - len(data))
    return json.loads(data)


def main(out):
    res = {}
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "model_info", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "status", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "eval_ruby", "arguments": {"code": "Sketchup.quit"}}},
            {"jsonrpc": "2.0", "id": 6, "method": "tools/call",
             "params": {"name": "house_from_drawing", "arguments": {"dump_path": "C:/Windows/win.ini"}}},
            {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "new_project", "arguments": {}}}]
    p = subprocess.run([sys.executable, "-m", "architect_engine.mcp_stdio"], cwd=ENGINE, capture_output=True, text=True,
                       input="".join(json.dumps(m) + "\n" for m in msgs), timeout=300)
    replies = {r["id"]: r for r in map(json.loads, p.stdout.splitlines())}
    text = lambda i: replies[i]["result"]["content"][0]["text"]
    res["initialize"] = replies[1]["result"]["serverInfo"]["name"] == "architect-ai"
    res["tools"] = sorted(t["name"] for t in replies[2]["result"]["tools"])
    res["model_info_ok"] = not replies[3]["result"]["isError"] and '"units_ready"' in text(3)
    res["status_ok"] = not replies[4]["result"]["isError"]
    res["eval_refused"] = replies[5]["result"]["isError"] and "not allowed" in text(5)
    res["file_arg_refused"] = replies[6]["result"]["isError"] and "file arguments" in text(6)
    res["unlisted_refused"] = replies[7]["result"]["isError"] and "not allowed" in text(7)
    bad = json.dumps({"jsonrpc": "2.0", "id": 9, "method": "tools/list", "params": {"token": "0" * 64}}).encode()
    res["wrong_token"] = raw(bad).get("error", {}).get("code") == -32001
    notoken = json.dumps({"jsonrpc": "2.0", "id": 9, "method": "tools/list"}).encode()
    res["no_token"] = raw(notoken).get("error", {}).get("code") == -32001
    res["oversize"] = raw(b"x", length=64 << 20).get("error", {}).get("code") == -32600
    res["garbage"] = raw(b"{not json").get("error", {}).get("code") == -32700
    res["stderr"] = p.stderr[-500:]
    Path(out).write_text(json.dumps(res), encoding="utf-8")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as e:  # the SketchUp step reports this instead of waiting for its limit
        Path(sys.argv[1]).write_text(json.dumps({"crash": f"{type(e).__name__}: {e}"}), encoding="utf-8")
