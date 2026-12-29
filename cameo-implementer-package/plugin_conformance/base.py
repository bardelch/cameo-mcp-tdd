"""Shared plumbing for the layer-J suite: your Java plugin inside the fake Cameo.

Plugin:  CAMEO_PLUGIN_CLASS      the class that extends com.nomagic.magicdraw.plugins.Plugin
         CAMEO_PLUGIN_CLASSPATH  where that class and its libraries are, compiled against the fake's jar
Java:    CAMEO_JAVA_HOME         optional: a JDK 17 or later; else JAVA_HOME, else PATH
         CAMEO_PLUGIN_JVM_ARGS   optional: more arguments for java, separated by spaces
Version: CAMEO_CONFORMANCE_API    optional: the api_version the plugin implements; 1 if not set

Every test starts its own fake Cameo, with the plugin on a free port given in the system property cameo.mcp.port.
"""
import atexit
import os
import shutil
import socket
import tempfile
import threading
import time
from typing import Any, Dict, Optional
from urllib.parse import quote

from conformance import client
from conformance.base import ConformanceCase, declared_api
from fake_cameo.build import build
from fake_cameo.cameo import FakeCameo

ELEMENTS = "/api/v1/elements"
PATIENCE_S = 60        # for a request that a test holds up on purpose
_jar: Optional[str] = None


def plugin_class() -> str:
    return os.environ.get("CAMEO_PLUGIN_CLASS", "")


def cameo_jar() -> str:
    """The fake Cameo, compiled once per test run."""
    global _jar
    if _jar is None:
        out = tempfile.mkdtemp(prefix="fake-cameo-")
        atexit.register(shutil.rmtree, out, ignore_errors=True)
        _jar = build(out)
    return _jar


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Pending:
    """A request running in the background, because the test holds it up."""

    def __init__(self, url: str, method: str, path: str, body: Any) -> None:
        self._reply: Optional[client.Response] = None
        self._error: Optional[Exception] = None
        self.seconds: Optional[float] = None
        self._thread = threading.Thread(target=self._run, args=(url, method, path, body), daemon=True)
        self._thread.start()

    def _run(self, *request: Any) -> None:
        begin = time.monotonic()
        try:
            self._reply = client.request(*request, timeout=PATIENCE_S)
        except Exception as exc:
            self._error = exc
        self.seconds = time.monotonic() - begin

    @property
    def done(self) -> bool:
        return not self._thread.is_alive()

    def result(self) -> client.Response:
        self._thread.join(PATIENCE_S + 5)
        if self._error:
            raise self._error
        assert self._reply is not None, "no reply"
        return self._reply


class PluginCase(ConformanceCase):
    """Reuses the black-box suite's assertions, against a fake Cameo that the test starts and controls."""
    cameo: FakeCameo
    api = 1               # the lowest api_version a class of tests is for

    def setUp(self) -> None:
        if not plugin_class():
            self.skipTest("set CAMEO_PLUGIN_CLASS and CAMEO_PLUGIN_CLASSPATH (see README)")
        if declared_api() < self.api:
            self.skipTest(f"needs api_version {self.api}: set CAMEO_CONFORMANCE_API={self.api}")

    def launch(self, scenario: str = "sysml-project", jar: Optional[str] = None, jvm_args=(), boot: bool = False,
               port: Optional[int] = None) -> FakeCameo:
        extra = os.environ.get("CAMEO_PLUGIN_JVM_ARGS", "").split()
        self._project_id = None
        self.cameo = cameo = FakeCameo(jar or cameo_jar(), plugin_class(), os.environ.get("CAMEO_PLUGIN_CLASSPATH", ""),
                                       port or free_port(), scenario, suite=True, jvm_args=[*extra, *jvm_args], boot=boot)
        self.addCleanup(cameo.stop)
        self.addCleanup(self._nothing_unmodeled, cameo)
        self.addCleanup(cameo.command, "release")
        return cameo

    def _nothing_unmodeled(self, cameo: FakeCameo) -> None:
        self.assertEqual(cameo.state()["not_modeled"], [],
                         "the plugin relied on something the fake does not model (see fake_cameo/README.md)")

    # ---- requests (the inherited helpers use these two)
    def request(self, method: str, path: str, **body: Any) -> client.Response:
        try:
            return client.request(self.cameo.url, method, path, **body)
        except OSError as exc:                    # refused, cut off or too slow
            self.fail(f"no reply to {method} {path}: {exc}")

    def get(self, path: str) -> client.Response:
        return self.request("GET", path)

    def post(self, path: str, body: Any = None, raw: Optional[bytes] = None) -> client.Response:
        return self.request("POST", path, json_body=self.meant(path, body), raw_body=raw)

    def create(self, type_: str, name: str = "New", parent_id: Optional[str] = None) -> client.Response:
        return self.post(ELEMENTS, {"type": type_, "name": name, "parent_id": parent_id or self.cameo.root_id})

    def start_create(self, name: str) -> Pending:
        return self.start(ELEMENTS, {"type": "Class", "name": name, "parent_id": self.cameo.root_id})

    def start(self, path: str, body: Dict[str, Any]) -> Pending:
        return Pending(self.cameo.url, "POST", path, self.meant(path, body))

    @staticmethod
    def delete_path(element_id: str) -> str:
        return f"{ELEMENTS}/{quote(element_id, safe='')}/delete"

    # ---- the fake's state
    def wait_until_held(self, what: str) -> Dict[str, Any]:
        """Until the user interface thread ("edt") or a change of the model ("edit") is being held up."""
        end = time.monotonic() + 10
        while time.monotonic() < end:
            state = self.cameo.state()
            if state["held"] == what:
                return state
            time.sleep(0.02)
        self.fail(f"nothing was held up at {what!r}: the request made no change of the model within 10 s")

    def assert_untouched(self, before: Dict[str, Any], after: Dict[str, Any]) -> None:
        """The model, the drawings, the undo history and the session are as they were."""
        for key in ("elements", "diagrams", "undo_steps", "session_open"):
            self.assertEqual(after[key], before[key], key)

    def named(self, state: Dict[str, Any], name: str) -> Dict[str, Any]:
        """The only element with this name."""
        found = [e for e in state["elements"] if e["name"] == name]
        self.assertEqual(len(found), 1, name)
        return found[0]

    def names(self, state: Dict[str, Any]) -> list:
        return [e["name"] for e in state["elements"]]
