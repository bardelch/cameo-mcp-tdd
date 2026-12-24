"""CL-VER-001 to -006: the checks that run in the MCP server (contract 5.7, version 5 servers).

Each check gets a clean model, which must pass without a finding, and a model with one planted defect per rule,
of which it must report exactly those.
"""
from contract_constants import (CHECK_ELEMENTS_MAX, CHECK_FIELDS, CHECK_FINDINGS_MAX, CHECK_RULES, FINDING_FIELDS, GRAPH_FIELDS,
                                GRAPH_NODE_FIELDS)
from conformance import client as http

from .base import ServerCase, fake_port, needs_api
from .stub_plugin import ELEMENT


class CheckCase(ServerCase):
    def model(self):
        """A fake plugin, a server on it, and an empty package in it."""
        self.plugin = self.fake("sysml-project")
        self.client = self.server(fake_port(self.plugin))
        self.pkg = self.make("Package", "checked", self.plugin.model.root_id)

    def post(self, path, body):
        reply = http.request(self.plugin.url, "POST", path, json_body=body).body
        self.assertIs(reply["ok"], True, reply)
        return reply["data"]

    def make(self, type_, name, parent=None):
        return self.post("/api/v1/elements", {"type": type_, "name": name, "parent_id": parent or self.pkg})["id"]

    def relate(self, type_, source, target, **more):
        return self.post("/api/v1/relationships", {"type": type_, "source_id": source, "target_id": target, **more})

    def tag(self, element, stereotype, **values):
        self.post(f"/api/v1/elements/{element}/stereotypes", {"stereotype": stereotype, "values": values})

    def requirement(self, name, number=None, text=None, parent=None):
        made = self.make("Requirement", name, parent)
        values = {k: v for k, v in (("Id", number), ("Text", text)) if v is not None}
        if values:
            self.tag(made, "Requirement", **values)
        return made

    def check(self, name, **args):
        """Run a check, test what every result must hold, and return it with its (rule, element, details) set."""
        result = self.assert_tool_ok(self.client.call_tool(f"cameo_check_{name}", args))
        self.assertEqual(set(result), set(CHECK_FIELDS))
        self.assertEqual(result["check"], name)
        rows = result["findings"]
        for row in rows:
            self.assertEqual(set(row), set(FINDING_FIELDS))
            self.assertEqual(row["severity"], CHECK_RULES[name][row["rule"]])
            self.assertIsInstance(row["message"], str)
        self.assertEqual([(r["severity"], r["rule"], r["element_id"]) for r in rows],
                         sorted((r["severity"], r["rule"], r["element_id"]) for r in rows))
        self.assertEqual(len(rows), min(result["finding_count"], CHECK_FINDINGS_MAX))
        errors = any(r["severity"] == "error" for r in rows)              # errors sort first, so a cut keeps one
        self.assertEqual(result["passed"], result["complete"] and not errors)
        return result

    def assert_findings(self, result, *expected):
        """expected: (rule, element_id) or (rule, element_id, details)"""
        key = lambda f: (f[0], f[1], str(sorted(f[2].items())))  # noqa: E731
        got = [(f["rule"], f["element_id"], f["details"]) for f in result["findings"]]
        self.assertEqual(sorted(got, key=key), sorted(((*e, {})[:3] for e in expected), key=key))

    def assert_nothing(self, name, element_id, **args):
        result = self.check(name, **args)
        self.assert_findings(result, ("nothing_to_check", element_id))
        self.assertEqual((result["passed"], result["checked_count"]), (False, 0))


class RequirementTests(CheckCase):
    @needs_api(5)
    def test_t_ver_001_01_one_defect_per_rule(self):
        self.model()
        good = "The pump shall start within 5 s."
        self.requirement("fine", "R-1", good)
        result = self.check("requirements", root_id=self.pkg)
        self.assertEqual((result["passed"], result["checked_count"], result["findings"]), (True, 1, []))
        no_id, no_text = self.requirement("no id", None, good), self.requirement("no text", "R-2")
        first, second = self.requirement("first", "R-3", good), self.requirement("second", "R-3", good)
        soft = self.requirement("soft", "R-4", "The pump starts within 5 s.")
        vague = self.requirement("vague", "R-5", "It shall be robust, user-friendly and use 5 W.")
        unmeasured = self.requirement("unmeasured", "R-6", "The pump shall start.")
        result = self.check("requirements", root_id=self.pkg)
        self.assert_findings(result, ("id_missing", no_id), ("text_missing", no_text),
                             ("id_duplicate", first, {"requirement_id": "R-3", "other_ids": [second]}),
                             ("id_duplicate", second, {"requirement_id": "R-3", "other_ids": [first]}), ("no_directive", soft),
                             ("vague_term", vague, {"term": "robust"}), ("vague_term", vague, {"term": "user friendly"}),
                             ("no_number", unmeasured))
        self.assertEqual((result["passed"], result["checked_count"]), (False, 8))
        self.assertEqual({f["element_name"] for f in result["findings"] if f["rule"] == "id_missing"}, {"no id"})

    @needs_api(5)
    def test_t_ver_001_02_whole_words_only_and_warnings_pass(self):
        self.model()
        self.requirement("words", "R-1", "The pump WILL hold 4 bar, steadfast in etching.")        # not "fast", not "etc"
        self.assertEqual(self.check("requirements", root_id=self.pkg)["findings"], [])
        soft = self.requirement("soft", "R-2", "Marshalling mustard takes 5 s.")                    # not "shall", not "must"
        result = self.check("requirements", root_id=self.pkg)
        self.assert_findings(result, ("no_directive", soft))
        self.assertIs(result["passed"], True)

    @needs_api(5)
    def test_t_ver_001_03_scope(self):
        self.model()
        self.make("Block", "not a requirement")
        self.assert_nothing("requirements", self.pkg, root_id=self.pkg)
        bad = self.requirement("outside", None, "x")
        nested = self.make("Package", "inside")
        self.assert_nothing("requirements", nested, root_id=nested)
        self.assertEqual(self.check("requirements", root_id=bad)["checked_count"], 1)              # the root itself counts


class TraceabilityTests(CheckCase):
    @needs_api(5)
    def test_t_ver_002_01_satisfied_and_verified(self):
        self.model()
        block = self.make("Block", "Pump")
        group = self.requirement("group")
        done, open_, unverified = (self.requirement(n, parent=group) for n in ("done", "open", "unverified"))
        for kind, target in (("Satisfy", done), ("Verify", done), ("Satisfy", unverified), ("Refine", open_)):
            self.relate(kind, block, target)
        self.relate("DeriveReqt", done, open_)
        result = self.check("traceability", root_id=self.pkg)
        self.assert_findings(result, ("not_satisfied", open_), ("not_verified", open_), ("not_verified", unverified))
        self.assertEqual((result["passed"], result["checked_count"]), (False, 3))                  # the group is not checked
        self.relate("Satisfy", block, open_)
        self.assertIs(self.check("traceability", root_id=self.pkg)["passed"], True)

    @needs_api(5)
    def test_t_ver_002_02_nothing_to_check(self):
        self.model()
        self.assert_nothing("traceability", self.pkg, root_id=self.pkg)


class ActivityTests(CheckCase):
    def activity(self):
        self.model()
        act = self.make("Activity", "Drive")
        return act, lambda type_, name: self.make(type_, name, act)

    def chain(self, *nodes):
        for a, b in zip(nodes, nodes[1:]):
            self.relate("ControlFlow", a, b)

    @needs_api(5)
    def test_t_ver_003_01_one_defect_per_rule(self):
        act, node = self.activity()
        start, step, choice, end = (node(*n) for n in (("InitialNode", "start"), ("OpaqueAction", "step"),
                                                       ("DecisionNode", "choice"), ("ActivityFinalNode", "end")))
        self.chain(start, step, choice, end)
        self.chain(choice, step)                                                                   # a loop is fine
        result = self.check("activity", activity_id=act)
        self.assertEqual((result["passed"], result["checked_count"], result["findings"]), (True, 4, []))
        alone, orphan, stuck = (node("OpaqueAction", n) for n in ("alone", "orphan", "stuck"))
        self.chain(orphan, step)
        self.chain(choice, stuck)
        result = self.check("activity", activity_id=act)
        self.assert_findings(result, ("unconnected", alone), ("unreachable", orphan), ("cannot_finish", stuck))
        self.assertIs(result["passed"], False)

    @needs_api(5)
    def test_t_ver_003_02_pins_belong_to_their_action(self):
        act, node = self.activity()
        start, read, write, end = (node(*n) for n in (("InitialNode", "start"), ("OpaqueAction", "read"),
                                                      ("OpaqueAction", "write"), ("ActivityFinalNode", "end")))
        self.chain(start, read)
        self.relate("ObjectFlow", self.make("OutputPin", "out", read), self.make("InputPin", "in", write))
        self.chain(write, end)
        self.assertEqual(self.check("activity", activity_id=act)["findings"], [])

    @needs_api(5)
    def test_t_ver_003_03_missing_ends_and_other_elements(self):
        act, node = self.activity()
        self.assert_nothing("activity", act, activity_id=act)
        a, b = node("OpaqueAction", "a"), node("OpaqueAction", "b")
        self.chain(a, b)
        inner = node("Activity", "nested")
        self.make("OpaqueAction", "in nested", inner)                                              # another activity's node
        self.assert_findings(self.check("activity", activity_id=act), ("no_initial_node", act), ("no_final_node", act))
        self.assert_tool_error(self.client.call_tool("cameo_check_activity", {"activity_id": self.pkg}), "NOT_APPLICABLE",
                               {"type": "Package", "name": "activity"})


class InterfaceTests(CheckCase):
    @needs_api(5)
    def test_t_ver_004_01_one_defect_per_rule(self):
        self.model()
        self.assert_nothing("interfaces", self.pkg, root_id=self.pkg)
        value = self.make("ValueType", "Volt")

        def flow(block, name, direction="in", typed=True):
            made = self.make("FlowProperty", name, block)
            if direction:
                self.tag(made, "FlowProperty", direction=direction)
            if typed:
                self.post(f"/api/v1/elements/{made}/specification", {"properties": {"type_id": value}})
            return made
        power, signal = self.make("InterfaceBlock", "Power"), self.make("InterfaceBlock", "Signal")
        flow(power, "supply")
        flow(signal, "supply", "out")                                    # the same name in another block is fine
        result = self.check("interfaces", root_id=self.pkg)
        self.assertEqual((result["passed"], result["checked_count"], result["findings"]), (True, 2, []))
        empty = self.make("InterfaceBlock", "Empty")
        aimless, untyped = flow(power, "aimless", None), flow(power, "untyped", "inout", False)
        one, two = flow(signal, "twice"), flow(signal, "twice", "out")
        nameless = flow(signal, "x")
        self.plugin.model.elements[nameless]["name"] = ""                # only a person can make one: the bridge refuses
        self.assert_findings(self.check("interfaces", root_id=self.pkg), ("no_flow_properties", empty), ("direction_missing", aimless),
                             ("type_missing", untyped), ("name_missing", nameless), ("name_duplicate", one, {"other_ids": [two]}),
                             ("name_duplicate", two, {"other_ids": [one]}))


class DiagramTests(CheckCase):
    @needs_api(5)
    def test_t_ver_005_01_one_defect_per_rule(self):
        self.model()
        a, b, c, hidden = (self.make("Block", n) for n in ("A", "B", "C", "Hidden"))
        gen = self.relate("Generalization", b, a)["id"]
        dgm = self.post("/api/v1/diagrams", {"type": "BDD", "name": "D", "parent_id": self.pkg})["id"]
        self.assert_nothing("diagram", dgm, diagram_id=dgm)
        self.assert_findings(self.check("diagram", diagram_id=dgm, expected_element_ids=[a]), ("nothing_to_check", dgm), ("element_missing", a))
        shape = lambda e, x: self.post(f"/api/v1/diagrams/{dgm}/shapes",  # noqa: E731
                                       {"element_id": e, "x": x, "y": 0, "width": 200, "height": 100})
        left = shape(a, 0)
        right = shape(b, left["x"] + left["width"])                      # touching is not overlapping
        self.post(f"/api/v1/diagrams/{dgm}/paths", {"relationship_id": gen})
        self.relate("Generalization", hidden, a)                         # its other end is not shown
        result = self.check("diagram", diagram_id=dgm, expected_element_ids=[a, gen])
        self.assertEqual((result["passed"], result["checked_count"], result["findings"]), (True, 3, []))
        other = shape(c, right["x"] + 10)
        comp = self.relate("Composition", a, c, part_name="c")["id"]
        pair = sorted((right, other), key=lambda s: s["id"])
        result = self.check("diagram", diagram_id=dgm, expected_element_ids=[hidden, a, hidden])
        self.assert_findings(result, ("element_missing", hidden), ("shapes_overlap", pair[0]["element_id"], {"shape_ids": [s["id"] for s in pair]}),
                             ("relationship_not_drawn", a, {"relationship_id": comp, "type": "Composition", "target_id": c}))
        self.assertEqual({f["element_name"] for f in result["findings"]}, {None})


class GraphTests(CheckCase):
    def graph(self, **args):
        data = self.assert_tool_ok(self.client.call_tool("cameo_get_trace_graph", args))
        self.assertEqual(set(data), set(GRAPH_FIELDS))
        for node in data["nodes"]:
            self.assertEqual(set(node), set(GRAPH_NODE_FIELDS))
        self.assertEqual(data["nodes"], sorted(data["nodes"], key=lambda n: (n["distance"], n["id"])))
        return data, {n["name"]: n["distance"] for n in data["nodes"]}

    @needs_api(5)
    def test_t_ver_006_01_walks_out_from_an_element(self):
        self.model()
        block, test = self.make("Block", "Pump"), self.make("Class", "Test")
        top, mid, low = (self.requirement(n) for n in ("top", "mid", "low"))
        rels = {n: self.relate(*r) for n, r in {"mid": ("DeriveReqt", mid, top), "low": ("DeriveReqt", low, mid),
                                               "sat": ("Satisfy", block, low), "ver": ("Verify", test, top)}.items()}
        edges = lambda *names: sorted((rels[n] for n in names), key=lambda r: r["id"])  # noqa: E731
        data, seen = self.graph(element_id=top)
        self.assertEqual(seen, {"top": 0, "mid": 1, "Test": 1, "low": 2})
        self.assertEqual((data["root_id"], data["edges"], data["truncated"]), (top, edges("mid", "ver", "low"), False))
        data, seen = self.graph(element_id=top, depth=5, types=["DeriveReqt", "Satisfy"], direction="in")
        self.assertEqual((seen, data["edges"]), ({"top": 0, "mid": 1, "low": 2, "Pump": 3}, edges("mid", "low", "sat")))
        self.assertEqual(self.graph(element_id=top, direction="out")[1], {"top": 0})
        data, _ = self.graph(element_id=top, limit=2)
        self.assertEqual((len(data["nodes"]), len(data["edges"]), data["truncated"]), (2, 1, True))
        self.assert_tool_error(self.client.call_tool("cameo_get_trace_graph", {"element_id": "nope"}), "ELEMENT_NOT_FOUND", {"id": "nope"})


class CommonTests(CheckCase):
    @needs_api(5)
    def test_t_ver_007_01_a_scope_larger_than_one_reply(self):
        self.model()
        inner = self.make("Package", "inner")
        for i in range(520):
            self.make("Requirement", f"r{i}", inner)
        result = self.check("requirements", root_id=self.pkg)
        self.assertEqual((result["complete"], result["checked_count"], result["finding_count"]), (True, 520, 1040))
        self.assertEqual(len(result["findings"]), CHECK_FINDINGS_MAX)

    @needs_api(5)
    def test_t_ver_007_02_too_much_to_check_is_never_a_pass(self):
        stub = self.stub()
        self.client = self.server(stub.port)
        reply = lambda data: (200, {"ok": True, "data": data}, "application/json")  # noqa: E731
        good = {"id": "r", "type": "Requirement", "name": "r", "documentation": None, "properties": {}, "stereotypes": [
            {"name": "Requirement", "profile": "SysML", "values": {"Id": None, "Text": "It shall take 5 s."}}]}
        root = {**ELEMENT, "id": "root", "type": "Package", "depth": 0, "child_count": CHECK_ELEMENTS_MAX + 500}

        def tree(seen):
            if seen.body["root_id"] == "root":
                return reply({"items": [root], "truncated": True})
            return reply({"items": [{**ELEMENT, "id": seen.body["root_id"], "type": "Block", "depth": 0, "child_count": 0}], "truncated": False})

        def children(seen):
            start = int(seen.body.get("cursor") or 0)
            stop = min(start + seen.body.get("limit", 100), root["child_count"])
            return reply({"items": [{**ELEMENT, "id": f"c{i}"} for i in range(start, stop)],
                          "next_cursor": str(stop) if stop < root["child_count"] else None})
        stub.overrides.update({"/api/v1/elements/tree": tree, "/api/v1/elements/query": children,
                               "/api/v1/elements/{id}/specification": lambda seen: reply(good)})
        result = self.assert_tool_ok(self.client.call_tool("cameo_check_requirements", {"root_id": "root"}))
        self.assertEqual((result["complete"], result["passed"]), (False, False))
        stub.overrides["/api/v1/elements/tree"] = lambda seen: reply({"items": [
            {**ELEMENT, "id": "root", "type": "Requirement", "depth": 0, "child_count": root["child_count"]}], "truncated": True})
        good["stereotypes"][0]["values"]["Id"] = "R-1"
        result = self.assert_tool_ok(self.client.call_tool("cameo_check_requirements", {"root_id": "root"}))
        self.assertEqual([f["severity"] for f in result["findings"] if f["severity"] == "error"], [])
        self.assertEqual((result["complete"], result["passed"]), (False, False))

    @needs_api(5)
    def test_t_ver_007_03_a_plugin_that_does_not_know_the_relationship_types(self):
        """Without this, an older plugin would make every requirement look unsatisfied."""
        stub = self.stub(api=4)
        self.client = self.server(stub.port)
        for tool, args, types in (("cameo_check_traceability", {"root_id": "r"}, ["Satisfy", "Verify"]),
                                  ("cameo_check_activity", {"activity_id": "a"}, ["ControlFlow", "ObjectFlow"])):
            with self.subTest(tool=tool):
                self.assert_tool_error(self.client.call_tool(tool, args), "PLUGIN_INCOMPATIBLE",
                                       {"plugin_api_version": 4, "missing_routes": [], "missing_relationship_types": types})
        for tool, args in (("cameo_check_requirements", {"root_id": "r"}), ("cameo_check_diagram", {"diagram_id": "d"})):
            with self.subTest(tool=tool):
                self.assert_tool_ok(self.client.call_tool(tool, args))
        status = self.assert_tool_ok(self.client.call_tool("cameo_status"))["compatibility"]
        self.assertEqual(status, self.compatibility(True, 4, set(self.ALL_ROUTES) - set(map(tuple, (
            (r["method"], r["path"]) for r in stub.capabilities["routes"])))))
        self.assertLessEqual({"cameo_check_traceability", "cameo_check_activity"}, set(status["unavailable_tools"]))

    @needs_api(5)
    def test_t_ver_007_04_arguments_and_errors(self):
        stub = self.stub()
        client = self.server(stub.port)
        for tool, args, field, reason in (
                ("cameo_check_requirements", {}, "root_id", "missing"), ("cameo_check_traceability", {"root_id": 1}, "root_id", "wrong_type"),
                ("cameo_check_interfaces", {"root_id": " "}, "root_id", "blank"), ("cameo_check_activity", {"root_id": "r"}, "root_id", "unknown"),
                ("cameo_check_diagram", {"diagram_id": "d", "expected_element_ids": "e"}, "expected_element_ids", "wrong_type"),
                ("cameo_check_diagram", {"diagram_id": "d", "expected_element_ids": ["e", 1]}, "expected_element_ids[1]", "wrong_type"),
                ("cameo_get_trace_graph", {"element_id": "e", "direction": "up"}, "direction", "not_allowed"),
                ("cameo_get_trace_graph", {"element_id": "e", "types": [""]}, "types[0]", "blank"),
                ("cameo_get_trace_graph", {"element_id": "e", "depth": 6}, "depth", "out_of_range"),
                ("cameo_get_trace_graph", {"element_id": "e", "limit": True}, "limit", "wrong_type")):
            with self.subTest(tool=tool, args=args):
                self.assert_tool_error(client.call_tool(tool, args), "INVALID_REQUEST", {"field": field, "reason": reason})
        self.assertEqual(stub.seen, [], "server-side validation must not contact the plugin")
        self.model()
        self.assert_tool_error(self.client.call_tool("cameo_check_requirements", {"root_id": "nope"}), "ELEMENT_NOT_FOUND", {"id": "nope"})
        self.assert_tool_error(self.client.call_tool("cameo_check_diagram", {"diagram_id": self.pkg}), "DIAGRAM_NOT_FOUND", {"id": self.pkg})
