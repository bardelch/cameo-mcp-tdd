"""The HTTP side: one request to the plugin, and every way it can fail (CL-MCP-002, CL-MCP-003 B6, B7)."""
import http.client
import io
import socket
import time

from . import strict_json

HOST = "127.0.0.1"  # A-003, A-004: not configurable
MAX_SOCKET_WAIT_S = 86400.0


class ToolError(Exception):
    """A failed tool result: `error` is a G-001 error object."""

    def __init__(self, code, message, details):
        super().__init__(message)
        self.code = code
        self.error = {"code": code, "message": message, "details": details}

    @classmethod
    def from_plugin(cls, error):
        """The plugin's error object, unchanged (CL-MCP-002 B5)."""
        made = cls(error["code"], error["message"], error["details"])
        made.error = error
        return made


class _DeadlineReader(io.RawIOBase):
    """Reads a socket under one deadline for the whole reply.

    http.client treats an end of stream inside the headers as the end of the headers. Here it is an
    error, because the connection dropped before a complete reply (CL-MCP-003 B7).
    """

    def __init__(self, owner):
        super().__init__()
        self._owner = owner
        self._tail = b""
        self._headers_done = False

    def readable(self):
        return True

    def readinto(self, buffer):
        count = self._owner.timed_socket().recv_into(buffer)
        if not self._headers_done:
            if count == 0:
                raise ConnectionResetError("connection closed before the end of the headers")
            seen = self._tail + bytes(memoryview(buffer)[:count])
            self._headers_done = b"\r\n\r\n" in seen or b"\n\n" in seen
            self._tail = seen[-3:]
        return count


class _DeadlineSocket:
    """The part of a socket that http.client uses, with a deadline instead of a per-call timeout."""

    def __init__(self, sock, deadline):
        self._sock = sock
        self._deadline = deadline

    def timed_socket(self):
        remaining = self._deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("deadline passed")
        self._sock.settimeout(min(remaining, MAX_SOCKET_WAIT_S))
        return self._sock

    def sendall(self, data):
        self.timed_socket().sendall(data)

    def makefile(self, mode):
        return io.BufferedReader(_DeadlineReader(self))

    def close(self):
        """Nothing yet: http.client closes its socket before the body of a "Connection: close" reply is
        read, and counts on the open file to keep it alive. Plugin._exchange closes the real socket."""


class Plugin:
    def __init__(self, port):
        self.port = port

    def request(self, route, timeout_s, path=None, body=None):
        """Send one request, never retried. Returns the envelope's `data`; raises ToolError.

        `route` is (method, path template); `path` is the real path when the template has an {id}.
        """
        method, template = route
        status, raw = self._exchange(method, path or template, timeout_s, body)
        try:
            envelope = strict_json.loads(raw)
        except ValueError:
            envelope = None
        out_of_sync = ToolError("PLUGIN_OUT_OF_SYNC",
                                f"The plugin does not serve {method} {template}. Redeploy the matching plugin.",
                                {"method": method, "path": template})
        if isinstance(envelope, dict):
            if envelope.get("ok") is True and isinstance(envelope.get("data"), dict):
                return envelope["data"]
            error = envelope.get("error")
            if (envelope.get("ok") is False and isinstance(error, dict) and isinstance(error.get("code"), str)
                    and isinstance(error.get("message"), str) and isinstance(error.get("details"), dict)):
                if error["code"] in ("ROUTE_NOT_FOUND", "METHOD_NOT_ALLOWED"):
                    raise out_of_sync
                raise ToolError.from_plugin(error)
        if status == 404:
            raise out_of_sync
        raise self._protocol_error(status)

    @staticmethod
    def _protocol_error(status):
        return ToolError("PLUGIN_PROTOCOL_ERROR", "The program on the plugin's port sent a reply that is not "
                         f"a bridge reply (HTTP status {status}).", {"http_status": status})

    def _unreachable(self, reason):
        return ToolError("PLUGIN_UNREACHABLE", f"No complete reply from the Cameo plugin on {HOST}:{self.port}: "
                         f"{reason}. Is Cameo running with the plugin?", {"port": self.port})

    def _exchange(self, method, path, timeout_s, body):
        deadline = time.monotonic() + timeout_s
        try:
            # A refused loopback connection takes about 2 s on Windows, so a limit that passes while
            # connecting still means that nothing accepted the connection.
            sock = socket.create_connection((HOST, self.port), timeout=min(timeout_s, MAX_SOCKET_WAIT_S))
        except OSError as exc:
            raise self._unreachable(exc) from None
        connection = http.client.HTTPConnection(HOST, self.port)
        connection.sock = _DeadlineSocket(sock, deadline)
        headers = {"Accept": "application/json", "Connection": "close"}
        payload = None
        if body is not None:
            payload = strict_json.dumps(body).encode("ascii")
            headers["Content-Type"] = "application/json"
        status = None
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            connection.request(method, path, body=payload, headers=headers)
            response = connection.getresponse()
            status = response.status
            return status, response.read()
        except TimeoutError:
            raise ToolError("TIMEOUT", f"The plugin did not answer within {timeout_s} s. A write may still have "
                            "been committed: read back before repeating it.", {"timeout_s": timeout_s}) from None
        except (http.client.IncompleteRead, OSError) as exc:  # RemoteDisconnected is an OSError too
            raise self._unreachable(exc or type(exc).__name__) from None
        except http.client.HTTPException:
            raise self._protocol_error(status) from None
        finally:
            connection.close()
            sock.close()
