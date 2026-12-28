"""CL-ELM-002 Get and query: off the user interface thread."""
import time

from .base import PluginCase


class ReadTests(PluginCase):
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
