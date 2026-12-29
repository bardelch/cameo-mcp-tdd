"""CL-GLB-003 A changing request names the project it is meant for (G-023)."""
import time

from conformance.base import declared_api

from .base import ELEMENTS, PluginCase


class ExpectedProjectTests(PluginCase):
    def test_t_glb_003_05_another_project_with_the_same_ids(self):
        """The dangerous case: a copy of the project has the same element IDs, so nothing else would refuse the request."""
        cameo = self.launch()
        first = self.project_id()
        package = self.assert_ok(self.create("Package", "Mine"))["id"]
        before = cameo.command("switch-project")
        second = self.assert_ok(self.get("/api/v1/project"))["project_id"]
        self.assertNotEqual(second, first)
        meant = {"project_id": first}
        requests = [(ELEMENTS, {"type": "Class", "name": "Never", "parent_id": package}), (self.delete_path(package), {}),
                    (self.delete_path(package), {"allow_write": True})]
        if declared_api() >= 2:
            requests.append(("/api/v1/relationships", {"type": "Generalization", "source_id": package, "target_id": package}))
        for path, body in requests:
            with self.subTest(path=path, body=body):
                self.assert_error(self.post(path, {**body, **meant}), "PROJECT_CHANGED", details={})
                self.assert_untouched(before, cameo.state())
        new = {"type": "Class", "name": "Meant", "parent_id": package}
        self.assert_ok(self.post(ELEMENTS, {**new, "project_id": second}))
        cameo.command("switch-project")
        self.assertEqual(self.assert_ok(self.get("/api/v1/project"))["project_id"], first, "a project keeps its ID while it is open")
        self.assert_ok(self.post(ELEMENTS, {**new, **meant}))

    def test_t_glb_003_06_a_switch_while_a_write_waits_for_its_turn(self):
        """The project must still be the right one when the write runs, not only when the request arrives."""
        cameo = self.launch()
        package = self.assert_ok(self.create("Package", "Mine"))["id"]
        for body in (None, {"allow_write": True}):
            with self.subTest(delete=body):
                cameo.command("hold-edt")
                before = self.wait_until_held("edt")
                if body is None:
                    waiting = self.start_create("Late")
                else:
                    waiting = self.start(self.delete_path(package), body)
                time.sleep(1)                      # nothing shows from outside that it has arrived and waits
                self.assertFalse(waiting.done, "it did not wait for the user interface thread")
                cameo.command("switch-project")
                cameo.command("release")
                self.assert_error(waiting.result(), "PROJECT_CHANGED", details={})
                self.assert_untouched(before, cameo.command("sync"))
                cameo.command("switch-project")
