"""CL-MCP-001 Transport, lifecycle and configuration."""
import json
import os
import subprocess
import time
from unittest import mock

from contract_constants import CHECK_TIMEOUT_ENV, INSTRUCTIONS_SENTENCE, MCP_PROTOCOL_VERSION, TEST_TOKEN, TOKEN_ENV

from .base import ServerCase, free_port, server_api, server_command
from .mcp_client import McpClient
from .stub_plugin import error


class TransportTests(ServerCase):
    def test_t_mcp_001_01_initialize_reply(self):
        stub = self.stub()
        result = self.launch(stub.port).initialize()["result"]
        self.assertEqual(result["protocolVersion"], MCP_PROTOCOL_VERSION)
        self.assertIsInstance(result["capabilities"].get("tools"), dict)
        self.assertIsInstance(result["serverInfo"]["name"], str)
        self.assertIsInstance(result["serverInfo"]["version"], str)

    def test_t_mcp_001_15_the_client_is_told_what_text_from_a_model_is(self):
        """B9"""
        result = self.launch(free_port()).initialize()["result"]
        self.assertIn(INSTRUCTIONS_SENTENCE, result.get("instructions", ""))

    def test_t_mcp_001_02_unknown_requested_version_gets_the_contract_version(self):
        stub = self.stub()
        result = self.launch(stub.port).initialize(version="1999-01-01")["result"]
        self.assertEqual(result["protocolVersion"], MCP_PROTOCOL_VERSION)

    def test_t_mcp_001_03_handshake_and_listing_need_no_plugin(self):
        stub = self.stub()
        client = self.server(stub.port)
        self.assertEqual(client.request("ping")["result"], {})
        self.assertIn("result", client.request("tools/list"))
        self.assertEqual(stub.seen, [], "initialize, ping and tools/list must not contact the plugin")
        nobody = self.server(free_port())
        self.assertIn("result", nobody.request("tools/list"))

    def test_t_mcp_001_04_jsonrpc_hygiene(self):
        client = self.server(free_port())
        self.assertEqual(client.request("ping")["result"], {})
        self.assert_jsonrpc_error(client.request("no/such/method"), -32601)
        client.notify("notifications/cancelled", {"requestId": 999, "reason": "test"})
        client.notify("no/such/notification")
        self.assertEqual(client.drain(1.0), [], "a notification must never get a reply")
        for rid in ("str-id", 7, 0):
            client.send({"jsonrpc": "2.0", "id": rid, "method": "ping"})
            (reply,) = client.drain(2.0)
            self.assertEqual(reply.get("id"), rid)
            self.assertEqual(reply.get("result"), {})

    def test_t_mcp_001_05_stdout_carries_only_jsonrpc(self):
        stub = self.stub()
        client = self.server(stub.port)
        client.request("tools/list")
        client.call_tool("cameo_status")
        client.call_tool("cameo_get_element", {"id": "x"})
        client.call_tool("cameo_get_element", {})
        client.call_tool("no_such_tool")
        client.request("no/such/method")
        client.close()
        self.assertTrue(client.lines)
        for line in client.lines:
            with self.subTest(line=line[:80]):
                self.assertTrue(line.endswith(b"\n"))
                message = json.loads(line.decode("utf-8"))
                self.assertIsInstance(message, dict)
                self.assertEqual(message.get("jsonrpc"), "2.0")

    def test_t_mcp_001_06_exits_cleanly_when_stdin_closes(self):
        client = self.server(free_port())
        started = time.monotonic()
        code = client.close(timeout=5.0)
        self.assertEqual(code, 0, f"exit status {code}")
        self.assertLess(time.monotonic() - started, 5.0)

    def test_t_mcp_001_07_bad_configuration_exits_non_zero(self):
        cases = [
            {"CAMEO_BRIDGE_PORT": "abc"}, {"CAMEO_BRIDGE_PORT": "0"}, {"CAMEO_BRIDGE_PORT": "70000"},
            {"CAMEO_BRIDGE_PORT": ""}, {"CAMEO_BRIDGE_READ_TIMEOUT_S": "0"},
            {"CAMEO_BRIDGE_READ_TIMEOUT_S": "fast"}, {"CAMEO_BRIDGE_WRITE_TIMEOUT_S": "-1"},
        ]
        cases += [{TOKEN_ENV: bad} for bad in ("", "x" * 15, "x" * 201, "wrong-form-token/", "wrong-form-token\r\nX-Other: 1")]
        if server_api() >= 5:
            cases += [{CHECK_TIMEOUT_ENV: "0"}, {CHECK_TIMEOUT_ENV: ""}]
        for env in cases:
            with self.subTest(env=env):
                client = McpClient(server_command(), {"CAMEO_BRIDGE_PORT": "18740", **env})
                self.addCleanup(client.close)
                try:
                    code = client.proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.fail(f"server kept running with {env}")
                client.close()
                self.assertNotEqual(code, 0)
                self.assertEqual(client.lines, [], "nothing may be written to stdout")
                self.assertFalse(b"wrong-form-token" in client.stderr, "the token is in the log")

    def test_t_mcp_001_13_the_token_goes_to_the_plugin_and_nowhere_else(self):
        """B7: with every request, and never in a reply or in the log."""
        stub = self.stub()
        client = self.server(stub.port)
        for tool, args in (("cameo_status", {}), ("cameo_get_project", {}), ("cameo_query_elements", {"parent_id": "p"})):
            self.assert_tool_ok(client.call_tool(tool, args))
        self.assertTrue(stub.seen)
        self.assertEqual({seen.token for seen in stub.seen}, {TEST_TOKEN})
        stub.overrides["/api/v1/project"] = error("UNAUTHORIZED", 401)
        self.assert_tool_error(client.call_tool("cameo_get_project"), "UNAUTHORIZED", {})
        client.close()
        self.assertFalse(any(TEST_TOKEN.encode() in line for line in [*client.lines, bytes(client.stderr)]), "the token is in the output")

    def test_t_mcp_001_14_without_a_token_the_plugin_decides(self):
        """B7: the tools are listed all the same, and a call says what is wrong."""
        stub = self.stub()
        stub.overrides["/api/v1/capabilities"] = stub.overrides["/api/v1/status"] = error("UNAUTHORIZED", 401)
        with mock.patch.dict(os.environ):
            os.environ.pop(TOKEN_ENV, None)
            client = McpClient(server_command(), {"CAMEO_BRIDGE_PORT": str(stub.port)})
        self.addCleanup(client.close)
        self.assertIn("result", client.initialize())
        self.assertTrue(client.request("tools/list")["result"]["tools"])
        for tool in ("cameo_status", "cameo_get_project"):
            self.assert_tool_error(client.call_tool(tool), "UNAUTHORIZED", {})
        self.assertEqual({seen.token for seen in stub.seen}, {None})

    def test_t_mcp_001_08_uses_loopback_on_the_configured_port(self):
        stub = self.stub()
        client = self.server(stub.port)
        self.assert_tool_ok(client.call_tool("cameo_get_project"))
        self.assertTrue(stub.seen, "the plugin on CAMEO_BRIDGE_PORT received nothing")

    def test_t_mcp_001_09_interpreter_startup_noise_never_reaches_stdout(self):
        # The target workstation's Python prints a notice to stdout from a site-wide
        # sitecustomize.py at every start (A-005). Put an equally noisy one first on PYTHONPATH:
        # the documented command (run with -S) must keep stdout clean all the same.
        import tempfile
        noisy = tempfile.mkdtemp(prefix="noisy-site-")
        self.addCleanup(__import__("shutil").rmtree, noisy, True)
        with open(os.path.join(noisy, "sitecustomize.py"), "w", encoding="utf-8") as f:
            f.write('print("[SECURITY] Pip installation is disabled in this Python environment.")\n')
        path = os.pathsep.join(p for p in (noisy, os.environ.get("PYTHONPATH", "")) if p)
        stub = self.stub()
        client = self.launch(stub.port, PYTHONPATH=path)
        self.assertIn("result", client.initialize())
        client.request("tools/list")
        client.close()
        self.assertTrue(client.lines)
        for line in client.lines:
            with self.subTest(line=line[:80]):
                message = json.loads(line.decode("utf-8"))
                self.assertEqual(message.get("jsonrpc"), "2.0")

    def test_t_mcp_001_10_exits_while_a_request_is_running(self):
        """B4 holds although the plugin takes longer than 5 s to answer."""
        stub = self.stub()
        client = self.server(stub.port)
        self.assert_tool_ok(client.call_tool("cameo_get_project"))
        stub.delays["/api/v1/elements"] = 12.0
        client.send({"jsonrpc": "2.0", "id": 99, "method": "tools/call", "params": {
            "name": "cameo_create_element", "arguments": {"type": "Class", "name": "c", "parent_id": "p"}}})
        deadline = time.monotonic() + 5
        while not stub.requests_to("/api/v1/elements") and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(client.close(timeout=6.0), 0)

    def test_t_mcp_001_11_malformed_messages(self):
        client = self.server(free_port())
        cases = [(b"{nope", -32700), (b"\xff\xfe", -32700), (b"[]", -32600), (b"3", -32600),
                 (b'[{"jsonrpc": "2.0", "id": 1, "method": "ping"}]', -32600), (b'{"jsonrpc": "2.0", "id": null, "method": "ping"}', -32600),
                 (b'{"jsonrpc": "2.0", "id": true, "method": "ping"}', -32600), (b'{"jsonrpc": "2.0", "id": {}, "method": "ping"}', -32600)]
        for line, code in cases:
            with self.subTest(line=line):
                client.proc.stdin.write(line + b"\n")
                client.proc.stdin.flush()
                (reply,) = client.drain(1.5)
                self.assert_jsonrpc_error(reply, code)
                self.assertIsNone(reply["id"])
        client.send({"jsonrpc": "2.0", "id": 5})
        (reply,) = client.drain(1.5)
        self.assert_jsonrpc_error(reply, -32600)
        self.assertEqual(reply["id"], 5)
        client.proc.stdin.write(b"\n")
        client.send({"jsonrpc": "2.0", "id": 6, "result": {}})          # a reply to a request we never made
        self.assertEqual(client.drain(1.0), [])
        self.assertEqual(client.request("ping")["result"], {}, "the server must survive all of this")

    def test_t_mcp_001_12_a_tool_call_without_an_id_does_nothing(self):
        stub = self.stub()
        client = self.server(stub.port)
        client.notify("tools/call", {"name": "cameo_get_project", "arguments": {}})
        self.assertEqual(client.drain(1.0), [])
        self.assertEqual(stub.seen, [])
