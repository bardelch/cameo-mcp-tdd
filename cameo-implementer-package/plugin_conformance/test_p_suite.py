"""The black-box suite (layer P, folder conformance/) against the plugin in the fake Cameo, once per scenario."""
from conformance.base import declared_api
from conformance.runner import run_against

from .base import PluginCase


class BlackBoxSuiteTests(PluginCase):
    def check(self, scenario):
        cameo = self.launch(scenario)
        result = run_against(cameo.url, scenario, declared_api(), suite_id=cameo.suite_id)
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
