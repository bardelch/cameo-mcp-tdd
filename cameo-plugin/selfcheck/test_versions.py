"""The live test runs the tests of the version that is loaded, and never with saving switched on."""
import tempfile
import unittest

from . import test_lost_connection as built     # first: it makes the other packages importable

from conformance.runner import run_against  # noqa: E402
from fake_cameo.cameo import FakeCameo  # noqa: E402
from live_test import Session, Stop  # noqa: E402
from plugin_conformance.base import free_port  # noqa: E402


def setUpModule():
    built.setUpModule()


def tearDownModule():
    built.tearDownModule()


class Quick(Session):
    LEFT_OUT = ("test_t_glb_001_09",)       # as in live_remote.py

    def confirm_project(self):
        self.project_id = self.call("GET", "/project")["project_id"]


class VersionTests(unittest.TestCase):
    def run_suite(self, *jvm_args):
        cameo = FakeCameo(built._built.jar, "cameomcp.BridgePlugin", built._built.plugin, free_port(), "sysml-project", jvm_args=list(jvm_args))
        self.addCleanup(cameo.stop)
        with tempfile.TemporaryDirectory() as out:
            session = Quick(f"http://127.0.0.1:{cameo.port}", out, "")
            session.suite("sysml-project")
        return session.results["sysml-project"]

    def test_the_version_that_is_loaded_is_tested(self):
        first, fifth = self.run_suite(), self.run_suite("-Dcameo.mcp.api=5")
        self.assertEqual((first["api_version"], fifth["api_version"]), (1, 5))
        self.assertEqual((first["failed"], fifth["failed"]), ([], []))
        self.assertGreater(fifth["passed"], first["passed"] + 50)

    def told(self, cameo, about):
        """The lines about this in Cameo's window."""
        return [line for line in cameo.output().splitlines() if "[notification window]" in line and about in line]

    def test_text_from_a_model_is_warned_about_once_for_each_project(self):
        """And not before a program reads one."""
        cameo = FakeCameo(built._built.jar, "cameomcp.BridgePlugin", built._built.plugin, free_port(), "sysml-project", jvm_args=["-Dcameo.mcp.api=5"])
        self.addCleanup(cameo.stop)
        session = Quick(f"http://127.0.0.1:{cameo.port}", "", "")
        for path in ("/status", "/capabilities"):
            session.call("GET", path)
        self.assertEqual(self.told(cameo, "mislead an AI"), [])
        for expected in (1, 2, 2):              # there, to another project, and back
            for _ in range(3):
                project = session.call("GET", "/project")
                session.call("POST", "/elements/query", {"parent_id": project["root_model_id"]})
            told = self.told(cameo, "mislead an AI")
            self.assertEqual(len(told), expected, told)
            cameo.command("switch-project")

    def test_dropped_requests_do_not_fill_cameos_window(self):
        """Sixteen clients that never finish their request are one line there, and no failure."""
        cameo = FakeCameo(built._built.jar, "cameomcp.BridgePlugin", built._built.plugin, free_port(), "sysml-project")
        self.addCleanup(cameo.stop)
        result = run_against(f"http://127.0.0.1:{cameo.port}", "sysml-project", pattern="test_glb_001.py", only="t_glb_001_09", switches=())
        self.assertEqual((len(result.passed), result.failures + result.errors, result.skipped), (1, [], []))
        told = self.told(cameo, "dropped")
        self.assertEqual(len(told), 1, told)
        self.assertIn("dropped a request that did not arrive completely", told[0])
        self.assertNotIn("Exception", cameo.output())

    def test_a_switch_that_is_off_is_explained_once_in_cameos_window(self):
        cameo = FakeCameo(built._built.jar, "cameomcp.BridgePlugin", built._built.plugin, free_port(), "sysml-project", jvm_args=["-Dcameo.mcp.api=5"])
        self.addCleanup(cameo.stop)
        session = Quick(f"http://127.0.0.1:{cameo.port}", "", "")
        project = session.call("GET", "/project")
        for _ in range(3):
            reply = session.ask("POST", "/project/save", {"project_id": project["project_id"], "allow_write": True})
            self.assertEqual((reply.status, reply.body["error"]["code"]), (403, "SWITCHED_OFF"))
        made = session.call("POST", "/elements", {"type": "Constraint", "name": "SECRET name", "parent_id": project["root_model_id"], "project_id": project["project_id"]})
        for _ in range(3):
            reply = session.ask("POST", f"/elements/{made['id']}/specification", {"project_id": project["project_id"], "properties": {"expression": "SECRET text"}})
            self.assertEqual((reply.status, reply.body["error"]["code"]), (403, "SWITCHED_OFF"), reply.body)
        told = self.told(cameo, "refused")
        self.assertEqual([[s in line for line in told] for s in ("allow.save_project=true", "allow.runnable_text=true")], [[True, False], [False, True]], told)
        self.assertNotIn("SECRET", " ".join(told))

    def test_nothing_runs_when_saving_is_switched_on(self):
        with self.assertRaisesRegex(Stop, "save_project"):
            self.run_suite("-Dcameo.mcp.api=5", "-Dcameo.mcp.allow.save_project=true")


if __name__ == "__main__":
    unittest.main()
