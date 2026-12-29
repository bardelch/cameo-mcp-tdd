"""G-019: a stereotype of the user's own can be a protected one too."""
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
