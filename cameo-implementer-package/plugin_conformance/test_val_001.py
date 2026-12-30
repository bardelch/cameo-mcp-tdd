"""Traces, flows and Cameo's own validation in the fake Cameo (Phase 5, api_version 5): what the black-box suite cannot see."""
from contract_constants import FLOW_TYPES, MODEL_SUITES, TRACE_TYPES

from .base import ELEMENTS, SWITCHED_ON, PluginCase
from .test_elm_001 import LIMIT_S

REL, QUERY = "/api/v1/relationships", "/api/v1/relationships/query"
SUITES, RUN = "/api/v1/validation/suites/query", "/api/v1/validation/run"


class Phase5Case(PluginCase):
    api = 5

    def make(self, type_, name, parent_id=None):
        return self.assert_ok(self.create(type_, name, parent_id))["id"]

    def relate(self, type_, source, target):
        return self.post(REL, {"type": type_, "source_id": source, "target_id": target})

    def related(self, element_id):
        return self.assert_ok(self.post(QUERY, {"element_id": element_id}))["items"]


class TraceTests(Phase5Case):
    def ends(self):
        pkg = self.make("Package", "P")
        return pkg, self.make("Block", "Pump", pkg), self.make("Requirement", "Flow", pkg), self.make("Requirement", "Rate", pkg)

    def test_t_rel_003_06_what_a_trace_is_in_the_model(self):
        """B1, B2: one Abstraction from client to supplier, in one session. A part of a Block belongs to the package around it."""
        cameo = self.launch()
        pkg, pump, flow, rate = self.ends()
        inner = self.make("Block", "Inner", pump)
        for kind in TRACE_TYPES:
            source, target = {"DeriveReqt": (rate, flow), "Allocate": (inner, pump)}.get(kind, (inner, flow))
            with self.subTest(type=kind):
                before = cameo.state()
                made = self.assert_ok(self.relate(kind, source, target))
                after = self.assert_one_step(before)
                self.assertEqual(len(after["elements"]), len(before["elements"]) + 1)
                line = next(e for e in after["elements"] if e["id"] == made["id"])
                self.assertEqual((line["kind"], line["stereotypes"], line["owner"]), ("Abstraction", [kind], pkg))
                self.assertEqual((line["source"], line["target"]), ([source], [target]))

    def test_t_rel_003_07_a_failure_leaves_nothing(self):
        """G-006, at each change and at the close."""
        self.launch()
        _, pump, flow, _ = self.ends()
        self.leaves_nothing(lambda: self.relate("Satisfy", pump, flow), 4)

    def test_t_rel_003_08_refused_before_any_session(self):
        """B3 and G-004; and what the trace would be put into must be editable."""
        cameo = self.launch()
        pkg, pump, flow, rate = self.ends()
        third = self.make("Requirement", "Third", pkg)
        self.assert_ok(self.relate("DeriveReqt", rate, flow))
        self.assert_ok(self.relate("DeriveReqt", third, rate))
        cameo.command("library")
        children = lambda i: self.assert_ok(self.post(ELEMENTS + "/query", {"parent_id": i, "limit": 500}))["items"]  # noqa: E731
        folder = next(i["id"] for i in children(cameo.root_id) if i["name"] == "Library")
        base = next(i["id"] for i in children(folder) if i["name"] == "Library base")
        before = cameo.state()
        for kind, source, target, reason in (("DeriveReqt", flow, third, "cycle"), ("DeriveReqt", flow, flow, "cycle"),
                                             ("Trace", pump, pump, "cycle"), ("Satisfy", flow, rate, "type"),
                                             ("Allocate", pump, flow, "type")):
            with self.subTest(type=kind, reason=reason):
                reply = self.relate(kind, source, target)
                self.assert_error(reply, "INVALID_ENDPOINTS")
                self.assertEqual(reply.body["error"]["details"]["reason"], reason)
        self.assert_error(self.relate("Satisfy", base, flow), "ELEMENT_READ_ONLY", details={"id": base})         # CL-REL-001 B9
        self.assertEqual(cameo.state()["sessions"], before["sessions"])
        self.assert_untouched(before, cameo.state())
        self.assert_ok(self.relate("Allocate", pump, base))                       # as a target it does not change

    def test_t_rel_003_09_traces_that_somebody_drew(self):
        """CL-REL-002 B2: neither one with two clients nor an Abstraction without a stereotype is one of the six."""
        cameo = self.launch()
        state = cameo.command("traces")
        need = self.named(state, "Flow rate")["id"]
        self.assertEqual([(r["type"], r["name"]) for r in self.related(need)], [("Satisfy", "drawn by hand")])
        self.assertEqual(self.related(self.named(state, "Valve")["id"]), [])

    def test_t_rel_004_04_what_a_flow_is_in_the_model(self):
        """CL-REL-004 B1 and G-006: owned by the Activity, also when it joins pins."""
        cameo = self.launch("uml-project")
        activity = self.make("Activity", "Drive")
        one, two = (self.make("OpaqueAction", n, activity) for n in ("Start", "Stop"))
        out, into = self.make("OutputPin", "speed", one), self.make("InputPin", "wanted", two)
        for kind, source, target in zip(sorted(FLOW_TYPES), (one, out), (two, into)):
            with self.subTest(type=kind):
                before = cameo.state()
                made = self.assert_ok(self.relate(kind, source, target))
                line = next(e for e in self.assert_one_step(before)["elements"] if e["id"] == made["id"])
                self.assertEqual((line["kind"], line["owner"], line["source"], line["target"]), (kind, activity, [source], [target]))
                self.leaves_nothing(lambda: self.relate(kind, source, target), 3)  # noqa: B023


class ValidationTests(Phase5Case):
    def suites(self):
        return {s["qualified_name"]: s["id"] for s in self.assert_ok(self.post(SUITES, {"limit": 500}))["items"]}

    def run_ok(self, suite, scope, **more):
        return self.assert_ok(self.post(RUN, {"suite_id": suite, "scope_id": scope, **more}))

    def scene(self):
        """A package in which Cameo's completeness suite finds something of three severities."""
        pkg = self.make("Package", "P")
        self.cameo.command("nameless", pkg)
        return pkg

    COMPLETENESS = "UML Standard Profile::Validation Profile::UML completeness constraints"

    def test_t_val_001_02_every_suite_is_listed(self):
        """CL-VAL-001 B1: with each of the three stereotypes and one that specializes them, also while Cameo is busy."""
        cameo = self.launch()
        cameo.command("suites")
        cameo.command("hold-edt")
        self.wait_until_held("edt")
        own = "UML Standard Profile::Validation Profile::"
        self.assertLessEqual({self.COMPLETENESS, own + "Active Validation::UML Correctness", own + "System",
                              "House library::Library rules", "Company rules"}, set(self.suites()))

    def test_t_val_002_06_a_run_is_a_read(self):
        """B2, B3: no session, no undo step, no dialog (the fake stops at one), and nothing changed."""
        cameo = self.launch()
        pkg = self.scene()
        before = cameo.state()
        found = self.run_ok(self.suites()[self.COMPLETENESS], pkg)
        self.assertEqual([f["severity"] for f in found["findings"]], ["error", "warning", "info"])
        after = cameo.state()
        self.assert_untouched(before, after)
        self.assertEqual((after["sessions"], after["unsaved"]), (before["sessions"], before["unsaved"]))
        self.assertEqual(after["scripts"], [])

    def test_t_val_002_07_ignored_ones_and_ones_about_nothing(self):
        """B2: what the user told Cameo to ignore is left out; a finding can lack a rule and an element."""
        cameo = self.launch()
        pkg = self.scene()
        suite = self.suites()[self.COMPLETENESS]
        worst = self.run_ok(suite, pkg)["findings"][0]
        cameo.command("ignore", worst["element_id"])
        cameo.command("loose-finding")
        found = self.run_ok(suite, pkg)
        self.assertEqual((found["finding_count"], len(found["findings"])), (3, 3))
        self.assertEqual({**found["findings"][0], "message": ""},
                         {"severity": "fatal", "message": "", "rule_id": None, "rule_name": None, "element_id": None})
        self.assertNotIn(worst["element_id"], [f["element_id"] for f in found["findings"]])
        self.assertIsInstance(found["findings"][0]["message"], str)

    def test_t_val_002_08_scripts_of_others_run_only_with_the_switch(self):
        """B5: not from the model, nor from a used library, nor with a stereotype of the user's own."""
        for switched_on in (False, True):
            cameo = self.launch(jvm_args=SWITCHED_ON if switched_on else ())
            cameo.command("suites")
            suites = self.suites()
            self.make("Class", "Ours")
            for name, script in (("House library::Library rules", "library script"), ("Company rules", "company script")):
                with self.subTest(suite=name, switched_on=switched_on):
                    reply = self.post(RUN, {"suite_id": suites[name]})
                    if switched_on:
                        self.assert_ok(reply)
                        self.assertIn(script, cameo.state()["scripts"])
                    else:
                        self.assert_error(reply, "SWITCHED_OFF", details={"switch": MODEL_SUITES})
                        self.assertEqual(cameo.state()["scripts"], [])
            for name in (self.COMPLETENESS, "UML Standard Profile::Validation Profile::System"):
                self.assert_ok(self.post(RUN, {"suite_id": suites[name]}))

    def test_t_val_002_09_a_run_that_overruns(self):
        """B4, G-008: it ends after 25 s, and what comes later works."""
        cameo = self.launch()
        suite = self.suites()[self.COMPLETENESS]
        cameo.command("hold-edit")
        slow = self.start(RUN, {"suite_id": suite})
        self.assert_error(slow.result(), "TIMEOUT", details={"started": True})
        self.assertLess(slow.seconds, LIMIT_S)
        cameo.command("release")
        cameo.command("sync")
        self.assert_ok(self.post(RUN, {"suite_id": suite}))
