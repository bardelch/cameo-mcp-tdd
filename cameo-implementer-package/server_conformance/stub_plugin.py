"""A scriptable stand-in for the plugin's HTTP boundary, for layer-C tests of failure handling.

Unlike fake_plugin it models nothing: it answers each route with a canned success, records every
request, and lets a test replace any route's reply, delay it, or change the capabilities.
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Tuple
from urllib.parse import unquote

from contract_constants import API_VERSION, MIN_CLIENT_API_VERSION, ROUTES_V1, SUPPORTED_TYPES


class Seen(NamedTuple):
    method: str
    raw_path: str
    body: Optional[Any]   # parsed JSON body, or None when absent
    raw_body: bytes


def template_of(raw_path: str) -> Optional[str]:
    segs = raw_path.split("?")[0].split("/")
    if raw_path in ("/api/v1/status", "/api/v1/capabilities", "/api/v1/project", "/api/v1/elements",
                    "/api/v1/elements/query"):
        return raw_path
    if len(segs) == 5 and segs[:4] == ["", "api", "v1", "elements"]:
        return "/api/v1/elements/{id}"
    if len(segs) == 6 and segs[:4] == ["", "api", "v1", "elements"] and segs[5] == "delete":
        return "/api/v1/elements/{id}/delete"
    return None


ELEMENT = {"id": "el-1", "type": "Class", "name": "C", "parent_id": "root", "applied_stereotypes": []}


class StubPlugin:
    def __init__(self, port: int = 0) -> None:
        self.seen: List[Seen] = []
        self.capabilities: Dict[str, Any] = {
            "plugin_version": "stub", "api_version": API_VERSION, "min_client_api_version": MIN_CLIENT_API_VERSION,
            "routes": [{"method": m, "path": p} for m, p in ROUTES_V1], "element_types": list(SUPPORTED_TYPES)}
        # template -> callable(Seen) -> (status, json-able or bytes, content_type)
        self.overrides: Dict[str, Callable[[Seen], Tuple[int, Any, str]]] = {}
        self.delays: Dict[str, float] = {}
        stub = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _go(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                try:
                    body = json.loads(raw.decode("utf-8")) if raw else None
                except ValueError:
                    body = None
                seen = Seen(self.command, self.path, body, raw)
                stub.seen.append(seen)
                template = template_of(self.path)
                time.sleep(stub.delays.get(template, 0.0))
                if template in stub.overrides:
                    status, payload, ctype = stub.overrides[template](seen)
                else:
                    status, payload, ctype = stub.default(seen, template)
                data = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except OSError:
                    pass  # the client gave up (timeout tests)

            do_GET = do_POST = do_PUT = do_DELETE = _go

            def log_message(self, *args) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]

    def default(self, seen: Seen, template: Optional[str]) -> Tuple[int, Any, str]:
        ok = lambda data: (200, {"ok": True, "data": data}, "application/json")
        if template == "/api/v1/status":
            return ok({"plugin_version": "stub", "api_version": API_VERSION, "cameo_version": None,
                       "project_open": True, "port": self.port})
        if template == "/api/v1/capabilities":
            return ok(self.capabilities)
        if template == "/api/v1/project":
            return ok({"name": "Stub", "file_path": None, "root_model_id": "root"})
        if template == "/api/v1/elements":
            return ok(ELEMENT)
        if template == "/api/v1/elements/{id}":
            return ok({**ELEMENT, "id": unquote(seen.raw_path.split("/")[4])})
        if template == "/api/v1/elements/query":
            return ok({"items": [ELEMENT], "next_cursor": None})
        if template == "/api/v1/elements/{id}/delete":
            return ok({"preview": True, "would_delete": [], "count": 0, "truncated": False})
        return (404, {"ok": False, "error": {"code": "ROUTE_NOT_FOUND", "message": "no route", "details": {}}},
                "application/json")

    def requests_to(self, template: str) -> List[Seen]:
        return [s for s in self.seen if template_of(s.raw_path) == template]

    def start(self) -> "StubPlugin":
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def error(code: str, status: int, details: Optional[Dict[str, Any]] = None):
    return lambda seen: (status, {"ok": False, "error": {"code": code, "message": code, "details": details or {}}},
                         "application/json")


def raw(status: int, data: bytes, ctype: str = "text/html"):
    return lambda seen: (status, data, ctype)
