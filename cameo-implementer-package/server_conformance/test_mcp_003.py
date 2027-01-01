"""CL-MCP-003 Plugin guard: compatibility, reachability and timeouts.
Also T-HSK-001-04 and T-HSK-002-05, the layer-C tests named in CL-HSK-001 and CL-HSK-002."""
import socket
import time

from contract_constants import ROUTES_BY_API, ROUTES_V1, STATUS_COMPATIBILITY_FIELDS_BY_API, STATUS_FIELDS, TOOLS_BY_API

from .base import ServerCase, as_routes, free_port, needs_api, server_api
from .stub_plugin import error, raw, template_of
from .test_mcp_002 import CHECK_CALLS, HELD_TOOLS, LATER_CALLS

API = server_api()
TOOLS = TOOLS_BY_API[API]
ALL_MISSING = as_routes(ROUTES_V1)      # what a Phase 1 tool's refusal lists (B2)
DELETE_ROUTE = {"method": "POST", "path": "/api/v1/elements/{id}/delete"}
NON_STATUS = {name: args for name, args in {
    "cameo_get_capabilities": {}, "cameo_get_project": {},
    "cameo_create_element": {"type": "Class", "name": "c", "parent_id": "p"},
    "cameo_get_element": {"id": "e"}, "cameo_query_elements": {"parent_id": "p"},
    "cameo_delete_element": {"id": "e"}}.items()}
NON_STATUS.update(LATER_CALLS + CHECK_CALLS)
CAPS = "/api/v1/capabilities"


def drop(stub, method, path):
    stub.capabilities["routes"] = [r for r in stub.capabilities["routes"] if (r["method"], r["path"]) != (method, path)]


class GuardTests(ServerCase):
    def non_route_requests(self, stub):
        return [s for s in stub.seen if s.raw_path != CAPS]

    def test_t_mcp_003_01_one_check_then_none_until_status(self):
        stub = self.stub()
        client = self.server(stub.port)
        for _ in range(3):
            self.assert_tool_ok(client.call_tool("cameo_get_project"))
        self.assertEqual(len(stub.requests_to(CAPS)), 1, "capabilities must be read once before the first call")
        self.assertEqual(stub.seen[0].raw_path, CAPS, "the check must come before the first route request")
        self.assert_tool_ok(client.call_tool("cameo_status"))
        self.assertEqual(len(stub.requests_to(CAPS)), 2, "status always checks afresh")
        self.assert_tool_ok(client.call_tool("cameo_get_project"))
        self.assertEqual(len(stub.requests_to(CAPS)), 2)

    def test_t_hsk_002_05_missing_route_refuses_every_non_status_tool(self):
        stub = self.stub()
        drop(stub, "POST", "/api/v1/elements/{id}/delete")
        client = self.server(stub.port)
        for tool, args in NON_STATUS.items():
            with self.subTest(tool=tool):
                self.assert_tool_error(client.call_tool(tool, args), "PLUGIN_INCOMPATIBLE",
                                       {"plugin_api_version": API, "missing_routes": [DELETE_ROUTE]})
        self.assertEqual(self.non_route_requests(stub), [], "no route may be called once incompatible")
        drop(stub, "GET", "/api/v1/status")
        drop(stub, "POST", "/api/v1/elements")
        stub.capabilities["api_version"] = 3
        self.assert_tool_ok(client.call_tool("cameo_status"))      # recheck
        self.assert_tool_error(client.call_tool("cameo_get_project"), "PLUGIN_INCOMPATIBLE", {
            "plugin_api_version": 3,
            "missing_routes": [{"method": "POST", "path": "/api/v1/elements"}, DELETE_ROUTE,
                               {"method": "GET", "path": "/api/v1/status"}]})   # sorted by path, then method

    def test_t_mcp_003_02_version_and_malformed_capabilities(self):
        cases = [
            ({"min_client_api_version": API + 1, "api_version": API + 1}, {"plugin_api_version": API + 1, "missing_routes": []}),
            ({"api_version": "1"}, {"plugin_api_version": None, "missing_routes": []}),
            ({"min_client_api_version": None}, {"plugin_api_version": API, "missing_routes": []}),
            ({"routes": "all"}, {"plugin_api_version": API, "missing_routes": ALL_MISSING}),
            ({"routes": None}, {"plugin_api_version": API, "missing_routes": ALL_MISSING}),
        ]
        for change, details in cases:
            with self.subTest(change=change):
                stub = self.stub()
                stub.capabilities.update(change)
                client = self.server(stub.port)
                self.assert_tool_error(client.call_tool("cameo_get_project"), "PLUGIN_INCOMPATIBLE", details)
        stub = self.stub()
        del stub.capabilities["routes"]
        self.assert_tool_error(self.server(stub.port).call_tool("cameo_get_project"), "PLUGIN_INCOMPATIBLE",
                               {"plugin_api_version": API, "missing_routes": ALL_MISSING})
        stub = self.stub()
        stub.capabilities.update(api_version=API + 1, min_client_api_version=1,
                                 routes=stub.capabilities["routes"] + [{"method": "GET", "path": "/api/v2/new"}])
        self.assert_tool_ok(self.server(stub.port).call_tool("cameo_get_project"))   # newer but still compatible

    def test_t_hsk_001_04_status_reports_mismatch_and_status_recovers(self):
        stub = self.stub()
        drop(stub, "POST", "/api/v1/elements/{id}/delete")
        client = self.server(stub.port)
        status = self.assert_tool_ok(client.call_tool("cameo_status"))
        self.assertEqual(status["compatibility"], self.compatibility(False, API, [("POST", DELETE_ROUTE["path"])]))
        self.assert_tool_error(client.call_tool("cameo_get_project"), "PLUGIN_INCOMPATIBLE")
        stub.capabilities["routes"].append(DELETE_ROUTE)                     # "redeploy"
        self.assert_tool_error(client.call_tool("cameo_get_project"), "PLUGIN_INCOMPATIBLE")  # still held
        status = self.assert_tool_ok(client.call_tool("cameo_status"))
        self.assertIs(status["compatibility"]["clientCompatible"], True)
        self.assert_tool_ok(client.call_tool("cameo_get_project"))

    def test_t_mcp_003_03_unreachable_plugin(self):
        port = free_port()
        client = self.server(port)
        for tool, args in [("cameo_status", {}), *NON_STATUS.items()]:
            with self.subTest(tool=tool):
                self.assert_tool_error(client.call_tool(tool, args), "PLUGIN_UNREACHABLE", {"port": port})
        stub = self.stub(port)                                            # plugin starts later
        self.assert_tool_ok(client.call_tool("cameo_get_project"))
        self.assertEqual(stub.seen[0].raw_path, CAPS)
        stub.stop()
        self.assert_tool_error(client.call_tool("cameo_get_project"), "PLUGIN_UNREACHABLE", {"port": port})
        again = self.stub(port)                                           # unreachable drops the held result
        self.assert_tool_ok(client.call_tool("cameo_get_project"))
        self.assertEqual(again.seen[0].raw_path, CAPS, "after an unreachable plugin the check must run again")

    def test_t_mcp_003_04_out_of_sync_replies(self):
        replies = [error("ROUTE_NOT_FOUND", 404), error("METHOD_NOT_ALLOWED", 405),
                   raw(404, b"<html>Not Found</html>")]
        for reply in replies:
            for tool, (_, _, routes, _) in TOOLS.items():
                if tool == "cameo_status" or tool in HELD_TOOLS:
                    continue
                method, path = routes[0]
                if path == CAPS:
                    continue
                with self.subTest(tool=tool, reply=reply):
                    stub = self.stub()
                    stub.overrides[path] = reply
                    client = self.server(stub.port)
                    self.assert_tool_error(client.call_tool(tool, NON_STATUS[tool]), "PLUGIN_OUT_OF_SYNC",
                                           {"method": method, "path": path})
        stub = self.stub()
        stub.overrides[CAPS] = raw(404, b"<html>Not Found</html>")
        client = self.server(stub.port)
        self.assert_tool_error(client.call_tool("cameo_get_project"), "PLUGIN_OUT_OF_SYNC",
                               {"method": "GET", "path": CAPS})
        status = self.assert_tool_ok(client.call_tool("cameo_status"))
        self.assertEqual(status["compatibility"], self.compatibility(False, None, self.ALL_ROUTES))
        self.assertEqual(len(stub.requests_to(CAPS)), 2, "a failed check is not held")

    def test_t_mcp_003_05_protocol_errors(self):
        for reply, status in [(raw(500, b"<html>boom</html>"), 500), (raw(200, b"not json", "application/json"), 200),
                              (raw(200, b'{"data": {}}', "application/json"), 200),
                              (raw(502, b'["ok"]', "application/json"), 502),
                              (raw(422, b'{"ok": false, "error": {"code": "X", "details": {}}}', "application/json"), 422),
                              (raw(422, b'{"ok": false, "error": {"code": "X", "message": "x"}}', "application/json"), 422)]:
            with self.subTest(status=status):
                stub = self.stub()
                stub.overrides["/api/v1/project"] = reply
                client = self.server(stub.port)
                self.assert_tool_error(client.call_tool("cameo_get_project"), "PLUGIN_PROTOCOL_ERROR",
                                       {"http_status": status})

    def test_t_mcp_003_12_when_the_held_result_goes(self):
        """B1, B3 and B5: a failed check is returned as it is and not held; any status call drops the held result."""
        stub = self.stub()
        client = self.server(stub.port)
        stub.overrides[CAPS] = error("INTERNAL_ERROR", 500, {"why": "busy"})
        self.assert_tool_error(client.call_tool("cameo_get_project"), "INTERNAL_ERROR", {"why": "busy"})
        del stub.overrides[CAPS]
        del stub.seen[:]
        self.assert_tool_ok(client.call_tool("cameo_get_capabilities"))
        self.assertEqual([s.raw_path for s in stub.seen], [CAPS, CAPS], "the check, then the tool's own request")
        stub.overrides["/api/v1/status"] = error("INTERNAL_ERROR", 500)
        self.assert_tool_error(client.call_tool("cameo_status"), "INTERNAL_ERROR")
        del stub.seen[:]
        self.assert_tool_ok(client.call_tool("cameo_get_project"))
        self.assertEqual([s.raw_path for s in stub.seen], [CAPS, "/api/v1/project"])

    def test_t_mcp_003_13_a_request_that_was_sent_says_so(self):
        """B7: the plugin may have carried out a request whose reply was lost."""
        cut = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 500\r\n\r\n{\"ok\": tr"
        for name, script in (("no reply", lambda c: None), ("half a reply", lambda c: c.sendall(cut))):
            for tool, args in (("cameo_create_element", {"type": "Class", "name": "c", "parent_id": "p"}), ("cameo_get_project", {})):
                with self.subTest(case=name, tool=tool):
                    plugin = self.raw_plugin(script)
                    client = self.server(plugin.port)
                    self.assert_tool_error(client.call_tool(tool, args), "PLUGIN_UNREACHABLE", {"port": plugin.port, "sent": True})
                    self.assertEqual(len(plugin.requests), 1, "never retried")
        port = free_port()
        self.assert_tool_error(self.server(port).call_tool("cameo_get_project"), "PLUGIN_UNREACHABLE", {"port": port})

    def test_t_mcp_003_14_not_http(self):
        plugin = self.raw_plugin(lambda c: c.sendall(b"220 mail.example ready\r\n"))
        self.assert_tool_error(self.server(plugin.port).call_tool("cameo_get_project"), "PLUGIN_PROTOCOL_ERROR", {"http_status": None})

    def test_t_mcp_003_15_the_limit_covers_the_whole_request(self):
        def dribble(connection):
            connection.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 100\r\n\r\n")
            for _ in range(40):
                connection.sendall(b" ")
                time.sleep(0.2)
        client = self.server(self.raw_plugin(dribble).port, CAMEO_BRIDGE_READ_TIMEOUT_S="1")
        started = time.monotonic()
        self.assert_tool_error(client.call_tool("cameo_get_project"), "TIMEOUT", {"timeout_s": 1})
        self.assertLess(time.monotonic() - started, 4.0)

    def test_t_mcp_003_16_no_connection_is_unreachable_not_a_timeout(self):
        """B7. A full listen queue leaves a connection attempt hanging; where it is refused instead, that works too."""
        listener = socket.socket()
        self.addCleanup(listener.close)
        listener.bind(("127.0.0.1", 0))
        listener.listen(0)
        for _ in range(8):
            filler = socket.socket()
            self.addCleanup(filler.close)
            filler.setblocking(False)
            filler.connect_ex(listener.getsockname())
        port = listener.getsockname()[1]
        client = self.server(port, CAMEO_BRIDGE_READ_TIMEOUT_S="0.5")
        self.assert_tool_error(client.call_tool("cameo_get_project"), "PLUGIN_UNREACHABLE", {"port": port})

    def test_t_mcp_003_06_timeouts_by_kind_and_no_retries(self):
        stub = self.stub()
        client = self.server(stub.port, CAMEO_BRIDGE_READ_TIMEOUT_S="1", CAMEO_BRIDGE_WRITE_TIMEOUT_S="4")
        self.assert_tool_ok(client.call_tool("cameo_get_project"))
        stub.delays["/api/v1/elements/{id}"] = 2.0
        started = time.monotonic()
        self.assert_tool_error(client.call_tool("cameo_get_element", {"id": "e"}), "TIMEOUT", {"timeout_s": 1})
        self.assertLess(time.monotonic() - started, 1.9, "the read limit was not applied")
        stub.delays["/api/v1/elements"] = 2.0
        stub.delays["/api/v1/elements/{id}/delete"] = 2.0
        self.assert_tool_ok(client.call_tool("cameo_create_element", {"type": "Class", "name": "c", "parent_id": "p"}))
        self.assert_tool_ok(client.call_tool("cameo_delete_element", {"id": "e"}))
        stub.delays["/api/v1/elements"] = 6.0
        del stub.seen[:]
        self.assert_tool_error(client.call_tool("cameo_create_element", {"type": "Class", "name": "c", "parent_id": "p"}),
                               "TIMEOUT", {"timeout_s": 4})
        time.sleep(2.5)
        self.assertEqual(len(stub.requests_to("/api/v1/elements")), 1, "a timed-out write must not be retried")
        slow = self.stub()
        slow.delays[CAPS] = 2.0
        fresh = self.server(slow.port, CAMEO_BRIDGE_READ_TIMEOUT_S="0.5")
        self.assert_tool_error(fresh.call_tool("cameo_create_element", {"type": "Class", "name": "c", "parent_id": "p"}),
                               "TIMEOUT", {"timeout_s": 0.5})

    def test_t_mcp_003_07_validation_precedes_the_check(self):
        stub = self.stub()
        drop(stub, "GET", "/api/v1/project")
        client = self.server(stub.port)
        self.assert_tool_error(client.call_tool("cameo_get_element", {}), "INVALID_REQUEST",
                               {"field": "id", "reason": "missing"})
        self.assert_tool_error(client.call_tool("cameo_get_project", {"x": 1}), "INVALID_REQUEST",
                               {"field": "x", "reason": "unknown"})
        self.assertEqual(stub.seen, [])
        unreachable = self.server(free_port())
        self.assert_tool_error(unreachable.call_tool("cameo_delete_element", {"id": " "}), "INVALID_REQUEST",
                               {"field": "id", "reason": "blank"})

    def test_t_mcp_003_08_status_result(self):
        stub = self.stub()
        client = self.server(stub.port)
        status = self.assert_tool_ok(client.call_tool("cameo_status"))
        self.assertEqual(set(status), set(STATUS_FIELDS) | {"compatibility"})
        self.assertEqual(set(status["compatibility"]), set(STATUS_COMPATIBILITY_FIELDS_BY_API[API]))
        self.assertEqual(status["compatibility"], self.compatibility(True, API))
        self.assertEqual(status["port"], stub.port)
        stub.overrides[CAPS] = raw(500, b"oops")
        status = self.assert_tool_ok(client.call_tool("cameo_status"))
        self.assertEqual(status["compatibility"], self.compatibility(False, None, self.ALL_ROUTES))
        stub.overrides["/api/v1/status"] = error("INTERNAL_ERROR", 500)
        self.assert_tool_error(client.call_tool("cameo_status"), "INTERNAL_ERROR")

    # ---- version 2 servers (contract 5.4.6)
    @needs_api(2)
    def test_t_mcp_003_09_a_version_1_plugin_still_serves_phase_1(self):
        stub = self.stub(api=1)
        client = self.server(stub.port)
        later = dict(LATER_CALLS + CHECK_CALLS)
        gone = set(ROUTES_BY_API[API]) - set(ROUTES_V1)
        for tool, args in NON_STATUS.items():
            with self.subTest(tool=tool):
                reply = client.call_tool(tool, args)
                if tool in later:
                    self.assert_tool_error(reply, "PLUGIN_INCOMPATIBLE", self.refusal(tool, 1, gone))
                else:
                    self.assert_tool_ok(reply)
        self.assertEqual(len(stub.requests_to(CAPS)), 2, "one check, and the capabilities tool's own request")
        self.assertEqual({template_of(s.raw_path) for s in stub.seen} - {path for _, path in ROUTES_V1}, set())
        status = self.assert_tool_ok(client.call_tool("cameo_status"))
        self.assertEqual(status["compatibility"], self.compatibility(True, 1, set(ROUTES_BY_API[API]) - set(ROUTES_V1)))
        self.assertEqual(status["compatibility"]["unavailable_tools"], sorted(later))

    @needs_api(2)
    def test_t_mcp_003_10_a_missing_phase_2_route_refuses_only_its_tool(self):
        stub = self.stub()
        drop(stub, "GET", "/api/v1/diagrams/{id}")
        client = self.server(stub.port)
        for tool, args in NON_STATUS.items():
            with self.subTest(tool=tool):
                reply = client.call_tool(tool, args)
                if ("GET", "/api/v1/diagrams/{id}") in TOOLS[tool][2]:
                    self.assert_tool_error(reply, "PLUGIN_INCOMPATIBLE", self.refusal(tool, API, [("GET", "/api/v1/diagrams/{id}")]))
                elif tool in HELD_TOOLS[1:]:
                    self.assert_tool_error(reply, "SNAPSHOT_NOT_FOUND", {"id": "s"})
                else:
                    self.assert_tool_ok(reply)
        drop(stub, "POST", "/api/v1/elements/{id}/delete")              # now a Phase 1 route is missing too
        status = self.assert_tool_ok(client.call_tool("cameo_status"))
        gone = [("GET", "/api/v1/diagrams/{id}"), ("POST", DELETE_ROUTE["path"])]
        self.assertEqual(status["compatibility"], self.compatibility(False, API, gone))
        self.assert_tool_error(client.call_tool("cameo_get_diagram", {"diagram_id": "d"}), "PLUGIN_INCOMPATIBLE",
                               {"plugin_api_version": API, "missing_routes": as_routes(gone)})
        self.assert_tool_error(client.call_tool("cameo_list_diagrams"), "PLUGIN_INCOMPATIBLE",
                               {"plugin_api_version": API, "missing_routes": [DELETE_ROUTE]})

    @needs_api(2)
    def test_t_mcp_003_11_later_timeouts_by_kind(self):
        stub = self.stub()
        client = self.server(stub.port, CAMEO_BRIDGE_READ_TIMEOUT_S="0.5", CAMEO_BRIDGE_WRITE_TIMEOUT_S="4")
        self.assert_tool_ok(client.call_tool("cameo_get_project"))
        for tool, args in LATER_CALLS:
            with self.subTest(tool=tool):
                _, _, ((_, path),), kind = TOOLS[tool]
                stub.delays[path] = 1.2
                reply = client.call_tool(tool, args)
                if kind == "write":
                    self.assert_tool_ok(reply)
                else:
                    self.assert_tool_error(reply, "TIMEOUT", {"timeout_s": 0.5})
