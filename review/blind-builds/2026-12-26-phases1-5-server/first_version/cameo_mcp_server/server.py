"""JSON-RPC over stdio (CL-MCP-001)."""
import os
import queue
import sys
import threading

from . import __version__, jsontext
from . import catalogue as cat
from .bridge import Bridge

PROTOCOL_VERSION = "2025-06-18"
GRACE_S = 3.5  # after stdin closes, for requests still running; the contract allows 5 s in all

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS = -32700, -32600, -32601, -32602


class RpcError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _valid_id(value):
    return isinstance(value, (str, int, float)) and not isinstance(value, bool)


class Server:
    def __init__(self, config, output):
        self._bridge = Bridge(config)
        self._output = output
        self._writing = threading.Lock()

    def run(self, lines):
        """Read on this thread and work on another, so that the end of stdin is seen while a request runs."""
        waiting = queue.SimpleQueue()
        worker = threading.Thread(target=self._work, args=(waiting,), daemon=True)
        worker.start()
        try:
            for line in lines:
                waiting.put(line)
        except (OSError, KeyboardInterrupt):
            pass
        waiting.put(None)
        worker.join(GRACE_S)
        # Leave between two messages, not inside one, unless the client has stopped reading.
        self._writing.acquire(timeout=0.5)
        os._exit(0)

    def _work(self, waiting):
        for line in iter(waiting.get, None):
            reply = self.handle(line)
            if reply is None:
                continue
            data = jsontext.dumps(reply).encode("ascii") + b"\n"
            with self._writing:
                try:
                    self._output.write(data)
                    self._output.flush()
                except (OSError, ValueError):
                    return  # the client is gone

    def handle(self, line):
        """The reply to one line, or None."""
        if not line.strip():
            return None
        request_id = None
        try:
            try:
                message = jsontext.loads(line)
            except ValueError:
                raise RpcError(PARSE_ERROR, "Not a line of UTF-8 JSON") from None
            if not isinstance(message, dict):
                raise RpcError(INVALID_REQUEST, "Not a JSON-RPC request object")
            method = message.get("method")
            if "method" not in message and ("result" in message or "error" in message):
                return None  # a reply to a request this server never made
            if "id" in message:
                if not _valid_id(message["id"]):
                    raise RpcError(INVALID_REQUEST, "id must be a string or a number")
                request_id = message["id"]
            if not isinstance(method, str):
                raise RpcError(INVALID_REQUEST, "method must be a string")
            if "id" not in message:
                return None  # a notification: no reply, and nothing is carried out
            return {"jsonrpc": "2.0", "id": request_id, "result": self._dispatch(method, message.get("params"))}
        except RpcError as error:
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": error.code, "message": str(error)}}

    def _dispatch(self, method, params):
        if method == "initialize":
            return {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {}},
                    "serverInfo": {"name": "cameo-mcp-server", "version": __version__}}
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": [tool.listing() for tool in cat.TOOLS]}
        if method == "tools/call":
            return self._call_tool(params)
        raise RpcError(METHOD_NOT_FOUND, "Unknown method %s" % method)

    def _call_tool(self, params):
        name = params.get("name") if isinstance(params, dict) else None
        tool = cat.BY_NAME.get(name) if isinstance(name, str) else None
        if tool is None:
            raise RpcError(INVALID_PARAMS, "Unknown tool: %r" % (name,))
        arguments = params.get("arguments", {})
        if not isinstance(arguments, dict):
            raise RpcError(INVALID_PARAMS, "arguments must be an object")
        return self._bridge.call(tool, arguments)


def main(config):
    output = sys.stdout.buffer
    sys.stdout = sys.stderr  # stdout carries messages only, whatever a library prints
    Server(config, output).run(iter(sys.stdin.buffer.readline, b""))
