"""CL-ELM-002 Get and query: off the user interface thread."""
import time

from .base import PluginCase


class ReadTests(PluginCase):
    def test_t_elm_002_12_cameo_s_bookkeeping_is_not_there(self):
        """B13: the documentation, the ends of a Connector, and what makes a stereotype fit its metaclass."""
        cameo = self.launch()
        state = cameo.command("relations")
        noted = self.named(state, "Noted")["id"]
        documentation, note = [e["id"] for e in state["elements"] if e["kind"] == "Comment" and e["owner"] == noted]
        wired = self.named(state, "Wired")["id"]
        marks = self.named(state, "Marks")["id"]
        system = self.named(state, "System")["id"]
        for parent, expected in ((noted, [note]), (marks, [self.named(state, "mark")["id"]]),
                                 (self.named(state, "mark")["id"], []), (self.named(state, "link")["id"], [])):
            with self.subTest(parent=parent):
                self.assertEqual([i["id"] for i in self.query_all(parent_id=parent)], expected)
        counts = {i["id"]: i["child_count"] for i in self.query_all(parent_id=wired)}
        self.assertEqual((counts[noted], counts[marks], counts[system]), (1, 1, 3))
        hidden = [e for e in state["elements"] if e["id"] == documentation or e["name"] in ("base_Class", "extension_mark")
                  or e["kind"] in ("ConnectorEnd", "Extension", "PackageImport", "ProfileApplication")]
        self.assertEqual(len(hidden), 8)
        for e in hidden:
            with self.subTest(kind=e["kind"], name=e["name"]):
                self.assert_error(self.get_element(e["id"]), "ELEMENT_NOT_FOUND", details={"id": e["id"]})

    def test_t_elm_002_13_what_has_no_name_says_null(self):
        """T2: a Generalization and a Comment cannot have a name; anything else has one, even if it is empty."""
        state = self.launch().command("relations")
        for kind in ("Generalization", "Comment"):
            made = [e for e in state["elements"] if e["kind"] == kind][-1]
            self.assertIsNone(self.assert_ok(self.get_element(made["id"]))["name"], kind)

    def test_t_elm_002_11_reads_do_not_wait_for_the_edt(self):
        """G-005: also while a write is under way, and without a session of their own."""
        cameo = self.launch()
        pkg = self.assert_ok(self.create("Package", "P"))["id"]
        sessions = len(cameo.state()["sessions"])
        reads = {
            "capabilities": lambda: self.get("/api/v1/capabilities"),
            "project": lambda: self.get("/api/v1/project"),
            "get": lambda: self.get_element(pkg),
            "query": lambda: self.query(parent_id=pkg),
        }

        def read_all(when):
            for name, read in reads.items():
                with self.subTest(read=name, when=when):
                    begin = time.monotonic()
                    self.assert_ok(read())
                    self.assertLess(time.monotonic() - begin, 5)

        cameo.command("hold-edt")
        self.wait_until_held("edt")
        read_all("the user interface thread is busy")
        cameo.command("release")
        self.assertEqual(len(cameo.command("sync")["sessions"]), sessions)
        cameo.command("hold-edit")
        writing = self.start_create("Slow")
        self.wait_until_held("edit")
        read_all("a write is under way")
        cameo.command("release")
        self.assert_ok(writing.result())
        self.assertEqual(len(cameo.state()["sessions"]), sessions + 1)
