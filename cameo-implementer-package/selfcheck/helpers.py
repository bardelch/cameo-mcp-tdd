import unittest

from conformance.runner import ROOT, discover, run_against  # noqa: F401  (re-exported for the selfchecks)
from contract_constants import SCENARIOS, SWITCHES  # noqa: F401  (re-exported for the selfchecks)
from fake_plugin.server import FakePlugin


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def run_suite(scenario, faults=(), api=1, file_path=None, only="", switches=SWITCHES):
    """Run the conformance suite, or the tests with this in their name, against a fresh fake plugin."""
    fake = FakePlugin(scenario, faults=faults, api_version=api, file_path=file_path, with_suite=True, switches=switches).start()
    try:
        return run_against(fake.url, scenario, api, fake.model.suite_id, only=only, switches=switches)
    finally:
        fake.stop()
