"""CL-GLB-004 What is switched off stays off (G-025, from api_version 3 on)."""
from contract_constants import RUNNABLE_TEXT, SAVE_PROJECT

from .base import needs
from .test_stm import OPEN, SAVE, MachineCase

CODE = {"language": "English", "body": "open valve"}


class SwitchTests(MachineCase):
    def refused(self, response, switch):
        self.assert_error(response, "SWITCHED_OFF", details={"switch": switch})

    @needs(*OPEN, mutates=True, api=3, off=RUNNABLE_TEXT)
    def test_t_glb_004_01_text_that_cameo_may_run_is_refused(self):
        pkg, _, _, _, idle, running = self.machine()
        signal = self.create_ok("Signal", "Go", pkg)["id"]
        rule = self.create_ok("Constraint", "R", pkg)["id"]
        go = self.transition(idle, running)["id"]
        started = [{"kind": "signal", "signal_id": signal}]
        before = self.assert_ok(self.set_transition(go, triggers=started))
        for body in ({"guard": "fuel > 0"}, {"effect": CODE}, {"triggers": [{"kind": "change", "expression": "key == on"}]},
                     {"triggers": started + [{"kind": "time", "expression": "after 5 s"}, {"kind": "change", "expression": "x"}]},
                     *({"triggers": [{"kind": "time", "expression": e}]} for e in (
                         "after delay()", "System.exit 0", "5; x", "after 5 s\nx", "after 5 s\n", "after", "5 s x", "\u0665 s"))):
            with self.subTest(transition=body):
                self.refused(self.set_transition(go, **body), RUNNABLE_TEXT)
        for slot in ("entry", "do", "exit"):
            with self.subTest(behavior=slot):
                self.refused(self.behaviors(idle, **{slot: CODE}), RUNNABLE_TEXT)
        self.refused(self.set_spec(rule, name="Renamed", properties={"expression": "p > 0"}), RUNNABLE_TEXT)
        self.refused(self.set_transition("nope", guard="g"), RUNNABLE_TEXT)            # before any look at the model
        self.assertEqual(self.assert_ok(self.get("/api/v1/transitions/" + self.quoted(go))), before)
        self.assertEqual(self.assert_ok(self.behaviors(idle)), {"id": idle, "entry": None, "do": None, "exit": None})
        self.assertEqual(self.specification(rule)["name"], "R")

    @needs(*OPEN, mutates=True, api=3, off=RUNNABLE_TEXT)
    def test_t_glb_004_02_everything_else_still_works(self):
        """Signals, plain times, and taking text away."""
        pkg, _, _, _, idle, running = self.machine()
        signal = self.create_ok("Signal", "Go", pkg)["id"]
        go = self.transition(idle, running)["id"]
        times = ["after 5 s", "at 12:30", "2 min", "1.5"]
        got = self.assert_ok(self.set_transition(go, guard=None, effect=None, triggers=[
            {"kind": "signal", "signal_id": signal}, *({"kind": "time", "expression": e} for e in times)]))
        self.assertEqual([t["expression"] for t in got["triggers"]], [None] + times)
        self.assertEqual(self.assert_ok(self.behaviors(idle, entry=None, do=None, exit=None))["entry"], None)
        rule = self.create_ok("Constraint", "R", pkg)["id"]
        self.assertEqual(self.assert_ok(self.set_spec(rule, properties={"expression": None}))["properties"], {"expression": None})

    @needs(*OPEN, api=3, off=SAVE_PROJECT)
    def test_t_glb_004_03_saving_is_refused_preview_included(self):
        for body in ({}, {"allow_write": False}, {"allow_write": True}):
            with self.subTest(body=body):
                self.refused(self.post(SAVE, body), SAVE_PROJECT)
