"""Start the fake Cameo with a plugin in it, and control it."""
import json
import os
import subprocess
import tempfile
import threading
from typing import Any, Dict, Optional, Sequence

from contract_constants import TEST_TOKEN, TOKEN_PROPERTY

from .build import java_tool

START_LIMIT_S = 60


class FakeCameo:
    """One running fake Cameo. Every command returns its state afterwards (see README.md)."""

    def __init__(self, jar: str, plugin_class: str, classpath: str, port: int, scenario: str = "sysml-project",
                 suite: bool = False, jvm_args: Sequence[str] = (), boot: bool = False,
                 token: Optional[str] = TEST_TOKEN) -> None:
        # boot: load Cameo's classes from the boot class path, where a class has no code source (T-HSK-001-07)
        cameo = [f"-Xbootclasspath/a:{jar}", "-cp", classpath] if boot else ["-cp", os.pathsep.join((jar, classpath))]
        project = os.path.join(tempfile.gettempdir(), scenario + ".mdzip")   # only a name: nothing is read or written
        self.port = port
        self.url = f"http://127.0.0.1:{port}"
        self._log = tempfile.TemporaryFile()
        self._process = subprocess.Popen(
            [java_tool("java"), "-Djava.awt.headless=true", f"-Dcameo.mcp.port={port}",
             *([f"-D{TOKEN_PROPERTY}={token}"] if token is not None else []), *jvm_args, *cameo,
             "fakecameo.Main", plugin_class, scenario, project, *(["suite"] if suite else [])],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._log, text=True, encoding="utf-8")
        try:
            hello = self._read()
            if "error" in hello:
                raise RuntimeError(f"{hello['error']}\n{self.output()}")
        except BaseException:
            self.stop()
            raise
        self.root_id: Optional[str] = hello.get("root_id")
        self.suite_id: Optional[str] = hello.get("suite_id")
        self.read_only_id: Optional[str] = hello.get("read_only_id")

    def _read(self) -> Dict[str, Any]:
        timer = threading.Timer(START_LIMIT_S, self._process.kill)
        timer.start()
        try:
            line = self._process.stdout.readline()
        finally:
            timer.cancel()
        if not line:
            raise RuntimeError("the fake Cameo stopped or did not answer:\n" + self.output())
        return json.loads(line)

    def output(self) -> str:
        """What the plugin and Java printed."""
        self._log.seek(0)
        return self._log.read().decode("utf-8", "replace")[-4000:]

    def command(self, *words: Any) -> Dict[str, Any]:
        self._process.stdin.write(" ".join(map(str, words)) + "\n")
        self._process.stdin.flush()
        reply = self._read()
        if "error" in reply:
            raise RuntimeError(f"{words}: {reply['error']}")
        return reply

    def state(self) -> Dict[str, Any]:
        return self.command("state")

    def stop(self) -> None:
        try:
            self._process.stdin.close()
            self._process.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            self._process.kill()
            self._process.wait()
        self._process.stdout.close()
        self._log.close()
