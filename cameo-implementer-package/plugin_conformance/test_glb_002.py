"""G-019: a stereotype of the user's own can be a protected one too."""
from conformance.base import declared_api

from .base import PluginCase


class ProtectedStereotypeTests(PluginCase):
    def test_t_glb_002_05_a_specializing_stereotype_is_protected(self):
        """It specializes validationRule through another one, and lies in a profile of the user's."""
        cameo = self.launch()
        before = cameo.command("own-rule")
        rule = self.named(before, "Own rule")["id"]
        self.assert_error(self.create("Constraint", parent_id=rule), "PROTECTED_STEREOTYPE",
                          details={"stereotype": "houseRule", "id": rule})
        self.assert_untouched(before, cameo.state())
        self.assert_ok(self.post(self.delete_path(rule), {}))

    def test_t_glb_002_07_how_a_table_is_set_up(self):
        """D-138: also for a stereotype that specializes DiagramTable. The table itself is not read-only."""
        if declared_api() < 3:
            self.skipTest("needs api_version 3")
        cameo = self.launch()
        table = self.named(cameo.command("table", "own"), "By hand")["id"]
        before = cameo.state()
        for name in ("DiagramTable", "houseTable"):
            for values in ({}, {"columnIds": ["x"]}):
                with self.subTest(stereotype=name, values=values):
                    self.assert_error(self.post(f"/api/v1/elements/{table}/stereotypes", {"stereotype": name, "values": values}),
                                      "PROTECTED_STEREOTYPE", details={"stereotype": name, "id": None})
        self.assert_untouched(before, cameo.state())
        renamed = self.assert_ok(self.post(f"/api/v1/elements/{table}/specification", {"name": "Mine"}))
        self.assertEqual(renamed["name"], "Mine")
