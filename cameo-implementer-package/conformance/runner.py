"""Run the whole black-box suite inside another test run. Used by selfcheck/ and plugin_conformance/."""
import io
import os
import unittest
from unittest import mock

from contract_constants import SWITCHES, TEST_TOKEN

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Recorder(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.append(test.id())


def discover(pattern="test_*.py"):
    return unittest.defaultTestLoader.discover(
        os.path.join(ROOT, "conformance"), pattern=pattern, top_level_dir=ROOT)


def named(suite, part):
    """The tests of the suite whose name has this part."""
    found = unittest.TestSuite()
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            found.addTest(named(item, part))
        elif part in item.id():
            found.addTest(item)
    return found


def run_against(url, scenario, api=1, suite_id=None, pattern="test_*.py", only="", switches=SWITCHES, token=TEST_TOKEN):
    """Every test of the suite, or of the files that match, or with this in the name, against a disposable target; returns the Recorder."""
    env = {"CAMEO_CONFORMANCE_URL": url, "CAMEO_CONFORMANCE_SCENARIO": scenario,
           "CAMEO_CONFORMANCE_DISPOSABLE": "yes", "CAMEO_CONFORMANCE_API": str(api),
           "CAMEO_CONFORMANCE_SUITE_ID": suite_id or "", "CAMEO_CONFORMANCE_SWITCHES": ",".join(switches),
           "CAMEO_CONFORMANCE_TOKEN": token}
    with mock.patch.dict(os.environ, env):
        return unittest.TextTestRunner(stream=io.StringIO(), resultclass=Recorder, verbosity=0).run(named(discover(pattern), only))
