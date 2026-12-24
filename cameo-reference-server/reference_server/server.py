"""Author-only reference implementation of the Python MCP server (contract v0.5, Section 5.3).

It exists to prove that the layer-C suite (implementer package, server_conformance/) is passable
and has teeth. It is the implementers' deliverable, so it must NEVER be given to them (2.4).
Stdlib only. Every behaviour cites the clause it implements.

Faults for the selfcheck: CAMEO_REFSERVER_FAULTS=name,name (see FAULTS).
"""
from __future__ import annotations

import http.client
import json
import os
import socket
import sys
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

from . import checks

PROTOCOL_VERSION = "2025-06-18"   # CL-MCP-001 T2
# The server's own version (CL-MCP-003 T2). A real server is one or the other; the reference can be either, so
# that the suite is proven for both: CAMEO_REFSERVER_API=1|2|3|4|5.
CLIENT_API_VERSION = int(os.environ.get("CAMEO_REFSERVER_API", "") or 5)
ROUTES = (("GET", "/api/v1/status"), ("GET", "/api/v1/capabilities"), ("GET", "/api/v1/project"),
          ("POST", "/api/v1/elements"), ("GET", "/api/v1/elements/{id}"), ("POST", "/api/v1/elements/query"),
          ("POST", "/api/v1/elements/{id}/delete"))
STATUS_ROUTE, CAPS_ROUTE = ROUTES[0], ROUTES[1]

# name -> (properties, required, body-less, route, kind)          CL-MCP-002 5.3.1
STR, BOOL, INT, ARR = {"type": "string"}, {"type": "boolean"}, {"type": "integer"}, {"type": "array", "items": {"type": "string"}}
TOOLS: Dict[str, Tuple[Dict[str, Any], Tuple[str, ...], Tuple[str, str], str]] = {
    "cameo_status": ({}, (), STATUS_ROUTE, "read"),
    "cameo_get_capabilities": ({}, (), CAPS_ROUTE, "read"),
    "cameo_get_project": ({}, (), ROUTES[2], "read"),
    "cameo_create_element": ({"type": STR, "name": STR, "parent_id": STR, "metaclasses": ARR},
                             ("type", "name", "parent_id"), ROUTES[3], "write"),
    "cameo_get_element": ({"id": STR}, ("id",), ROUTES[4], "read"),
    "cameo_query_elements": ({"parent_id": STR, "type": STR, "name": STR, "stereotype": STR, "limit": INT,
                              "cursor": {"type": ["string", "null"]}}, ("parent_id",), ROUTES[5], "read"),
    "cameo_delete_element": ({"id": STR, "allow_write": BOOL}, ("id",), ROUTES[6], "write"),
}
PHASE2_TOOLS: Dict[str, Any] = {                                              # CL-MCP-002 5.4.6
    "cameo_create_relationship": ({"type": STR, "source_id": STR, "target_id": STR, "part_name": STR},
                                  ("type", "source_id", "target_id"), ("POST", "/api/v1/relationships"), "write"),
    "cameo_get_relationships": ({"element_id": STR, "direction": STR, "type": STR, "limit": INT,
                                 "cursor": {"type": ["string", "null"]}}, ("element_id",),
                                ("POST", "/api/v1/relationships/query"), "read"),
    "cameo_create_diagram": ({"type": STR, "name": STR, "parent_id": STR}, ("type", "name", "parent_id"),
                             ("POST", "/api/v1/diagrams"), "write"),
    "cameo_list_diagrams": ({"type": STR, "limit": INT, "cursor": {"type": ["string", "null"]}}, (),
                            ("POST", "/api/v1/diagrams/query"), "read"),
    "cameo_get_diagram": ({"diagram_id": STR}, ("diagram_id",), ("GET", "/api/v1/diagrams/{id}"), "read"),
    "cameo_add_to_diagram": ({"diagram_id": STR, "element_id": STR, "x": INT, "y": INT, "width": INT, "height": INT},
                             ("diagram_id", "element_id", "x", "y"), ("POST", "/api/v1/diagrams/{id}/shapes"), "write"),
    "cameo_add_diagram_path": ({"diagram_id": STR, "relationship_id": STR}, ("diagram_id", "relationship_id"),
                               ("POST", "/api/v1/diagrams/{id}/paths"), "write"),
}
OBJ = {"type": "object"}
CODE = {"type": ["object", "null"], "properties": {"language": STR, "body": STR}}
TEXT = {"type": ["string", "null"]}
E = "/api/v1/elements/{id}/"
PHASE3_TOOLS: Dict[str, Any] = {                                              # CL-MCP-002 5.5.8
    "cameo_get_specification": ({"id": STR}, ("id",), ("GET", E + "specification"), "read"),
    "cameo_set_specification": ({"id": STR, "name": STR, "documentation": TEXT, "properties": OBJ}, ("id",),
                                ("POST", E + "specification"), "write"),
    "cameo_apply_stereotype": ({"id": STR, "stereotype": STR, "profile": STR, "values": OBJ}, ("id", "stereotype"),
                               ("POST", E + "stereotypes"), "write"),
    "cameo_apply_profile": ({"id": STR, "profile_id": STR}, ("id", "profile_id"), ("POST", E + "profiles"), "write"),
    "cameo_get_transition": ({"id": STR}, ("id",), ("GET", "/api/v1/transitions/{id}"), "read"),
    "cameo_set_transition": ({"id": STR, "triggers": {"type": "array", "items": OBJ}, "guard": TEXT, "effect": CODE}, ("id",),
                             ("POST", "/api/v1/transitions/{id}"), "write"),
    "cameo_get_state_behaviors": ({"id": STR}, ("id",), ("GET", "/api/v1/states/{id}/behaviors"), "read"),
    "cameo_set_state_behaviors": ({"id": STR, "entry": CODE, "do": CODE, "exit": CODE}, ("id",),
                                  ("POST", "/api/v1/states/{id}/behaviors"), "write"),
    "cameo_get_containment_tree": ({"root_id": STR, "depth": INT, "limit": INT}, ("root_id",),
                                   ("POST", "/api/v1/elements/tree"), "read"),
    "cameo_save_project": ({"allow_write": BOOL}, (), ("POST", "/api/v1/project/save"), "write"),
}
OBJS = {"type": "array", "items": OBJ}
DGM = "/api/v1/diagrams/{id}/"
IMAGE_TOOL = "cameo_get_diagram_image"
PHASE4_TOOLS: Dict[str, Any] = {                                              # CL-MCP-002 5.6.8
    "cameo_get_ui_state": ({}, (), ("GET", "/api/v1/ui"), "read"),
    IMAGE_TOOL: ({"diagram_id": STR, "scale": INT}, ("diagram_id",), ("POST", DGM + "image"), "write"),   # the write limit
    "cameo_move_shapes": ({"diagram_id": STR, "shapes": OBJS}, ("diagram_id", "shapes"), ("POST", DGM + "shapes/move"), "write"),
    "cameo_route_paths": ({"diagram_id": STR, "paths": OBJS}, ("diagram_id", "paths"), ("POST", DGM + "paths/route"), "write"),
    "cameo_remove_from_diagram": ({"diagram_id": STR, "ids": ARR}, ("diagram_id", "ids"), ("POST", DGM + "remove"), "write"),
    "cameo_layout_diagram": ({"diagram_id": STR}, ("diagram_id",), ("POST", DGM + "layout"), "write"),
    "cameo_get_display_settings": ({"diagram_id": STR, "presentation_id": STR}, ("diagram_id",),
                                   ("POST", DGM + "display/query"), "read"),
    "cameo_set_display_settings": ({"diagram_id": STR, "presentation_id": STR, "values": OBJ}, ("diagram_id", "values"),
                                   ("POST", DGM + "display"), "write"),
}
CURSOR = {"type": ["string", "null"]}
PHASE5_TOOLS: Dict[str, Any] = {                                              # CL-MCP-002 5.7.6
    "cameo_list_validation_suites": ({"limit": INT, "cursor": CURSOR}, (), ("POST", "/api/v1/validation/suites/query"), "read"),
    "cameo_run_validation": ({"suite_id": STR, "scope_id": STR, "minimum_severity": STR, "limit": INT}, ("suite_id",),
                             ("POST", "/api/v1/validation/run"), "write"),      # the write limit
}
_TREE, _SPEC, _RELATED = ("POST", checks.TREE), ("GET", checks.SPEC), ("POST", checks.RELATED)
# These run here, over many reads. The third entry is every later route they need.
CHECK_TOOLS: Dict[str, Any] = {
    "cameo_check_requirements": ({"root_id": STR}, ("root_id",), (_TREE, _SPEC), "check"),
    "cameo_check_traceability": ({"root_id": STR}, ("root_id",), (_TREE, _RELATED), "check"),
    "cameo_check_activity": ({"activity_id": STR}, ("activity_id",), (_TREE, _RELATED), "check"),
    "cameo_check_interfaces": ({"root_id": STR}, ("root_id",), (_TREE, _SPEC), "check"),
    "cameo_check_diagram": ({"diagram_id": STR, "expected_element_ids": ARR}, ("diagram_id",),
                            (("GET", checks.DIAGRAM), _RELATED), "check"),
    "cameo_get_trace_graph": ({"element_id": STR, "direction": STR, "types": ARR, "depth": INT, "limit": INT}, ("element_id",),
                              (("GET", checks.ELEMENT), _RELATED), "check"),
} if CLIENT_API_VERSION >= 5 else {}
NEEDED_TYPES = {"cameo_check_traceability": ("Satisfy", "Verify"), "cameo_check_activity": ("ControlFlow", "ObjectFlow")}
LATER_TOOLS = {**(PHASE2_TOOLS if CLIENT_API_VERSION >= 2 else {}), **(PHASE3_TOOLS if CLIENT_API_VERSION >= 3 else {}),
               **(PHASE4_TOOLS if CLIENT_API_VERSION >= 4 else {}),
               **(PHASE5_TOOLS if CLIENT_API_VERSION >= 5 else {})}
TOOLS.update(LATER_TOOLS)
ROUTES_OF = {**{n: (t[2],) for n, t in TOOLS.items()}, **{n: t[2] for n, t in CHECK_TOOLS.items()}}
# CL-MCP-002 B2: POST tools with no ID in their path send their arguments unchanged.
PASS_THROUGH = tuple(n for n, (_, _, (m, path), _) in TOOLS.items() if m == "POST" and "{id}" not in path)
NEEDED = ROUTES + tuple(t[2] for t in LATER_TOOLS.values())

FAULTS = (
    "no_compat_check", "check_every_call", "status_refused_when_incompatible", "keep_result_after_unreachable",
    "encode_keep_slash", "validate_create", "jsonrpc_errors_for_tool_failures", "single_timeout",
    "retry_writes", "log_to_stdout", "html_404_protocol_error", "missing_routes_unsorted",
    "ignore_port_env", "contact_plugin_on_initialize", "default_on_bad_config", "pass_route_not_found",
    # version 2
    "phase2_needed_by_all", "phase2_unchecked", "path_id_in_body", "no_unavailable_tools", "phase2_read_timeout",
    # version 4
    "image_bytes_in_text", "unchecked_image",
    # version 5
    "unchecked_types",
) + checks.FAULTS


class ToolError(Exception):
    def __init__(self, code: str, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.error = {"code": code, "message": message, "details": details or {}}


def _invalid(field: str, reason: str) -> ToolError:
    return ToolError("INVALID_REQUEST", f"invalid argument {field}: {reason}", {"field": field, "reason": reason})


# ---------------------------------------------------------------- configuration (CL-MCP-001 T2, B5)

def _config(env: Dict[str, str], faults: frozenset) -> Tuple[int, float, float]:
    def number(name: str, default: float) -> float:
        raw = env.get(name)
        if raw is None:
            return default
        try:
            value = float(raw)
        except ValueError:
            raise ValueError(f"{name}={raw!r} is not a number")
        if not value > 0 or value != value or value == float("inf"):
            raise ValueError(f"{name}={raw!r} must be a positive number")
        return value

    raw_port = env.get("CAMEO_BRIDGE_PORT")
    port = 18740
    if raw_port is not None and "ignore_port_env" not in faults:
        if not raw_port.isdigit() or not 1 <= int(raw_port) <= 65535:
            raise ValueError(f"CAMEO_BRIDGE_PORT={raw_port!r} must be an integer from 1 to 65535")
        port = int(raw_port)
    return port, number("CAMEO_BRIDGE_READ_TIMEOUT_S", 10.0), number("CAMEO_BRIDGE_WRITE_TIMEOUT_S", 30.0)


class Bridge:
    def __init__(self, port: int, read_s: float, write_s: float, faults: frozenset) -> None:
        self.port, self.read_s, self.write_s, self.faults = port, read_s, write_s, faults
        self.compat: Optional[Dict[str, Any]] = None   # held check result (CL-MCP-003 B1)

    # ---- one plugin request (CL-MCP-002 B1, B5; CL-MCP-003 B6, B7) ----
    def request(self, method: str, template: str, path: str, body: Any, timeout_s: float) -> Dict[str, Any]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout_s)   # A-003, A-004
        try:
            data = None if body is None else json.dumps(body).encode("utf-8")
            headers = {"Content-Type": "application/json"} if data is not None else {}
            conn.request(method, path, body=data, headers=headers)
            reply = conn.getresponse()
            status, raw = reply.status, reply.read()
        except (socket.timeout, TimeoutError):
            raise ToolError("TIMEOUT", f"no reply within {timeout_s} s", {"timeout_s": timeout_s})
        except (ConnectionError, http.client.HTTPException, OSError):
            if "keep_result_after_unreachable" not in self.faults:
                self.compat = None
            raise ToolError("PLUGIN_UNREACHABLE", f"no plugin answered on 127.0.0.1:{self.port}", {"port": self.port})
        finally:
            conn.close()
        try:
            envelope = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            envelope = None
        ok = isinstance(envelope, dict) and isinstance(envelope.get("ok"), bool) and (
            isinstance(envelope.get("data"), dict) if envelope["ok"] else
            isinstance(envelope.get("error"), dict) and isinstance(envelope["error"].get("code"), str))
        if not ok:
            if status == 404 and "html_404_protocol_error" not in self.faults:
                raise ToolError("PLUGIN_OUT_OF_SYNC", f"{method} {template} is not served",
                                {"method": method, "path": template})
            raise ToolError("PLUGIN_PROTOCOL_ERROR", f"reply is not a contract envelope (HTTP {status})",
                            {"http_status": status})
        if envelope["ok"]:
            return envelope["data"]
        err = envelope["error"]
        if err["code"] in ("ROUTE_NOT_FOUND", "METHOD_NOT_ALLOWED") and "pass_route_not_found" not in self.faults:
            raise ToolError("PLUGIN_OUT_OF_SYNC", f"{method} {template} is not served", {"method": method, "path": template})
        raise ToolError(err["code"], str(err.get("message", "")),
                        err.get("details") if isinstance(err.get("details"), dict) else {})

    # ---- compatibility (CL-MCP-003 B1, B2, B3) ----
    def check(self) -> Dict[str, Any]:
        caps = self.request("GET", CAPS_ROUTE[1], CAPS_ROUTE[1], None, self.read_s)
        api = caps.get("api_version")
        api = api if type(api) is int else None
        minimum = caps.get("min_client_api_version")
        routes = caps.get("routes")
        offered = set()
        if isinstance(routes, list):
            offered = {(r.get("method"), r.get("path")) for r in routes if isinstance(r, dict)}
        missing = [r for r in NEEDED if r not in offered]
        if "missing_routes_unsorted" not in self.faults:
            missing.sort(key=lambda r: (r[1], r[0]))
        compatible = (api is not None and type(minimum) is int and minimum <= CLIENT_API_VERSION
                      and not any(r in ROUTES or "phase2_needed_by_all" in self.faults for r in missing))
        types = caps.get("relationship_types")
        self.compat = {"compatible": compatible, "plugin_api_version": api, "types": types if isinstance(types, list) else [],
                       "missing_routes": [{"method": m, "path": p} for m, p in missing]}
        return self.compat

    def missing_types(self, name: str, compat: Dict[str, Any]) -> List[str]:
        return [] if "unchecked_types" in self.faults else [t for t in NEEDED_TYPES.get(name, ()) if t not in compat["types"]]

    def guard(self, name: str) -> None:
        if "no_compat_check" in self.faults:
            return
        if self.compat is None or "check_every_call" in self.faults:
            self.check()
        types = self.missing_types(name, self.compat)
        # CL-MCP-003 B2 and B9: the Phase 1 routes, plus this tool's own.
        relevant = [r for r in self.compat["missing_routes"]
                    if (r["method"], r["path"]) in ROUTES or (r["method"], r["path"]) in ROUTES_OF[name]]
        blocked = not self.compat["compatible"] or ((relevant or types) and "phase2_unchecked" not in self.faults)
        if blocked:
            raise ToolError("PLUGIN_INCOMPATIBLE", "the plugin does not match this server; redeploy it",
                            {"plugin_api_version": self.compat["plugin_api_version"], "missing_routes": relevant,
                             **({"missing_relationship_types": types} if types else {})})

    # ---- tools (CL-MCP-002) ----
    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if name in CHECK_TOOLS:
            return self.run_check(name, args)
        props, required, (method, template), kind = TOOLS[name]
        timeout_s = self.write_s if kind == "write" and "single_timeout" not in self.faults else self.read_s
        if "phase2_read_timeout" in self.faults and name in LATER_TOOLS:
            timeout_s = self.read_s
        if name in PASS_THROUGH:                                         # B2: no server validation
            if "validate_create" in self.faults and name == "cameo_create_element":
                for f in required:
                    if f not in args:
                        raise _invalid(f, "required")
            self.guard(name)
            return self._send(method, template, template, args, timeout_s, kind)
        unknown = sorted(k for k in args if k not in props)              # B4 (1)
        if unknown:
            raise _invalid(unknown[0], "unknown")
        path, body = template, None
        if "{id}" in template:                                           # B4 (2), B3
            key = "id" if "id" in props else "diagram_id"
            if key not in args:
                raise _invalid(key, "missing")
            if not isinstance(args[key], str):
                raise _invalid(key, "wrong_type")
            if not args[key].strip():
                raise _invalid(key, "blank")
            path = template.replace("{id}", quote(args[key], safe="/" if "encode_keep_slash" in self.faults else ""))
            if method == "POST":
                body = {k: v for k, v in args.items() if k != key or "path_id_in_body" in self.faults}
        if name == "cameo_status":
            return self.status()
        self.guard(name)
        data = self._send(method, template, path, body, timeout_s, kind)
        if name == IMAGE_TOOL and "unchecked_image" not in self.faults:  # B10
            if data.get("format") != "png" or not isinstance(data.get("data"), str):
                raise ToolError("PLUGIN_PROTOCOL_ERROR", "the reply holds no PNG", {"http_status": 200})
        return data

    def run_check(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:   # 5.7.6 B11
        try:
            checks.validate(name, args, CHECK_TOOLS[name][0])
        except checks.BadArgument as exc:
            raise _invalid(exc.field, exc.reason)
        self.guard(name)

        def read(method: str, template: str, path_id: Optional[str], body: Any) -> Dict[str, Any]:
            path = template if path_id is None else template.replace("{id}", quote(path_id, safe=""))
            return self.request(method, template, path, body, self.read_s)
        try:
            return checks.CHECKS[name](read, args, self.faults)
        except checks.NotApplicable as exc:
            raise ToolError("NOT_APPLICABLE", f"a {exc.type} is not an {exc.name}", {"type": exc.type, "name": exc.name})

    def _send(self, method, template, path, body, timeout_s, kind):
        try:
            return self.request(method, template, path, body, timeout_s)
        except ToolError:
            if "retry_writes" in self.faults and kind == "write":
                return self.request(method, template, path, body, timeout_s)
            raise

    def status(self) -> Dict[str, Any]:                                  # CL-MCP-003 B5
        data = self.request("GET", STATUS_ROUTE[1], STATUS_ROUTE[1], None, self.read_s)
        try:
            compat = self.check()
        except ToolError:
            self.compat = None
            compat = {"compatible": False, "plugin_api_version": None, "types": [],
                      "missing_routes": [{"method": m, "path": p} for m, p in sorted(NEEDED, key=lambda r: (r[1], r[0]))]}
        if "status_refused_when_incompatible" in self.faults and not compat["compatible"]:
            raise ToolError("PLUGIN_INCOMPATIBLE", "incompatible", {})
        report = {"clientCompatible": compat["compatible"], "client_api_version": CLIENT_API_VERSION,
                  "plugin_api_version": compat["plugin_api_version"], "missing_routes": compat["missing_routes"]}
        if CLIENT_API_VERSION >= 2:                                      # B10
            missing = {(r["method"], r["path"]) for r in compat["missing_routes"]}
            report["unavailable_tools"] = [] if "no_unavailable_tools" in self.faults else sorted(
                n for n, routes in ROUTES_OF.items() if n != "cameo_status" and (
                    not compat["compatible"] or missing & set(routes) or self.missing_types(n, compat)))
        return {**data, "compatibility": report}


def _result(payload: Dict[str, Any], is_error: bool) -> Dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
            "structuredContent": payload, "isError": is_error}


def _image_result(payload: Dict[str, Any], faults: frozenset) -> Dict[str, Any]:
    """CL-MCP-002 B10: the bytes travel once, as an MCP image item."""
    if "image_bytes_in_text" in faults:
        return _result(payload, False)
    result = _result({k: v for k, v in payload.items() if k != "data"}, False)
    result["content"].append({"type": "image", "data": payload.get("data"), "mimeType": "image/png"})
    return result


def _tool_list() -> List[Dict[str, Any]]:
    return [{"name": name, "description": f"{route[0]} {route[1]}",
             "inputSchema": {"type": "object", "properties": props, "required": list(required),
                             "additionalProperties": False}}
            for name, (props, required, (route, *_), _) in
            [(n, (t[0], t[1], (t[2],), t[3])) for n, t in TOOLS.items()] + list(CHECK_TOOLS.items())]


def main() -> int:
    faults = frozenset(f for f in os.environ.get("CAMEO_REFSERVER_FAULTS", "").split(",") if f)
    unknown = faults - set(FAULTS)
    if unknown:
        print(f"unknown faults {sorted(unknown)}", file=sys.stderr)
        return 2
    try:
        port, read_s, write_s = _config(dict(os.environ), faults)
    except ValueError as exc:                                            # CL-MCP-001 B5
        if "default_on_bad_config" not in faults:
            print(f"cameo-mcp-server: bad configuration: {exc}", file=sys.stderr)
            return 2
        port, read_s, write_s = 18740, 10.0, 30.0
    bridge = Bridge(port, read_s, write_s, faults)
    # MCP stdio is UTF-8 with bare \n line ends. Python's defaults on Windows are the ANSI code
    # page and \r\n, so set both explicitly.
    for stream in (sys.stdin, sys.stdout):
        stream.reconfigure(encoding="utf-8", newline="\n" if stream is sys.stdout else None)
    out = sys.stdout

    def send(message: Dict[str, Any]) -> None:
        out.write(json.dumps(message, ensure_ascii=False) + "\n")
        out.flush()

    if "log_to_stdout" in faults:
        out.write("cameo-mcp-server starting\n")
        out.flush()
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
            continue
        if not isinstance(msg, dict) or "method" not in msg:
            continue                                                     # replies to us, or junk
        rid, method, params = msg.get("id"), msg["method"], msg.get("params") or {}
        is_request = "id" in msg
        if not is_request:
            continue                                                     # CL-MCP-001 B3: notifications
        reply: Dict[str, Any] = {"jsonrpc": "2.0", "id": rid}
        if method == "initialize":                                       # CL-MCP-001 B1, B2
            if "contact_plugin_on_initialize" in faults:
                try:
                    bridge.check()
                except ToolError:
                    pass
            reply["result"] = {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {}},
                               "serverInfo": {"name": "cameo-mcp-bridge-reference", "version": "0.5"}}
        elif method == "ping":
            reply["result"] = {}
        elif method == "tools/list":                                     # CL-MCP-002 B7
            reply["result"] = {"tools": _tool_list()}
        elif method == "tools/call":
            name, args = params.get("name"), params.get("arguments", {})
            if name not in ROUTES_OF or not isinstance(args, dict):          # CL-MCP-002 B6
                reply["error"] = {"code": -32602, "message": f"unknown tool or bad arguments: {name!r}"}
            else:
                try:
                    data = bridge.call(name, args)
                    reply["result"] = _image_result(data, faults) if name == IMAGE_TOOL else _result(data, False)
                except ToolError as exc:
                    if "jsonrpc_errors_for_tool_failures" in faults:
                        reply["error"] = {"code": -32000, "message": exc.error["message"], "data": exc.error}
                    else:
                        reply["result"] = _result(exc.error, True)
        else:
            reply["error"] = {"code": -32601, "message": f"method not found: {method}"}
        send(reply)
    return 0
