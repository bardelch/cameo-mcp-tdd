"""CL-STM-001, CL-STM-002, CL-PRJ-002 and G-025 in the fake Cameo (Phase 3, api_version 3): what the black-box suite cannot see."""
from conformance.base import declared_api
from contract_constants import SWITCHES_BY_API

from .base import SWITCHED_ON
from .test_spc_001 import EditingCase

RELATIONSHIPS, SAVE = "/api/v1/relationships", "/api/v1/project/save"


class MachineCase(EditingCase):
    def transition(self, element_id, **body):
        path = "/api/v1/transitions/" + self.quoted(element_id)
        return self.post(path, body) if body else self.get(path)

    def behaviors(self, element_id, **body):
        path = f"/api/v1/states/{self.quoted(element_id)}/behaviors"
        return self.post(path, body) if body else self.get(path)

    def relate(self, source, target):
        return self.post(RELATIONSHIPS, {"type": "Transition", "source_id": source, "target_id": target})

    def handmade(self):
        """The IDs in the package "Handmade", by name."""
        self.cameo.command("machine")
        found = {}

        def walk(parent):
            for item in self.assert_ok(self.post("/api/v1/elements/query", {"parent_id": parent, "limit": 500}))["items"]:
                found[item["name"]] = item["id"]
                walk(item["id"])
        walk(self.id_of("Handmade", self.cameo.root_id))
        return found

    def element(self, state, element_id):
        return next((e for e in state["elements"] if e["id"] == element_id), None)


class TransitionTests(MachineCase):
    def test_t_stm_001_07_where_everything_is(self):
        """B1 and B3, in the model itself, and in one session."""
        cameo = self.launch(jvm_args=SWITCHED_ON)
        ids = self.handmade()
        region = self.element(cameo.state(), ids["Shut"])["owner"]
        before = cameo.state()
        made = self.assert_ok(self.relate(ids["Open"], ids["Open"]))["id"]
        self.assertEqual(self.element(cameo.state(), made)["owner"], region)
        self.assert_one_step(before)
        made = self.leaves_nothing(lambda: self.relate(ids["Open"], ids["Open"]), 3)["id"]
        full = {"guard": "a > 0", "effect": {"language": "English", "body": "go"}, "triggers": [
            {"kind": "signal", "signal_id": ids["Knock"]}, {"kind": "change", "expression": "b > 0"}, {"kind": "time", "expression": "at 12:30"}]}
        before = cameo.state()
        self.assert_ok(self.transition(made, **full))
        after = self.assert_one_step(before)
        old = {e["id"] for e in before["elements"]}
        kinds = {e["kind"]: e for e in after["elements"] if e["id"] not in old}
        self.assertEqual({k: (kinds[k]["name"], kinds[k]["owner"]) for k in ("Constraint", "OpaqueBehavior", "SignalEvent", "ChangeEvent", "TimeEvent")}, {
            "Constraint": ("Open to Open guard", made), "OpaqueBehavior": ("Open to Open effect", made),
            **{k: (n, self.id_of("Handmade", cameo.root_id)) for k, n in (("SignalEvent", "Knock"), ("ChangeEvent", "b &gt; 0"), ("TimeEvent", "at 12:30"))}})
        self.assertEqual([e["name"] for e in after["elements"] if e["kind"] == "Trigger" and e["owner"] == made], ["Knock", "b &gt; 0", "at 12:30"])  # G-031
        self.assertIs(kinds["TimeEvent"]["relative"], False, "CL-STM-001 B7: at a time of day")
        after_a_while = self.assert_ok(self.relate(ids["Open"], ids["Open"]))["id"]
        self.assert_ok(self.transition(after_a_while, triggers=[{"kind": "time", "expression": "after 5 s"}]))
        self.assertEqual([e["relative"] for e in cameo.state()["elements"] if e["kind"] == "TimeEvent" and e["name"] == "after 5 s"], [True], "B7")
        self.leaves_nothing(lambda: self.transition(made, **full), 20)

    def test_t_stm_001_08_a_failure_at_any_step_keeps_the_old_ones(self):
        """G-006, when there is something to replace: triggers with their events, a guard and an effect."""
        self.launch(jvm_args=SWITCHED_ON)
        ids = self.handmade()
        self.leaves_nothing(lambda: self.transition(ids["shuts"], triggers=[{"kind": "time", "expression": "after 5 s"}], guard="c > 0"), 10)
        self.leaves_nothing(lambda: self.transition(ids["opens"], guard=None, effect=None), 2)
        for name in ("opens guard", "opens effect"):
            self.assertIsNone(self.element(self.cameo.state(), ids[name]), name)

    def test_t_stm_001_09_a_shared_event_stays(self):
        """B2: another transition still uses it."""
        cameo = self.launch()
        ids = self.handmade()
        self.assertEqual(self.assert_ok(self.transition(ids["opens"], triggers=[]))["triggers"], [])
        self.assertIsNotNone(self.element(cameo.state(), ids["Knock event"]), "the other transition uses it")
        self.assertEqual(self.assert_ok(self.transition(ids["shuts"]))["triggers"][0]["signal_id"], ids["Knock"])
        self.assert_ok(self.transition(ids["shuts"], triggers=[]))
        self.assertIsNone(self.element(cameo.state(), ids["Knock event"]), "nothing uses it any more")

    def test_t_stm_001_10_what_somebody_wrote_by_hand(self):
        """B6 and G-025: reading needs no switch; what a hand-made machine lacks is null."""
        self.launch()
        ids = self.handmade()
        opens = self.assert_ok(self.transition(ids["opens"]))
        self.assertEqual((opens["guard"], opens["effect"]), ("not locked", {"language": "Groovy", "body": "ring()"}))
        self.assertEqual(self.assert_ok(self.transition(ids["shuts"]))["triggers"], [
            {"kind": "signal", "name": "knock to shut", "signal_id": ids["Knock"], "expression": None},
            {"kind": "change", "name": "wind", "signal_id": None, "expression": "wind > 9"},
            {"kind": None, "name": "nothing yet", "signal_id": None, "expression": None}])
        self.assertEqual(self.assert_ok(self.behaviors(ids["Open"])), {
            "id": ids["Open"], "entry": {"name": "Open entry", "language": None, "body": "light(on)"},
            "do": {"name": "Wave", "language": None, "body": None}, "exit": None})
        self.assertEqual(self.assert_ok(self.transition(ids["opens"], guard=None, effect=None))["guard"], None, "nor does clearing")

    def test_t_stm_001_12_a_text_in_several_languages_is_not_replaced(self):
        """CL-SPC-001 B5, for every text a client can set: neither replaced nor cleared, and refused before any session."""
        cameo = self.launch(jvm_args=SWITCHED_ON)
        before = {e["id"] for e in cameo.state()["elements"]}
        new = [e for e in cameo.command("languages")["elements"] if e["id"] not in before]
        ids = {e["name"]: e["id"] for e in new if e["name"]}
        code, change = {"language": "English", "body": "x"}, {"kind": "change", "expression": "x"}
        cases = [(self.transition, "crossing", {"guard": "x"}, "guard"), (self.transition, "crossing", {"effect": code}, "effect"),
                 (self.transition, "crossing", {"triggers": [change]}, "triggers"), (self.transition, "crossing", {"triggers": []}, "triggers"),
                 *((self.behaviors, "From", {slot: code}, slot) for slot in ("entry", "do", "exit"))]
        cases += [(ask, name, {field: None}, field) for ask, name, _, field in cases if field != "triggers"]
        self.refused_quietly([(lambda c=c: c[0](ids[c[1]], **c[2]), "INVALID_VALUE", {"name": c[3], "reason": "several_languages"}) for c in cases])
        texts = [("rule", "expression")] + ([("flow", "guard"), ("Aim", "goal")] if declared_api() >= 6 else [])
        self.refused_quietly([(lambda n=n, p=p, v=v: self.set(ids[n], properties={p: v}), "INVALID_VALUE", {"name": p, "reason": "several_languages"})
                              for n, p in texts for v in ("x", None)])
        self.assertEqual(self.assert_ok(self.transition(ids["crossing"]))["guard"], "first text", "it can still be read")
        self.assert_ok(self.set(ids["rule"], name="renamed"))

    def test_t_stm_001_11_refused_before_any_session(self):
        """B1: any other Pseudostate is no start. Then the shared rules."""
        self.launch(jvm_args=SWITCHED_ON)
        ids = self.handmade()
        region = self.element(self.cameo.state(), ids["Shut"])["owner"]
        start = self.make("InitialState", "start", region)
        types = {"type": "Transition", "source_type": "State", "target_type": "Pseudostate", "reason": "type"}
        self.refused_quietly((
            (lambda: self.relate(ids["Shut"], start), "INVALID_ENDPOINTS", types),
            (lambda: self.relate(ids["Way out"], ids["Shut"]), "INVALID_ENDPOINTS", {**types, "source_type": "Pseudostate", "target_type": "State"}),
            (lambda: self.transition(ids["Shut"], guard="g"), "NOT_APPLICABLE", {"type": "State", "name": "transition"}),
            (lambda: self.behaviors(ids["opens"], entry=None), "NOT_APPLICABLE", {"type": "Transition", "name": "behaviors"})))

    def test_t_stm_002_04_state_behaviors_come_and_go_together(self):
        """CL-STM-002 B1: one session; a behavior that is replaced leaves nothing behind."""
        cameo = self.launch(jvm_args=SWITCHED_ON)
        ids = self.handmade()
        code = {"language": "English", "body": "x"}
        ask = lambda: self.behaviors(ids["Open"], entry=code, do=None, exit=code)  # noqa: E731
        before = cameo.state()
        self.assert_ok(ask())
        self.assert_one_step(before)
        self.leaves_nothing(ask, 3)
        owned = [(e["kind"], e["name"]) for e in cameo.state()["elements"] if e["owner"] == ids["Open"]]
        self.assertEqual(sorted(owned), [("OpaqueBehavior", "Open entry"), ("OpaqueBehavior", "Open exit")])


class SwitchTests(MachineCase):
    def test_t_glb_004_04_only_true_switches_on(self):
        """G-025: anything but exactly "true" is off."""
        for value in ("TRUE", "1", "yes", ""):
            with self.subTest(value=value):
                self.launch(jvm_args=[arg.replace("true", value) for arg in SWITCHED_ON])
                got = self.assert_ok(self.get("/api/v1/capabilities"))["switches"]
                self.assertEqual(got, dict.fromkeys(SWITCHES_BY_API[declared_api()], False))
        for i, name in enumerate(SWITCHES_BY_API[declared_api()]):
            with self.subTest(only=name):
                self.launch(jvm_args=[SWITCHED_ON[i]])
                got = self.assert_ok(self.get("/api/v1/capabilities"))["switches"]
                self.assertEqual({n for n, on in got.items() if on}, {name})


class SaveTests(MachineCase):
    def save(self, **body):
        return self.post(SAVE, body)

    def test_t_prj_002_04_a_save_is_no_session(self):
        """CL-PRJ-002 B1 and B3: on the user interface thread, without a dialog; the fake accepts nothing else."""
        cameo = self.launch(jvm_args=SWITCHED_ON)
        self.assertFalse(self.assert_ok(self.save())["unsaved_changes"])
        self.make("Class", "C")
        before = cameo.state()
        self.assertTrue(self.assert_ok(self.save())["unsaved_changes"])
        self.assertEqual(cameo.state()["saves"], [])
        self.assertFalse(self.assert_ok(self.save(allow_write=True))["unsaved_changes"])
        after = cameo.state()
        self.assertEqual((after["saves"], after["sessions"], after["unsaved"]), (["saved"], before["sessions"], False))
        self.assert_untouched(before, after)

    def test_t_prj_002_05_a_save_that_fails(self):
        """B3: Cameo says no, or throws, or somebody else is in the middle of a change."""
        cameo = self.launch(jvm_args=SWITCHED_ON)
        self.make("Class", "C")
        for how in ("false", "throws"):
            with self.subTest(how=how):
                cameo.command("fail-save", how)
                self.assert_error(self.save(allow_write=True), "INTERNAL_ERROR")
                self.assertTrue(self.assert_ok(self.save())["unsaved_changes"])
        saves = cameo.command("open-session")["saves"]
        self.assert_error(self.save(allow_write=True), "SESSION_CONFLICT", details={})
        self.assertEqual(cameo.command("close-session")["saves"], saves)

    def test_t_prj_002_06_a_project_that_cannot_be_saved(self):
        """B2: without a file getFileName() gives the project's name, says the vendor; a save would ask for one."""
        for command, reason in (("no-file", "no_file"), ("remote", "remote")):
            with self.subTest(reason=reason):
                cameo = self.launch(jvm_args=SWITCHED_ON)
                cameo.command(command)
                self._project_id = None
                for body in ({}, {"allow_write": True}):
                    self.assert_error(self.save(**body), "PROJECT_NOT_SAVABLE", details={"reason": reason})
                self.assertEqual(cameo.state()["saves"], [])
