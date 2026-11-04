"""Local HTTP/JSON engine that the SketchUp extension talks to. Run: py -m architect_engine.server"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import PROTOCOL, VERSION, architecture, boq, interior, materials

HOST = "127.0.0.1"  # local only: the engine is never reachable from the network
PORT = 8765
MAX_BODY = 5_000_000
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}
GET_ROUTES = {
    "/health": lambda: {"status": "ok", "engine": "architect-ai", "version": VERSION},
    "/v1/materials": materials.list_materials,
    "/v1/furniture/catalog": interior.catalog,
}
POST_ROUTES = {
    "/v1/architecture/room": architecture.room_operations,
    "/v1/furniture/item": interior.item,
    "/v1/interior/layout": interior.layout,
    "/v1/boq": boq.boq,
}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _host_ok(self):
        # Blocks DNS-rebinding: a web page cannot reach us under a foreign host name.
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        if host not in ALLOWED_HOSTS:
            self._send(403, {"error": "forbidden host"})
            return False
        return True

    def do_GET(self):
        if not self._host_ok():
            return
        handler = GET_ROUTES.get(self.path)
        if handler is None:
            return self._send(404, {"error": "not found"})
        self._send(200, {"protocol": PROTOCOL, **handler()})

    def do_POST(self):
        if not self._host_ok():
            return
        handler = POST_ROUTES.get(self.path)
        if handler is None:
            return self._send(404, {"error": "not found"})
        # Requiring JSON forces a CORS preflight, which we never grant, so browsers cannot post here.
        if self.headers.get_content_type() != "application/json":
            return self._send(415, {"error": "Content-Type must be application/json"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                raise ValueError("request body too large")
            data = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(data, dict):
                raise ValueError("request body must be a JSON object")
            self._send(200, {"protocol": PROTOCOL, **handler(data)})
        except ValueError as e:  # includes json.JSONDecodeError
            self._send(400, {"error": str(e)})


def make_server(port=PORT):
    return ThreadingHTTPServer((HOST, port), Handler)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    server = make_server(port)
    print(f"ARCHITECT AI engine {VERSION} listening on http://{HOST}:{port}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
