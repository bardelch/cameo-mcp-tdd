"""CL-REL-003 and -004, CL-VAL-001 and -002: traces, flows and native validation (Phase 5, api_version 5)."""
from contract_constants import (FLOW_TYPES, MODEL_SUITES, NATIVE_FINDING_FIELDS, RELATIONSHIP_FIELDS, RELATIONSHIP_FIELDS_BY_API, SEVERITIES, SUITE_FIELDS,
                                TRACE_METACLASS, TRACE_TYPES, VALIDATION_FIELDS)

from .base import ConformanceCase, declared_api, declared_suite, declared_switches, needs

SYSML = "sysml-project"
ANY = (SYSML, "uml-project")
SUITES, RUN = "/api/v1/validation/suites/query", "/api/v1/validation/run"


class RelatedCase(ConformanceCase):
    def make(self, pkg, *pairs):
        return [self.create_ok(t, n, pkg)["id"] for t, n in pairs]

    def related(self, type_, source, target):
        return self.assert_ok(self.relate(type=type_, source_id=source, target_id=target))

    def refused(self, type_, source, target, source_type, target_type, reason):
        with self.subTest(type=type_, ends=(source_type, target_type)):
            self.assert_error(self.relate(type=type_, source_id=source, target_id=target), "INVALID_ENDPOINTS", details={
                "type": type_, "source_type": source_type, "target_type": target_type, "reason": reason})

    def goes_too(self, element_id, relationship_id):
        """Deleting the element takes the relationship; the preview says so, and nothing else goes."""
        preview = self.assert_ok(self.delete(element_id))
        self.assertEqual([w["id"] for w in preview["would_delete"]], [element_id, relationship_id])
        self.assertEqual(self.assert_ok(self.delete(element_id, {"allow_write": True}))["deleted_count"], 2)
        self.assert_error(self.get_element(relationship_id), "ELEMENT_NOT_FOUND")


class TraceTests(RelatedCase):
    @needs(SYSML, mutates=True, api=5)
    def test_t_rel_003_01_every_trace_type(self):
        pkg = self.fresh_package("trace")
        block, block2, req, req2 = self.make(pkg, ("Block", "Engine"), ("Block", "ECU"), ("Requirement", "Start"),
                                             ("Requirement", "Cold start"))
        ends = {"DeriveReqt": (req2, req), "Allocate": (block, block2), "Trace": (req, block)}
        names = {block: "Engine", block2: "ECU", req: "Start", req2: "Cold start"}
        for kind in TRACE_TYPES:
            with self.subTest(type=kind):
                source, target = ends.get(kind, (block, req))
                rel = self.related(kind, source, target)
                self.assertEqual(set(rel), set(RELATIONSHIP_FIELDS_BY_API[declared_api()]))
                self.assertEqual({k: rel[k] for k in RELATIONSHIP_FIELDS if k != "id"}, {
                    "type": kind, "name": f"{names[source]} to {names[target]}", "parent_id": pkg, "source_id": source,
                    "target_id": target, "part_property_id": None})
                element = self.assert_ok(self.get_element(rel["id"]))
                self.assertEqual(element["type"], TRACE_METACLASS)
                self.assertIn(kind, element["applied_stereotypes"])
                found = self.pages("/api/v1/relationships/query", {"element_id": target, "direction": "in", "type": kind})
                self.assertEqual(found, [rel])

    @needs(SYSML, mutates=True, api=5)
    def test_t_rel_003_02_ends_that_make_no_sense(self):
        pkg = self.fresh_package("trace")
        block, req = self.make(pkg, ("Block", "B"), ("Requirement", "R"))
        self.refused("Satisfy", req, block, "Requirement", "Block", "type")        # the wrong way round
        self.refused("Verify", block, block, "Block", "Block", "type")
        self.refused("DeriveReqt", block, req, "Block", "Requirement", "type")
        self.refused("Refine", req, block, "Requirement", "Block", "type")
        self.refused("Allocate", block, req, "Block", "Requirement", "type")
        self.refused("Trace", block, block, "Block", "Block", "cycle")
        self.assertEqual({e["type"] for e in self.query_all(parent_id=pkg)}, {"Block", "Requirement"})

    @needs(SYSML, mutates=True, api=5)
    def test_t_rel_003_03_requirements_cannot_derive_from_themselves(self):
        a, b, c = self.make(self.fresh_package("trace"), *(("Requirement", n) for n in "abc"))
        self.related("DeriveReqt", b, a)
        self.related("DeriveReqt", c, b)
        self.refused("DeriveReqt", a, a, "Requirement", "Requirement", "cycle")
        self.refused("DeriveReqt", a, c, "Requirement", "Requirement", "cycle")

    @needs("uml-project", mutates=True, api=5)
    def test_t_rel_003_04_traces_need_sysml(self):
        pkg = self.fresh_package("trace")
        a, b = self.make(pkg, ("Class", "A"), ("Class", "B"))
        for kind in TRACE_TYPES:
            self.assert_error(self.relate(type=kind, source_id=a, target_id=b), "REQUIRED_PROFILE_MISSING", details={"stereotype": kind})
        self.assertEqual(len(self.query_all(parent_id=pkg)), 2)

    @needs(SYSML, mutates=True, api=5)
    def test_t_rel_003_05_a_trace_goes_with_either_end(self):
        pkg = self.fresh_package("trace")
        for doomed in (0, 1):
            with self.subTest(deleted=("source", "target")[doomed]):
                ends = self.make(pkg, ("Block", "Engine"), ("Requirement", "Start"))
                rel = self.related("Satisfy", *ends)["id"]
                self.goes_too(ends[doomed], rel)
                self.assert_ok(self.get_element(ends[1 - doomed]))


class FlowTests(RelatedCase):
    @needs(*ANY, mutates=True, api=5)
    def test_t_rel_004_01_control_and_object_flows(self):
        activity = self.create_ok("Activity", "Drive", self.fresh_package("flow"))["id"]
        start, act, act2, end = self.make(activity, ("InitialNode", "start"), ("OpaqueAction", "read"), ("OpaqueAction", "write"),
                                          ("ActivityFinalNode", "end"))
        out, into = self.create_ok("OutputPin", "data out", act)["id"], self.create_ok("InputPin", "data in", act2)["id"]
        for kind, source, target, name in ((FLOW_TYPES[0], start, act, "start to read"), (FLOW_TYPES[0], act2, end, "write to end"),
                                           (FLOW_TYPES[1], out, into, "data out to data in")):
            with self.subTest(flow=name):
                rel = self.related(kind, source, target)
                self.assertEqual({k: rel[k] for k in RELATIONSHIP_FIELDS if k != "id"}, {
                    "type": kind, "name": name, "parent_id": activity, "source_id": source, "target_id": target, "part_property_id": None})
                self.assertEqual(self.assert_ok(self.get_element(rel["id"]))["type"], kind)

    @needs(*ANY, mutates=True, api=5)
    def test_t_rel_004_02_flows_that_uml_forbids(self):
        pkg = self.fresh_package("flow")
        one, two = self.make(pkg, ("Activity", "One"), ("Activity", "Two"))
        start, act, end = self.make(one, ("InitialNode", "s"), ("OpaqueAction", "a"), ("ActivityFinalNode", "e"))
        other, = self.make(two, ("OpaqueAction", "b"))
        self.refused("ControlFlow", act, start, "OpaqueAction", "InitialNode", "type")
        self.refused("ControlFlow", end, act, "ActivityFinalNode", "OpaqueAction", "type")
        self.refused("ObjectFlow", act, end, "OpaqueAction", "ActivityFinalNode", "type")
        self.refused("ControlFlow", act, other, "OpaqueAction", "OpaqueAction", "activity")

    @needs(*ANY, mutates=True, api=5)
    def test_t_rel_004_03_flows_go_with_their_action(self):
        activity = self.create_ok("Activity", "Drive", self.fresh_package("flow"))["id"]
        start, act = self.make(activity, ("InitialNode", "start"), ("OpaqueAction", "read"))
        rel = self.related("ControlFlow", start, act)["id"]
        self.goes_too(act, rel)
        self.assertEqual([i["id"] for i in self.query_all(parent_id=activity)], [start])


class ValidationTests(RelatedCase):
    def suites(self):
        found = self.pages(SUITES, {"limit": 1})
        self.assertTrue(found, "Cameo ships with validation suites, so the list cannot be empty")
        return found

    def run_ok(self, **body):
        data = self.assert_ok(self.post(RUN, body))
        self.assertEqual(set(data), set(VALIDATION_FIELDS))
        rank = lambda f: (-SEVERITIES.index(f["severity"]), f["element_id"] or "", f["rule_id"] or "", f["message"])  # noqa: E731
        self.assertEqual(data["findings"], sorted(data["findings"], key=rank))
        self.assertEqual(data["truncated"], data["finding_count"] > len(data["findings"]))
        for finding in data["findings"]:
            self.assertEqual(set(finding), set(NATIVE_FINDING_FIELDS))
            self.assertIn(finding["severity"], SEVERITIES)
        return data

    @needs(*ANY, api=5)
    def test_t_val_001_01_suites_are_listed(self):
        found = self.suites()
        for suite in found:
            self.assertEqual(set(suite), set(SUITE_FIELDS))
            self.assertTrue(suite["qualified_name"].endswith(suite["name"]))
        self.assertEqual([s["id"] for s in found], sorted({s["id"] for s in found}))

    @needs(*ANY, mutates=True, api=5)
    def test_t_val_002_01_a_run_reports_only_its_scope(self):
        pkg = self.fresh_package("val")
        self.make(pkg, ("Class", "Same"), ("Class", "Same"), ("Class", "Other"))
        inside = {pkg} | {e["id"] for e in self.query_all(parent_id=pkg)}
        own = self.suites()
        if MODEL_SUITES not in declared_switches():                              # then only Cameo's own can run (B5)
            own = [s for s in own if self.post(RUN, {"suite_id": s["id"], "scope_id": pkg}).status != 403]
            self.assertTrue(own, "none of the suites can run without the switch")
        for suite in own:
            with self.subTest(suite=suite["name"]):
                everything = self.run_ok(suite_id=suite["id"], scope_id=pkg)
                self.assertEqual((everything["suite_id"], everything["scope_id"]), (suite["id"], pkg))
                self.assertLessEqual({f["element_id"] for f in everything["findings"]} - {None}, inside)
                serious = self.run_ok(suite_id=suite["id"], scope_id=pkg, minimum_severity="error")
                self.assertEqual(serious["findings"], [f for f in everything["findings"] if f["severity"] in ("error", "fatal")])
                short = self.run_ok(suite_id=suite["id"], scope_id=pkg, limit=1)
                self.assertEqual(short["finding_count"], everything["finding_count"])
                self.assertEqual(short["findings"], everything["findings"][:1])

    @needs(*ANY, api=5)
    def test_t_val_002_02_unknown_suite_and_scope(self):
        self.assert_error(self.post(RUN, {"suite_id": "nope", "scope_id": "nope"}), "SUITE_NOT_FOUND", details={"suite_id": "nope"})
        own = next(s["id"] for s in self.suites() if s["id"] != declared_suite())
        self.assert_error(self.post(RUN, {"suite_id": own, "scope_id": "nope"}), "ELEMENT_NOT_FOUND", details={"id": "nope"})

    @needs(*ANY, api=5, off=MODEL_SUITES)
    def test_t_val_002_05_a_suite_of_the_model_needs_the_switch(self):
        """B5: it is listed, but its rules can hold scripts."""
        if not declared_suite():
            self.skipTest("needs a suite made by hand: set CAMEO_CONFORMANCE_SUITE_ID (see README)")
        self.assertIn(declared_suite(), [s["id"] for s in self.suites()])
        for scope in ({}, {"scope_id": "nope"}):
            self.assert_error(self.post(RUN, {"suite_id": declared_suite(), **scope}), "SWITCHED_OFF", details={"switch": MODEL_SUITES})

    @needs(api=5)
    def test_t_val_002_03_invalid_requests(self):
        ok = {"suite_id": "s"}
        for path, body, field, reason in (
                (SUITES, {"name": "x"}, "name", "unknown"), (SUITES, {"limit": 0}, "limit", "out_of_range"), (RUN, {}, "suite_id", "missing"),
                (RUN, {"suite_id": " "}, "suite_id", "blank"), (RUN, {**ok, "scope_id": None}, "scope_id", "wrong_type"),
                (RUN, {**ok, "minimum_severity": 3}, "minimum_severity", "wrong_type"),
                (RUN, {**ok, "minimum_severity": "Error"}, "minimum_severity", "not_allowed"), (RUN, {**ok, "limit": 501}, "limit", "out_of_range")):
            with self.subTest(path=path, body=body):
                self.assert_error(self.post(path, body), "INVALID_REQUEST", details={"field": field, "reason": reason})

    @needs("no-project", api=5)
    def test_t_val_002_04_no_project(self):
        for path, body in ((SUITES, {}), (RUN, {"suite_id": "s"})):
            self.assert_error(self.post(path, body), "NO_ACTIVE_PROJECT", details={})
