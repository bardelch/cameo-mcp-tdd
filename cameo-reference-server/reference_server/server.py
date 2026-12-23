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

PROTOCOL_VERSION = "2025-06-18"   # CL-MCP-001 T2
CLIENT_API_VERSION = 1            # CL-MCP-003 T2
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
PASS_THROUGH = ("cameo_create_element", "cameo_query_elements")   # CL-MCP-002 B2

FAULTS = (
    "no_compat_check", "check_every_call", "status_refused_when_incompatible", "keep_result_after_unreachable",
    "encode_keep_slash", "validate_create", "jsonrpc_errors_for_tool_failures", "single_timeout",
    "retry_writes", "log_to_stdout", "html_404_protocol_error", "missing_routes_unsorted",
    "ignore_port_env", "contact_plugin_on_initialize", "default_on_bad_config", "pass_route_not_found",
)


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
        missing = [r for r in ROUTES if r not in offered]
        if "missing_routes_unsorted" not in self.faults:
            missing.sort(key=lambda r: (r[1], r[0]))
        compatible = (api is not None and type(minimum) is int and minimum <= CLIENT_API_VERSION and not missing)
        self.compat = {"compatible": compatible, "plugin_api_version": api,
                       "missing_routes": [{"method": m, "path": p} for m, p in missing]}
        return self.compat

    def guard(self) -> None:
        if "no_compat_check" in self.faults:
            return
        if self.compat is None or "check_every_call" in self.faults:
            self.check()
        if not self.compat["compatible"]:
            raise ToolError("PLUGIN_INCOMPATIBLE", "the plugin does not match this server; redeploy it",
                            {"plugin_api_version": self.compat["plugin_api_version"],
                             "missing_routes": self.compat["missing_routes"]})

    # ---- tools (CL-MCP-002) ----
    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        props, required, (method, template), kind = TOOLS[name]
        timeout_s = self.write_s if kind == "write" and "single_timeout" not in self.faults else self.read_s
        if name in PASS_THROUGH:                                         # B2: no server validation
            if "validate_create" in self.faults and name == "cameo_create_element":
                for f in required:
                    if f not in args:
                        raise _invalid(f, "required")
            self.guard()
            return self._send(method, template, template, args, timeout_s, kind)
        unknown = sorted(k for k in args if k not in props)              # B4 (1)
        if unknown:
            raise _invalid(unknown[0], "unknown")
        path, body = template, None
        if "id" in props:                                                # B4 (2), B3
            if "id" not in args:
                raise _invalid("id", "missing")
            if not isinstance(args["id"], str):
                raise _invalid("id", "wrong_type")
            if not args["id"].strip():
                raise _invalid("id", "blank")
            path = template.replace("{id}", quote(args["id"], safe="/" if "encode_keep_slash" in self.faults else ""))
            if method == "POST":
                body = {k: v for k, v in args.items() if k != "id"}
        if name == "cameo_status":
            return self.status()
        self.guard()
        return self._send(method, template, path, body, timeout_s, kind)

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
            compat = {"compatible": False, "plugin_api_version": None,
                      "missing_routes": [{"method": m, "path": p} for m, p in sorted(ROUTES, key=lambda r: (r[1], r[0]))]}
        if "status_refused_when_incompatible" in self.faults and not compat["compatible"]:
            raise ToolError("PLUGIN_INCOMPATIBLE", "incompatible", {})
        return {**data, "compatibility": {"clientCompatible": compat["compatible"],
                                          "client_api_version": CLIENT_API_VERSION,
                                          "plugin_api_version": compat["plugin_api_version"],
                                          "missing_routes": compat["missing_routes"]}}


def _result(payload: Dict[str, Any], is_error: bool) -> Dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
            "structuredContent": payload, "isError": is_error}


def _tool_list() -> List[Dict[str, Any]]:
    return [{"name": name, "description": f"{route[0]} {route[1]}",
             "inputSchema": {"type": "object", "properties": props, "required": list(required),
                             "additionalProperties": False}}
            for name, (props, required, route, _) in TOOLS.items()]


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
            if name not in TOOLS or not isinstance(args, dict):          # CL-MCP-002 B6
                reply["error"] = {"code": -32602, "message": f"unknown tool or bad arguments: {name!r}"}
            else:
                try:
                    reply["result"] = _result(bridge.call(name, args), False)
                except ToolError as exc:
                    if "jsonrpc_errors_for_tool_failures" in faults:
                        reply["error"] = {"code": -32000, "message": exc.error["message"], "data": exc.error}
                    else:
                        reply["result"] = _result(exc.error, True)
        else:
            reply["error"] = {"code": -32601, "message": f"method not found: {method}"}
        send(reply)
    return 0
