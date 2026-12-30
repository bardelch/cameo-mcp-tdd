"""CL-REL-001 and CL-REL-002 in the fake Cameo (Phase 2, api_version 2): what the black-box suite cannot see."""
from conformance.base import declared_api
from conformance.runner import run_against

from .base import ELEMENTS, PluginCase

REL, QUERY = "/api/v1/relationships", "/api/v1/relationships/query"


class RelationshipTests(PluginCase):
    api = 2

    def relate(self, type_, source, target, part_name=None):
        body = {"type": type_, "source_id": source, "target_id": target}
        return self.post(REL, body if part_name is None else {**body, "part_name": part_name})

    def make(self, type_, name, parent_id=None):
        return self.assert_ok(self.create(type_, name, parent_id))["id"]

    def query(self, element_id, **more):
        return self.assert_ok(self.post(QUERY, {"element_id": element_id, **more}))["items"]

    def library(self, cameo):
        """The IDs of a used project's classes, by name."""
        cameo.command("library")
        children = lambda i: self.assert_ok(self.post(ELEMENTS + "/query", {"parent_id": i, "limit": 500}))["items"]  # noqa: E731
        folder = next(i["id"] for i in children(cameo.root_id) if i["name"] == "Library")
        return {i["name"]: i["id"] for i in children(folder)}

    def test_t_rel_001_12_one_session_and_one_undo_step(self):
        """B3: whatever a relationship consists of."""
        cameo = self.launch()
        pkg = self.make("Package", "P")
        whole, part = (self.make("Block", n, pkg) for n in ("Vehicle", "Engine"))
        for request in (("Generalization", whole, part), ("Composition", whole, part, "engine")):
            with self.subTest(type=request[0]):
                before = cameo.state()
                self.assert_ok(self.relate(*request))
                after = cameo.state()
                self.assertEqual(after["undo_steps"], before["undo_steps"] + 1)
                self.assertEqual(len(after["sessions"]), len(before["sessions"]) + 1)
                self.assertEqual((after["sessions"][-1]["outcome"], after["sessions"][-1]["all_on_edt"]), ("closed", True))
                self.assertEqual(cameo.command("undo")["elements"], before["elements"])

    def test_t_rel_001_13_a_failure_at_any_step_leaves_nothing(self):
        """G-006, for every change that a Composition takes."""
        cameo = self.launch()
        pkg = self.make("Package", "P")
        whole, part = (self.make("Block", n, pkg) for n in ("Vehicle", "Engine"))
        before = cameo.state()
        for step in range(1, 50):
            cameo.command("fail-edit", step)
            reply = self.relate("Composition", whole, part, "engine")
            after = cameo.command("fail-edit", 0)
            if reply.status == 200:
                self.assertGreater(step, 5, "a Composition takes more changes than that")
                return
            self.assert_error(reply, "INTERNAL_ERROR")
            self.assert_untouched(before, after)
        self.fail("no end of steps")

    def test_t_rel_001_14_what_a_composition_is_in_the_model(self):
        """B3: who owns, types and aggregates what. The whole lies in a Block, so the package is not its parent."""
        cameo = self.launch()
        pkg = self.make("Package", "P")
        outer = self.make("Block", "Outer", pkg)
        whole, part = self.make("Block", "Vehicle", outer), self.make("Block", "Engine", pkg)
        rel = self.assert_ok(self.relate("Composition", whole, part, "engine"))
        self.assertEqual(rel["parent_id"], pkg)
        state = cameo.state()
        property_, end, association = (self.named(state, n) for n in ("engine", "vehicle", "A_vehicle_engine"))
        self.assertEqual((property_["id"], association["id"]), (rel["part_property_id"], rel["id"]))
        self.assertEqual((property_["owner"], property_["typed_by"], property_["aggregation"]), (whole, part, "composite"))
        self.assertEqual((end["owner"], end["typed_by"], end["aggregation"]), (rel["id"], whole, "none"))
        self.assertEqual(sorted(association["memberEnd"]), sorted([property_["id"], end["id"]]))
        self.assertEqual(property_["stereotypes"], ["PartProperty"], "Cameo gives it that itself")
        self.assertEqual(association["stereotypes"] + end["stereotypes"], [])

    def test_t_rel_001_15_refused_before_any_session(self):
        """B4, B5, B8 and G-004: none of these refusals opens one."""
        cameo = self.launch()
        pkg = self.make("Package", "P")
        a, b = (self.make("Block", n, pkg) for n in ("A", "B"))
        actor = self.make("Actor", "Driver", pkg)
        types = {a: "Block", b: "Block", actor: "Actor"}
        self.assert_ok(self.relate("Generalization", b, a))
        before = cameo.state()
        for request, reason in ((("Generalization", a, b), "cycle"), (("Generalization", a, a), "cycle"),
                                (("Composition", a, actor, "p"), "type")):
            with self.subTest(request=request):
                self.assert_error(self.relate(*request), "INVALID_ENDPOINTS", details={
                    "type": request[0], "source_type": types[request[1]], "target_type": types[request[2]], "reason": reason})
        self.assertEqual(cameo.state()["sessions"], before["sessions"])
        self.assert_untouched(before, cameo.state())

    def test_t_rel_001_16_only_what_changes_must_be_editable(self):
        """B9: a type of a used project can be specialized and used as a part, but not changed."""
        cameo = self.launch("uml-project")
        library = self.library(cameo)
        base, other = library["Library base"], library["Library part"]
        ours = self.make("Class", "Ours")
        before = cameo.state()
        for request in (("Generalization", base, ours), ("Generalization", base, other), ("Composition", other, ours, "p")):
            with self.subTest(refused=request):
                self.assert_error(self.relate(*request), "ELEMENT_READ_ONLY", details={"id": request[1]})
        self.assertEqual(cameo.state()["sessions"], before["sessions"])
        self.assert_untouched(before, cameo.state())
        for request in (("Generalization", ours, base), ("Composition", ours, other, "p")):
            with self.subTest(accepted=request):
                self.assertEqual(self.assert_ok(self.relate(*request))["target_id"], request[2])

    def test_t_rel_001_17_a_failed_close_leaves_nothing(self):
        """G-006: whatever the failed close did with the session; the user's own last step stays."""
        cameo = self.launch()
        pkg = self.make("Package", "P")
        whole, part = (self.make("Block", n, pkg) for n in ("Vehicle", "Engine"))
        for request in (("Generalization", whole, part), ("Composition", whole, part, "engine")):
            for how in ("open", "closed", "rolled-back"):
                with self.subTest(type=request[0], session=how):
                    before = cameo.state()
                    cameo.command("fail-close", how)
                    self.assert_error(self.relate(*request), "INTERNAL_ERROR")
                    self.assert_untouched(before, cameo.state())
            self.assert_ok(self.relate(*request))

    def test_t_rel_002_06_relationships_that_somebody_drew(self):
        """CL-REL-002 B2: only Generalizations and Compositions, and the composite end is the part, in either order."""
        cameo = self.launch()
        state = cameo.command("relations")
        element = lambda n: self.named(state, n)["id"]  # noqa: E731
        for name, type_, source, target, part in (("Car", "Generalization", "Car", "Vehicle", None),
                                                  ("Vehicle", "Generalization", "Car", "Vehicle", None),
                                                  ("Whole", "Composition", "Whole", "Part", "plain part"),
                                                  ("Part block", "Composition", "Whole block", "Part block", "block part"),
                                                  ("Near", "Composition", "Far", "Near", "part first near")):
            with self.subTest(element=name):
                hits = self.query(element(name))
                if declared_api() >= 6:                                      # a plain Association counts too (CL-REL-005 B7)
                    hits = [r for r in hits if r["type"] != "Association"]
                self.assertEqual(len(hits), 1, hits)
                found = hits[0]
                self.assertEqual((found["type"], found["source_id"], found["target_id"]), (type_, element(source), element(target)))
                self.assertEqual(found["part_property_id"], part and element(part))
        self.assertEqual([r["name"] for r in self.query(element("Far"), direction="out")], ["part first"])
        for name in ("Engine", "Need", "System"):
            with self.subTest(nothing_for=name):
                self.assertEqual(self.query(element(name)), [])
        # A flow counts from version 5 on (CL-REL-004).
        self.assertEqual([(r["type"], r["source_id"], r["target_id"]) for r in self.query(element("read"))],
                         [("ControlFlow", element("read"), element("write"))] if declared_api() >= 5 else [])
        # A Transition counts from version 3 on (CL-STM-001).
        self.assertEqual([(r["type"], r["source_id"], r["target_id"]) for r in self.query(element("Off"))],
                         [("Transition", element("Off"), element("On"))] if declared_api() >= 3 else [])

    def test_the_black_box_tests_of_relationships(self):
        """Until the fake has diagrams, only these of the version 2 tests can run here."""
        for scenario in ("no-project", "uml-project", "sysml-project"):
            with self.subTest(scenario=scenario):
                cameo = self.launch(scenario)
                result = run_against(cameo.url, scenario, declared_api(), pattern="test_rel.py")
                self.assertGreater(len(result.passed), 0)
                problems = "\n".join(f"{t.id()}\n{trace}" for t, trace in result.failures + result.errors)
                self.assertEqual(problems, "", f"\n{problems}")
