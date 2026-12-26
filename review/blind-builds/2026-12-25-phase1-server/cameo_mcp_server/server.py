"""MCP over stdio: JSON-RPC framing, the handshake and shutdown (CL-MCP-001)."""
import queue
import sys
import threading
import traceback

from . import __version__, strict_json
from .plugin import ToolError
from .tools import CATALOGUE

PROTOCOL_VERSION = "2025-06-18"
DRAIN_S = 4.0  # after stdin closes, time for requests already received; the contract allows 5 s in all

PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS = -32700, -32600, -32601, -32602


class RpcError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class Server:
    def __init__(self, bridge, stdin, stdout):
        self._bridge = bridge
        self._stdin = stdin
        self._stdout = stdout
        self._client_gone = False

    def run(self):
        """Serve until stdin ends. Requests run on a worker, so a slow plugin cannot hide the end of stdin."""
        lines = queue.Queue()
        worker = threading.Thread(target=self._work, args=(lines,), daemon=True)
        worker.start()
        for line in self._stdin:
            lines.put(line)
        lines.put(None)
        worker.join(DRAIN_S)

    def _work(self, lines):
        while (line := lines.get()) is not None:
            if self._client_gone:
                continue
            reply = self._reply_to(line)
            if reply is not None:
                try:
                    self._stdout.write(strict_json.dumps(reply).encode("ascii") + b"\n")
                    self._stdout.flush()
                except (OSError, ValueError):
                    self._client_gone = True

    def _reply_to(self, line):
        if not line.strip():
            return None
        request_id = None
        try:
            try:
                message = strict_json.loads(line)
            except ValueError as exc:
                raise RpcError(PARSE_ERROR, f"Not a JSON message: {exc}") from None
            if not isinstance(message, dict):
                raise RpcError(INVALID_REQUEST, "A message must be one JSON object")
            has_id = "id" in message
            if has_id and isinstance(message["id"], (str, int, float)) and not isinstance(message["id"], bool):
                request_id = message["id"]
            if "method" not in message and ("result" in message or "error" in message):
                return None  # a response; this server never asks anything
            if (message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str)
                    or (has_id and request_id is None)):
                raise RpcError(INVALID_REQUEST, "Not a JSON-RPC 2.0 request")
            if not has_id:
                return None  # a notification: no reply, and nothing here needs one
            result = self._dispatch(message["method"], message.get("params", {}))
            return {"jsonrpc": "2.0", "id": request_id, "result": result}
        except RpcError as error:
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": error.code, "message": error.message}}
        except Exception:
            traceback.print_exc(file=sys.stderr)
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32603, "message": "Internal error"}}

    def _dispatch(self, method, params):
        if method == "initialize":
            return {"protocolVersion": PROTOCOL_VERSION, "capabilities": {"tools": {}},
                    "serverInfo": {"name": "cameo-mcp-server", "version": __version__}}
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": [tool.listing() for tool in CATALOGUE.values()]}
        if method == "tools/call":
            return self._call_tool(params)
        raise RpcError(METHOD_NOT_FOUND, f"Unknown method: {method}")

    def _call_tool(self, params):
        name = params.get("name") if isinstance(params, dict) else None
        tool = CATALOGUE.get(name) if isinstance(name, str) else None
        if tool is None:
            raise RpcError(INVALID_PARAMS, f"Unknown tool: {name!r}")
        arguments = params.get("arguments", {})
        if not isinstance(arguments, dict):
            raise RpcError(INVALID_PARAMS, "arguments must be an object")
        try:
            content, failed = self._bridge.call(tool, arguments), False
        except ToolError as error:
            content, failed = error.error, True
        except Exception:
            traceback.print_exc(file=sys.stderr)
            content, failed = {"code": "INTERNAL_ERROR", "message": "Unexpected fault in the MCP server; see its "
                               "stderr.", "details": {}}, True
        return {"content": [{"type": "text", "text": strict_json.dumps(content)}],
                "structuredContent": content, "isError": failed}
