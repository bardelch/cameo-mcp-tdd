"""The authors' Python server and the authors' plugin together, the plugin in the fake Cameo.

The layer-C tests run the server against a Python stand-in for the plugin, and the layer-J tests run the plugin without the server.
Here the same layer-C scenarios go through both real programs, so that what the two stand-ins agree on is not only between them.

    python -m unittest selfcheck.test_with_server -v        (from cameo-plugin; needs a JDK, not Cameo)
"""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

from . import test_lost_connection as built     # first: it makes the other packages importable

from conformance import client as http  # noqa: E402
from contract_constants import SWITCH_PROPERTY, SWITCHES  # noqa: E402
from fake_cameo.cameo import FakeCameo  # noqa: E402
from plugin_conformance.base import free_port  # noqa: E402

SERVER = os.path.join(os.path.dirname(built.PLUGIN), "cameo-reference-server")
NEWEST_SERVER, NEWEST_PLUGIN = 12, 12
SETTINGS = {"CAMEO_SERVER_CMD": f'"{sys.executable}" -B -S -m reference_server', "CAMEO_SERVER_API": str(NEWEST_SERVER),
            "CAMEO_REFSERVER_API": str(NEWEST_SERVER), "PYTHONPATH": os.pathsep.join([SERVER, built.IMPLEMENTER])}
with mock.patch.dict(os.environ, SETTINGS):     # these modules read the version when they are imported
    from server_conformance import test_mcp_002, test_req, test_snp, test_ver, test_ver_05  # noqa: E402

ALLOWED = [f"-D{SWITCH_PROPERTY}{name}=true" for name in SWITCHES]
BY_HAND = "imitates an edit by a person in the memory of the stand-in"
STAND_IN_ONLY = ("test_t_ver_004_01_one_defect_per_rule", "test_t_ver_008_02_one_defect_per_rule_in_every_field",
                 "test_t_ver_008_07_a_long_run_of_spaces")


def setUpModule():
    built.setUpModule()
    global _env
    _env = mock.patch.dict(os.environ, SETTINGS)
    _env.start()


def tearDownModule():
    _env.stop()
    built.tearDownModule()


class RealPlugin:
    """Starts the plugin where a layer-C test asks for the stand-in."""

    def fake(self, scenario="sysml-project"):
        cameo = FakeCameo(built._built.jar, "cameomcp.BridgePlugin", built._built.plugin, free_port(), scenario,
                          jvm_args=[f"-Dcameo.mcp.api={NEWEST_PLUGIN}", *ALLOWED])
        self.addCleanup(cameo.stop)
        self.addCleanup(self._nothing_odd, cameo)
        if scenario != "no-project":
            cameo.command("no-file")                # as in the stand-in
        cameo.model = SimpleNamespace(root_id=cameo.root_id, project_id=self.project_id(cameo))
        return cameo

    @staticmethod
    def project_id(cameo):
        reply = http.request(cameo.url, "GET", "/api/v1/project").body
        return reply["data"]["project_id"] if reply["ok"] else None


    def stub(self, *args, **more):
        self.skipTest("about the server alone: the stand-in gives replies that no plugin gives")

    def _nothing_odd(self, cameo):
        state = cameo.state()
        self.assertIs(state["session_open"], False)
        self.assertEqual(state["not_modeled"], [], "the plugin relied on something the fake does not model")


def _with_the_plugin(name, case):
    left_out = {test: unittest.skip(BY_HAND)(lambda self: None) for test in STAND_IN_ONLY if hasattr(case, test)}
    return type(name, (RealPlugin, case), {"__module__": __name__, **left_out})


# Every class of these files, with the real plugin in it. Left out are three tests that only the stand-in can serve, and test_ver_06, which
# writes its texts into the memory of the stand-in.
for _module in (test_mcp_002, test_ver, test_ver_05, test_req, test_snp):
    for _case in list(vars(_module).values()):
        if isinstance(_case, type) and issubclass(_case, unittest.TestCase) and _case.__module__ == _module.__name__:
            _name = f"{_case.__name__}_{_module.__name__.rpartition('test_')[2]}"       # two files have a PlanTests
            globals()[_name] = _with_the_plugin(_name, _case)
del _case


if __name__ == "__main__":
    unittest.main()
