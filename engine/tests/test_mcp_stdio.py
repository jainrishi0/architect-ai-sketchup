"""Stage 1: the MCP stdio server, against a fake SketchUp bridge speaking the same framing as extension/architect_ai/mcp.rb."""

import io
import json
import subprocess
import shutil
import socket
import struct
import tempfile
import threading
import unittest
from pathlib import Path

from architect_engine import mcp_stdio

TOKEN = "t" * 64
ALLOWED = {"status": ("Engine and model status", False), "house_undo": ("Undo the last house change", True)}
SCHEMA = {"type": "object", "properties": {"width": {"type": "number", "minimum": 10}}, "additionalProperties": False}


def fake_bridge():
    """Answers like mcp.rb: token check, whitelist, file-argument refusal. Returns (port, requests seen)."""
    srv = socket.create_server(("127.0.0.1", 0))
    seen = []

    def serve():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            with c:
                n = struct.unpack(">I", mcp_stdio._recv(c, 4))[0]
                req = json.loads(mcp_stdio._recv(c, n))
                seen.append(req)
                p = req["params"]
                if p.get("token") != TOKEN:
                    out = {"error": {"code": -32001, "message": "invalid token"}}
                elif req["method"] == "tools/list":
                    out = {"result": {"tools": [{"name": k, "description": d, "changes_model": w} for k, (d, w) in ALLOWED.items()]
                                      + [{"name": "proc_shape", "description": "a primitive", "changes_model": True, "schema": SCHEMA}]}}
                elif p["name"] not in ALLOWED:
                    out = {"error": {"code": -32601, "message": f"tool not allowed: {p['name']}"}}
                else:
                    out = {"result": {"ok": True, "text": "ready", "data": {"echo": p["arguments"]}}}
                body = json.dumps({"jsonrpc": "2.0", "id": req["id"], **out}).encode()
                c.sendall(struct.pack(">I", len(body)) + body)

    threading.Thread(target=serve, daemon=True).start()
    return srv, seen


class McpStdioTest(unittest.TestCase):
    def setUp(self):
        self.srv, self.seen = fake_bridge()
        self.dir = tempfile.TemporaryDirectory()
        self.info = Path(self.dir.name) / "mcp.json"
        self.info.write_text(json.dumps({"port": self.srv.getsockname()[1], "token": TOKEN}))

    def tearDown(self):
        self.srv.close()
        self.dir.cleanup()

    def session(self, *msgs):
        out = io.StringIO()
        mcp_stdio.main(io.StringIO("".join(json.dumps(m) + "\n" for m in msgs) + "not json\n[1]\n"), out, self.info)
        return [json.loads(line) for line in out.getvalue().splitlines()]

    def test_session(self):
        r = self.session({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                         {"jsonrpc": "2.0", "method": "notifications/initialized"},
                         {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                         {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "status", "arguments": {"a": 1}}},
                         {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "eval_ruby", "arguments": {"code": "1"}}},
                         {"jsonrpc": "2.0", "id": 5, "method": "resources/list"})
        self.assertEqual([m["id"] for m in r], [1, 2, 3, 4, 5, None, None])  # notification unanswered; bad lines get errors
        self.assertEqual(r[0]["result"]["serverInfo"]["name"], "architect-ai")
        tools = {t["name"]: t for t in r[1]["result"]["tools"]}
        self.assertEqual(set(tools), set(ALLOWED) | {"proc_shape"})
        self.assertEqual(tools["proc_shape"]["inputSchema"], SCHEMA)  # the engine's typed schema reaches the client
        self.assertTrue(tools["status"]["inputSchema"]["additionalProperties"])
        self.assertIn("Ctrl+Z", tools["house_undo"]["description"])
        self.assertFalse(r[2]["result"]["isError"])
        self.assertIn('"a": 1', r[2]["result"]["content"][0]["text"])
        self.assertTrue(r[3]["result"]["isError"])  # refused by the bridge, reported as a tool error
        self.assertIn("not allowed", r[3]["result"]["content"][0]["text"])
        self.assertEqual(r[4]["error"]["code"], -32601)
        self.assertTrue(all(q["params"]["token"] == TOKEN for q in self.seen))

    def test_sketchup_not_running(self):
        self.info.unlink()
        listed, called, *_ = self.session({"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
                                       {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "status", "arguments": {}}})
        # the tools are listed from the shipped catalogue, each saying SketchUp must be open; a call fails clearly
        tools = listed["result"]["tools"]
        self.assertTrue(listed["result"]["_meta"]["offline"])
        self.assertIn("status", [t["name"] for t in tools])
        self.assertTrue(all("SketchUp is closed" in t["description"] for t in tools))
        self.assertTrue(any(t["inputSchema"].get("properties") for t in tools))  # the proc_* schemas are kept
        self.assertTrue(called["result"]["isError"])
        self.assertIn("MCP Bridge", called["result"]["content"][0]["text"])
        old, mcp_stdio.CATALOGUE = mcp_stdio.CATALOGUE, self.info.parent / "none.json"
        try:  # no catalogue either: the honest protocol error, as before
            r = self.session({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})[0]
        finally:
            mcp_stdio.CATALOGUE = old
        self.assertIn("MCP Bridge", r["error"]["message"])

    def test_catalogue_matches_the_extension_code(self):
        ruby = Path("C:/Ruby32-x64/bin/ruby.exe")
        if not ruby.exists() and not shutil.which("ruby"):
            self.skipTest("Ruby not installed: run ruby tools/mcp_catalog.rb --check by hand")
        r = subprocess.run([str(ruby) if ruby.exists() else "ruby", str(mcp_stdio.CATALOGUE.parents[1] / "tools" / "mcp_catalog.rb"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_wrong_token(self):
        self.info.write_text(json.dumps({"port": self.srv.getsockname()[1], "token": "x"}))
        with self.assertRaisesRegex(mcp_stdio.BridgeError, "invalid token"):
            mcp_stdio.call("tools/list", info=self.info)


if __name__ == "__main__":
    unittest.main()
