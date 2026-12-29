"""The black-box suite (layer P, folder conformance/) against the plugin in the fake Cameo, once per scenario."""
from conformance.base import declared_api
from conformance.runner import run_against
from contract_constants import SWITCHES

from .base import SWITCHED_ON, PluginCase


class BlackBoxSuiteTests(PluginCase):
    def check(self, scenario, switches=SWITCHES):
        """With everything of G-025 switched on, if the plugin has it."""
        cameo = self.launch(scenario, jvm_args=SWITCHED_ON if switches and declared_api() >= 3 else ())
        result = run_against(cameo.url, scenario, declared_api(), suite_id=cameo.suite_id, switches=switches)
        self.assertGreater(len(result.passed), 0)
        problems = "\n".join(f"{test.id()}\n{trace}" for test, trace in result.failures + result.errors)
        self.assertEqual(problems, "", f"\n{problems}")
        if scenario != "no-project":
            self.assertFalse(cameo.state()["session_open"])

    def test_no_project(self):
        self.check("no-project")

    def test_uml_project(self):
        self.check("uml-project")

    def test_sysml_project(self):
        self.check("sysml-project")

    def test_with_everything_switched_off(self):
        if declared_api() < 3:
            self.skipTest("api_version 3 has the first switches")
        self.check("sysml-project", switches=())
