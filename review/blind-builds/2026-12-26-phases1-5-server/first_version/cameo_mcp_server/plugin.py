"""One HTTP request to the plugin, and what its reply means (CL-MCP-002 errors, CL-MCP-003 B6 and B7)."""
import http.client
import io
import re
import socket
import time
from urllib.parse import quote

from . import jsontext
from .errors import ToolError, protocol_error

HOST = "127.0.0.1"
_MAX_WAIT = 1_000_000.0  # seconds; the operating systems do not take larger socket timeouts
_HTTP_START = re.compile(rb"HTTP/\d")


class _TimeUp(Exception):
    pass


class _Deadline:
    def __init__(self, seconds):
        self._end = time.monotonic() + min(seconds, _MAX_WAIT)

    def left(self):
        left = self._end - time.monotonic()
        if left <= 0:
            raise _TimeUp()
        return left


class _Reader(io.RawIOBase):
    """Reads the socket against one deadline, however slowly the bytes come, and remembers the reply's head."""

    def __init__(self, sock, deadline):
        self._sock, self._deadline = sock, deadline
        self.head = b""
        self.head_complete = False

    def readable(self):
        return True

    def readinto(self, buffer):
        self._sock.settimeout(self._deadline.left())
        try:
            count = self._sock.recv_into(buffer)
        except socket.timeout:
            raise _TimeUp() from None
        if not self.head_complete:
            self.head += bytes(buffer[:count])
            self.head_complete = b"\r\n\r\n" in self.head or b"\n\n" in self.head
        return count


class _ReplySource:
    """What http.client.HTTPResponse needs of a socket."""

    def __init__(self, reader):
        self._reader = reader

    def makefile(self, mode):
        return io.BufferedReader(self._reader)


class Plugin:
    def __init__(self, port):
        self.port = port

    def call(self, method, template, timeout, element_id=None, body=None):
        """Send one request, never repeated. Returns the reply's data object or raises ToolError."""
        path = template if element_id is None else template.replace("{id}", quote(element_id, safe=""))
        payload = None if body is None else jsontext.dumps(body).encode("ascii")
        status, raw = self._exchange(method, path, payload, timeout)
        return self._interpret(method, template, status, raw)

    def _unreachable(self, sent, why):
        details = {"port": self.port}
        if sent:
            details["sent"] = True
            why += ". The request had been sent; after a write, read back before repeating it"
        return ToolError("PLUGIN_UNREACHABLE", "Cameo plugin on %s:%d: %s" % (HOST, self.port, why), details)

    def _exchange(self, method, path, payload, timeout):
        head = "%s %s HTTP/1.1\r\nHost: %s:%d\r\nAccept: application/json\r\nConnection: close\r\n" % (
            method, path, HOST, self.port)
        if payload is not None:
            head += "Content-Type: application/json\r\nContent-Length: %d\r\n" % len(payload)
        message = (head + "\r\n").encode("ascii") + (payload or b"")
        deadline = _Deadline(timeout)
        try:
            sock = socket.create_connection((HOST, self.port), timeout=deadline.left())
        except (OSError, _TimeUp) as error:
            raise self._unreachable(False, "no connection (%s)" % (error or "time limit")) from None
        sent = 0
        reader = None
        try:
            view = memoryview(message)
            while sent < len(message):
                sock.settimeout(deadline.left())
                sent += sock.send(view[sent:])
            reader = _Reader(sock, deadline)
            response = http.client.HTTPResponse(_ReplySource(reader), method=method)
            response.begin()
            if not reader.head_complete:
                raise ConnectionError("the reply ended inside its headers")
            return response.status, response.read()
        except (_TimeUp, socket.timeout):
            raise ToolError("TIMEOUT", "The plugin did not finish its reply within %s s. A write may still be carried "
                            "out; read back before repeating it" % timeout, {"timeout_s": timeout}) from None
        except (http.client.IncompleteRead, OSError) as error:
            raise self._unreachable(sent > 0, "the connection dropped (%s)" % error) from None
        except (http.client.HTTPException, ValueError):
            start = reader.head if reader else b""
            if b"\n" not in start and (b"HTTP/".startswith(start) or _HTTP_START.match(start)):
                raise self._unreachable(True, "the reply was cut off") from None
            raise protocol_error(None, "The reply on port %d is not HTTP" % self.port) from None
        finally:
            sock.close()

    def _interpret(self, method, template, status, raw):
        try:
            reply = jsontext.loads(raw)
        except ValueError:
            reply = None
        if isinstance(reply, dict):
            if reply.get("ok") is True and isinstance(reply.get("data"), dict):
                return reply["data"]
            error = reply.get("error")
            if (reply.get("ok") is False and isinstance(error, dict) and isinstance(error.get("code"), str)
                    and isinstance(error.get("message"), str) and isinstance(error.get("details"), dict)):
                if error["code"] in ("ROUTE_NOT_FOUND", "METHOD_NOT_ALLOWED"):
                    raise self._out_of_sync(method, template)
                raise ToolError.from_plugin(error)
        if status == 404:
            raise self._out_of_sync(method, template)
        raise protocol_error(status, "The plugin's reply to %s %s (HTTP %d) is not a contract envelope"
                             % (method, template, status))

    @staticmethod
    def _out_of_sync(method, template):
        return ToolError("PLUGIN_OUT_OF_SYNC", "The plugin does not serve %s %s; plugin and server do not match"
                         % (method, template), {"method": method, "path": template})
