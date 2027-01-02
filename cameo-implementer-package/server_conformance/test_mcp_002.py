"""CL-MCP-002 Tool surface and result mapping."""
import base64
from urllib.parse import quote

from contract_constants import IMAGE_TOOL, PATH_ARGUMENT, RESERVED_IDS, TOOLS_BY_API
from conformance import client as http

from .base import ServerCase, fake_port, free_port, needs_api, server_api
from .stub_plugin import IMAGE, error, template_of

TOOLS = TOOLS_BY_API[server_api()]
PHASE2_CALLS = [
    ("cameo_create_relationship", {"type": "Generalization", "source_id": "a", "target_id": "b"}),
    ("cameo_get_relationships", {"element_id": "a"}), ("cameo_create_diagram", {"type": "BDD", "name": "d", "parent_id": "p"}),
    ("cameo_list_diagrams", {}), ("cameo_get_diagram", {"diagram_id": "d"}),
    ("cameo_add_to_diagram", {"diagram_id": "d", "element_id": "e", "x": 1, "y": 2}),
    ("cameo_add_diagram_path", {"diagram_id": "d", "relationship_id": "r"}),
]
PHASE3_CALLS = [
    ("cameo_get_specification", {"id": "e"}), ("cameo_set_specification", {"id": "e", "name": "n", "properties": {"lower": 0}}),
    ("cameo_apply_stereotype", {"id": "e", "stereotype": "Block"}), ("cameo_apply_profile", {"id": "e", "profile_id": "p"}),
    ("cameo_get_transition", {"id": "t"}), ("cameo_set_transition", {"id": "t", "guard": None}),
    ("cameo_get_state_behaviors", {"id": "s"}), ("cameo_set_state_behaviors", {"id": "s", "entry": None}),
    ("cameo_get_containment_tree", {"root_id": "r"}), ("cameo_save_project", {}),
]
PHASE4_CALLS = [
    ("cameo_get_ui_state", {}), ("cameo_get_diagram_image", {"diagram_id": "d", "scale": 50}),
    ("cameo_move_shapes", {"diagram_id": "d", "shapes": [{"id": "s", "x": 1, "y": 2}]}),
    ("cameo_route_paths", {"diagram_id": "d", "paths": [{"id": "p", "points": []}]}),
    ("cameo_remove_from_diagram", {"diagram_id": "d", "ids": ["s"]}), ("cameo_layout_diagram", {"diagram_id": "d"}),
    ("cameo_get_display_settings", {"diagram_id": "d"}),
    ("cameo_set_display_settings", {"diagram_id": "d", "values": {"SHOW": True}}),
]
PHASE5_CALLS = [("cameo_list_validation_suites", {}), ("cameo_run_validation", {"suite_id": "v"})]
PHASE6_CALLS = [
    ("cameo_search_elements", {"name_contains": "x"}), ("cameo_get_element_details", {"id": "e"}), ("cameo_list_profiles", {}),
    ("cameo_list_stereotypes", {"profile_id": "p"}),
]
PHASE7_CALLS = [("cameo_reparent_shape", {"diagram_id": "d", "shape_id": "s", "parent_shape_id": None, "x": 0, "y": 0})]
PHASE8_CALLS = [("cameo_add_swimlanes", {"diagram_id": "d", "partition_ids": ["p"]})]
PHASE9_CALLS = [
    ("cameo_get_labels", {"diagram_id": "d", "path_ids": ["p"]}), ("cameo_reset_labels", {"diagram_id": "d", "path_ids": ["p"]}),
    ("cameo_set_display_batch", {"diagram_id": "d", "items": [{"presentation_id": None, "values": {"SHOW": True}}]}),
    ("cameo_replace_texts", {"items": [{"element_id": "e", "field": "name", "expected": "a", "value": "b"}]}),
]
PHASE10_CALLS = [("cameo_import_requirements", {"items": [{"name": "Safety", "parent_id": "p"}]})]
PHASE12_CALLS = [("cameo_create_table", {"name": "t", "parent_id": "p", "types": ["Block"], "scope_ids": ["p"], "columns": ["owner"]}),
                 ("cameo_get_table", {"table_id": "t"}), ("cameo_get_table_rows", {"table_id": "t"}),
                 ("cameo_create_matrix", {"name": "m", "parent_id": "p", "kind": "satisfy", "row_scope_ids": ["p"], "column_scope_ids": ["p"]}),
                 ("cameo_get_matrix", {"matrix_id": "m"}), ("cameo_get_matrix_cells", {"matrix_id": "m"})]
# The checks run in the server and send many requests (5.7.6), so the one-request tests leave them out.
CHECK_CALLS = [
    ("cameo_check_requirements", {"root_id": "r"}), ("cameo_check_traceability", {"root_id": "r"}),
    ("cameo_check_activity", {"activity_id": "a"}), ("cameo_check_interfaces", {"root_id": "r"}),
    ("cameo_check_diagram", {"diagram_id": "d"}), ("cameo_get_trace_graph", {"element_id": "e"}),
] if server_api() >= 5 else []
CHECK_CALLS += [("cameo_check_labels", {"diagram_id": "d"}), ("cameo_check_text", {"root_id": "r"}),
                ("cameo_plan_display", {"diagram_id": "d", "preset": "line_names_shown"})] if server_api() >= 9 else []
CHECK_CALLS += [("cameo_export_requirements", {"root_id": "r"}),
                ("cameo_plan_requirements_import", {"root_id": "r", "data": "name,text\r\n"})] if server_api() >= 10 else []
CHECK_CALLS += [("cameo_create_snapshot", {"root_id": "r"}), ("cameo_list_snapshots", {}), ("cameo_diff_snapshots", {"before_id": "s"}),
                ("cameo_delete_snapshot", {"snapshot_id": "s"})] if server_api() >= 11 else []
CHECK_CALLS += [("cameo_check_misleading_text", {"root_id": "r"})] if server_api() >= 12 else []
# These look at what the server holds before they read the model, if they read it at all (5.13).
HELD_TOOLS = ("cameo_list_snapshots", "cameo_diff_snapshots", "cameo_delete_snapshot")
LATER_CALLS = ((PHASE2_CALLS if server_api() >= 2 else []) + (PHASE3_CALLS if server_api() >= 3 else [])
               + (PHASE4_CALLS if server_api() >= 4 else [])
               + (PHASE5_CALLS if server_api() >= 5 else [])
               + (PHASE6_CALLS if server_api() >= 6 else [])
               + (PHASE7_CALLS if server_api() >= 7 else [])
               + (PHASE8_CALLS if server_api() >= 8 else [])
               + (PHASE9_CALLS if server_api() >= 9 else [])
               + (PHASE10_CALLS if server_api() >= 10 else [])
               + (PHASE12_CALLS if server_api() >= 12 else []))   # after Phase 1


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
                for prop, rule in schema.get("properties", {}).items():
                    self.assertIn("type", rule, prop)
                    self.assertEqual(set(rule) & {"minimum", "maximum", "enum", "const", "pattern", "minLength", "maxLength"}, set(),
                                     f"{prop}: the plugin judges values, not the schema")

    def test_t_mcp_002_02_success_carries_the_plugin_data(self):
        fake, client = self._fake_client("sysml-project")
        direct = http.request(fake.url, "GET", "/api/v1/project").body["data"]
        self.assertEqual(self.assert_tool_ok(client.call_tool("cameo_get_project")), direct)
        caps = http.request(fake.url, "GET", "/api/v1/capabilities").body["data"]
        self.assertEqual(self.assert_tool_ok(client.call_tool("cameo_get_capabilities")), caps)


    def caller(self, client):
        """Calls a tool that must succeed, and names the open project where the tool wants it (G-023)."""
        project_id = self.assert_tool_ok(client.call_tool("cameo_get_project"))["project_id"]

        def call(tool, **args):
            meant = call.meant if "project_id" in TOOLS[tool][0] else {}
            return self.assert_tool_ok(client.call_tool(tool, {**args, **meant}))
        call.meant = {"project_id": project_id}
        return call

    def test_t_mcp_002_03_plugin_errors_pass_through_unchanged(self):
        fake, client = self._fake_client("sysml-project")
        project = self.assert_tool_ok(client.call_tool("cameo_get_project"))
        root, meant = project["root_model_id"], {"project_id": project["project_id"]}
        cases = [
            ("cameo_create_element", {"type": "Block", "parent_id": root, **meant}, "POST", "/api/v1/elements"),
            ("cameo_create_element", {"type": "Widget", "name": "w", "parent_id": root, **meant}, "POST", "/api/v1/elements"),
            ("cameo_create_element", {"type": "Block", "name": "w", "parent_id": root}, "POST", "/api/v1/elements"),
            ("cameo_create_element", {"type": "Block", "name": "w", "parent_id": root, "project_id": "another"}, "POST", "/api/v1/elements"),
            ("cameo_query_elements", {"parent_id": root, "limit": 0}, "POST", "/api/v1/elements/query"),
            ("cameo_get_element", {"id": "nope"}, "GET", "/api/v1/elements/nope"),
            ("cameo_delete_element", {"id": root, **meant}, "POST", f"/api/v1/elements/{quote(root, safe='')}/delete"),
            ("cameo_delete_element", {"id": "x", "allow_write": "true", **meant}, "POST", "/api/v1/elements/x/delete"),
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
                                    ("é", "%C3%A9"), ("queries", "queries"), ("A-z.0_~", "A-z.0_~"),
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
            ("cameo_create_element", "/api/v1/elements", {"type": "Block", "name": "b", "parent_id": "p", "project_id": "one"}),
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
        for args, body in [({"id": "e1"}, {}), ({"id": "e1", "project_id": "one"}, {"project_id": "one"}),
                           ({"id": "e1", "allow_write": True}, {"allow_write": True}),
                           ({"id": "e1", "allow_write": "true"}, {"allow_write": "true"}),
                           ({"id": "e1", "allow_write": True, "preview_token": "t"}, {"allow_write": True, "preview_token": "t"}),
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
        project = self.assert_tool_ok(client.call_tool("cameo_get_project"))
        root, meant = project["root_model_id"], {"project_id": project["project_id"]}
        pkg = self.assert_tool_ok(client.call_tool("cameo_create_element",
                                                   {"type": "Package", "name": "mcp-e2e", "parent_id": root, **meant}))
        block = self.assert_tool_ok(client.call_tool("cameo_create_element",
                                                     {"type": "Block", "name": "Sensor", "parent_id": pkg["id"], **meant}))
        self.assertEqual(block["applied_stereotypes"], ["Block"])
        self.assertEqual(self.assert_tool_ok(client.call_tool("cameo_get_element", {"id": pkg["id"]})), pkg)
        self.assertEqual(self.assert_tool_ok(client.call_tool("cameo_get_element", {"id": block["id"]})), block)
        page = self.assert_tool_ok(client.call_tool("cameo_query_elements", {"parent_id": pkg["id"]}))
        self.assertEqual(page, {"items": [{**block, "child_count": 0}], "next_cursor": None})
        preview = self.assert_tool_ok(client.call_tool("cameo_delete_element", {"id": pkg["id"], **meant}))
        self.assertEqual((preview["preview"], preview["count"]), (True, 2))
        self.assert_tool_error(client.call_tool("cameo_delete_element", {"id": pkg["id"], "allow_write": True, **meant}),
                               "INVALID_REQUEST", {"field": "preview_token", "reason": "missing"})
        commit = self.assert_tool_ok(client.call_tool("cameo_delete_element", {
            "id": pkg["id"], "allow_write": True, "preview_token": preview["preview_token"], **meant}))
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
        calls += LATER_CALLS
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

    def test_t_mcp_002_18_bodies_are_sent_as_json(self):
        """G-013: a real plugin refuses any other content type."""
        stub = self.stub()
        client = self.server(stub.port)
        for tool, args in [("cameo_create_element", {"type": "Class", "name": "c", "parent_id": "p"}),
                           ("cameo_query_elements", {"parent_id": "p"}), ("cameo_delete_element", {"id": "e"})] + LATER_CALLS:
            client.call_tool(tool, args)
        posts = [s for s in stub.seen if s.method == "POST"]
        self.assertGreaterEqual(len(posts), 3)
        for seen in posts:
            with self.subTest(path=seen.raw_path):
                self.assertEqual((seen.content_type or "").split(";")[0].strip().lower(), "application/json")

    def test_t_mcp_002_19_ids_that_name_a_route(self):
        """B3: GET /elements/query would be refused as a wrong method, and a healthy plugin look out of sync."""
        stub = self.stub()
        client = self.server(stub.port)
        self.assert_tool_ok(client.call_tool("cameo_get_project"))
        del stub.seen[:]
        for tool, (ids, code) in RESERVED_IDS.items():
            for one in ids if tool in TOOLS else ():
                with self.subTest(tool=tool, id=one):
                    self.assert_tool_error(client.call_tool(tool, {TOOLS[tool][1][0]: one}), code, {"id": one})
        self.assertEqual(stub.seen, [], "such an ID needs no request")
        self.assert_tool_ok(client.call_tool("cameo_delete_element", {"id": "query"}))
        self.assertEqual([s.raw_path for s in stub.seen], ["/api/v1/elements/query/delete"])

    # ---- version 2 servers (contract 5.4.6)
    @needs_api(2)
    def test_t_mcp_002_11_phase_two_arguments(self):
        """B2 to B4 for the Phase 2 tools: bodies verbatim, diagram_id in the path and never in the body."""
        stub = self.stub()
        client = self.server(stub.port)
        for tool, args in PHASE2_CALLS + [
                ("cameo_create_relationship", {"type": 5, "zzz": None}), ("cameo_get_relationships", {}),
                ("cameo_create_diagram", {}), ("cameo_list_diagrams", {"limit": 0, "x": 1}),
                ("cameo_add_to_diagram", {"diagram_id": "a/b c", "x": "left"}), ("cameo_add_diagram_path", {"diagram_id": "d"})]:
            with self.subTest(tool=tool, args=args):
                del stub.seen[:]
                self.assert_tool_ok(client.call_tool(tool, args))
                (sent,) = [s for s in stub.seen if s.raw_path != "/api/v1/capabilities"]
                method, template = TOOLS[tool][2][0]
                path_arg = PATH_ARGUMENT.get(tool)
                path = template.replace("{id}", quote(args[path_arg], safe="")) if path_arg else template
                self.assertEqual((sent.method, sent.raw_path), (method, path))
                body = {k: v for k, v in args.items() if k != path_arg}
                self.assertEqual(sent.body, None if method == "GET" else body)
        for tool in ("cameo_get_diagram", "cameo_add_to_diagram", "cameo_add_diagram_path"):
            for args, field, reason in (({}, "diagram_id", "missing"), ({"diagram_id": 1}, "diagram_id", "wrong_type"),
                                        ({"diagram_id": " "}, "diagram_id", "blank"),
                                        ({"id": "d", "diagram_id": "d"}, "id", "unknown")):
                with self.subTest(tool=tool, args=args):
                    del stub.seen[:]
                    self.assert_tool_error(client.call_tool(tool, args), "INVALID_REQUEST", {"field": field, "reason": reason})
                    self.assertEqual(stub.seen, [], "server-side validation must not contact the plugin")

    @needs_api(2)
    def test_t_mcp_002_12_phase_two_scenario_through_the_tools(self):
        _, client = self._fake_client("sysml-project")
        call = self.caller(client)
        root = call("cameo_get_project")["root_model_id"]
        pkg = call("cameo_create_element", type="Package", name="mcp-ph2", parent_id=root)["id"]
        vehicle, car, engine = (call("cameo_create_element", type="Block", name=n, parent_id=pkg)["id"]
                                for n in ("Vehicle", "Car", "Engine"))
        gen = call("cameo_create_relationship", type="Generalization", source_id=car, target_id=vehicle)
        comp = call("cameo_create_relationship", type="Composition", source_id=vehicle, target_id=engine, part_name="engine")
        found = call("cameo_get_relationships", element_id=vehicle)["items"]
        self.assertEqual(found, sorted((gen, comp), key=lambda r: r["id"]))
        dgm = call("cameo_create_diagram", type="BDD", name="Structure", parent_id=pkg)
        self.assertIn(dgm, call("cameo_list_diagrams")["items"])
        shapes = [call("cameo_add_to_diagram", diagram_id=dgm["id"], element_id=e, x=x, y=y)
                  for e, x, y in ((vehicle, 100, 50), (car, 100, 300), (engine, 500, 50))]
        paths = [call("cameo_add_diagram_path", diagram_id=dgm["id"], relationship_id=r["id"]) for r in (gen, comp)]
        by_id = lambda items: sorted(items, key=lambda i: i["id"])  # noqa: E731
        self.assertEqual(call("cameo_get_diagram", diagram_id=dgm["id"]),
                         {**dgm, "shapes": by_id(shapes), "paths": by_id(paths)})
        self.assert_tool_error(client.call_tool("cameo_add_to_diagram", {"diagram_id": dgm["id"], "element_id": car, "x": 0, "y": 0, **call.meant}),
                               "ALREADY_ON_DIAGRAM", {"element_id": car, "presentation_id": shapes[1]["id"]})
        call("cameo_delete_element", id=pkg, allow_write=True, preview_token=call("cameo_delete_element", id=pkg)["preview_token"])
        self.assert_tool_error(client.call_tool("cameo_get_diagram", {"diagram_id": dgm["id"]}), "DIAGRAM_NOT_FOUND",
                               {"id": dgm["id"]})

    # ---- version 3 servers (contract 5.5.8)
    @needs_api(3)
    def test_t_mcp_002_13_phase_three_arguments(self):
        stub = self.stub()
        client = self.server(stub.port)
        for tool, args in PHASE3_CALLS + [
                ("cameo_set_specification", {"id": "a/b", "properties": {"zzz": [1, None]}, "name": 5}),
                ("cameo_apply_stereotype", {"id": "é"}), ("cameo_set_transition", {"id": "t", "triggers": [{"kind": 1}]}),
                ("cameo_get_containment_tree", {"depth": -1, "extra": 1}), ("cameo_save_project", {"allow_write": "yes"})]:
            with self.subTest(tool=tool, args=args):
                del stub.seen[:]
                self.assert_tool_ok(client.call_tool(tool, args))
                (sent,) = [s for s in stub.seen if s.raw_path != "/api/v1/capabilities"]
                method, template = TOOLS[tool][2][0]
                body = dict(args)
                path = template.replace("{id}", quote(body.pop("id"), safe="")) if "{id}" in template else template
                self.assertEqual((sent.method, sent.raw_path, sent.body), (method, path, None if method == "GET" else body))
        for tool, args, field, reason in (("cameo_get_transition", {}, "id", "missing"),
                                          ("cameo_set_specification", {"id": "e", "lower": 1}, "lower", "unknown"),
                                          ("cameo_set_state_behaviors", {"id": ""}, "id", "blank")):
            with self.subTest(tool=tool, args=args):
                del stub.seen[:]
                self.assert_tool_error(client.call_tool(tool, args), "INVALID_REQUEST", {"field": field, "reason": reason})
                self.assertEqual(stub.seen, [])

    @needs_api(3)
    def test_t_mcp_002_14_phase_three_scenario_through_the_tools(self):
        _, client = self._fake_client("sysml-project")
        call = self.caller(client)
        pkg = call("cameo_create_element", type="Package", name="mcp-ph3", parent_id=call("cameo_get_project")["root_model_id"])["id"]
        req = call("cameo_create_element", type="Requirement", name="Start", parent_id=pkg)["id"]
        call("cameo_apply_stereotype", id=req, stereotype="Requirement", values={"Id": "R-1", "Text": "It shall start."})
        spec = call("cameo_set_specification", id=req, documentation="Agreed.")
        self.assertEqual(call("cameo_get_specification", id=req), spec)
        self.assertEqual((spec["documentation"], spec["stereotypes"][0]["values"]), ("Agreed.", {"Id": "R-1", "Text": "It shall start."}))
        machine = call("cameo_create_element", type="StateMachine", name="M", parent_id=pkg)["id"]
        region = call("cameo_query_elements", parent_id=machine)["items"][0]["id"]
        off, on = (call("cameo_create_element", type="State", name=n, parent_id=region)["id"] for n in ("Off", "On"))
        go = call("cameo_create_relationship", type="Transition", source_id=off, target_id=on)["id"]
        changed = call("cameo_set_transition", id=go, triggers=[{"kind": "change", "expression": "key == on"}])
        self.assertEqual(call("cameo_get_transition", id=go), changed)
        entry = call("cameo_set_state_behaviors", id=on, entry={"language": "English", "body": "pump on"})
        self.assertEqual(call("cameo_get_state_behaviors", id=on), entry)
        tree = call("cameo_get_containment_tree", root_id=machine, depth=20)
        listed = [i["name"] for i in tree["items"] if i["type"] in ("StateMachine", "Region", "State", "Transition")]
        self.assertEqual(listed, ["M", "M region", "Off", "On", "Off to On"], "behaviors and events may be listed too (D-064)")
        self.assert_tool_error(client.call_tool("cameo_save_project", {"allow_write": True, **call.meant}), "PROJECT_NOT_SAVABLE", {"reason": "no_file"})

    # ---- version 4 servers (contract 5.6.8)
    @needs_api(4)
    def test_t_mcp_002_15_phase_four_arguments(self):
        stub = self.stub()
        client = self.server(stub.port)
        for tool, args in PHASE4_CALLS + [("cameo_move_shapes", {"diagram_id": "a/b", "shapes": "all"}),
                                          ("cameo_get_diagram_image", {"diagram_id": "d", "scale": "big"}),
                                          ("cameo_layout_diagram", {"diagram_id": "d", "allow_write": "yes"}),
                                          ("cameo_set_display_settings", {"diagram_id": "d", "presentation_id": None})]:
            with self.subTest(tool=tool, args=args):
                del stub.seen[:]
                self.assert_tool_ok(client.call_tool(tool, args))
                (sent,) = [s for s in stub.seen if s.raw_path != "/api/v1/capabilities"]
                method, template = TOOLS[tool][2][0]
                body = dict(args)
                path = template.replace("{id}", quote(body.pop("diagram_id"), safe="")) if "{id}" in template else template
                self.assertEqual((sent.method, sent.raw_path, sent.body), (method, path, None if method == "GET" else body))
        for tool, args, field, reason in (("cameo_layout_diagram", {}, "diagram_id", "missing"),
                                          ("cameo_get_ui_state", {"x": 1}, "x", "unknown"),
                                          ("cameo_get_diagram_image", {"diagram_id": "d", "format": "png"}, "format", "unknown")):
            with self.subTest(tool=tool, args=args):
                del stub.seen[:]
                self.assert_tool_error(client.call_tool(tool, args), "INVALID_REQUEST", {"field": field, "reason": reason})
                self.assertEqual(stub.seen, [])

    @needs_api(4)
    def test_t_mcp_002_16_an_image_is_an_mcp_image(self):
        """B10: the picture is an image item the client can show; the text holds everything but the bytes."""
        stub = self.stub()
        client = self.server(stub.port)
        result = self.tool_result(client.call_tool(IMAGE_TOOL, {"diagram_id": "d"}))
        self.assertIs(result["isError"], False)
        self.assertEqual(result["structuredContent"], {k: v for k, v in IMAGE.items() if k != "data"})
        self.assertEqual(result["content"][1], {"type": "image", "data": IMAGE["data"], "mimeType": "image/png"})
        for broken in ({k: v for k, v in IMAGE.items() if k != "data"}, {**IMAGE, "data": None}, {**IMAGE, "format": "bmp"}):
            with self.subTest(reply=broken):
                stub.overrides["/api/v1/diagrams/{id}/image"] = lambda seen: (200, {"ok": True, "data": broken}, "application/json")
                self.assert_tool_error(client.call_tool(IMAGE_TOOL, {"diagram_id": "d"}), "PLUGIN_PROTOCOL_ERROR", {"http_status": 200})
        stub.overrides["/api/v1/diagrams/{id}/image"] = error("IMAGE_TOO_LARGE", 422, {"reason": "bytes", "limit": 1})
        self.assert_tool_error(client.call_tool(IMAGE_TOOL, {"diagram_id": "d"}), "IMAGE_TOO_LARGE", {"reason": "bytes", "limit": 1})

    @needs_api(4)
    def test_t_mcp_002_17_phase_four_scenario_through_the_tools(self):
        _, client = self._fake_client("sysml-project")
        call = self.caller(client)
        pkg = call("cameo_create_element", type="Package", name="mcp-ph4", parent_id=call("cameo_get_project")["root_model_id"])["id"]
        vehicle, car = (call("cameo_create_element", type="Block", name=n, parent_id=pkg)["id"] for n in ("Vehicle", "Car"))
        gen = call("cameo_create_relationship", type="Generalization", source_id=car, target_id=vehicle)["id"]
        dgm = call("cameo_create_diagram", type="BDD", name="Structure", parent_id=pkg)["id"]
        top, bottom = (call("cameo_add_to_diagram", diagram_id=dgm, element_id=e, x=0, y=0)["id"] for e in (vehicle, car))
        path = call("cameo_add_diagram_path", diagram_id=dgm, relationship_id=gen)["id"]
        call("cameo_move_shapes", diagram_id=dgm, shapes=[{"id": bottom, "x": 300, "y": 300}])
        self.assertIs(call("cameo_layout_diagram", diagram_id=dgm)["preview"], True)
        self.assertIs(call("cameo_layout_diagram", diagram_id=dgm, allow_write=True)["preview"], False)
        point = {"x": 500, "y": 500}
        routed = call("cameo_route_paths", diagram_id=dgm, paths=[{"id": path, "points": [point]}])
        self.assertEqual(routed["paths"][0]["points"], [point])
        self.assertEqual(call("cameo_get_diagram", diagram_id=dgm), routed)
        flag = next(s for s in call("cameo_get_display_settings", diagram_id=dgm, presentation_id=top)["settings"] if s["kind"] == "boolean")
        shown = call("cameo_set_display_settings", diagram_id=dgm, presentation_id=top, values={flag["id"]: not flag["value"]})
        self.assertEqual(call("cameo_get_display_settings", diagram_id=dgm, presentation_id=top), shown)
        image = self.tool_result(client.call_tool(IMAGE_TOOL, {"diagram_id": dgm, **call.meant}))
        self.assertEqual(base64.b64decode(image["content"][1]["data"])[:4], b"\x89PNG")
        self.assertEqual(call("cameo_remove_from_diagram", diagram_id=dgm, ids=[bottom])["removed_ids"], sorted([bottom, path]))
        self.assertIsNone(call("cameo_get_ui_state")["active_diagram"])

    @needs_api(6)
    def test_t_mcp_002_20_check_only_and_the_new_arguments_reach_the_plugin(self):
        """5.8.7: also to an older plugin, which refuses them as unknown and so writes nothing."""
        calls = [("cameo_create_relationship", {"type": "DirectedAssociation", "source_id": "a", "target_id": "b", "end_name": 1,
                                                "name": "n", "guard": None}, {}, "/api/v1/relationships"),
                 ("cameo_apply_stereotype", {"stereotype": "Block", "check_only": "maybe"}, {"id": "e/1"}, "/api/v1/elements/{id}/stereotypes"),
                 ("cameo_apply_profile", {"profile_id": "p", "check_only": True}, {"id": "e/1"}, "/api/v1/elements/{id}/profiles")]
        for api in (6, 5):
            stub = self.stub(api=api)
            client = self.server(stub.port)
            for tool, body, path, template in calls:
                with self.subTest(tool=tool, plugin=api):
                    self.assert_tool_ok(client.call_tool(tool, {**body, **path, "project_id": "q"}))
                    seen, = stub.requests_to(template)
                    self.assertEqual(seen.body, {**body, "project_id": "q"})

    @needs_api(7)
    def test_t_mcp_002_21_the_arguments_of_release_0_3_reach_the_plugin(self):
        """5.9.6: also to an older plugin, which refuses them as unknown and so writes nothing."""
        dgm = {"diagram_id": "d/1"}
        calls = [("cameo_create_relationship", {"type": "Connector", "source_id": "a", "target_id": "b", "context_id": 1, "source_part_id": "p",
                                                "target_part_id": None}, {}, "/api/v1/relationships"),
                 ("cameo_create_relationship", {"type": "ItemFlow", "source_id": "a", "target_id": "b", "conveyed_ids": "c", "connector_id": "k"}, {},
                  "/api/v1/relationships"),
                 ("cameo_add_to_diagram", {"element_id": "e", "x": 0, "y": 0, "parent_shape_id": "s"}, dgm, "/api/v1/diagrams/{id}/shapes"),
                 ("cameo_add_diagram_path", {"relationship_id": "r", "source_shape_id": "s", "target_shape_id": 2}, dgm, "/api/v1/diagrams/{id}/paths")]
        for api in (7, 6):
            stub = self.stub(api=api)
            client = self.server(stub.port)
            for tool, body, path, template in calls:
                with self.subTest(tool=tool, type=body.get("type"), plugin=api):
                    del stub.seen[:]
                    self.assert_tool_ok(client.call_tool(tool, {**body, **path, "project_id": "q"}))
                    seen, = stub.requests_to(template)
                    self.assertEqual(seen.body, {**body, "project_id": "q"})

    @needs_api(7)
    def test_t_mcp_002_22_release_0_3_scenario_through_the_tools(self):
        _, client = self._fake_client("sysml-project")
        call = self.caller(client)
        pkg = call("cameo_create_element", type="Package", name="mcp-r3", parent_id=call("cameo_get_project")["root_model_id"])["id"]
        car, axle, wheel = (call("cameo_create_element", type="Block", name=n, parent_id=pkg)["id"] for n in ("Car", "Axle", "Wheel"))
        parts = [call("cameo_create_relationship", type="Composition", source_id=a, target_id=b, part_name=n)["part_property_id"]
                 for a, b, n in ((car, axle, "front"), (car, axle, "rear"), (axle, wheel, "left"))]
        shaft = call("cameo_create_relationship", type="Connector", source_id=parts[0], target_id=parts[1], context_id=car)
        flow = call("cameo_create_relationship", type="ItemFlow", source_id=parts[0], target_id=parts[1], conveyed_ids=[wheel], connector_id=shaft["id"])
        dgm = call("cameo_create_diagram", type="IBD", name="Car inside", parent_id=car)["id"]
        front, rear = (call("cameo_add_to_diagram", diagram_id=dgm, element_id=p, x=x, y=0, width=300, height=200)["id"]
                       for p, x in ((parts[0], 0), (parts[1], 500)))
        left = call("cameo_add_to_diagram", diagram_id=dgm, element_id=parts[2], x=50, y=50, parent_shape_id=front, width=80, height=80)
        path = call("cameo_add_diagram_path", diagram_id=dgm, relationship_id=shaft["id"], source_shape_id=front)
        self.assertEqual((path["source_shape_id"], path["target_shape_id"]), (front, rear))
        moved = call("cameo_reparent_shape", diagram_id=dgm, shape_id=left["id"], parent_shape_id=rear, x=550, y=50)
        self.assertEqual(next(s for s in moved["shapes"] if s["id"] == left["id"]), {**left, "parent_shape_id": rear, "x": 550})
        self.assertEqual(call("cameo_get_diagram", diagram_id=dgm), moved)
        self.assert_tool_error(client.call_tool("cameo_reparent_shape", {"diagram_id": dgm, "shape_id": rear, "parent_shape_id": left["id"], "x": 0, "y": 0,
                                                                         **call.meant}),
                               "INVALID_SHAPE_PARENT", {"parent_shape_id": left["id"], "reason": "cycle"})
        missing, = call("cameo_check_diagram", diagram_id=dgm)["findings"]
        self.assertEqual((missing["rule"], missing["details"]["relationship_id"]), ("relationship_not_drawn", flow["id"]), "a connector's line does not show its flow")
        call("cameo_add_diagram_path", diagram_id=dgm, relationship_id=flow["id"], source_shape_id=front, target_shape_id=rear)
        self.assertEqual(call("cameo_check_diagram", diagram_id=dgm)["findings"], [], "a part in a part is no overlap")

    @needs_api(8)
    def test_t_mcp_002_23_release_0_4_scenario_through_the_tools(self):
        _, client = self._fake_client("sysml-project")
        call = self.caller(client)
        pkg = call("cameo_create_element", type="Package", name="mcp-r4", parent_id=call("cameo_get_project")["root_model_id"])["id"]
        act = call("cameo_create_element", type="Activity", name="Drive", parent_id=pkg)["id"]
        driver, car, start, steer = (call("cameo_create_element", type=t, name=n, parent_id=act)["id"] for t, n in (
            ("ActivityPartition", "Driver"), ("ActivityPartition", "Car"), ("InitialNode", "start"), ("OpaqueAction", "steer")))
        call("cameo_set_specification", id=steer, properties={"partition_ids": [car]})
        flow = call("cameo_create_relationship", type="ControlFlow", source_id=start, target_id=steer)["id"]
        dgm = call("cameo_create_diagram", type="ActivityDiagram", name="Drive", parent_id=act)["id"]
        lanes = {s["element_id"]: s for s in call("cameo_add_swimlanes", diagram_id=dgm, partition_ids=[driver, car], orientation="horizontal")["shapes"]}
        lane = lanes[car]
        inside = call("cameo_add_to_diagram", diagram_id=dgm, element_id=steer, x=lane["x"] + 20, y=lane["y"] + 60, parent_shape_id=lane["id"])
        call("cameo_add_to_diagram", diagram_id=dgm, element_id=start, x=lane["x"] + lane["width"] + 50, y=lane["y"])
        call("cameo_add_diagram_path", diagram_id=dgm, relationship_id=flow)
        self.assertEqual(inside["parent_shape_id"], lane["id"])
        self.assertEqual(call("cameo_check_diagram", diagram_id=dgm)["findings"], [], "a node in its lane is no overlap")
        self.assert_tool_error(client.call_tool("cameo_add_swimlanes", {"diagram_id": dgm, "partition_ids": [driver], **call.meant}),
                               "DIAGRAM_NOT_EMPTY", {"shape_count": 4})

    @needs_api(9)
    def test_t_mcp_002_24_release_0_5_scenario_through_the_tools(self):
        _, client = self._fake_client("sysml-project")
        call = self.caller(client)
        pkg = call("cameo_create_element", type="Package", name="mcp-r5", parent_id=call("cameo_get_project")["root_model_id"])["id"]
        a, b = (call("cameo_create_element", type="Block", name=n, parent_id=pkg)["id"] for n in ("Pump", "Tank"))
        feeds = call("cameo_create_relationship", type="Allocate", source_id=a, target_id=b, name="feeds")["id"]
        dgm = call("cameo_create_diagram", type="BDD", name="Water", parent_id=pkg)["id"]
        for element, x in ((a, 50), (b, 600)):
            call("cameo_add_to_diagram", diagram_id=dgm, element_id=element, x=x, y=50)
        line = call("cameo_add_diagram_path", diagram_id=dgm, relationship_id=feeds)["id"]
        call("cameo_set_display_settings", diagram_id=dgm, presentation_id=line, values={"SHOW_NAME": False})
        call("cameo_set_specification", id=a, documentation="It  pumps.")
        hidden, = call("cameo_check_labels", diagram_id=dgm)["findings"]
        self.assertEqual((hidden["rule"], hidden["element_id"], hidden["details"]), ("name_hidden", feeds, {"path_id": line}))
        plan = call("cameo_plan_display", diagram_id=dgm, preset="line_names_shown")
        call("cameo_set_display_batch", diagram_id=dgm, items=plan["changes"])
        call("cameo_reset_labels", diagram_id=dgm, path_ids=[line])
        self.assertEqual(call("cameo_check_labels", diagram_id=dgm)["findings"], [])
        found, = call("cameo_check_text", root_id=pkg)["findings"]
        item = {"element_id": found["element_id"], **{k: found["details"][k] for k in ("field", "expected")}, "value": found["details"]["suggestion"]}
        self.assertEqual(call("cameo_replace_texts", items=[item]), {"preview": True, "count": 1})
        call("cameo_replace_texts", items=[item], allow_write=True)
        self.assertEqual(call("cameo_check_text", root_id=pkg)["findings"], [])
        self.assert_tool_error(client.call_tool("cameo_replace_texts", {"items": [item], "allow_write": True, **call.meant}),
                               "VALUE_CHANGED", {"index": 0, "name": "documentation"})

    @needs_api(10)
    def test_t_mcp_002_25_release_0_6_scenario_through_the_tools(self):
        _, client = self._fake_client("sysml-project")
        call = self.caller(client)
        pkg = call("cameo_create_element", type="Package", name="mcp-r6", parent_id=call("cameo_get_project")["root_model_id"])["id"]
        outer = call("cameo_create_element", type="Requirement", name="Speed", parent_id=pkg)["id"]
        inner = call("cameo_create_element", type="Requirement", name="Top speed", parent_id=outer)["id"]
        rows = call("cameo_export_requirements", root_id=pkg, format="json")["data"]
        self.assertEqual([(r["element_id"], r["parent_id"]) for r in rows], [(outer, None), (inner, outer)])
        rows[1]["text"] = "=It shall reach 50 km/h."
        rows.append({"id": "B-1", "name": "Brakes", "text": "It shall stop.", "parent_id": outer})
        plan = call("cameo_plan_requirements_import", root_id=pkg, format="json", data=rows)
        self.assertEqual((plan["new_count"], plan["changed_count"], plan["same_count"], plan["problems"]), (1, 1, 1, []))
        self.assertIs(call("cameo_import_requirements", items=plan["items"])["preview"], True)
        self.assertEqual(call("cameo_plan_requirements_import", root_id=pkg, format="json", data=rows)["items"], plan["items"])
        done = call("cameo_import_requirements", items=plan["items"], allow_write=True)
        self.assertEqual((done["created_count"], done["changed_count"], done["undo_steps"]), (1, 1, 2))
        self.assertEqual(call("cameo_plan_requirements_import", root_id=pkg, format="json", data=rows)["same_count"], 3)
        data = call("cameo_export_requirements", root_id=pkg)["data"]
        self.assertIn(f"{inner},", data)
        self.assertIn(",'=It shall reach 50 km/h.,", data)
        again = call("cameo_plan_requirements_import", root_id=pkg, data=data)
        self.assertEqual((again["items"], again["problems"], again["same_count"]), ([], [], 3))
        self.assert_tool_error(client.call_tool("cameo_import_requirements", {"items": plan["items"], "allow_write": True, **call.meant}),
                               "VALUE_CHANGED", {"index": 0, "name": "text"})

    @needs_api(11)
    def test_t_mcp_002_26_snapshots_through_the_tools(self):
        _, client = self._fake_client("sysml-project")
        call = self.caller(client)
        pkg = call("cameo_create_element", type="Package", name="mcp-r7", parent_id=call("cameo_get_project")["root_model_id"])["id"]
        speed = call("cameo_create_element", type="Requirement", name="Speed", parent_id=pkg)["id"]
        old = call("cameo_create_element", type="Block", name="Old", parent_id=pkg)["id"]
        before = call("cameo_create_snapshot", root_id=pkg, label="before")["snapshot_id"]
        same = call("cameo_diff_snapshots", before_id=before)
        self.assertEqual((same["added"], same["removed"], same["changed"]), ([], [], []))
        call("cameo_set_specification", id=speed, documentation="Why.")
        call("cameo_apply_stereotype", id=speed, stereotype="Requirement", values={"Text": "It shall move."})
        token = call("cameo_delete_element", id=old)["preview_token"]
        call("cameo_delete_element", id=old, allow_write=True, preview_token=token)
        new = call("cameo_create_element", type="Block", name="New", parent_id=pkg)["id"]
        diff = call("cameo_diff_snapshots", before_id=before)
        self.assertEqual(([e["id"] for e in diff["added"]], [e["id"] for e in diff["removed"]], [e["id"] for e in diff["changed"]]), ([new], [old], [speed]))
        self.assertEqual([(c["field"], c["name"], c["after"]) for c in diff["changed"][0]["changes"]],
                         [("documentation", None, "Why."), ("tag", "Text", "It shall move.")])
        self.assertIs(call("cameo_delete_snapshot", snapshot_id=before)["deleted"], True)
        self.assertEqual(call("cameo_list_snapshots")["snapshots"], [])

    @needs_api(12)
    def test_t_mcp_002_27_tables_and_matrices_through_the_tools(self):
        _, client = self._fake_client("sysml-project")
        call = self.caller(client)
        pkg = call("cameo_create_element", type="Package", name="mcp-r6t", parent_id=call("cameo_get_project")["root_model_id"])["id"]
        speed = call("cameo_create_element", type="Requirement", name="Speed", parent_id=pkg)["id"]
        table = call("cameo_create_table", name="Overview", parent_id=pkg, types=["Requirement"], scope_ids=[pkg], columns=["text"])
        self.assertEqual(call("cameo_get_table", table_id=table["id"]), table)
        call("cameo_apply_stereotype", id=speed, stereotype="Requirement", values={"Text": "It shall move."})
        rows = call("cameo_get_table_rows", table_id=table["id"])
        self.assertEqual((rows["columns"], rows["rows"]), (table["columns"], [{"element_id": speed, "cells": ["1", "Speed", "It shall move."]}]))
        self.assert_tool_error(client.call_tool("cameo_get_table", {"table_id": pkg}), "DIAGRAM_NOT_FOUND", {"id": pkg})
        pump = call("cameo_create_element", type="Block", name="Pump", parent_id=pkg)["id"]
        link = call("cameo_create_relationship", type="Satisfy", source_id=pump, target_id=speed)["id"]
        matrix = call("cameo_create_matrix", name="Coverage", parent_id=pkg, kind="satisfy", row_scope_ids=[pkg], column_scope_ids=[pkg])
        self.assertEqual(call("cameo_get_matrix", matrix_id=matrix["id"]), matrix)
        self.assertEqual(call("cameo_get_matrix_cells", matrix_id=matrix["id"])["cells"], [{"row_id": pump, "column_id": speed, "relationship_ids": [link]}])
