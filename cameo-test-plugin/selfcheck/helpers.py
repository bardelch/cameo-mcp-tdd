"""Compile the test plugin and run the implementer package's layer-J suite against it."""
import atexit
import io
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.environ.get("CAMEO_IMPLEMENTER_PACKAGE") or os.path.join(os.path.dirname(HERE), "cameo-implementer-package")
sys.path.insert(0, PACKAGE)

from conformance.runner import Recorder  # noqa: E402
from fake_cameo.build import compile_java  # noqa: E402
from plugin_conformance.base import cameo_jar  # noqa: E402

_classes = None


def plugin_classes() -> str:
    global _classes
    if _classes is None:
        _classes = tempfile.mkdtemp(prefix="test-plugin-")
        atexit.register(shutil.rmtree, _classes, ignore_errors=True)
        compile_java(os.path.join(HERE, "src"), _classes, cameo_jar())
    return _classes


def run_layer_j(*names: str, faults: str = "", api: int = 1) -> Recorder:
    """The named tests ("test_elm_001.CreateTests.test_...", or a module), or all of them."""
    load = unittest.defaultTestLoader
    suite = (load.loadTestsFromNames([f"plugin_conformance.{n}" for n in names]) if names else
             load.discover(os.path.join(PACKAGE, "plugin_conformance"), pattern="test_*.py", top_level_dir=PACKAGE))
    env = {"CAMEO_PLUGIN_CLASS": "testplugin.TestPlugin", "CAMEO_PLUGIN_CLASSPATH": plugin_classes(),
           "CAMEO_CONFORMANCE_API": str(api),
           "CAMEO_PLUGIN_JVM_ARGS": f"-Dtestplugin.api={api}" + (f" -Dtestplugin.faults={faults}" if faults else "")}
    with mock.patch.dict(os.environ, env):
        return unittest.TextTestRunner(stream=io.StringIO(), resultclass=Recorder, verbosity=0).run(suite)


def problems(result: Recorder) -> str:
    return "\n".join(f"{test.id()}\n{trace}" for test, trace in result.failures + result.errors)
