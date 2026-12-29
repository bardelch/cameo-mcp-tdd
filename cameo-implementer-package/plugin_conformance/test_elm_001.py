"""CL-ELM-001 Create element: sessions, threads, failures and time limits."""
import time

from .base import PluginCase

LIMIT_S = 27   # G-008: the plugin waits at most 25 s; two more for starting the request and sending the reply
MOST_EDITS = 50


class CreateTests(PluginCase):
    def test_t_elm_001_03_a_refused_create_does_nothing(self):
        """B1, B6: no element, no undo step, no open session, whoever refuses."""
        cameo = self.launch("uml-project")
        before = cameo.state()
        for type_, code in (("Block", "REQUIRED_PROFILE_MISSING"), ("Property", "INVALID_PARENT_FOR_TYPE")):
            with self.subTest(type=type_):
                self.assert_error(self.create(type_), code)
                self.assert_untouched(before, cameo.state())

    def test_t_elm_001_18_only_sysml_s_own_stereotype_counts(self):
        """B1: Cameo's lookup gives a stereotype of any profile, such as one of the user's own named Block."""
        cameo = self.launch("uml-project")
        before = cameo.command("own-stereotype", "Block")
        self.assert_error(self.create("Block"), "REQUIRED_PROFILE_MISSING", details={"stereotype": "Block"})
        self.assert_untouched(before, cameo.state())

    def test_t_elm_001_21_a_comment_keeps_the_text(self):
        """B8: a Comment has no name, so the text it was given must not get lost."""
        cameo = self.launch()
        made = self.assert_ok(self.create("Comment", "  Check this.  "))
        self.assertIsNone(made["name"])
        (comment,) = [e for e in cameo.state()["elements"] if e["id"] == made["id"]]
        self.assertEqual(comment["body"], "  Check this.  ")

    def test_t_elm_001_22_a_read_only_parent(self):
        """B11: checked before Cameo is asked, and before anything changes."""
        cameo = self.launch()
        before = cameo.state()
        for type_ in ("Constraint", "Block"):
            with self.subTest(type=type_):
                self.assert_error(self.create(type_, parent_id=cameo.read_only_id), "ELEMENT_READ_ONLY",
                                  details={"id": cameo.read_only_id})
                self.assert_untouched(before, cameo.state())
        self.assertEqual(cameo.state()["sessions"], before["sessions"])

    def test_t_elm_001_05_a_failure_midway_leaves_nothing(self):
        """B2, G-006: whichever change of the model fails, the first, the second and so on."""
        cameo = self.launch()
        for type_ in ("Class", "Block", "StateMachine"):
            before = cameo.state()
            for n in range(1, MOST_EDITS):
                cameo.command("fail-edit", n)
                reply = self.create(type_)
                if cameo.state()["fail_pending"]:          # the create makes fewer than n changes
                    cameo.command("fail-edit", 0)
                    self.assert_ok(reply)
                    self.assertGreater(n, 1, "the create changed nothing")
                    break
                with self.subTest(type=type_, failing_change=n):
                    after = cameo.state()
                    self.assert_error(reply, "INTERNAL_ERROR")
                    self.assert_untouched(before, after)
            else:
                self.fail(f"a create of a {type_} made {MOST_EDITS} changes or more")

    def test_t_elm_001_23_a_failed_close_leaves_nothing(self):
        """G-006: whatever the failed close did with the session. An undo too many would take back the user's own last step."""
        cameo = self.launch()
        self.assert_ok(self.create("Package", "The user's own last step"))
        for how in ("open", "closed", "rolled-back"):
            with self.subTest(session=how):
                before = cameo.state()
                cameo.command("fail-close", how)
                self.assert_error(self.create("Class", "Failed"), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())
        self.assert_ok(self.create("Class", "Works again"))

    def test_t_elm_001_06_one_session_per_request(self):
        """B3, G-004: one session, on the user interface thread, and one undo takes the whole creation back."""
        cameo = self.launch()
        for type_ in ("Class", "Block", "StateMachine"):
            with self.subTest(type=type_):
                before = cameo.state()
                self.assert_ok(self.create(type_))
                after = cameo.state()
                new = after["sessions"][len(before["sessions"]):]
                self.assertEqual([(s["outcome"], s["all_on_edt"]) for s in new], [("closed", True)])
                self.assertFalse(after["session_open"])
                self.assertNotEqual(after["elements"], before["elements"])
                self.assertEqual(cameo.command("undo")["elements"], before["elements"])

    def test_t_elm_001_07_two_writes_take_turns(self):
        """B9: the second waits for the first and then succeeds."""
        cameo = self.launch()
        cameo.command("hold-edit")
        first = self.start_create("First")
        self.wait_until_held("edit")
        second = self.start_create("Second")
        time.sleep(1)
        self.assertFalse(first.done or second.done, "a create answered while the first one was held up")
        self.assertEqual(len(cameo.state()["sessions"]), 1)
        cameo.command("release")
        self.assert_ok(first.result())
        self.assert_ok(second.result())
        state = cameo.state()
        self.assertEqual([s["outcome"] for s in state["sessions"]], ["closed", "closed"])
        self.assertLess({"First", "Second"}, set(self.names(state)))

    def test_t_elm_001_13_a_write_that_cannot_start_never_runs(self):
        """G-008"""
        cameo = self.launch()
        before = cameo.state()
        cameo.command("hold-edt")
        self.wait_until_held("edt")
        late = self.start_create("Late")
        self.assert_error(late.result(), "TIMEOUT", details={"started": False})
        self.assertLess(late.seconds, LIMIT_S)
        cameo.command("release")
        after = cameo.command("sync")
        self.assert_untouched(before, after)
        self.assertEqual(after["sessions"], [])
        self.assert_ok(self.create("Class", "Next"))

    def test_t_elm_001_14_a_write_that_overruns_says_it_started(self):
        """G-008: it may still commit, and later writes work."""
        cameo = self.launch()
        cameo.command("hold-edit")
        slow = self.start_create("Slow")
        self.assert_error(slow.result(), "TIMEOUT", details={"started": True})
        self.assertLess(slow.seconds, LIMIT_S)
        self.assertEqual(cameo.state()["held"], "edit", "the write was not under way")
        cameo.command("release")
        self.assertFalse(cameo.command("sync")["session_open"])
        self.assert_ok(self.create("Class", "Next"))

    def test_t_elm_001_15_somebody_elses_session_is_left_alone(self):
        """G-004: also by a delete."""
        cameo = self.launch()
        mine = self.assert_ok(self.create("Class", "Mine"))["id"]
        machine = self.assert_ok(self.create("StateMachine", "M"))["id"]
        before = cameo.command("open-session")
        self.assertIn("Theirs", self.names(before))
        for path, body in (("/api/v1/elements", {"type": "Class", "name": "New", "parent_id": cameo.root_id}),
                           (self.delete_path(mine), {"allow_write": True})):
            self.assert_error(self.post(path, body), "SESSION_CONFLICT", details={})
            after = cameo.state()
            self.assert_untouched(before, after)
            self.assertEqual(after["sessions"], before["sessions"])
        # B11: a pair the bridge itself refuses comes before the open session, and one that only Cameo refuses after it.
        self.assert_error(self.create("Pseudostate", parent_id=machine), "INVALID_PARENT_FOR_TYPE")
        self.assert_error(self.create("Package", parent_id=mine), "SESSION_CONFLICT", details={})
        self.assertIn("Theirs", self.names(cameo.command("close-session")))
        self.assert_ok(self.create("Class", "New"))
