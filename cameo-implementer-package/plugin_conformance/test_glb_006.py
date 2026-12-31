"""G-030: a bridge that only reads."""
from contract_constants import READ_ONLY_PROPERTY, ROUTES_BY_API, STILL_SERVED_READ_ONLY, names_project
from conformance.base import declared_api

from .base import ELEMENTS, SWITCHED_ON, PluginCase


class ReadOnlyTests(PluginCase):
    def test_t_glb_006_01_nothing_can_be_changed(self):
        """Every route that could, a preview too, and also with everything of G-025 switched on. Reading goes on."""
        cameo = self.launch(jvm_args=[*SWITCHED_ON, f"-D{READ_ONLY_PROPERTY}=true"])
        before = cameo.state()
        for method, path in ROUTES_BY_API[declared_api()]:
            with self.subTest(route=f"{method} {path}"):
                reply = self.request(method, path.replace("{id}", "no-such-id"), **({"json_body": {}} if method == "POST" else {}))
                if names_project(method, path) and not path.endswith(STILL_SERVED_READ_ONLY):
                    self.assert_error(reply, "READ_ONLY_MODE", details={})
                else:
                    self.assertNotEqual(reply.status, 403, reply.body)
        self.assert_error(self.create("Class"), "READ_ONLY_MODE", details={})
        self.assert_ok(self.post(ELEMENTS + "/query", {"parent_id": cameo.root_id}))
        after = cameo.state()
        self.assertEqual((after["sessions"], after["elements"]), (before["sessions"], before["elements"]))

    def test_t_glb_006_02_only_the_word_false_allows_changes(self):
        """A typing error is on the safe side."""
        for value, may in (("false", True), ("", False), ("TRUE", False), ("yes", False), ("False", False), ("0", False)):
            with self.subTest(value=value):
                self.launch(jvm_args=[f"-D{READ_ONLY_PROPERTY}={value}"])
                reply = self.create("Class")
                self.assert_ok(reply) if may else self.assert_error(reply, "READ_ONLY_MODE", details={})
                self.doCleanups()
