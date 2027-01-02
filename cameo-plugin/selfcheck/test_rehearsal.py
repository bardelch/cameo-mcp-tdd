"""A rehearsal of the next live session: live_remote.py as it is, against the newest version of the plugin in the fake Cameo.

The plugin is loaded once for each kind of project, and everything the script does runs on it. What this cannot show: the sweep of a real
project and the probes, for the stand-in for the shim runs no Groovy.
"""
import glob
import json
import os
import unittest
from unittest import mock

from .test_lost_connection import Bench, live_remote, setUpModule, tearDownModule  # noqa: F401  (it sets the path for the next one)

from contract_constants import API_VERSION_12, TEST_TOKEN  # noqa: E402


class Rehearsal(Bench):
    jvm_args = (f"-Dcameo.mcp.api={API_VERSION_12}",)

    def rehearse(self, *stages):
        arguments = ["live_remote.py", "--uml-file", "y", "--sysml-file", "x", "--out", self.out.name]
        with mock.patch.dict(os.environ, CAMEO_PROBE_TOKEN="token", CAMEO_BRIDGE_TOKEN=TEST_TOKEN), \
                mock.patch.object(live_remote, "Remote", lambda *a: self.adopt(*a)), \
                mock.patch("sys.argv", arguments + [a for s in stages for a in ("--stage", s)]), self.assertRaises(SystemExit) as ended:
            self.quietly(live_remote.main)
        with open(glob.glob(os.path.join(self.out.name, "*", "summary.json"))[0], encoding="utf-8") as f:
            summary = json.load(f)
        self.assertEqual(ended.exception.code, 0, self.said.getvalue()[-6000:])
        self.assertEqual(set(summary), set(stages))
        for stage in set(stages) - {"deletes"}:
            self.assertEqual((summary[stage]["api_version"], summary[stage]["failed"]), (API_VERSION_12, []))
            self.assertGreater(summary[stage]["passed"], 0)
        return summary


class SysmlRehearsal(Rehearsal):
    def test_the_sysml_project_and_the_deletes(self):
        self.rehearse("sysml-project", "deletes")


class UmlRehearsal(Rehearsal):
    scenario = "uml-project"

    def test_the_uml_project(self):
        self.rehearse("uml-project")


class NoProjectRehearsal(Rehearsal):
    scenario = "no-project"

    def test_no_project(self):
        self.rehearse("no-project")


if __name__ == "__main__":
    unittest.main()
