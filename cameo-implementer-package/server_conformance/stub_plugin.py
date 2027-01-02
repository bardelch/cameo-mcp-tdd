"""A scriptable stand-in for the plugin's HTTP boundary, for layer-C tests of failure handling.

Unlike fake_plugin it models nothing: it answers each route with a canned success, records every
request, and lets a test replace any route's reply, delay it, or change the capabilities.
"""
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Tuple
from urllib.parse import unquote

from contract_constants import (DIAGRAM_TYPES_BY_API, MIN_CLIENT_API_VERSION, RELATIONSHIP_TYPES_BY_API, ROUTES_BY_API, ROUTES_V12,
                                SUPPORTED_TYPES_BY_API, SWITCHES_BY_API, TOKEN_HEADER)


class Seen(NamedTuple):
    method: str
    raw_path: str
    body: Optional[Any]   # parsed JSON body, or None when absent
    raw_body: bytes
    content_type: Optional[str] = None
    token: Optional[str] = None


def template_of(raw_path: str) -> Optional[str]:
    templates = [path for _, path in ROUTES_V12]
    if raw_path in templates:                       # a literal segment beats {id} (G-011)
        return raw_path
    segs = raw_path.split("?")[0].split("/")
    for template in templates:
        parts = template.split("/")
        if len(parts) == len(segs) and all(p == s or p == "{id}" for p, s in zip(parts, segs)):
            return template
    return None


ELEMENT = {"id": "el-1", "type": "Class", "name": "C", "parent_id": "root", "applied_stereotypes": []}
DIAGRAM = {"id": "d-1", "type": "BDD", "name": "D", "parent_id": "root"}
PHASE2_REPLIES = {
    "/api/v1/relationships": {"id": "r-1", "type": "Generalization", "name": None, "parent_id": "a", "source_id": "a",
                              "target_id": "b", "part_property_id": None},
    "/api/v1/relationships/query": {"items": [], "next_cursor": None},
    "/api/v1/diagrams": DIAGRAM,
    "/api/v1/diagrams/query": {"items": [DIAGRAM], "next_cursor": None},
    "/api/v1/diagrams/{id}": {**DIAGRAM, "shapes": [], "paths": []},
    "/api/v1/diagrams/{id}/shapes": {"id": "s-1", "element_id": "e", "x": 0, "y": 0, "width": 10, "height": 10},
    "/api/v1/diagrams/{id}/paths": {"id": "p-1", "relationship_id": "r", "source_shape_id": "s-1", "target_shape_id": "s-2"},
}
SPEC = {"id": "el-1", "type": "Class", "name": "C", "documentation": None, "properties": {}, "stereotypes": []}
TRANSITION = {"id": "t-1", "name": "a to b", "source_id": "a", "target_id": "b", "triggers": [], "guard": None, "effect": None}
PHASE3_REPLIES = {
    "/api/v1/elements/{id}/specification": SPEC,
    "/api/v1/elements/{id}/stereotypes": SPEC,
    "/api/v1/elements/{id}/profiles": {"id": "p", "applied_profile_ids": ["x"]},
    "/api/v1/transitions/{id}": TRANSITION,
    "/api/v1/states/{id}/behaviors": {"id": "s", "entry": None, "do": None, "exit": None},
    "/api/v1/project/save": {"preview": True, "saved": False, "file_path": "x.mdzip", "unsaved_changes": True},
}
CONTENTS = {**DIAGRAM, "shapes": [], "paths": []}
SETTINGS = {"diagram_id": "d-1", "presentation_id": None, "settings": []}
IMAGE = {"id": "d-1", "format": "png", "scale": 100, "width": 1, "height": 1, "data": "iVBORw0KGgo="}
PHASE4_REPLIES = {
    "/api/v1/ui": {"active_diagram": None, "selected_element_ids": [], "selected_presentation_ids": []},
    "/api/v1/diagrams/{id}/image": IMAGE,
    "/api/v1/diagrams/{id}/shapes/move": CONTENTS,
    "/api/v1/diagrams/{id}/paths/route": CONTENTS,
    "/api/v1/diagrams/{id}/remove": {**CONTENTS, "removed_ids": ["s-1"]},
    "/api/v1/diagrams/{id}/layout": {"diagram_id": "d-1", "preview": True, "shape_count": 0, "path_count": 0},
    "/api/v1/diagrams/{id}/display": SETTINGS,
    "/api/v1/diagrams/{id}/display/query": SETTINGS,
}
PHASE5_REPLIES = {
    "/api/v1/validation/suites/query": {"items": [{"id": "v-1", "name": "S", "qualified_name": "P::S"}], "next_cursor": None},
    "/api/v1/validation/run": {"suite_id": "v-1", "scope_id": "root", "finding_count": 0, "findings": [], "truncated": False},
}
PHASE6_REPLIES = {
    "/api/v1/elements/search/query": {"items": [{**ELEMENT, "child_count": 0}], "next_cursor": None},
    "/api/v1/elements/{id}/details": {"id": "el-1", "type": "Class", "name": "C", "details": []},
    "/api/v1/profiles/query": {"items": [{"id": "pr-1", "name": "P", "qualified_name": "P", "stereotype_count": 0}], "next_cursor": None},
    "/api/v1/stereotypes/query": {"items": [], "next_cursor": None},
}

PHASE9_REPLIES = {
    "/api/v1/diagrams/{id}/labels/query": {"diagram_id": "d-1", "paths": []},
    "/api/v1/diagrams/{id}/labels/reset": {"diagram_id": "d-1", "paths": []},
    "/api/v1/diagrams/{id}/display/batch": {"diagram_id": "d-1", "items": []},
    "/api/v1/texts/replace": {"preview": True, "count": 1},
}

PHASE10_REPLIES = {"/api/v1/requirements/import": {"preview": True, "created_count": 1, "changed_count": 0, "created_ids": [], "undo_steps": 0}}
TABLE = {"id": "t-1", "name": "T", "parent_id": "p", "types": ["Block"], "scope_ids": ["p"], "columns": ["_NUMBER_"], "readable": True, "reasons": []}
MATRIX = {"id": "m-1", "name": "M", "parent_id": "p", "type": "Satisfy Requirement Matrix", "row_types": ["Block"], "column_types": ["Requirement"],
          "row_scope_ids": ["p"], "column_scope_ids": ["p"], "readable": True, "reasons": []}
PHASE12_REPLIES = {"/api/v1/tables": TABLE, "/api/v1/tables/{id}": TABLE,
                   "/api/v1/tables/{id}/rows": {"id": "t-1", "columns": ["_NUMBER_"], "row_count": 1, "rows": [{"element_id": "e", "cells": ["1"]}]},
                   "/api/v1/matrices": MATRIX, "/api/v1/matrices/{id}": MATRIX,
                   "/api/v1/matrices/{id}/cells": {"id": "m-1", "row_ids": ["a"], "column_ids": ["b"], "cell_count": 1,
                                                   "cells": [{"row_id": "a", "column_id": "b", "relationship_ids": ["r"]}]}}


class StubPlugin:
    def __init__(self, port: int = 0, api: int = 1) -> None:
        self.api = api
        self.seen: List[Seen] = []
        self.capabilities: Dict[str, Any] = {
            "plugin_version": "stub", "api_version": api, "min_client_api_version": MIN_CLIENT_API_VERSION,
            "routes": [{"method": m, "path": p} for m, p in ROUTES_BY_API[api]], "element_types": list(SUPPORTED_TYPES_BY_API[api])}
        if api >= 2:
            self.capabilities.update(relationship_types=list(RELATIONSHIP_TYPES_BY_API[api]), diagram_types=list(DIAGRAM_TYPES_BY_API[api]))
        if api >= 3:
            self.capabilities["switches"] = {name: False for name in SWITCHES_BY_API[api]}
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
                seen = Seen(self.command, self.path, body, raw, self.headers.get("Content-Type"), self.headers.get(TOKEN_HEADER))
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

    def seen_of(self, template: str) -> int:
        """How many requests came for this route."""
        return sum(template_of(seen.raw_path) == template for seen in self.seen)

    def default(self, seen: Seen, template: Optional[str]) -> Tuple[int, Any, str]:
        if template and (seen.method, template) not in ROUTES_V12:            # G-011: GET /elements/query is no element
            return error("METHOD_NOT_ALLOWED", 405)(seen)
        ok = lambda data: (200, {"ok": True, "data": data}, "application/json")
        if template == "/api/v1/status":
            return ok({"plugin_version": "stub", "api_version": self.api, "cameo_version": None,
                       "project_open": True, "port": self.port})
        if template == "/api/v1/capabilities":
            return ok(self.capabilities)
        if template == "/api/v1/project":
            return ok({"name": "Stub", "file_path": None, "root_model_id": "root", "project_id": "stub-project"})
        if template == "/api/v1/elements":
            return ok(ELEMENT)
        if template == "/api/v1/elements/{id}":
            return ok({**ELEMENT, "id": unquote(seen.raw_path.split("/")[4])})
        if template == "/api/v1/elements/query":
            return ok({"items": [{**ELEMENT, "child_count": 0}], "next_cursor": None})
        if template == "/api/v1/elements/tree" and self.api >= 3:           # CL-TRE-001: the root asked for comes first
            root_id = seen.body.get("root_id") if isinstance(seen.body, dict) else None
            return ok({"items": [{**ELEMENT, "id": root_id if isinstance(root_id, str) else "el-1", "type": "Activity",
                                  "depth": 0, "child_count": 0}], "truncated": False})
        if template == "/api/v1/elements/{id}/delete":
            return ok({"preview": True, "would_delete": [], "count": 0, "truncated": False})
        if template in PHASE2_REPLIES and self.api >= 2:
            return ok(PHASE2_REPLIES[template])
        if template in PHASE3_REPLIES and self.api >= 3:
            return ok(PHASE3_REPLIES[template])
        if template in PHASE4_REPLIES and self.api >= 4:
            return ok(PHASE4_REPLIES[template])
        if template in PHASE5_REPLIES and self.api >= 5:
            return ok(PHASE5_REPLIES[template])
        if template in PHASE6_REPLIES and self.api >= 6:
            return ok(PHASE6_REPLIES[template])
        if template in PHASE9_REPLIES and self.api >= 9:
            return ok(PHASE9_REPLIES[template])
        if template in PHASE10_REPLIES and self.api >= 10:
            return ok(PHASE10_REPLIES[template])
        if template in PHASE12_REPLIES and self.api >= 12:
            return ok(PHASE12_REPLIES[template])
        if template == "/api/v1/diagrams/{id}/swimlanes" and self.api >= 8:
            return ok(CONTENTS)
        if template == "/api/v1/diagrams/{id}/shapes/reparent" and self.api >= 7:
            return ok(CONTENTS)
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


def serve_model(stub: StubPlugin, elements, specs=None, relationships=()) -> None:
    """Let `stub` answer the element, tree, query, specification and relationship reads for a model of any size.

    elements: (id, type, parent_id) or (id, type, parent_id, name), parents before children, in containment order;
    specs: id -> {stereotype: tag values}; relationships: (id, type, source_id, target_id).
    """
    rows = {e[0]: {"id": e[0], "type": e[1], "name": e[3] if len(e) > 3 else e[0], "parent_id": e[2],
                   "applied_stereotypes": []} for e in elements}
    children: Dict[Any, List[str]] = {}
    for i, row in rows.items():
        children.setdefault(row["parent_id"], []).append(i)
    edges = [{"id": i, "type": t, "name": None, "parent_id": None, "source_id": a, "target_id": b, "part_property_id": None}
             for i, t, a, b in relationships]
    count = lambda i: len(children.get(i, ()))
    ok = lambda data: (200, {"ok": True, "data": data}, "application/json")

    def page(body, items):
        start = int(body.get("cursor") or 0)
        stop = start + body.get("limit", 100)
        return ok({"items": items[start:stop], "next_cursor": str(stop) if stop < len(items) else None})

    def tree(seen):
        root_id, deepest, limit = seen.body["root_id"], seen.body.get("depth", 2), seen.body.get("limit", 100)
        if root_id not in rows:
            return error("ELEMENT_NOT_FOUND", 404, {"id": root_id})(seen)
        found, todo = [], [(root_id, 0)]
        while todo and len(found) <= limit:
            i, depth = todo.pop()
            found.append({**rows[i], "depth": depth, "child_count": count(i)})
            if depth < deepest:
                todo += [(c, depth + 1) for c in reversed(children.get(i, ()))]
        return ok({"items": found[:limit], "truncated": len(found) > limit})

    def query(seen):
        kept = [i for i in children.get(seen.body["parent_id"], ()) if all(
            rows[i][f] == seen.body[f] for f in ("type", "name") if f in seen.body)]
        return page(seen.body, [{**rows[i], "child_count": count(i)} for i in kept])

    def element(seen):
        i = unquote(seen.raw_path.split("/")[4])
        return ok(rows[i]) if i in rows else error("ELEMENT_NOT_FOUND", 404, {"id": i})(seen)

    def specification(seen):
        i = unquote(seen.raw_path.split("/")[4])
        return ok({**{k: rows[i][k] for k in ("id", "type", "name")}, "documentation": None, "properties": {}, "stereotypes": [
            {"name": name, "profile": "SysML", "values": values} for name, values in (specs or {}).get(i, {}).items()]})

    def related(seen):
        i, way = seen.body["element_id"], seen.body.get("direction", "both")
        return page(seen.body, [e for e in edges if (way != "in" and e["source_id"] == i or way != "out" and e["target_id"] == i)
                                and seen.body.get("type", e["type"]) == e["type"]])

    stub.overrides.update({"/api/v1/elements/tree": tree, "/api/v1/elements/query": query, "/api/v1/elements/{id}": element,
                           "/api/v1/elements/{id}/specification": specification, "/api/v1/relationships/query": related})


class RawPlugin:
    """A plugin whose capabilities are fine and whose every other request is handled by `script(connection)`,
    called once the request has been read. For replies that no HTTP server class would send."""

    def __init__(self, api: int, script: Callable[[socket.socket], None]) -> None:
        self.capabilities, self.script = StubPlugin(0, api), script
        self.requests: List[bytes] = []
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.port = self.listener.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        while True:
            try:
                connection, _ = self.listener.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(connection,), daemon=True).start()

    def _serve(self, connection: socket.socket) -> None:
        with connection:
            try:
                data = b""
                while b"\r\n\r\n" not in data:
                    data += connection.recv(65536) or b"\r\n\r\n"
                head, _, body = data.partition(b"\r\n\r\n")
                length = next((int(h.split(b":")[1]) for h in head.lower().split(b"\r\n") if h.startswith(b"content-length:")), 0)
                while len(body) < length:
                    body += connection.recv(65536)
                if b" /api/v1/capabilities " in head:
                    reply = json.dumps({"ok": True, "data": self.capabilities.capabilities}).encode("utf-8")
                    connection.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n"
                                       b"Content-Length: %d\r\n\r\n" % len(reply) + reply)
                else:
                    self.requests.append(head)
                    self.script(connection)
            except OSError:
                pass

    def stop(self) -> None:
        self.listener.close()
        self.capabilities.server.server_close()
