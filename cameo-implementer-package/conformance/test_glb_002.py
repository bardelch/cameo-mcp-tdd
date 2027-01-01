"""G-019: a client cannot make Cameo run text it supplies, by way of validation rules or customizations."""
from contract_constants import PROTECTED_EXAMPLES, REFUSED_EXAMPLES, RUNNABLE_TEXT

from .base import ConformanceCase, declared_suite, declared_switches, needs

OPEN = ("uml-project", "sysml-project")


class ProtectedStereotypeTests(ConformanceCase):
    def suite(self):
        if not declared_suite():
            self.skipTest("set CAMEO_CONFORMANCE_SUITE_ID to a hand-made validation suite with a rule in it")
        return declared_suite()

    def refused(self, resp, stereotype, element_id):
        self.assert_error(resp, "PROTECTED_STEREOTYPE", details={"stereotype": stereotype, "id": element_id})

    @needs(*OPEN, mutates=True, api=3)
    def test_t_glb_002_01_protected_stereotypes_cannot_be_applied(self):
        """Whether the stereotype would fit the element makes no difference."""
        pkg = self.fresh_package("rules")
        rule = self.create_ok("Constraint", "R", pkg)["id"]
        for element_id in (pkg, rule):
            for name in PROTECTED_EXAMPLES:
                with self.subTest(name=name, element=element_id):
                    before = self.specification(element_id)
                    self.refused(self.stereotype(element_id, stereotype=name), name, None)
                    self.assertEqual(self.specification(element_id), before)

    @needs(*OPEN, mutates=True, api=3)
    def test_t_glb_002_06_how_a_table_is_set_up_is_not_a_tag_to_set(self):
        """D-138. It fits only a diagram, and is refused all the same, with or without values."""
        pkg = self.fresh_package("tables")
        before = self.specification(pkg)
        for name in sorted(set(REFUSED_EXAMPLES) - set(PROTECTED_EXAMPLES)):
            for values in ({}, {"query": "x"}):
                with self.subTest(name=name, values=values):
                    self.refused(self.stereotype(pkg, stereotype=name, values=values), name, None)
        self.assertEqual(self.specification(pkg), before)

    @needs(*OPEN, mutates=True)
    def test_t_glb_002_02_nothing_can_be_created_in_a_suite(self):
        suite = self.suite()
        before = self.query_all(parent_id=suite)
        for kind in ("Constraint", "Package", "Class"):
            with self.subTest(kind=kind):
                self.refused(self.post("/api/v1/elements", {"type": kind, "name": "X", "parent_id": suite}),
                             "validationSuite", suite)
        self.assertEqual(self.query_all(parent_id=suite), before)

    @needs(*OPEN, mutates=True, api=2)
    def test_t_glb_002_03_nothing_can_be_related_from_a_suite(self):
        """The check comes before the one that the ends fit, so any two elements will do."""
        suite = self.suite()
        cls = self.create_ok("Class", "C", self.fresh_package("rules"))["id"]
        self.refused(self.relate(type="Generalization", source_id=suite, target_id=cls), "validationSuite", suite)
        self.refused(self.post("/api/v1/diagrams", {"type": "BDD", "name": "D", "parent_id": suite}), "validationSuite", suite)

    @needs(*OPEN, mutates=True, api=3)
    def test_t_glb_002_04_rules_cannot_be_edited_but_can_be_read(self):
        suite = self.suite()
        rules = [i for i in self.query_all(parent_id=suite) if "validationRule" in i["applied_stereotypes"]]
        self.assertTrue(rules, "the suite holds no element with validationRule")
        rule = rules[0]["id"]
        before = self.specification(rule)
        if RUNNABLE_TEXT in declared_switches():             # else that is refused first (G-025)
            self.refused(self.set_spec(rule, properties={"expression": "true"}), "validationRule", rule)
        for resp in (self.set_spec(rule, name="Renamed"), self.set_spec(rule, properties={"expression": None}),
                     self.stereotype(rule, stereotype="validationRule", values={"severity": "info"})):
            self.refused(resp, "validationRule", rule)
        self.refused(self.set_spec(suite, documentation="x"), "validationSuite", suite)
        self.assertEqual(self.specification(rule), before)
