import io
import os
import shlex
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMPLEMENTER = os.environ.get("CAMEO_IMPLEMENTER_PACKAGE",
                             os.path.join(os.path.dirname(HERE), "cameo-implementer-package"))
if IMPLEMENTER not in sys.path:
    sys.path.insert(0, IMPLEMENTER)


class Recorder(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.append(test.id())


def discover(pattern="test_*.py"):
    return unittest.defaultTestLoader.discover(
        os.path.join(IMPLEMENTER, "server_conformance"), pattern=pattern, top_level_dir=IMPLEMENTER)


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def server_command(site=False):
    """The reference server's command line, quoted for this platform (Python may live under
    C:\\Program Files). It runs with -S, the documented launch (A-005); site=True drops -S."""
    argv = [sys.executable, "-B"] + ([] if site else ["-S"]) + ["-m", "reference_server"]
    return subprocess.list2cmdline(argv) if os.name == "nt" else " ".join(shlex.quote(a) for a in argv)


def run_suite(faults=(), only=None, command=None, api=12):
    """Run the server suite (or the tests whose id contains `only`) against the reference server."""
    # The test modules read CAMEO_SERVER_API when imported, so a run at another version imports them again.
    for name in [m for m in sys.modules if m.startswith("server_conformance")]:
        del sys.modules[name]
    env = {"CAMEO_SERVER_API": str(api), "CAMEO_REFSERVER_API": str(api), "CAMEO_SERVER_CMD": command or server_command(),
           "PYTHONPATH": HERE + os.pathsep + os.environ.get("PYTHONPATH", ""),
           "CAMEO_REFSERVER_FAULTS": ",".join(faults)}
    with mock.patch.dict(os.environ, env):
        suite = unittest.TestSuite(t for t in flatten(discover()) if only is None or only in t.id())
        runner = unittest.TextTestRunner(stream=io.StringIO(), resultclass=Recorder, verbosity=0)
        return runner.run(suite)
