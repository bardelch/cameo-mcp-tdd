"""Shared plumbing for the layer-C suite: tests of the Python MCP server (contract Section 5.3).

Server:  CAMEO_SERVER_CMD   the command that starts the implementer's server, e.g.
                            "python -m cameo_mcp_server". Each test starts its own server
                            process with CAMEO_BRIDGE_* set, and its own plugin on a free port.
API:     CAMEO_SERVER_API   the server's own API version: 1 (default, Phase 1) | 2 (adds Phase 2) | 3 (adds Phase 3) | 4 (adds Phase 4a) | 5 (adds Phase 5) | 6 (adds release 0.2) | 7 (adds release 0.3) | 8 (adds release 0.4) | 9 (adds release 0.5) | 10 (adds release 0.6) | 11 (adds the snapshots of 0.7) | 12 (adds the tables and matrices of 0.6).
"""
import json
import os
import socket
import unittest
from typing import Any, Dict, Optional

from contract_constants import RELATIONSHIP_TYPES_BY_API, ROUTES_BY_API, ROUTES_V1, TEST_TOKEN, TOKEN_ENV, TOOL_RELATIONSHIP_TYPES, TOOLS_BY_API
from fake_plugin.server import FakePlugin

from .mcp_client import McpClient
from .stub_plugin import RawPlugin, StubPlugin


def server_command() -> str:
    return os.environ.get("CAMEO_SERVER_CMD", "")


def server_api() -> int:
    return int(os.environ.get("CAMEO_SERVER_API", "") or 1)


def as_routes(pairs) -> list:
    """The missing_routes form: objects sorted by path, then method (CL-MCP-003 B2)."""
    return [{"method": m, "path": p} for m, p in sorted(pairs, key=lambda r: (r[1], r[0]))]


def missing_types(tool: str, plugin_api: Optional[int]) -> list:
    known = RELATIONSHIP_TYPES_BY_API.get(plugin_api, ())
    return [t for t in TOOL_RELATIONSHIP_TYPES.get(tool, ()) if t not in known]


def needs_api(version: int):
    def decorate(fn):
        fn.needs_server_api = version
        return fn
    return decorate


def fake_port(fake: FakePlugin) -> int:
    return int(fake.url.rsplit(":", 1)[1])


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ServerCase(unittest.TestCase):
    def setUp(self) -> None:
        if not server_command():
            self.skipTest("set CAMEO_SERVER_CMD (see README)")
        needed = getattr(getattr(self, self._testMethodName), "needs_server_api", 1)
        if server_api() < needed:
            self.skipTest(f"needs a version {needed} server: set CAMEO_SERVER_API={needed}")

    # ---- plugins ----
    def stub(self, port: int = 0, api: Optional[int] = None) -> StubPlugin:
        """A stub plugin of the server's own API version, unless `api` says otherwise."""
        stub = StubPlugin(port, api or server_api()).start()
        self.addCleanup(stub.stop)
        return stub

    def raw_plugin(self, script) -> RawPlugin:
        plugin = RawPlugin(server_api(), script)
        self.addCleanup(plugin.stop)
        return plugin

    def fake(self, scenario: str = "sysml-project") -> FakePlugin:
        fake = FakePlugin(scenario, api_version=server_api()).start()
        self.addCleanup(fake.stop)
        return fake

    # ---- server ----
    def launch(self, port: int, **env: str) -> McpClient:
        client = McpClient(server_command(), {"CAMEO_BRIDGE_PORT": str(port), TOKEN_ENV: TEST_TOKEN, **env})
        self.addCleanup(client.close)
        return client

    def server(self, port: int, **env: str) -> McpClient:
        client = self.launch(port, **env)
        reply = client.initialize()
        self.assertIn("result", reply, reply)
        return client

    def compatibility(self, ok: bool, plugin_api: Optional[int], missing=()) -> Dict[str, Any]:
        """The status tool's `compatibility` when the plugin lacks the `missing` (method, path) routes (B5, B10)."""
        expected = {"clientCompatible": ok, "client_api_version": server_api(), "plugin_api_version": plugin_api,
                    "missing_routes": as_routes(missing)}
        if server_api() >= 2:
            expected["unavailable_tools"] = sorted(
                n for n, t in TOOLS_BY_API[server_api()].items()
                if n != "cameo_status" and (not ok or set(t[2]) & set(missing) or missing_types(n, plugin_api)))
        return expected

    def refusal(self, tool: str, plugin_api: int, missing=()) -> Dict[str, Any]:
        """The details of a tool that this plugin cannot serve (CL-MCP-003 B9, 5.7.6)."""
        types = missing_types(tool, plugin_api)
        relevant = [r for r in missing if r in ROUTES_V1 or r in TOOLS_BY_API[server_api()][tool][2]]
        return {"plugin_api_version": plugin_api, "missing_routes": as_routes(relevant),
                **({"missing_relationship_types": types} if types else {})}

    ALL_ROUTES = property(lambda self: ROUTES_BY_API[server_api()])
    BASE_ROUTES = ROUTES_V1

    # ---- tool results (CL-MCP-002 "Tool results") ----
    def tool_result(self, reply: Dict[str, Any]) -> Dict[str, Any]:
        self.assertNotIn("error", reply, f"tool call became a JSON-RPC error: {reply}")
        result = reply["result"]
        self.assertIsInstance(result.get("isError"), bool, result)
        self.assertIsInstance(result.get("structuredContent"), dict, result)
        content = result.get("content")
        self.assertIsInstance(content, list, result)
        # One text item, plus one image item exactly when the tool returns a picture (CL-MCP-002 B10).
        picture = result["structuredContent"].get("format") == "png"
        self.assertEqual([c.get("type") for c in content], ["text", "image"] if picture else ["text"], result)
        self.assertEqual(json.loads(content[0]["text"]), result["structuredContent"],
                         "the text item must hold the JSON of structuredContent")
        return result

    def assert_tool_ok(self, reply: Dict[str, Any]) -> Dict[str, Any]:
        result = self.tool_result(reply)
        self.assertIs(result["isError"], False, result)
        return result["structuredContent"]

    def assert_tool_error(self, reply: Dict[str, Any], code: str,
                          details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        result = self.tool_result(reply)
        self.assertIs(result["isError"], True, result)
        error = result["structuredContent"]
        self.assertEqual(set(error), {"code", "message", "details"}, error)
        self.assertIsInstance(error["message"], str)
        self.assertIsInstance(error["details"], dict)
        self.assertEqual(error["code"], code, error)
        if details is not None:
            self.assertEqual(error["details"], details)
        return error

    def assert_jsonrpc_error(self, reply: Dict[str, Any], code: int) -> None:
        self.assertIn("error", reply, reply)
        self.assertEqual(reply["error"].get("code"), code, reply)
