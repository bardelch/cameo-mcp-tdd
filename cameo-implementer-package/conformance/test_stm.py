"""CL-STM-001, CL-STM-002, CL-TRE-001 and CL-PRJ-002 (Phase 3, api_version 3)."""
from contract_constants import RELATIONSHIP_FIELDS, TRANSITION_FIELDS, TRIGGER_FIELDS

from .base import ConformanceCase, needs

OPEN = ("uml-project", "sysml-project")
TREE, SAVE = "/api/v1/elements/tree", "/api/v1/project/save"


class MachineCase(ConformanceCase):
    def machine(self):
        """A package with a StateMachine M: start, Idle and Running in its Region."""
        pkg = self.fresh_package("stm")
        machine = self.create_ok("StateMachine", "M", pkg)["id"]
        (region,) = self.query_all(parent_id=machine)
        start = self.create_ok("InitialState", "start", region["id"])["id"]
        idle, running = (self.create_ok("State", n, region["id"])["id"] for n in ("Idle", "Running"))
        return pkg, machine, region["id"], start, idle, running

    def transition(self, source, target):
        return self.assert_ok(self.relate(type="Transition", source_id=source, target_id=target))

    def set_transition(self, element_id, **body):
        return self.post("/api/v1/transitions/" + self.quoted(element_id), body)

    def behaviors(self, state, **body):
        path = f"/api/v1/states/{self.quoted(state)}/behaviors"
        return self.post(path, body) if body else self.get(path)


class TransitionTests(MachineCase):
    @needs(*OPEN, mutates=True, api=3)
    def test_t_stm_001_01_create_a_transition(self):
        _, _, region, start, idle, running = self.machine()
        rel = self.transition(idle, running)
        self.assertEqual({k: rel[k] for k in RELATIONSHIP_FIELDS if k != "id"}, {
            "type": "Transition", "name": "Idle to Running", "parent_id": region, "source_id": idle, "target_id": running,
            "part_property_id": None})
        got = self.assert_ok(self.get("/api/v1/transitions/" + self.quoted(rel["id"])))
        self.assertEqual(set(got), set(TRANSITION_FIELDS))
        self.assertEqual(got, {"id": rel["id"], "name": "Idle to Running", "source_id": idle, "target_id": running,
                               "triggers": [], "guard": None, "effect": None})
        self.assertEqual(self.transition(start, idle)["name"], "start to Idle")
        self.assertEqual(self.transition(running, running)["name"], "Running to Running")
        self.assertEqual(self.pages("/api/v1/relationships/query", {"element_id": running, "direction": "in", "type": "Transition", "limit": 1})[0]["type"],
                         "Transition")

    @needs(*OPEN, mutates=True, api=3)
    def test_t_stm_001_02_ends_that_cannot_be_joined(self):
        pkg, machine, _, start, idle, _ = self.machine()
        other = self.create_ok("Region", "second", machine)["id"]
        far = self.create_ok("State", "Far", other)["id"]
        for source, target, types, reason in ((idle, start, ("State", "Pseudostate"), "type"), (idle, pkg, ("State", "Package"), "type"),
                                              (idle, far, ("State", "State"), "region")):
            with self.subTest(reason=reason, types=types):
                self.assert_error(self.relate(type="Transition", source_id=source, target_id=target), "INVALID_ENDPOINTS", details={
                    "type": "Transition", "source_type": types[0], "target_type": types[1], "reason": reason})

    @needs(*OPEN, mutates=True, api=3, on="runnable_text")
    def test_t_stm_001_03_triggers_guard_and_effect(self):
        pkg, _, _, _, idle, running = self.machine()
        signal = self.create_ok("Signal", "Go", pkg)["id"]
        rel = self.transition(idle, running)["id"]
        got = self.assert_ok(self.set_transition(rel, guard="fuel > 0", effect={"language": "English", "body": "start pump"}, triggers=[
            {"kind": "signal", "signal_id": signal}, {"kind": "change", "expression": "key == on", "name": "key turned"}]))
        for trigger in got["triggers"]:
            self.assertEqual(set(trigger), set(TRIGGER_FIELDS))
        self.assertEqual(got["triggers"], [
            {"kind": "signal", "name": "Go", "signal_id": signal, "expression": None},
            {"kind": "change", "name": "key turned", "signal_id": None, "expression": "key == on"}])
        self.assertEqual((got["guard"], got["effect"]), ("fuel > 0", {"language": "English", "body": "start pump"}))
        self.assertEqual(self.assert_ok(self.get("/api/v1/transitions/" + self.quoted(rel))), got)
        after = self.assert_ok(self.set_transition(rel, triggers=[{"kind": "time", "expression": "after 5 s"}]))
        self.assertEqual([t["name"] for t in after["triggers"]], ["after 5 s"], "triggers are replaced, not added")
        self.assertEqual(after["guard"], "fuel > 0", "absent fields must not change")
        cleared = self.assert_ok(self.set_transition(rel, triggers=[], guard=None, effect=None))
        self.assertEqual((cleared["triggers"], cleared["guard"], cleared["effect"]), ([], None, None))

    @needs(*OPEN, mutates=True, api=3, on="runnable_text")
    def test_t_stm_001_06_an_old_guard_is_deleted(self):
        pkg, _, _, _, idle, running = self.machine()
        rel = self.transition(idle, running)["id"]
        for guard, most in (("a > 0", 1), ("b > 0", 1), (None, 0)):
            self.assert_ok(self.set_transition(rel, guard=guard))
            items = self.assert_ok(self.post("/api/v1/elements/tree", {"root_id": pkg, "depth": 10}))["items"]
            self.assertLessEqual(sum(i["type"] == "Constraint" for i in items), most, f"after setting the guard to {guard!r}")

    @needs(*OPEN, mutates=True, api=3, on="runnable_text")
    def test_t_stm_001_04_refused_changes(self):
        pkg, _, _, _, idle, running = self.machine()
        rel = self.transition(idle, running)["id"]
        for signal, reason in (("nope", "not_found"), (idle, "wrong_element_type")):
            self.assert_error(self.set_transition(rel, guard="g", triggers=[{"kind": "signal", "signal_id": signal}]), "INVALID_VALUE",
                              details={"name": "triggers[0].signal_id", "reason": reason})
        self.assertIsNone(self.assert_ok(self.get("/api/v1/transitions/" + self.quoted(rel)))["guard"])
        self.assert_error(self.set_transition(idle, guard="g"), "NOT_APPLICABLE", details={"type": "State", "name": "transition"})
        self.assert_error(self.get("/api/v1/transitions/nope"), "ELEMENT_NOT_FOUND", details={"id": "nope"})

    @needs(api=3)
    def test_t_stm_001_05_invalid_requests(self):
        t = lambda **trigger: {"triggers": [trigger]}  # noqa: E731
        cases = [
            ({}, {"reason": "nothing_to_set"}), ({"trigger": 1}, {"field": "trigger", "reason": "unknown"}),
            ({"triggers": None}, {"field": "triggers", "reason": "wrong_type"}), ({"triggers": ["x"]}, {"field": "triggers[0]", "reason": "wrong_type"}),
            (t(), {"field": "triggers[0].kind", "reason": "missing"}), (t(kind="call"), {"field": "triggers[0].kind", "reason": "not_allowed"}),
            (t(kind="signal"), {"field": "triggers[0].signal_id", "reason": "missing"}),
            (t(kind="time", expression=" "), {"field": "triggers[0].expression", "reason": "blank"}),
            (t(kind="change", expression="e", signal_id="s"), {"field": "triggers[0].signal_id", "reason": "not_allowed"}),
            (t(kind="change", expression="e", name=""), {"field": "triggers[0].name", "reason": "blank"}),
            ({"guard": ""}, {"field": "guard", "reason": "blank"}), ({"effect": "x"}, {"field": "effect", "reason": "wrong_type"}),
            ({"effect": {"body": "b"}}, {"field": "effect.language", "reason": "missing"}),
        ]
        for body, details in cases:
            with self.subTest(body=body):
                self.assert_error(self.set_transition("any", **body), "INVALID_REQUEST", details=details)


class BehaviorTests(MachineCase):
    @needs(*OPEN, mutates=True, api=3, on="runnable_text")
    def test_t_stm_002_01_entry_do_and_exit(self):
        idle = self.machine()[4]
        self.assertEqual(self.assert_ok(self.behaviors(idle)), {"id": idle, "entry": None, "do": None, "exit": None})
        code = {"language": "English", "body": "close valve"}
        got = self.assert_ok(self.behaviors(idle, entry=code, do={"language": "English", "body": "wait"}))
        self.assertEqual(got["entry"], {"name": "Idle entry", **code})
        got = self.assert_ok(self.behaviors(idle, exit=code, do=None))
        self.assertEqual(got, {"id": idle, "entry": {"name": "Idle entry", **code}, "do": None, "exit": {"name": "Idle exit", **code}})
        self.assertEqual(self.assert_ok(self.behaviors(idle)), got)

    @needs(*OPEN, mutates=True, api=3)
    def test_t_stm_002_02_only_states_have_behaviors(self):
        start = self.machine()[3]
        self.assert_error(self.behaviors(start), "NOT_APPLICABLE", details={"type": "Pseudostate", "name": "behaviors"})
        self.assert_error(self.behaviors("nope", entry=None), "ELEMENT_NOT_FOUND", details={"id": "nope"})

    @needs(api=3)
    def test_t_stm_002_03_invalid_requests(self):
        for body, details in (({"during": None}, {"field": "during", "reason": "unknown"}),
                              ({"entry": {"language": "L", "body": 1}}, {"field": "entry.body", "reason": "wrong_type"}),
                              ({"exit": {"language": "L", "body": "b", "x": 1}}, {"field": "exit.x", "reason": "unknown"})):
            with self.subTest(body=body):
                self.assert_error(self.behaviors("any", **body), "INVALID_REQUEST", details=details)
        self.assert_error(self.post("/api/v1/states/any/behaviors", {}), "INVALID_REQUEST", details={"reason": "nothing_to_set"})


class TreeTests(MachineCase):
    @needs(*OPEN, mutates=True, api=3)
    def test_t_tre_001_01_depth_and_order(self):
        pkg = self.fresh_package("tre")
        a = self.create_ok("Package", "a", pkg)["id"]
        b = self.create_ok("Class", "b", pkg)["id"]
        a1 = self.create_ok("Package", "a1", a)["id"]
        self.create_ok("Class", "deep", a1)
        for body, expected in (({"depth": 1}, [(pkg, 0, 2), (a, 1, 1), (b, 1, 0)]),
                               ({}, [(pkg, 0, 2), (a, 1, 1), (a1, 2, 1), (b, 1, 0)])):
            with self.subTest(body=body):
                data = self.assert_ok(self.post(TREE, {"root_id": pkg, **body}))
                self.assertIs(data["truncated"], False)
                self.assertEqual([(i["id"], i["depth"], i["child_count"]) for i in data["items"]], expected)
        for item in data["items"]:
            element = self.assert_ok(self.get_element(item["id"]))
            self.assertEqual({k: item[k] for k in element}, element)
        cut = self.assert_ok(self.post(TREE, {"root_id": pkg, "limit": 2}))
        self.assertEqual((cut["truncated"], [i["id"] for i in cut["items"]]), (True, [pkg, a]))

    @needs(api=3)
    def test_t_tre_001_02_invalid_requests(self):
        for body, field, reason in (({}, "root_id", "missing"), ({"root_id": "r", "depth": 0}, "depth", "out_of_range"),
                                    ({"root_id": "r", "depth": "2"}, "depth", "wrong_type"), ({"root_id": "r", "limit": 501}, "limit", "out_of_range")):
            with self.subTest(body=body):
                self.assert_error(self.post(TREE, body), "INVALID_REQUEST", details={"field": field, "reason": reason})

    @needs(*OPEN, api=3)
    def test_t_tre_001_03_unknown_root(self):
        self.assert_error(self.post(TREE, {"root_id": "nope"}), "ELEMENT_NOT_FOUND", details={"id": "nope"})


class SaveTests(ConformanceCase):
    def file_path(self):
        return self.assert_ok(self.get("/api/v1/project"))["file_path"]

    @needs(*OPEN, mutates=True, api=3, on="save_project")
    def test_t_prj_002_01_a_project_without_a_file_cannot_be_saved(self):
        if self.file_path() is not None:
            self.skipTest("this project has a file")
        for body in ({}, {"allow_write": True}):
            self.assert_error(self.post(SAVE, body), "PROJECT_NOT_SAVABLE", details={"reason": "no_file"})

    @needs(*OPEN, mutates=True, api=3, on="save_project")
    def test_t_prj_002_02_preview_then_save(self):
        path = self.file_path()
        if path is None:
            self.skipTest("this project has no file")
        self.fresh_package("save")
        preview = {"preview": True, "saved": False, "file_path": path, "unsaved_changes": True}
        for body in ({}, {"allow_write": False}):
            self.assertEqual(self.assert_ok(self.post(SAVE, body)), preview)
        self.assertEqual(self.assert_ok(self.post(SAVE, {"allow_write": True})),
                         {"preview": False, "saved": True, "file_path": path, "unsaved_changes": False})
        self.assertIs(self.assert_ok(self.post(SAVE, {}))["unsaved_changes"], False)

    @needs(api=3)
    def test_t_prj_002_03_invalid_requests(self):
        for body, field, reason in (({"allow_write": "true"}, "allow_write", "wrong_type"), ({"path": "x"}, "path", "unknown")):
            with self.subTest(body=body):
                self.assert_error(self.post(SAVE, body), "INVALID_REQUEST", details={"field": field, "reason": reason})


class PhaseThreeEndToEnd(MachineCase):
    @needs("sysml-project", mutates=True, api=3, on="runnable_text")
    def test_t_ph3_001_requirement_and_state_machine(self):
        """The Phase 3 exit scenario (contract 5.1), without the save."""
        pkg, _, _, start, idle, running = self.machine()
        req = self.create_ok("Requirement", "Start", pkg)["id"]
        self.assert_ok(self.stereotype(req, stereotype="Requirement", values={"Id": "R-1", "Text": "The engine shall start."}))
        self.assert_ok(self.set_spec(req, documentation="Agreed with the customer."))
        signal = self.create_ok("Signal", "Go", pkg)["id"]
        self.transition(start, idle)
        go = self.transition(idle, running)["id"]
        self.assert_ok(self.set_transition(go, triggers=[{"kind": "signal", "signal_id": signal}]))
        self.assert_ok(self.behaviors(running, entry={"language": "English", "body": "open valve"}))
        spec = self.specification(req)
        (tags,) = [s["values"] for s in spec["stereotypes"] if s["name"] == "Requirement"]
        self.assertEqual((tags["Id"], tags["Text"], spec["documentation"]), ("R-1", "The engine shall start.", "Agreed with the customer."))
        self.assertEqual(self.assert_ok(self.get("/api/v1/transitions/" + self.quoted(go)))["triggers"][0]["signal_id"], signal)
        self.assertEqual(self.assert_ok(self.behaviors(running))["entry"]["body"], "open valve")
        self.assert_ok(self.delete(pkg, {"allow_write": True}))
        for element_id in (req, go, running):
            self.assert_error(self.get_element(element_id), "ELEMENT_NOT_FOUND")
