"""CL-ELM-003 Delete element, guarded: sessions, read-only elements and failures."""
from .base import PluginCase


class DeleteTests(PluginCase):
    def tree(self):
        """A package with a class and a state machine (and its region) in it."""
        pkg = self.assert_ok(self.create("Package", "P"))["id"]
        self.assert_ok(self.create("Class", "C", pkg))
        self.assert_ok(self.create("StateMachine", "M", pkg))
        return pkg

    def test_t_elm_003_09_a_preview_opens_no_session(self):
        """B1: deleting and then cancelling would lose shapes (G-006)."""
        cameo = self.launch()
        path = self.delete_path(self.tree())
        before = cameo.state()
        self.assertEqual(self.assert_ok(self.post(path, {}))["count"], 4)
        after = cameo.state()
        self.assertEqual(after["sessions"], before["sessions"])
        self.assert_untouched(before, after)

    def test_t_elm_003_10_an_element_of_a_used_profile_is_read_only(self):
        """B8: for a preview as well."""
        cameo = self.launch()
        before = cameo.state()
        for body in ({}, {"allow_write": True}):
            with self.subTest(body=body):
                self.assert_error(self.post(self.delete_path(cameo.read_only_id), body), "ELEMENT_READ_ONLY",
                                  details={"id": cameo.read_only_id})
                self.assert_untouched(before, cameo.state())

    def test_t_elm_003_11_a_delete_is_one_session_or_nothing(self):
        """B5, G-006: one undo step when it works, and no change when it fails."""
        cameo = self.launch()
        path = self.delete_path(self.tree())
        before = cameo.state()
        cameo.command("fail-edit", 1)
        self.assert_error(self.post(path, {"allow_write": True}), "INTERNAL_ERROR")
        failed = cameo.state()
        self.assertFalse(failed["fail_pending"], "the delete changed nothing")
        self.assert_untouched(before, failed)
        self.assertEqual(self.assert_ok(self.post(path, {"allow_write": True})), {"preview": False, "deleted_count": 4})
        after = cameo.state()
        new = after["sessions"][len(failed["sessions"]):]
        self.assertEqual([(s["outcome"], s["all_on_edt"]) for s in new], [("closed", True)])
        self.assertNotIn("P", self.names(after))
        self.assertEqual(cameo.command("undo")["elements"], before["elements"])
