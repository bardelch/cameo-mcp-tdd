"""CL-MCP-003 Plugin guard: compatibility, reachability and timeouts.
Also T-HSK-001-04 and T-HSK-002-05, the layer-C tests named in CL-HSK-001 and CL-HSK-002."""
import time

from contract_constants import ROUTES_V1, STATUS_COMPATIBILITY_FIELDS, STATUS_FIELDS, TOOLS

from .base import ServerCase, free_port
from .stub_plugin import StubPlugin, error, raw

ALL_MISSING = [{"method": m, "path": p} for m, p in sorted(ROUTES_V1, key=lambda r: (r[1], r[0]))]
DELETE_ROUTE = {"method": "POST", "path": "/api/v1/elements/{id}/delete"}
NON_STATUS = {name: args for name, args in {
    "cameo_get_capabilities": {}, "cameo_get_project": {},
    "cameo_create_element": {"type": "Class", "name": "c", "parent_id": "p"},
    "cameo_get_element": {"id": "e"}, "cameo_query_elements": {"parent_id": "p"},
    "cameo_delete_element": {"id": "e"}}.items()}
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
                                       {"plugin_api_version": 1, "missing_routes": [DELETE_ROUTE]})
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
            ({"min_client_api_version": 2, "api_version": 2}, {"plugin_api_version": 2, "missing_routes": []}),
            ({"api_version": "1"}, {"plugin_api_version": None, "missing_routes": []}),
            ({"min_client_api_version": None}, {"plugin_api_version": 1, "missing_routes": []}),
            ({"routes": "all"}, {"plugin_api_version": 1, "missing_routes": ALL_MISSING}),
            ({"routes": None}, {"plugin_api_version": 1, "missing_routes": ALL_MISSING}),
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
                               {"plugin_api_version": 1, "missing_routes": ALL_MISSING})
        stub = self.stub()
        stub.capabilities.update(api_version=2, min_client_api_version=1,
                                 routes=stub.capabilities["routes"] + [{"method": "GET", "path": "/api/v2/new"}])
        self.assert_tool_ok(self.server(stub.port).call_tool("cameo_get_project"))   # newer but still compatible

    def test_t_hsk_001_04_status_reports_mismatch_and_status_recovers(self):
        stub = self.stub()
        drop(stub, "POST", "/api/v1/elements/{id}/delete")
        client = self.server(stub.port)
        status = self.assert_tool_ok(client.call_tool("cameo_status"))
        self.assertEqual(status["compatibility"], {"clientCompatible": False, "client_api_version": 1,
                                                   "plugin_api_version": 1, "missing_routes": [DELETE_ROUTE]})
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
                if tool == "cameo_status":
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
        self.assertEqual(status["compatibility"], {"clientCompatible": False, "client_api_version": 1,
                                                   "plugin_api_version": None, "missing_routes": ALL_MISSING})
        self.assertEqual(len(stub.requests_to(CAPS)), 2, "a failed check is not held")

    def test_t_mcp_003_05_protocol_errors(self):
        for reply, status in [(raw(500, b"<html>boom</html>"), 500), (raw(200, b"not json", "application/json"), 200),
                              (raw(200, b'{"data": {}}', "application/json"), 200),
                              (raw(502, b'["ok"]', "application/json"), 502)]:
            with self.subTest(status=status):
                stub = self.stub()
                stub.overrides["/api/v1/project"] = reply
                client = self.server(stub.port)
                self.assert_tool_error(client.call_tool("cameo_get_project"), "PLUGIN_PROTOCOL_ERROR",
                                       {"http_status": status})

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
        self.assertEqual(set(status["compatibility"]), set(STATUS_COMPATIBILITY_FIELDS))
        self.assertEqual(status["compatibility"], {"clientCompatible": True, "client_api_version": 1,
                                                   "plugin_api_version": 1, "missing_routes": []})
        self.assertEqual(status["port"], stub.port)
        stub.overrides[CAPS] = raw(500, b"oops")
        status = self.assert_tool_ok(client.call_tool("cameo_status"))
        self.assertEqual(status["compatibility"]["clientCompatible"], False)
        self.assertEqual(status["compatibility"]["missing_routes"], ALL_MISSING)
        stub.overrides["/api/v1/status"] = error("INTERNAL_ERROR", 500)
        self.assert_tool_error(client.call_tool("cameo_status"), "INTERNAL_ERROR")
