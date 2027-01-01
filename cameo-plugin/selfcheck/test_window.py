"""What a failure writes into Cameo's notification window: few, short and plain lines, whatever the request held."""
import unittest

from . import test_lost_connection as built     # first: it makes the other packages importable

from conformance import client as http  # noqa: E402
from fake_cameo.cameo import FakeCameo  # noqa: E402
from plugin_conformance.base import free_port  # noqa: E402


def setUpModule():
    built.setUpModule()


def tearDownModule():
    built.tearDownModule()


class FailureTests(unittest.TestCase):
    def test_failures_cannot_fill_the_window_or_draw_in_it(self):
        cameo = FakeCameo(built._built.jar, "cameomcp.BridgePlugin", built._built.plugin, free_port(), "uml-project")
        self.addCleanup(cameo.stop)
        project = http.request(cameo.url, "GET", "/api/v1/project").body["data"]

        def shown():
            cameo._log.seek(0)                  # output() gives only the end
            return [line for line in cameo._log.read().decode().splitlines() if "[notification window]" in line and "request failed" in line]

        body = {"type": "Class", "name": "a", "parent_id": project["root_model_id"], "project_id": project["project_id"]}
        for n in range(15):
            cameo.command("fail-edit", 1)
            reply = http.request(cameo.url, "POST", "/api/v1/elements?" + "x" * 400, json_body=body)
            self.assertEqual(reply.body["error"]["code"], "INTERNAL_ERROR")
            if n == 0:
                line, = shown()
                self.assertIn("POST /api/v1/elements?xxx", line)
                self.assertLess(len(line), 500)
        self.assertEqual(len(shown()), 10)
        self.assertEqual([n for n, line in enumerate(shown()) if "More failures within this minute are not listed" in line], [9])


if __name__ == "__main__":
    unittest.main()
