"""The MCP gateway against fake child MCP servers: prefixing, include/exclude, routing, a dead adapter, configs by reference."""

import io
import json
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

from architect_engine import gateway

CHILD = textwrap.dedent('''
    import json, sys
    TOOLS = [{"name": n, "description": n.upper(), "inputSchema": {"type": "object"}} for n in sys.argv[1].split(",")]
    MODE = sys.argv[3] if len(sys.argv) > 3 else ""
    if MODE == "bad":
        TOOLS.append({"description": "a tool with no name"})
    print("a server that logs to stdout", flush=True)
    for line in sys.stdin:
        m = json.loads(line)
        if "id" not in m or "method" not in m:
            continue
        if MODE == "mute" and m["method"] == "initialize":
            continue
        if MODE == "ask" and m["method"] == "tools/list":  # a request of its own, with the id the gateway is waiting on
            print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "method": "roots/list"}), flush=True)
        if MODE == "deaf" and m["method"] == "tools/list":  # replies, then never reads again: its stdin pipe fills up
            print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": {"tools": TOOLS}}), flush=True)
            import time; time.sleep(60)
        if MODE == "slow" and m["method"] == "tools/call":
            import time; time.sleep(1.5)
        if MODE == "listid":
            print(json.dumps({"jsonrpc": "2.0", "id": [1], "result": {}}), flush=True)  # an id that cannot be looked up
        if MODE == "bad" and m["method"] == "tools/call":
            print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "error": "a bare string"}), flush=True)
            continue
        r = {"jsonrpc": "2.0", "id": m["id"]}
        if m["method"] == "initialize":
            r["result"] = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "fake"}}
        elif m["method"] == "tools/list":
            r["result"] = {"tools": TOOLS}
            if MODE == "offline":
                r["result"]["_meta"] = {"offline": True}
            print("to stderr", file=sys.stderr, flush=True)
        elif m["method"] == "tools/call":
            p = m["params"]
            r["result"] = {"content": [{"type": "text", "text": sys.argv[2] + ":" + p["name"] + ":" + json.dumps(p["arguments"])}], "isError": False}
        print(json.dumps(r), flush=True)
''')


class GatewayTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="gw test "))  # a space in the path, as on this machine
        self.child = self.dir / "child.py"
        self.child.write_text(CHILD, encoding="utf-8")
        self._logs, gateway.LOGS = gateway.LOGS, self.dir / "logs"  # never write into the user's own app data

    def tearDown(self):
        gateway.LOGS = self._logs

    def registry(self, servers):
        p = self.dir / "registry.json"
        p.write_text(json.dumps({"servers": servers}), encoding="utf-8")
        return p

    def entry(self, name, tools, **kw):
        return {"name": name, "enabled": True, "command": sys.executable, "args": [str(self.child), tools, name], **kw}

    def run_gw(self, reg, *msgs):
        out = io.StringIO()
        gateway.main(["--registry", str(reg)], stdin=io.StringIO("".join(json.dumps(m) + "\n" for m in msgs)), stdout=out)
        return sorted((json.loads(x) for x in out.getvalue().splitlines()), key=lambda r: (r["id"] is None, r["id"] or 0))  # replies come as they finish

    def test_tools_are_prefixed_filtered_and_routed(self):
        reg = self.registry([self.entry("sketchup", "status,house_build,eval_ruby", exclude=["eval_*"]),
                             self.entry("revit", "list_levels,send_code_to_revit", include=["list_*"]),
                             {**self.entry("max", "anything"), "enabled": False}])
        init, listed, called, refused, unknown = self.run_gw(
            reg, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "revit__list_levels", "arguments": {"a": 1}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "sketchup__eval_ruby", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "max__anything", "arguments": {}}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "architect-gateway")
        names = [t["name"] for t in listed["result"]["tools"]]
        self.assertEqual(names, ["sketchup__status", "sketchup__house_build", "revit__list_levels"])
        self.assertTrue(listed["result"]["tools"][0]["description"].startswith("[sketchup] "))
        self.assertEqual(called["result"]["content"][0]["text"], 'revit:list_levels:{"a": 1}')
        self.assertTrue(refused["result"]["isError"])
        self.assertIn("not enabled", refused["result"]["content"][0]["text"])
        self.assertTrue(unknown["result"]["isError"])  # a disabled adapter is never started

    def test_a_dead_adapter_does_not_hide_the_others(self):
        reg = self.registry([{"name": "autocad", "enabled": True, "command": str(self.dir / "missing.exe")},
                             self.entry("sketchup", "status")])
        (listed,) = self.run_gw(reg, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual([t["name"] for t in listed["result"]["tools"]], ["sketchup__status"])
        rows = gateway.Gateway(reg).check()
        self.assertEqual([(r[0], r[1]) for r in rows], [("autocad", "FAIL"), ("sketchup", "ok")])
        self.assertIn("command not found", rows[0][3])

    def test_entry_read_from_an_existing_config_by_reference(self):
        cfg = self.dir / "claude.json"
        proj = str(self.dir / "my project")
        cfg.write_text(json.dumps({"mcpServers": {"g": {"command": sys.executable, "args": [str(self.child), "g1", "g"]}},
                                   "projects": {proj.replace("\\", "/"): {"mcpServers": {
                                       "p": {"command": sys.executable, "args": [str(self.child), "p1", "p"], "env": {"X": "1"}}}}}}),
                       encoding="utf-8")
        reg = self.registry([{"name": "glob", "enabled": True, "from_config": str(cfg), "key": "g"},
                             {"name": "proj", "enabled": True, "from_config": str(cfg), "project": proj, "key": "p"},
                             {"name": "nope", "enabled": True, "from_config": str(cfg), "key": "missing"}])
        rows = {r[0]: r for r in gateway.Gateway(reg).check()}
        self.assertEqual((rows["glob"][1], rows["glob"][2]), ("ok", "1"))
        self.assertEqual((rows["proj"][1], rows["proj"][2]), ("ok", "1"))
        self.assertEqual(rows["nope"][1], "FAIL")

    def test_bad_replies_and_child_requests_never_end_the_gateway(self):
        reg = self.registry([{**self.entry("bad", "a"), "args": [str(self.child), "a", "bad", "bad"]},
                             {**self.entry("ask", "b"), "args": [str(self.child), "b", "ask", "ask"]}])
        listed, called, wrong_case, ping = self.run_gw(
            reg, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "bad__a", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "ask__B", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 4, "method": "ping"})
        self.assertEqual(sorted(t["name"] for t in listed["result"]["tools"]), ["ask__b", "bad__a"])
        self.assertEqual(called["result"]["content"][0]["text"], "a bare string")
        self.assertTrue(wrong_case["result"]["isError"])  # only the exact listed name
        self.assertEqual(ping["result"], {})

    def test_a_child_that_stops_reading_times_out_and_blocks_nothing_else(self):
        reg = self.registry([{**self.entry("deaf", "a"), "args": [str(self.child), "a", "deaf", "deaf"]},
                             {**self.entry("slow", "b"), "args": [str(self.child), "b", "slow", "slow"]},
                             {**self.entry("odd", "c"), "args": [str(self.child), "c", "odd", "listid"]}])
        old, gateway.CALL_S = gateway.CALL_S, 2
        out = io.StringIO()
        big = {"x": "y" * 400_000}  # more than a pipe holds
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}] + [
            {"jsonrpc": "2.0", "id": 2 + i, "method": "tools/call", "params": {"name": "deaf__a", "arguments": big}} for i in range(3)] + [
            {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "slow__b", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "odd__c", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 11, "method": "ping"}]
        try:
            gateway.main(["--registry", str(reg)], stdin=io.StringIO(json.dumps(msgs[0]) + "\n"), stdout=out)  # list first
            t0 = time.monotonic()
            gateway.main(["--registry", str(reg)], stdin=io.StringIO("".join(json.dumps(m) + "\n" for m in msgs)), stdout=out)
        finally:
            gateway.CALL_S = old
        self.assertLess(time.monotonic() - t0, 20)
        order = [json.loads(x) for x in out.getvalue().splitlines()][1:]
        by = {r["id"]: r for r in order}
        self.assertTrue(all(by[i]["result"]["isError"] for i in (2, 3, 4)))  # timed out, not hung
        self.assertEqual(by[9]["result"]["content"][0]["text"], "slow:b:{}")
        self.assertEqual(by[10]["result"]["content"][0]["text"], "odd:c:{}")  # a bad id did not kill the reader
        self.assertLess([r["id"] for r in order].index(11), [r["id"] for r in order].index(9))  # ping not held by the slow call

    def test_an_app_that_is_not_running_is_reported_off_and_stderr_is_logged(self):
        reg = self.registry([{**self.entry("su", "status"), "args": [str(self.child), "status", "su", "offline"]}])
        rows = gateway.Gateway(reg).check()
        self.assertEqual(rows[0][:3], ("su", "off", "1"))
        self.assertIn("not running", rows[0][3])
        self.assertIn("to stderr", (self.dir / "logs" / "su.log").read_text(encoding="utf-8"))

    def test_an_adapter_that_never_initialises_is_stopped(self):
        a = gateway.Adapter({**self.entry("mute", "x"), "args": [str(self.child), "x", "mute", "mute"]})
        old, gateway.INIT_S = gateway.INIT_S, 1
        try:
            with self.assertRaises(gateway.AdapterError):
                a.start()
        finally:
            gateway.INIT_S = old
        self.assertIsNone(a.proc)

    def test_bad_registry_names_are_refused(self):
        with self.assertRaises(ValueError):
            gateway.Gateway(self.registry([self.entry("a__b", "x")]))
        with self.assertRaises(ValueError):
            gateway.Gateway(self.registry([self.entry("a", "x"), self.entry("a", "y")]))

    def test_the_shipped_registry_is_valid_and_only_sketchup_is_on(self):
        gw = gateway.Gateway(gateway.REGISTRY)
        self.assertEqual(list(gw.adapters), ["sketchup"])
        for e in gw.entries:
            self.assertFalse(any(k in json.dumps(e).lower() for k in ("api_key", "token\":", "secret")), e["name"])
            if e["name"] != "sketchup":  # third-party adapters: an allow-list of read tools, never everything
                self.assertTrue(e.get("include") and all(p[:1].isalpha() for p in e["include"]), e["name"])


if __name__ == "__main__":
    unittest.main()
