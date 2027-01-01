import unittest

from conformance.base import non_loopback_ip
from contract_constants import SCENARIOS

from .helpers import discover, flatten, run_suite


def describe(result):
    return "\n".join(f"{t.id()}\n{tb}" for t, tb in result.failures + result.errors)


class FakePassesConformance(unittest.TestCase):
    def every_scenario_passes(self, api):
        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario):
                result = run_suite(scenario, api=api)
                self.assertTrue(result.wasSuccessful(), describe(result))
                self.assertGreaterEqual(len(result.passed), 8)

    def test_every_scenario_passes_at_version_1(self):
        self.every_scenario_passes(1)

    def test_every_scenario_passes_at_version_2(self):
        self.every_scenario_passes(2)

    def test_every_scenario_passes_at_version_3(self):
        self.every_scenario_passes(3)

    def test_every_scenario_passes_at_version_4(self):
        self.every_scenario_passes(4)

    def test_every_scenario_passes_at_version_5(self):
        self.every_scenario_passes(5)

    def test_every_scenario_passes_at_version_6(self):
        self.every_scenario_passes(6)

    def test_every_scenario_passes_at_version_7(self):
        self.every_scenario_passes(7)

    def test_every_scenario_passes_at_version_8(self):
        self.every_scenario_passes(8)

    def test_every_scenario_passes_at_version_9(self):
        self.every_scenario_passes(9)

    def test_every_scenario_passes_at_version_10(self):
        self.every_scenario_passes(10)

    def test_every_scenario_passes_at_version_12(self):
        self.every_scenario_passes(12)

    def test_a_project_with_a_file_passes(self):
        result = run_suite("sysml-project", api=12, file_path="C:/work/demo.mdzip")
        self.assertTrue(result.wasSuccessful(), describe(result))

    def passes_switched_off(self, scenario):
        for api in (3, 5, 6, 7, 8, 9, 10, 12):
            with self.subTest(api=api):
                result = run_suite(scenario, api=api, file_path="C:/work/demo.mdzip", switches=())
                self.assertTrue(result.wasSuccessful(), describe(result))

    def test_everything_switched_off_passes_with_sysml(self):
        self.passes_switched_off("sysml-project")

    def test_everything_switched_off_passes_without_sysml(self):
        self.passes_switched_off("uml-project")

    def test_everything_switched_off_passes_without_a_project(self):
        self.passes_switched_off("no-project")

    def test_every_conformance_test_runs_in_at_least_one_scenario(self):
        everything = {t.id() for t in flatten(discover())}
        ran = set(run_suite("uml-project", api=12, file_path="C:/work/demo.mdzip").passed)
        ran |= set(run_suite("uml-project", api=3, only="t_glb_004", switches=()).passed)
        ran |= set(run_suite("uml-project", api=5, only="t_val_002_05", switches=()).passed)
        ran |= set(run_suite("uml-project", api=12, only="t_glb_004_05", switches=()).passed)
        for scenario in SCENARIOS:
            ran |= set(run_suite(scenario, api=12).passed)
        missing = everything - ran
        if non_loopback_ip() is None:  # that test needs a second network interface
            missing = {m for m in missing if "t_hsk_001_05" not in m}
        self.assertEqual(missing, set(), "tests that never ran in any scenario")


if __name__ == "__main__":
    unittest.main()
