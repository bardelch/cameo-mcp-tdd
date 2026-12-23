"""Shared plumbing for the layer-C suite: tests of the Python MCP server (contract Section 5.3).

Server:  CAMEO_SERVER_CMD   the command that starts the implementer's server, e.g.
                            "python -m cameo_mcp_server". Each test starts its own server
                            process with CAMEO_BRIDGE_* set, and its own plugin on a free port.
"""
import json
import os
import socket
import unittest
from typing import Any, Dict, Optional

from fake_plugin.server import FakePlugin

from .mcp_client import McpClient
from .stub_plugin import StubPlugin


def server_command() -> str:
    return os.environ.get("CAMEO_SERVER_CMD", "")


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

    # ---- plugins ----
    def stub(self, port: int = 0) -> StubPlugin:
        stub = StubPlugin(port).start()
        self.addCleanup(stub.stop)
        return stub

    def fake(self, scenario: str = "sysml-project") -> FakePlugin:
        fake = FakePlugin(scenario).start()
        self.addCleanup(fake.stop)
        return fake

    # ---- server ----
    def launch(self, port: int, **env: str) -> McpClient:
        client = McpClient(server_command(), {"CAMEO_BRIDGE_PORT": str(port), **env})
        self.addCleanup(client.close)
        return client

    def server(self, port: int, **env: str) -> McpClient:
        client = self.launch(port, **env)
        reply = client.initialize()
        self.assertIn("result", reply, reply)
        return client

    # ---- tool results (CL-MCP-002 "Tool results") ----
    def tool_result(self, reply: Dict[str, Any]) -> Dict[str, Any]:
        self.assertNotIn("error", reply, f"tool call became a JSON-RPC error: {reply}")
        result = reply["result"]
        self.assertIsInstance(result.get("isError"), bool, result)
        self.assertIsInstance(result.get("structuredContent"), dict, result)
        content = result.get("content")
        self.assertIsInstance(content, list, result)
        self.assertEqual(len(content), 1, result)
        self.assertEqual(content[0].get("type"), "text", result)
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
