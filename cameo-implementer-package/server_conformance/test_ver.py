"""CL-VER-001 to -006: the checks that run in the MCP server (contract 5.7, version 5 servers).

Each check gets a clean model, which must pass without a finding, and a model with one planted defect per rule,
of which it must report exactly those.
"""
import json
import time

from contract_constants import (CHECK_ELEMENTS_MAX, CHECK_FIELDS, CHECK_FINDINGS_MAX, CHECK_RULES, CHECK_TIMEOUT_ENV, FINDING_FIELDS,
                                GRAPH_FIELDS, GRAPH_NODE_FIELDS, VAGUE_TERMS, names_project)
from conformance import client as http

from .base import ServerCase, fake_port, needs_api
from .stub_plugin import DIAGRAM, serve_model

REQUIREMENT = {"Requirement": {"Id": "R-1", "Text": "It shall take 5 s."}}


class CheckCase(ServerCase):
    def model(self):
        """A fake plugin, a server on it, and an empty package in it."""
        self.plugin = self.fake("sysml-project")
        self.client = self.server(fake_port(self.plugin))
        self.pkg = self.make("Package", "checked", self.plugin.model.root_id)

    def post(self, path, body):
        meant = {"project_id": self.plugin.model.project_id} if names_project("POST", path) else {}
        reply = http.request(self.plugin.url, "POST", path, json_body={**body, **meant}).body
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
        # A new Requirement already has an Id from Cameo (CL-STR-001 B6), so having none means clearing it.
        self.tag(made, "Requirement", Id=number, **({} if text is None else {"Text": text}))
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
        order = [(r["severity"], r["rule"], r["element_id"] is not None, r["element_id"] or "",
                  json.dumps(r["details"], sort_keys=True, ensure_ascii=False)) for r in rows]
        self.assertEqual(order, sorted(order))
        self.assertEqual(len(rows), min(result["finding_count"], CHECK_FINDINGS_MAX))
        errors = any(r["severity"] == "error" for r in rows)              # errors sort first, so a cut keeps one
        self.assertEqual(result["passed"], result["complete"] and not errors)
        return result

    def big_model(self, elements, specs=None, relationships=(), **env):
        """A stub that serves a model the fake could not build quickly or at all, and a server on it."""
        self.plugin = self.stub()
        serve_model(self.plugin, elements, specs, relationships)
        self.client = self.server(self.plugin.port, **env)

    def assert_findings(self, result, *expected):
        """expected: (rule, element_id) or (rule, element_id, details)"""
        key = lambda f: (f[0], str(f[1]), str(sorted(f[2].items())))  # noqa: E731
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


    @needs_api(5)
    def test_t_ver_001_04_blank_and_trimmed_ids_and_every_vague_term(self):
        good = "It shall take 5 s."
        texts = {"adequate": "adequate", "and or": "and/or", "as possible": "As possible", "tbc": "TBC", "tbd": "(TBD)", "user friendly": "user-friendly"}
        tags = {"blank": (" ", good), "none": (None, good), "same": (" R-1 ", good), "again": ("R-1", good), "case": ("r-1", good),
                "apart": ("R-2", "It must be possible, as 5 is, and it will do or not."), "empty": ("R-3", " ")}
        tags.update({f"v{i}": (f"V-{i}", f"It shall be {texts.get(t, t)} in 5 s.") for i, t in enumerate(VAGUE_TERMS)})
        self.big_model([("p", "Package", None)] + [(i, "Requirement", "p") for i in tags],
                       {i: {"Requirement": {"Id": number, "Text": text}} for i, (number, text) in tags.items()})
        self.assert_findings(self.check("requirements", root_id="p"), ("id_missing", "blank"), ("id_missing", "none"), ("text_missing", "empty"),
                             ("id_duplicate", "same", {"requirement_id": "R-1", "other_ids": ["again"]}),
                             ("id_duplicate", "again", {"requirement_id": "R-1", "other_ids": ["same"]}),
                             *(("vague_term", f"v{i}", {"term": t}) for i, t in enumerate(VAGUE_TERMS)))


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

    @needs_api(5)
    def test_t_ver_002_03_from_outside_the_scope_and_indirect_groups(self):
        self.big_model([("p", "Package", None), ("b", "Block", "p"), ("in", "Package", "p"), ("r", "Requirement", "in"),
                        ("c", "Class", "r"), ("deep", "Requirement", "c")],       # r owns no Requirement directly, so it is judged
                       None, [("s", "Satisfy", "b", "r"), ("v", "Verify", "b", "deep")])
        result = self.check("traceability", root_id="in")
        self.assert_findings(result, ("not_verified", "r"), ("not_satisfied", "deep"))
        self.assertEqual(result["checked_count"], 2)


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


    @needs_api(5)
    def test_t_ver_003_04_flows_through_elements_that_are_not_judged(self):
        """An action fed by a parameter runs, and so does what follows an event that nothing leads to."""
        flow = lambda n, a, b: (f"f{n}", "ObjectFlow", a, b)  # noqa: E731
        self.big_model([("a", "Activity", None), ("i", "InitialNode", "a"), ("x", "OpaqueAction", "a"), ("e", "FlowFinalNode", "a"),
                        ("param", "ActivityParameterNode", "a"), ("result", "ActivityParameterNode", "a"), ("fed", "OpaqueAction", "a"),
                        ("fed.in", "InputPin", "fed"), ("fed.out", "OutputPin", "fed"),
                        ("signal", "SendSignalAction", "a"), ("signal.in", "InputPin", "signal"), ("after", "OpaqueAction", "a"),
                        ("lost", "OpaqueAction", "a"), ("lost2", "OpaqueAction", "a")], None,
                       [flow(1, "i", "x"), flow(2, "x", "e"), flow(3, "param", "fed.in"), flow(4, "fed.out", "result"),
                        flow(5, "x", "signal.in"), flow(6, "signal", "after"), flow(7, "after", "e"),
                        flow(8, "lost", "lost2"), flow(9, "lost2", "lost")])
        result = self.check("activity", activity_id="a")
        self.assert_findings(result, *((rule, node) for rule in ("unreachable", "cannot_finish") for node in ("lost", "lost2")))
        self.assertEqual(result["checked_count"], 7)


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


    @needs_api(5)
    def test_t_ver_005_02_shapes_without_an_element(self):
        """A note or a picture has no element (CL-DGM-004 B1). Two such shapes and a block, all overlapping."""
        self.plugin = self.stub()
        self.client = self.server(self.plugin.port)
        shape = lambda i, element: {"id": i, "element_id": element, "x": 0, "y": 0, "width": 50, "height": 50}  # noqa: E731
        path = {"id": "p", "relationship_id": None, "source_shape_id": "s1", "target_shape_id": "s2"}
        self.plugin.overrides["/api/v1/diagrams/{id}"] = lambda seen: (200, {"ok": True, "data": {
            **DIAGRAM, "shapes": [shape("s3", "b"), shape("s2", "a"), shape("s1", None), shape("s4", None)], "paths": [path]}}, "application/json")
        result = self.check("diagram", diagram_id="d-1", expected_element_ids=["z", "a"])
        pairs = ((None, "s1", "s2"), (None, "s1", "s3"), (None, "s1", "s4"), ("a", "s2", "s3"), ("a", "s2", "s4"), ("b", "s3", "s4"))
        self.assertEqual([(f["rule"], f["element_id"], f["details"]) for f in result["findings"]],
                         [("element_missing", "z", {})] + [("shapes_overlap", e, {"shape_ids": [a, b]}) for e, a, b in pairs])
        self.assertEqual(result["checked_count"], 5)

    @needs_api(7)
    def test_t_ver_005_03_shapes_inside_shapes(self):
        """A shape overlaps what it lies in, at any depth, and that is no finding. Two shapes in one other are compared."""
        self.plugin = self.stub()
        self.client = self.server(self.plugin.port)
        shape = lambda i, outer: {"id": i, "element_id": "e-" + i, "x": 0, "y": 0, "width": 50, "height": 50, "parent_shape_id": outer}  # noqa: E731
        for shapes, pairs in (([shape("s1", None), shape("s2", "s1"), shape("s3", "s2")], []),
                              ([shape("s1", None), shape("s2", "s1"), shape("s3", "s1")], [("s2", "s3")]),
                              ([shape("s1", None), shape("s2", "s1"), shape("s3", None)], [("s1", "s3"), ("s2", "s3")]),
                              ([shape("s1", "gone"), shape("s2", "s1")], [])):
            with self.subTest(outer=[s["parent_shape_id"] for s in shapes]):
                self.plugin.overrides["/api/v1/diagrams/{id}"] = lambda seen: (200, {"ok": True, "data": {
                    **DIAGRAM, "type": "IBD", "shapes": shapes, "paths": []}}, "application/json")
                result = self.check("diagram", diagram_id="d-1")
                self.assertEqual([(f["rule"], tuple(f["details"]["shape_ids"])) for f in result["findings"]], [("shapes_overlap", p) for p in pairs])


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

    @needs_api(5)
    def test_t_ver_006_02_the_limit_and_an_empty_list_of_types(self):
        self.big_model([(i, "Class", None) for i in "abcd"], None, [("r1", "Trace", "a", "d"), ("r2", "Trace", "a", "c"), ("r3", "Trace", "c", "b"),
                                                                    ("r4", "Trace", "c", "d")])
        data, seen = self.graph(element_id="a", limit=4)                 # exactly as many as there are: nothing is left out
        self.assertEqual((seen, data["truncated"]), ({"a": 0, "c": 1, "d": 1, "b": 2}, False))
        data, seen = self.graph(element_id="a", limit=2)
        self.assertEqual((seen, [e["id"] for e in data["edges"]], data["truncated"]), ({"a": 0, "c": 1}, ["r2"], True))
        data, seen = self.graph(element_id="a", depth=1)                 # c and d are as far as it goes, so r4 was never read
        self.assertEqual((seen, [e["id"] for e in data["edges"]], data["truncated"]), ({"a": 0, "c": 1, "d": 1}, ["r1", "r2"], False))
        data, seen = self.graph(element_id="a", types=[])
        self.assertEqual((seen, data["edges"], data["truncated"]), ({"a": 0}, [], False))


class CommonTests(CheckCase):
    @needs_api(5)
    def test_t_ver_007_01_a_scope_larger_than_one_reply(self):
        self.model()
        inner = self.make("Package", "inner")
        for i in range(520):
            self.make("Requirement", f"r{i}", inner)
        result = self.check("requirements", root_id=self.pkg)
        self.assertEqual((result["complete"], result["checked_count"], result["finding_count"]), (True, 520, 520))     # each without text; Cameo gave each an Id
        self.assertEqual(len(result["findings"]), CHECK_FINDINGS_MAX)

    @needs_api(5)
    def test_t_ver_007_02_the_first_5000_elements(self):
        """5.7.4 B2: depth-first order decides which elements are read, so every server gives the same answer."""
        filler = lambda parent, start, stop: [(f"c{i}", "Class", parent) for i in range(start, stop)]  # noqa: E731
        ends = [("early", "Requirement", "root"), ("group", "Package", "root")]
        tags = {i: {"Requirement": {"Id": None, "Text": "It shall take 5 s."}} for i in ("early", "last", "beyond")}
        for total, complete, found in ((CHECK_ELEMENTS_MAX, True, ("early", "last")), (CHECK_ELEMENTS_MAX + 1, False, ("early", "last"))):
            with self.subTest(total=total):
                rows = [("root", "Package", None)] + ends + filler("group", 0, CHECK_ELEMENTS_MAX - 4) + [("last", "Requirement", "root")]
                rows += [("beyond", "Requirement", "root")][:total - CHECK_ELEMENTS_MAX]
                self.assertEqual(len(rows), total)
                self.big_model(rows, tags)
                result = self.check("requirements", root_id="root")
                self.assertEqual((result["complete"], result["checked_count"], result["passed"]), (complete, 2, False))
                self.assert_findings(result, *(("id_missing", i) for i in found))
                reads = len(self.plugin.requests_to("/api/v1/elements/tree")) + len(self.plugin.requests_to("/api/v1/elements/query"))
                self.assertLess(reads, 50, "an element with no children need not be asked for (child_count)")

    @needs_api(5)
    def test_t_ver_007_05_what_was_not_read_is_not_judged(self):
        """Beyond 5,000 elements no finding may rest on what was left out, and nothing is said to be missing."""
        big = [(f"c{i}", "Class", "root") for i in range(CHECK_ELEMENTS_MAX + 100)]
        for name, type_ in (("requirements", "Package"), ("traceability", "Requirement"), ("interfaces", "InterfaceBlock"), ("activity", "Activity")):
            with self.subTest(check=name):
                self.big_model([("root", type_, None)] + big + [("late", "Requirement", "root"), ("flow", "FlowProperty", "root")])
                result = self.check(name, **{"activity_id" if name == "activity" else "root_id": "root"})
                self.assertEqual((result["complete"], result["passed"], result["findings"]), (False, False, []))
                self.assertEqual(result["checked_count"], 1 if name == "interfaces" else 0)

    @needs_api(5)
    def test_t_ver_007_06_a_check_has_a_time_limit(self):
        """CL-MCP-003 B12: a check answers with what it has, and never calls that a pass."""
        rows = [("root", "Package", None)] + [(f"r{i}", "Requirement", "root") for i in range(40)]
        slow = "/api/v1/elements/{id}/specification"
        self.big_model(rows, {f"r{i}": {"Requirement": {"Id": f"R-{i}", "Text": "It shall take 5 s."}} for i in range(40)}, **{CHECK_TIMEOUT_ENV: "2"})
        self.plugin.delays[slow] = 0.3
        started = time.monotonic()
        result = self.check("requirements", root_id="root")
        self.assertLess(time.monotonic() - started, 4.0)
        self.assertEqual((result["complete"], result["passed"], result["findings"]), (False, False, []))
        self.assertTrue(1 <= result["checked_count"] < 40, result)
        self.plugin.delays = {"/api/v1/elements/tree": 5.0}                 # nothing was read at all
        self.assert_tool_error(self.client.call_tool("cameo_check_requirements", {"root_id": "root"}), "TIMEOUT", {"timeout_s": 2})
        self.big_model([(f"n{i}", "Class", None) for i in range(20)], None,
                       [(f"e{i}", "Trace", "n0", f"n{i}") for i in range(1, 20)], **{CHECK_TIMEOUT_ENV: "2"})
        self.plugin.delays["/api/v1/elements/{id}"] = 0.3
        data = self.assert_tool_ok(self.client.call_tool("cameo_get_trace_graph", {"element_id": "n0"}))
        self.assertIs(data["truncated"], True)
        self.assertTrue(1 <= len(data["nodes"]) < 20, data)

    @needs_api(5)
    def test_t_ver_007_07_replies_that_break_their_clause(self):
        element = {"id": "root", "type": "Requirement", "name": "r", "parent_id": None, "applied_stereotypes": [], "depth": 0, "child_count": 0}
        spec = "/api/v1/elements/{id}/specification"
        for label, path, data in (
                ("another root", "/api/v1/elements/tree", {"items": [{**element, "id": "other"}], "truncated": False}),
                ("no items", "/api/v1/elements/tree", {"items": [], "truncated": False}),
                ("no child_count", "/api/v1/elements/tree", {"items": [{k: v for k, v in element.items() if k != "child_count"}], "truncated": False}),
                ("not a list", "/api/v1/elements/tree", {"items": {}, "truncated": False}),
                ("no stereotypes", spec, {"id": "root", "properties": {}})):
            with self.subTest(case=label):
                self.big_model([("root", "Requirement", None)], {"root": REQUIREMENT})
                self.plugin.overrides[path] = lambda seen, data=data: (200, {"ok": True, "data": data}, "application/json")
                self.assert_tool_error(self.client.call_tool("cameo_check_requirements", {"root_id": "root"}),
                                       "PLUGIN_PROTOCOL_ERROR", {"http_status": 200})
        self.big_model([("n", "Class", None)])                              # a cursor that leads back to itself never ends
        self.plugin.overrides["/api/v1/relationships/query"] = lambda seen: (200, {"ok": True, "data": {"items": [], "next_cursor": "same"}}, "application/json")
        self.assert_tool_error(self.client.call_tool("cameo_get_trace_graph", {"element_id": "n"}), "PLUGIN_PROTOCOL_ERROR", {"http_status": 200})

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
