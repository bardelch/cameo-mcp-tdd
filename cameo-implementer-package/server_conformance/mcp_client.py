"""Minimal MCP stdio client (JSON-RPC 2.0, one message per line), stdlib only."""
import json
import os
import queue
import shlex
import subprocess
import threading
import time
from typing import Any, Dict, List, Optional

from contract_constants import MCP_PROTOCOL_VERSION


class McpError(Exception):
    pass


def command_argv(command: str) -> Any:
    """CAMEO_SERVER_CMD as Popen wants it. POSIX: split with shell rules. Windows: pass the
    command line unsplit, because Windows parses it itself and shlex would strip the backslashes
    out of paths such as C:\\venv\\Scripts\\python.exe."""
    return command if os.name == "nt" else shlex.split(command)


class McpClient:
    def __init__(self, command: str, env: Dict[str, str]) -> None:
        self.proc = subprocess.Popen(
            command_argv(command), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env={**os.environ, **env})
        self.lines: List[bytes] = []          # every raw stdout line, for T-MCP-001-05
        self.stderr = bytearray()
        self._messages: "queue.Queue[Any]" = queue.Queue()
        self._next_id = 0
        self._readers = [threading.Thread(target=self._read_stdout, daemon=True),
                         threading.Thread(target=self._read_stderr, daemon=True)]
        for reader in self._readers:
            reader.start()

    def _read_stdout(self) -> None:
        for line in self.proc.stdout:
            self.lines.append(line)
            try:
                self._messages.put(json.loads(line.decode("utf-8")))
            except ValueError:
                self._messages.put({"__unparseable__": line})
        self._messages.put(None)

    def _read_stderr(self) -> None:
        for chunk in iter(lambda: self.proc.stderr.read(4096), b""):
            self.stderr.extend(chunk)

    def send(self, message: Dict[str, Any]) -> None:
        self.proc.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def notify(self, method: str, params: Optional[Dict[str, Any]] = None) -> None:
        self.send({"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {})})

    def request(self, method: str, params: Optional[Dict[str, Any]] = None, timeout: float = 60.0) -> Dict[str, Any]:
        """Send a request and return the whole response message (result or error)."""
        self._next_id += 1
        rid = self._next_id
        self.send({"jsonrpc": "2.0", "id": rid, "method": method, **({"params": params} if params is not None else {})})
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise McpError(f"no reply to {method} within {timeout}s; stderr: {bytes(self.stderr)[-500:]!r}")
            try:
                msg = self._messages.get(timeout=remaining)
            except queue.Empty:
                continue
            if msg is None:
                raise McpError(f"server closed stdout during {method}; stderr: {bytes(self.stderr)[-500:]!r}")
            if isinstance(msg, dict) and msg.get("id") == rid and ("result" in msg or "error" in msg):
                return msg
            # server-initiated requests/notifications are ignored by this client

    def initialize(self, version: str = MCP_PROTOCOL_VERSION) -> Dict[str, Any]:
        reply = self.request("initialize", {"protocolVersion": version, "capabilities": {},
                                            "clientInfo": {"name": "cameo-server-conformance", "version": "0"}})
        self.notify("notifications/initialized")
        return reply

    def call_tool(self, name: str, arguments: Any = None, *, omit_arguments: bool = False,
                  timeout: float = 60.0) -> Dict[str, Any]:
        params: Dict[str, Any] = {"name": name}
        if not omit_arguments:
            params["arguments"] = {} if arguments is None else arguments
        return self.request("tools/call", params, timeout=timeout)

    def drain(self, seconds: float) -> List[Any]:
        """Collect whatever arrives in the next `seconds` (to check that nothing does)."""
        out, deadline = [], time.monotonic() + seconds
        while time.monotonic() < deadline:
            try:
                msg = self._messages.get(timeout=max(0.0, deadline - time.monotonic()))
            except queue.Empty:
                break
            if msg is None:
                break
            out.append(msg)
        return out

    def close(self, timeout: float = 5.0) -> Optional[int]:
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            code: Optional[int] = self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
            code = None
        for reader in self._readers:
            reader.join(timeout=2)
        for stream in (self.proc.stdout, self.proc.stderr):
            stream.close()
        return code
