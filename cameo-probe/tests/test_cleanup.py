"""The clean-up section lists and removes what probes left, and touches nothing else."""
import json
import unittest

from cameo_probe.cleanup import LOOK, REMOVE
from tests.stub_shim import StubShim
from tests.test_cli import run_cli


class CleanUpTests(unittest.TestCase):
    def setUp(self):
        self.left, self.session, self.stays, self.removals = ["__probe_a__", "__probe_b__"], False, False, 0
        self.shim = StubShim().start()
        self.addCleanup(self.shim.stop)
        self.shim.handler = self.answer

    def answer(self, body):
        if body["code"].endswith(REMOVE.code):
            self.removals += 1
            self.left = self.left if self.stays else []
        elif not body["code"].endswith(LOOK.code):
            return 200, {"ok": True, "result": '{"ok": true}'}
        return 200, {"ok": True, "result": json.dumps({"ok": True, "left": self.left, "session_open": self.session})}

    def cleanup(self, *more):
        return run_cli("cleanup", "--url", self.shim.url, *more)[:2]

    def test_without_remove_it_only_lists(self):
        code, out = self.cleanup()
        self.assertEqual((code, self.removals), (1, 0))
        self.assertIn("left: __probe_a__\n  left: __probe_b__\n  nothing removed", out)

    def test_remove(self):
        code, out = self.cleanup("--remove")
        self.assertEqual((code, self.removals), (0, 1))
        self.assertIn("removed 2", out)
        self.assertEqual(self.cleanup(), (0, "Clean-up\n  nothing left\n"))

    def test_an_open_session_is_left_alone(self):
        self.session = True
        code, out = self.cleanup("--remove")
        self.assertEqual((code, self.removals), (1, 0))
        self.assertIn("a session is open", out)

    def test_what_stays_is_reported(self):
        self.stays = True
        code, out = self.cleanup("--remove")
        self.assertEqual(code, 1)
        self.assertIn("still there: __probe_a__", out)

    def test_an_answer_that_says_nothing_is_not_clean(self):
        for reply in ({"ok": True, "result": '{"ok": true}'}, {"ok": False, "error_type": "Boom", "error_message": "no"}):
            with self.subTest(reply=reply):
                self.shim.handler = lambda body: (200, reply)
                code, out = self.cleanup("--remove")
                self.assertEqual(code, 1)
                self.assertIn("could not look", out)

    def test_only_names_of_probes_directly_under_the_root(self):
        for step in (LOOK, REMOVE):
            self.assertIn('primaryModel.getOwnedElement().findAll', step.code)
            self.assertIn('startsWith("__probe_")', step.code)
        self.assertNotIn("removeElement", LOOK.code)
        self.assertNotIn("Session(project,", LOOK.code)


if __name__ == "__main__":
    unittest.main()
