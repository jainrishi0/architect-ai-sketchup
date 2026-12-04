"""One MCP server in front of every design app: SketchUp, AutoCAD, Revit, 3ds Max, Blender ...

    py -m architect_engine.gateway [--registry FILE]      serve MCP on stdio (any MCP client: JARVIS, Claude, OpenJarvis)
    py -m architect_engine.gateway --check                start each enabled adapter, list its tools, report; then exit

Standard library only; no Claude Code dependency. The registry (default: <repo>/platform/registry.json) lists adapter
servers. An entry either gives its own command, or points at an existing MCP config ("from_config" + "key", optionally
"project") so commands and their environment are read where the owner keeps them, never copied into this repo.
Tools are exposed as "<adapter>__<tool>"; "include"/"exclude" are fnmatch patterns on the adapter's own tool names, and
only a tool the adapter listed and the patterns let through can be called. Third-party adapters get an allow-list
("include") of read tools: an exclude list cannot keep up with tools that run code or delete under a harmless name. The
adapter's own guards (SketchUp whitelist + consent, AutoCAD live-write off) still apply behind this one.
"""

import fnmatch
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path

from .mcp_stdio import PROTOCOL

REPO = Path(__file__).resolve().parents[2]
REGISTRY = REPO / "platform" / "registry.json"
# each adapter's stderr, kept on this machine only (it may hold paths or tokens a server prints): the reason a child failed
LOGS = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "ArchitectAI" / "gateway_logs"
LOG_MAX = 1_000_000
SEP = "__"
INIT_S, LIST_S, CALL_S, GRACE_S = 60, 60, 600, 10


class AdapterError(Exception):
    pass


def _expand(s):
    return os.path.expanduser(str(s).replace("${python}", sys.executable).replace("${repo}", str(REPO)))


def resolve(entry):
    """A registry entry -> (command list, env, cwd). Raises AdapterError when it cannot be resolved."""
    if "from_config" in entry:
        path = Path(_expand(entry["from_config"]))
        try:
            cfg = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise AdapterError(f"config {path} unreadable: {e}") from None
        servers = cfg.get("mcpServers") or {}
        if entry.get("project"):
            want = os.path.normcase(os.path.normpath(_expand(entry["project"])))
            proj = next((v for k, v in (cfg.get("projects") or {}).items() if os.path.normcase(os.path.normpath(k)) == want), {})
            servers = proj.get("mcpServers") or {}
        src = servers.get(entry["key"])
        if not src:
            raise AdapterError(f"no server '{entry['key']}' in {path}")
        if src.get("url") or src.get("type") in ("http", "sse"):
            raise AdapterError("http MCP servers are not proxied yet (stdio only)")
        command, args, extra = src.get("command", ""), src.get("args") or [], src.get("env") or {}
        own = str  # a config the owner keeps elsewhere is used exactly as written there
    else:
        command, args, extra = entry.get("command", ""), entry.get("args") or [], entry.get("env") or {}
        own = _expand
    exe = shutil.which(own(command)) or own(command)
    if not exe or not (Path(exe).exists() or shutil.which(exe)):
        raise AdapterError(f"command not found: {command}")
    env = {**os.environ, **{k: own(v) for k, v in extra.items()}}
    cwd = _expand(entry["cwd"]) if entry.get("cwd") else None
    return [exe] + [own(a) for a in args], env, cwd


class Adapter:
    """One child MCP server over stdio (newline-delimited JSON-RPC)."""

    def __init__(self, entry):
        self.name, self.entry = entry["name"], entry
        self.proc, self.tools, self.error, self.offline, self.closed = None, None, None, False, False
        self._next, self._lock, self._start_lock, self._chan = 1, threading.Lock(), threading.Lock(), None

    def allowed(self, tool):
        inc, exc = self.entry.get("include") or ["*"], self.entry.get("exclude") or []
        return any(fnmatch.fnmatchcase(tool, p) for p in inc) and not any(fnmatch.fnmatchcase(tool, p) for p in exc)

    def start(self):
        with self._start_lock:
            if self.closed:
                raise AdapterError("the gateway is shutting down")
            if self.proc and self.proc.poll() is None:
                return
            self.stop()  # an exited child: close its pipes before the next one
            cmd, env, cwd = resolve(self.entry)
            try:
                try:  # shortcut: the cap is checked at each start; one long run of a chatty server can pass it
                    LOGS.mkdir(parents=True, exist_ok=True)
                    log = LOGS / f"{self.name}.log"
                    err = open(log, "w" if log.exists() and log.stat().st_size > LOG_MAX else "a", encoding="utf-8")
                except OSError:
                    err = None  # no log is no reason to refuse the adapter
                try:
                    self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                 stderr=err or subprocess.DEVNULL, env=env, cwd=cwd, text=True,
                                                 encoding="utf-8", bufsize=1)
                finally:
                    if err:
                        err.close()
            except OSError as e:
                raise AdapterError(f"could not start: {e}") from None
            # each child has its own waiters and its own writer: the last one's exit never fails the next one's requests,
            # and a child that stops reading blocks only its writer thread, never a caller (whose timeout then fires)
            chan = self._chan = (self.proc, {}, queue.Queue())
            threading.Thread(target=self._read, args=chan, daemon=True).start()
            threading.Thread(target=self._write, args=chan, daemon=True).start()
            try:
                self.request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                            "clientInfo": {"name": "architect-gateway", "version": "1.0"}}, INIT_S)
                self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            except AdapterError as e:
                self.stop()  # never leave a child that was not initialised for the next request to find
                raise AdapterError(f"{e} (its own messages: {LOGS / (self.name + '.log')})") from None

    @staticmethod
    def _fail(waiting, why):
        for q in list(waiting.values()):
            q.put({"error": {"message": why}})

    def _read(self, proc, waiting, out):
        try:
            for line in proc.stdout:
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue  # a server that logs to stdout: skip the noise
                if not isinstance(msg, dict) or not isinstance(msg.get("id"), (int, str, type(None))):
                    continue  # never an id that cannot be looked up
                if "method" in msg:  # the child asks something (ping, roots, elicitation): not a reply to us
                    if msg.get("id") is not None:
                        reply = {"result": {}} if msg["method"] == "ping" else {"error": {"code": -32601, "message": "not supported by the gateway"}}
                        out.put(json.dumps({"jsonrpc": "2.0", "id": msg["id"], **reply}))
                    continue
                q = waiting.get(msg.get("id"))
                if q:
                    q.put(msg)
        except (OSError, ValueError):
            pass  # the pipe was closed by stop()
        finally:
            self._fail(waiting, "adapter exited")

    def _write(self, proc, waiting, out):
        while (line := out.get()) is not None:
            try:
                proc.stdin.write(line + "\n")
                proc.stdin.flush()
            except (OSError, ValueError):
                self._fail(waiting, "adapter pipe closed")
                return

    def _send(self, msg, chan=None):
        chan = chan or self._chan
        if not chan:
            raise AdapterError("adapter not started")
        chan[2].put(json.dumps(msg))

    def request(self, method, params, timeout):
        with self._lock:
            mid, self._next = self._next, self._next + 1
        chan = self._chan
        if not chan:
            raise AdapterError("adapter not started")
        waiting = chan[1]
        q = waiting[mid] = queue.Queue()
        if chan[0].poll() is not None:  # died before this request was registered: its reader has already finished
            waiting.pop(mid, None)
            raise AdapterError("adapter exited")
        try:
            self._send({"jsonrpc": "2.0", "id": mid, "method": method, "params": params}, chan)
            try:
                reply = q.get(timeout=timeout)
            except queue.Empty:
                raise AdapterError(f"{method} timed out after {timeout} s") from None
        finally:
            waiting.pop(mid, None)
        err = reply.get("error")
        if err is not None:
            raise AdapterError(err.get("message", "error") if isinstance(err, dict) else str(err))
        res = reply.get("result")
        return res if isinstance(res, dict) else {}

    def list_tools(self):
        if self.tools is None:
            self.start()
            tools, cursor = [], None
            for _ in range(50):  # follow nextCursor pages
                page = self.request("tools/list", {"cursor": cursor} if cursor else {}, LIST_S)
                tools += [t for t in page.get("tools") or [] if isinstance(t, dict) and isinstance(t.get("name"), str)]
                self.offline = bool((page.get("_meta") or {}).get("offline")) if isinstance(page.get("_meta"), dict) else False
                cursor = page.get("nextCursor")
                if not cursor:
                    break
            self.tools = [t for t in tools if self.allowed(t["name"])]
        return self.tools

    def call(self, tool, arguments):
        self.start()  # a child that exited since its tools were listed is started again (and listed again)
        if self.offline:  # listed while the app was closed: list again, now that it may be open
            self.tools = None
        # only a tool this adapter listed and the registry lets through: never a near-miss name the server might accept
        if tool not in {t["name"] for t in self.list_tools()}:
            raise AdapterError(f"{self.name}{SEP}{tool} is not enabled in the registry")
        return self.request("tools/call", {"name": tool, "arguments": arguments}, CALL_S)

    def close(self):
        """Stop for good: no later request starts it again."""
        with self._start_lock:
            self.closed = True
            self.stop()

    def stop(self):
        proc, chan, self.proc, self.tools, self._chan = self.proc, self._chan, None, None, None
        if chan:
            chan[2].put(None)  # ends the writer once it is free
        if not proc:
            return
        if proc.poll() is None:
            try:
                if os.name != "nt":
                    raise OSError
                # uvx / npx.cmd start the real server as a grandchild: end the whole tree
                subprocess.run([str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"),
                                "/T", "/F", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               check=False, timeout=10)
            except (OSError, subprocess.SubprocessError):
                proc.terminate()
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(5)
        for f in (proc.stdin, proc.stdout):
            try:
                f.close()
            except OSError:
                pass


class Gateway:
    def __init__(self, registry=REGISTRY):
        data = json.loads(Path(registry).read_text(encoding="utf-8"))
        names = [e["name"] for e in data["servers"]]
        bad = [n for n in names if SEP in n or names.count(n) > 1]
        if bad:
            raise ValueError(f"adapter names must be unique and contain no '{SEP}': {sorted(set(bad))}")
        self.entries = data["servers"]
        self.adapters = {e["name"]: Adapter(e) for e in self.entries if e.get("enabled")}

    def tools(self):
        def one(a):
            try:
                return [{**t, "name": f"{a.name}{SEP}{t['name']}", "description": f"[{a.name}] {t.get('description', '')}"}
                        for t in a.list_tools()]
            except AdapterError as e:
                a.error = str(e)
                print(f"[gateway] {a.name}: {e}", file=sys.stderr)  # one adapter down never hides the others
                return []
        adapters = list(self.adapters.values())
        with ThreadPoolExecutor(max(1, len(adapters))) as pool:  # adapters start side by side, not one timeout after another
            return [t for ts in pool.map(one, adapters) for t in ts]

    def call(self, name, arguments):
        prefix, _, tool = (name or "").partition(SEP)
        a = self.adapters.get(prefix)
        try:
            if not a or not tool:
                raise AdapterError(f"unknown tool: {name}")
            return a.call(tool, arguments)
        except AdapterError as e:  # a failed tool is a tool result (MCP spec), not a protocol error
            return {"content": [{"type": "text", "text": str(e)}], "isError": True}

    def handle(self, msg):
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if mid is None:
            return None
        if method == "initialize":
            result = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                      "serverInfo": {"name": "architect-gateway", "version": "1.0"}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": self.tools()}
        elif method == "tools/call":
            result = self.call(params.get("name"), params.get("arguments") or {})
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method: {method}"}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def check(self):
        """Rows of (adapter, state, tool count, note) for every registry entry; enabled ones are started and listed."""
        rows = []
        for e in self.entries:
            if not e.get("enabled"):  # not started; only say whether its command resolves
                try:
                    resolve(e)
                    rows.append((e["name"], "off", "-", "resolves; " + e.get("note", "")))
                except AdapterError as err:
                    rows.append((e["name"], "off", "-", f"does not resolve: {err}"))
                continue
            a = self.adapters[e["name"]]
            try:
                n = str(len(a.list_tools()))
                rows.append((a.name, "off" if a.offline else "ok", n,
                             "tools listed from its catalogue; the app is not running, so calls fail" if a.offline else e.get("note", "")))
            except AdapterError as err:
                rows.append((a.name, "FAIL", "-", str(err)))
        self.stop()  # a health check leaves nothing running
        return rows

    def stop(self):
        for a in self.adapters.values():
            a.stop()

    def close(self):
        for a in self.adapters.values():
            a.close()


def main(argv=None, stdin=sys.stdin, stdout=sys.stdout):
    args = list(sys.argv[1:] if argv is None else argv)
    reg = args[args.index("--registry") + 1] if "--registry" in args else REGISTRY
    gw = Gateway(reg)
    try:
        if "--check" in args:
            for name, state, n, note in gw.check():
                stdout.write(f"{name:<12} {state:<5} {n:>4}  {note}\n")
            return
        out_lock = threading.Lock()

        def write(reply):
            with out_lock:
                stdout.write(json.dumps(reply) + "\n")
                stdout.flush()

        def serve(msg):
            try:
                reply = gw.handle(msg)
            except Exception as e:  # a bad adapter reply fails this request, never the gateway
                reply = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": f"gateway error: {e}"}}
            if reply is not None:
                write(reply)

        # requests run side by side: a 10-minute tool call never holds up a ping or another adapter
        pool, running = ThreadPoolExecutor(8), []
        try:
            for line in stdin:
                if not line.strip():
                    continue
                try:
                    msg = json.loads(line)
                except ValueError:
                    write({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "not JSON"}})
                    continue
                if not isinstance(msg, dict):
                    write({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "batches are not supported"}})
                    continue
                running = [f for f in running if not f.done()] + [pool.submit(serve, msg)]
        finally:
            # the client has gone: answers still on their way get GRACE_S seconds, then stopping the adapters ends the rest
            wait(running, timeout=GRACE_S)
            pool.shutdown(wait=False, cancel_futures=True)
    finally:
        gw.close()


if __name__ == "__main__":
    main()
