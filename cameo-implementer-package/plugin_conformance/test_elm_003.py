"""CL-ELM-003 Delete element, guarded: sessions, read-only elements and failures."""
import time

from .base import PluginCase


# What Cameo removes with an element, besides what the element owns (B3; P-ELM-020, P-REL-008, P-REL-009, P-STM-001).
# "Car *" is the unnamed Generalization in Car.
GOES_WITH = {
    "Vehicle": ["Car *"],
    "Engine": ["Engine to Need"],
    "Need": ["Engine to Need"],
    "Whole": ["plain association", "plain whole"],
    "Part": ["plain association", "plain whole", "plain part"],
    "plain part": ["plain association", "plain whole"],
    "plain association": ["plain part"],
    "Whole block": ["block association", "block whole"],
    "Part block": ["block association", "block whole"],
    "block part": ["block association", "block whole"],
    "block association": [],
    "Mixed other": ["mixed association", "mixed part", "mixed whole"],
    "mixed association": ["mixed part"],
    "Face other": ["face association", "face whole"],
    "face association": [],
    "Points other": ["points association", "points part", "points whole"],
    "points association": ["points part"],
    "left": ["link"],
    "read": ["read to write", "data out to data in"],
    "data out": ["data out to data in"],
    "data in": ["data out to data in"],
    "On": ["Off to On", "Go trigger", "Go event"],
    "Off": ["Off to On", "Go trigger", "Go event"],
    "Off to On": ["Go event"],
    "Go trigger": ["Go event"],
    "Go": [],
    "Mine": ["ask", "ask to answer", "answer to agree"],                           # P-DGM-041: "agree" is also in Yours, and stays
    "Yours": ["answer", "look up", "ask to answer", "answer to agree"],
    "Within yours": ["look up"],
    "ask": ["ask to answer"],
    "Shared work": [],
    "Wired": [],
}
BOOKKEEPING = ("ConnectorEnd", "Extension", "ExtensionEnd", "PackageImport", "ProfileApplication")


class DeleteTests(PluginCase):
    def test_t_elm_003_12_a_preview_lists_what_goes_elsewhere(self):
        """B3, B7, B9: exactly what a commit then removes, although much of it belongs to other elements."""
        cameo = self.launch()
        state = cameo.command("relations")
        by_id = {e["id"]: e for e in state["elements"]}
        documentation = next(e["id"] for e in state["elements"] if e["kind"] == "Comment")
        hidden = {e["id"] for e in state["elements"]
                  if e["kind"] in BOOKKEEPING or e["name"] == "base_Class" or e["id"] == documentation}

        def owned(top):
            """Depth-first, as state() lists them, without what CL-ELM-002 B13 hides."""
            inside = {top}
            for e in state["elements"]:
                if e["owner"] in inside:
                    inside.add(e["id"])
            return [e["id"] for e in state["elements"] if e["id"] in inside - hidden]

        def find(label):
            if label.endswith(" *"):
                owner = self.named(state, label[:-2])["id"]
                return next(e["id"] for e in state["elements"] if e["owner"] == owner)
            return self.named(state, label)["id"]

        for victim, others in GOES_WITH.items():
            with self.subTest(deleting=victim):
                target = find(victim)
                expected = owned(target) + sorted(find(o) for o in others)
                preview = self.assert_ok(self.post(self.delete_path(target), {}))
                self.assertEqual([by_id[i["id"]]["name"] or i["id"] for i in preview["would_delete"]],
                                 [by_id[i]["name"] or i for i in expected])
                self.assertEqual(preview["count"], len(expected))
                self.assertEqual(self.assert_ok(self.post(self.delete_path(target), {"allow_write": True})),
                                 {"preview": False, "deleted_count": len(expected)})
                left = {e["id"] for e in cameo.state()["elements"]}
                self.assertEqual(set(by_id) - left - hidden, set(expected), "what went is not what was announced")
                self.assertEqual(cameo.command("undo")["elements"], state["elements"])

    def test_t_elm_003_17_nothing_goes_that_the_preview_did_not_list(self):
        """B15: whatever nobody has tried, a delete that takes more than announced is undone."""
        cameo = self.launch()
        target, _ = self.assert_ok(self.create("Class", "Target"))["id"], self.assert_ok(self.create("Class", "Bystander"))
        before = cameo.state()
        self.assert_ok(self.post(self.delete_path(target), {}))
        cameo.command("delete-more")
        self.assert_error(self.post(self.delete_path(target), {"allow_write": True}), "INTERNAL_ERROR")
        self.assert_untouched(before, cameo.state())
        self.assertEqual(self.assert_ok(self.post(self.delete_path(target), {"allow_write": True})), {"preview": False, "deleted_count": 1})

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

    def test_t_elm_003_16_changes_by_the_user_outdate_a_preview(self):
        """B14: a new name, another place, and what goes elsewhere; also while the delete waits for its turn."""
        cameo = self.launch()
        state = cameo.command("relations")
        vehicle, car, wired = (self.named(state, n)["id"] for n in ("Vehicle", "Car", "Wired"))
        generalization = next(e["id"] for e in state["elements"] if e["owner"] == car)
        other = self.assert_ok(self.create("Class", "Other"))["id"]
        path = self.delete_path(vehicle)
        inside = self.assert_ok(self.create("Class", "Inside", vehicle))["id"]
        for change in (("rename", inside, "Changed"), ("move", inside, wired), ("move", generalization, other)):
            for waiting in (False, True):
                with self.subTest(change=change[0], element=change[1], while_waiting=waiting):
                    token = self.assert_ok(self.post(path, {}))["preview_token"]
                    body = {"allow_write": True, "preview_token": token}
                    old = next(e for e in cameo.state()["elements"] if e["id"] == change[1])
                    if waiting:
                        cameo.command("hold-edt")
                        self.wait_until_held("edt")
                        pending = self.start(path, body)
                        time.sleep(1)                      # nothing shows from outside that it has arrived and waits
                        self.assertFalse(pending.done, "it did not wait for the user interface thread")
                    before = cameo.command(*change)
                    if waiting:
                        cameo.command("release")
                    reply = pending.result() if waiting else self.post(path, body)
                    self.assert_error(reply, "PREVIEW_OUTDATED", details={})
                    after = cameo.command("sync")
                    self.assert_untouched(before, after)
                    self.assertEqual(after["sessions"], before["sessions"], "checked before a session is opened")
                    cameo.command(change[0], change[1], old["name"] if change[0] == "rename" else old["owner"])
        self.assert_ok(self.post(path, {"allow_write": True}))

    def test_t_elm_003_13_a_failed_close_leaves_everything(self):
        """B5, G-006: as for a create (T-ELM-001-23)."""
        cameo = self.launch()
        path = self.delete_path(self.tree())
        for how in ("open", "closed", "rolled-back"):
            with self.subTest(session=how):
                before = cameo.state()
                cameo.command("fail-close", how)
                self.assert_error(self.post(path, {"allow_write": True}), "INTERNAL_ERROR")
                self.assert_untouched(before, cameo.state())
        self.assertEqual(self.assert_ok(self.post(path, {"allow_write": True}))["deleted_count"], 4)
