"""CL-MCP-002 Tool surface and result mapping."""
from urllib.parse import quote

from contract_constants import TOOLS
from conformance import client as http

from .base import ServerCase, fake_port, free_port
from .stub_plugin import error, template_of


class ToolSurfaceTests(ServerCase):
    def _fake_client(self, scenario):
        fake = self.fake(scenario)
        return fake, self.server(fake_port(fake))

    def test_t_mcp_002_01_tools_list_is_the_catalogue(self):
        result = self.server(free_port()).request("tools/list")["result"]
        self.assertNotIn("nextCursor", result)
        tools = {t["name"]: t for t in result["tools"]}
        self.assertEqual(len(tools), len(result["tools"]), "duplicate tool names")
        self.assertEqual(set(tools), set(TOOLS))
        for name, (props, required, _, _) in TOOLS.items():
            with self.subTest(tool=name):
                schema = tools[name]["inputSchema"]
                self.assertEqual(schema.get("type"), "object")
                self.assertEqual(set(schema.get("properties", {})), set(props))
                self.assertEqual(set(schema.get("required", [])), set(required))
                self.assertIs(schema.get("additionalProperties"), False)

    def test_t_mcp_002_02_success_carries_the_plugin_data(self):
        fake, client = self._fake_client("sysml-project")
        direct = http.request(fake.url, "GET", "/api/v1/project").body["data"]
        self.assertEqual(self.assert_tool_ok(client.call_tool("cameo_get_project")), direct)
        caps = http.request(fake.url, "GET", "/api/v1/capabilities").body["data"]
        self.assertEqual(self.assert_tool_ok(client.call_tool("cameo_get_capabilities")), caps)


    def test_t_mcp_002_03_plugin_errors_pass_through_unchanged(self):
        fake, client = self._fake_client("sysml-project")
        root = self.assert_tool_ok(client.call_tool("cameo_get_project"))["root_model_id"]
        cases = [
            ("cameo_create_element", {"type": "Block", "parent_id": root}, "POST", "/api/v1/elements"),
            ("cameo_create_element", {"type": "Widget", "name": "w", "parent_id": root}, "POST", "/api/v1/elements"),
            ("cameo_query_elements", {"parent_id": root, "limit": 0}, "POST", "/api/v1/elements/query"),
            ("cameo_get_element", {"id": "nope"}, "GET", "/api/v1/elements/nope"),
            ("cameo_delete_element", {"id": root}, "POST", f"/api/v1/elements/{quote(root, safe='')}/delete"),
            ("cameo_delete_element", {"id": "x", "allow_write": "true"}, "POST", "/api/v1/elements/x/delete"),
        ]
        for tool, args, method, path in cases:
            with self.subTest(tool=tool, args=args):
                body = {k: v for k, v in args.items() if k != "id"} if method == "POST" and "id" in args else args
                direct = http.request(fake.url, method, path, json_body=None if method == "GET" else body).body
                self.assertIs(direct["ok"], False, direct)
                error = self.assert_tool_error(client.call_tool(tool, args), direct["error"]["code"],
                                               direct["error"]["details"])
                self.assertNotIn(error["code"], ("PLUGIN_OUT_OF_SYNC", "PLUGIN_PROTOCOL_ERROR"))
        _, empty = self._fake_client("no-project")
        self.assert_tool_error(empty.call_tool("cameo_get_project"), "NO_ACTIVE_PROJECT", {})

    def test_t_mcp_002_04_ids_are_one_percent_encoded_segment(self):
        stub = self.stub()
        client = self.server(stub.port)
        for element_id, encoded in [("a/b", "a%2Fb"), ("sp ace", "sp%20ace"), ("pct%41", "pct%2541"),
                                    ("é", "%C3%A9"), ("query", "query"), ("A-z.0_~", "A-z.0_~"),
                                    ("?#&+=", "%3F%23%26%2B%3D")]:
            with self.subTest(id=element_id):
                del stub.seen[:]
                self.assert_tool_ok(client.call_tool("cameo_get_element", {"id": element_id}))
                self.assert_tool_ok(client.call_tool("cameo_delete_element", {"id": element_id}))
                paths = [s.raw_path for s in stub.seen if s.raw_path != "/api/v1/capabilities"]
                self.assertEqual([p.upper() for p in paths],
                                 [f"/api/v1/elements/{encoded}".upper(), f"/api/v1/elements/{encoded}/delete".upper()])
        _, via_fake = self._fake_client("uml-project")
        self.assert_tool_error(via_fake.call_tool("cameo_get_element", {"id": "a/b"}), "ELEMENT_NOT_FOUND", {"id": "a/b"})

    def test_t_mcp_002_05_create_and_query_arguments_are_sent_verbatim(self):
        stub = self.stub()
        client = self.server(stub.port)
        bodies = [
            ("cameo_create_element", "/api/v1/elements", {"type": "Block", "name": "  spaced  ", "parent_id": "p"}),
            ("cameo_create_element", "/api/v1/elements", {"type": "Stereotype", "name": "s", "parent_id": "p",
                                                          "metaclasses": ["Class"]}),
            ("cameo_create_element", "/api/v1/elements", {"name": 5, "zzz": None, "aaa": [1]}),
            ("cameo_create_element", "/api/v1/elements", {}),
            ("cameo_query_elements", "/api/v1/elements/query", {"parent_id": "p", "limit": 1.5, "cursor": None}),
            ("cameo_query_elements", "/api/v1/elements/query", {"parent_id": "p", "type": "Block", "extra": True}),
        ]
        for tool, path, args in bodies:
            with self.subTest(tool=tool, args=args):
                del stub.seen[:]
                client.call_tool(tool, args)
                sent = stub.requests_to(path)
                self.assertEqual(len(sent), 1, stub.seen)
                self.assertEqual(sent[0].method, "POST")
                self.assertEqual(sent[0].body, args)

    def test_t_mcp_002_06_delete_sends_the_remaining_arguments(self):
        stub = self.stub()
        client = self.server(stub.port)
        for args, body in [({"id": "e1"}, {}), ({"id": "e1", "allow_write": True}, {"allow_write": True}),
                           ({"id": "e1", "allow_write": "true"}, {"allow_write": "true"}),
                           ({"id": "e1", "allow_write": None}, {"allow_write": None})]:
            with self.subTest(args=args):
                del stub.seen[:]
                client.call_tool("cameo_delete_element", args)
                (sent,) = stub.requests_to("/api/v1/elements/{id}/delete")
                self.assertEqual(sent.method, "POST")
                self.assertEqual(sent.body, body)

    def test_t_mcp_002_07_server_side_validation(self):
        stub = self.stub()
        client = self.server(stub.port)
        cases = [
            ("cameo_status", {"verbose": True}, {"field": "verbose", "reason": "unknown"}),
            ("cameo_get_capabilities", {"b": 1, "a": 2}, {"field": "a", "reason": "unknown"}),
            ("cameo_get_project", {"x": None}, {"field": "x", "reason": "unknown"}),
            ("cameo_get_element", {}, {"field": "id", "reason": "missing"}),
            ("cameo_get_element", {"id": None}, {"field": "id", "reason": "wrong_type"}),
            ("cameo_get_element", {"id": 42}, {"field": "id", "reason": "wrong_type"}),
            ("cameo_get_element", {"id": "  "}, {"field": "id", "reason": "blank"}),
            ("cameo_get_element", {"id": "x", "zeta": 1, "beta": 2}, {"field": "beta", "reason": "unknown"}),
            ("cameo_get_element", {"allow_write": True}, {"field": "allow_write", "reason": "unknown"}),
            ("cameo_delete_element", {"allow_write": True}, {"field": "id", "reason": "missing"}),
            ("cameo_delete_element", {"id": ""}, {"field": "id", "reason": "blank"}),
            ("cameo_delete_element", {"id": "x", "force": True}, {"field": "force", "reason": "unknown"}),
            ("cameo_delete_element", {"id": ["x"]}, {"field": "id", "reason": "wrong_type"}),
        ]
        for tool, args, details in cases:
            with self.subTest(tool=tool, args=args):
                del stub.seen[:]
                self.assert_tool_error(client.call_tool(tool, args), "INVALID_REQUEST", details)
                self.assertEqual(stub.seen, [], "server-side validation must not contact the plugin")

    def test_t_mcp_002_08_unknown_tools_and_bad_arguments(self):
        stub = self.stub()
        client = self.server(stub.port)
        self.assert_jsonrpc_error(client.call_tool("cameo_drop_database", {}), -32602)
        self.assert_jsonrpc_error(client.call_tool("cameo_get_project", ["not", "an", "object"]), -32602)
        self.assert_jsonrpc_error(client.call_tool("cameo_get_project", "x"), -32602)
        self.assertEqual(stub.seen, [])
        self.assert_tool_ok(client.call_tool("cameo_get_project", omit_arguments=True))
        self.assert_tool_error(client.call_tool("cameo_get_element", omit_arguments=True),
                               "INVALID_REQUEST", {"field": "id", "reason": "missing"})

    def test_t_mcp_002_09_phase_one_scenario_through_the_tools(self):
        fake, client = self._fake_client("sysml-project")
        status = self.assert_tool_ok(client.call_tool("cameo_status"))
        self.assertIs(status["compatibility"]["clientCompatible"], True)
        self.assert_tool_ok(client.call_tool("cameo_get_capabilities"))
        root = self.assert_tool_ok(client.call_tool("cameo_get_project"))["root_model_id"]
        pkg = self.assert_tool_ok(client.call_tool("cameo_create_element",
                                                   {"type": "Package", "name": "mcp-e2e", "parent_id": root}))
        block = self.assert_tool_ok(client.call_tool("cameo_create_element",
                                                     {"type": "Block", "name": "Sensor", "parent_id": pkg["id"]}))
        self.assertEqual(block["applied_stereotypes"], ["Block"])
        self.assertEqual(self.assert_tool_ok(client.call_tool("cameo_get_element", {"id": pkg["id"]})), pkg)
        self.assertEqual(self.assert_tool_ok(client.call_tool("cameo_get_element", {"id": block["id"]})), block)
        page = self.assert_tool_ok(client.call_tool("cameo_query_elements", {"parent_id": pkg["id"]}))
        self.assertEqual(page, {"items": [block], "next_cursor": None})
        preview = self.assert_tool_ok(client.call_tool("cameo_delete_element", {"id": pkg["id"]}))
        self.assertEqual((preview["preview"], preview["count"]), (True, 2))
        commit = self.assert_tool_ok(client.call_tool("cameo_delete_element", {"id": pkg["id"], "allow_write": True}))
        self.assertEqual(commit, {"preview": False, "deleted_count": 2})
        for gone in (pkg["id"], block["id"]):
            self.assert_tool_error(client.call_tool("cameo_get_element", {"id": gone}), "ELEMENT_NOT_FOUND", {"id": gone})

    def test_t_mcp_002_10_one_request_per_tool_and_no_retries(self):
        stub = self.stub()
        client = self.server(stub.port)
        self.assert_tool_ok(client.call_tool("cameo_get_project"))        # performs the compatibility check
        calls = [("cameo_get_capabilities", {}), ("cameo_get_project", {}),
                 ("cameo_create_element", {"type": "Class", "name": "c", "parent_id": "p"}),
                 ("cameo_get_element", {"id": "e"}), ("cameo_query_elements", {"parent_id": "p"}),
                 ("cameo_delete_element", {"id": "e", "allow_write": True})]
        for tool, args in calls:
            with self.subTest(tool=tool):
                del stub.seen[:]
                self.assert_tool_ok(client.call_tool(tool, args))
                got = [(s.method, template_of(s.raw_path)) for s in stub.seen]
                self.assertEqual(got, list(TOOLS[tool][2]))
        stub.overrides["/api/v1/elements"] = error("INTERNAL_ERROR", 500)
        del stub.seen[:]
        self.assert_tool_error(client.call_tool("cameo_create_element", {"type": "Class", "name": "c", "parent_id": "p"}),
                               "INTERNAL_ERROR")
        self.assertEqual(len(stub.requests_to("/api/v1/elements")), 1, "a failed write must not be retried")
        del stub.seen[:]
        self.assert_tool_ok(client.call_tool("cameo_status"))
        self.assertEqual([(s.method, s.raw_path) for s in stub.seen], list(TOOLS["cameo_status"][2]))
