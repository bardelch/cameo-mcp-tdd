"""CL-GLB-001 Limits on requests at once (G-024)."""
import time

from contract_constants import REQUESTS_MAX

from .base import ELEMENTS, PluginCase


class RequestLimitTests(PluginCase):
    def test_t_glb_001_10_writes_that_wait_for_cameo_count(self):
        """Not only requests that are still arriving take a place, but also writes that wait for the user interface."""
        cameo = self.launch()
        self.project_id()
        cameo.command("hold-edt")
        self.wait_until_held("edt")
        waiting = [self.start_create(f"Waiting{i}") for i in range(REQUESTS_MAX)]
        time.sleep(2)                              # nothing shows from outside that they have arrived and wait
        self.assertFalse(any(w.done for w in waiting), "they did not wait for the user interface thread")
        self.assert_error(self.get("/api/v1/status"), "BUSY", details={})
        self.assert_error(self.create("Class", "Refused"), "BUSY", details={})
        cameo.command("release")
        for one in waiting:
            self.assert_ok(one.result())
        names = self.names(cameo.command("sync"))
        self.assertEqual(sorted(n for n in names if n and n.startswith("Waiting")), sorted(f"Waiting{i}" for i in range(REQUESTS_MAX)))
        self.assertNotIn("Refused", names)
        self.assert_ok(self.post(f"{ELEMENTS}/query", {"parent_id": cameo.root_id}))
