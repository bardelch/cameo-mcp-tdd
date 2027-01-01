"""CL-GLB-001 Envelope and routing (G-001, G-002)."""
import http.client
import socket
import time
from urllib.parse import urlsplit

from contract_constants import REQUEST_ARRIVES_S, REQUESTS_MAX, TOKEN_HEADER

from . import client
from .base import ConformanceCase, needs, target_url


MAX_BODY = 1_048_576


class EnvelopeAndRoutingTests(ConformanceCase):
    @needs()
    def test_t_glb_001_01_unknown_route_is_a_404_envelope(self):
        self.assert_error(self.get("/api/v1/no-such-route"), "ROUTE_NOT_FOUND")

    @needs()
    def test_t_glb_001_02_wrong_method_is_a_405_envelope(self):
        self.assert_error(self.post("/api/v1/status", {}), "METHOD_NOT_ALLOWED")
        self.assert_error(self.get("/api/v1/elements"), "METHOD_NOT_ALLOWED")

    @needs()
    def test_t_glb_001_03_success_replies_use_the_envelope(self):
        self.assert_ok(self.get("/api/v1/status"))

    @needs()
    def test_t_glb_001_04_paths_match_exactly(self):
        """G-011: no trailing-slash or case normalisation."""
        self.assert_error(self.get("/api/v1/status/"), "ROUTE_NOT_FOUND")
        self.assert_error(self.get("/API/v1/status"), "ROUTE_NOT_FOUND")

    @needs()
    def test_t_glb_001_05_bodies_must_be_json(self):
        """G-013: another content type is refused before the body is looked at; parameters do not matter."""
        send = lambda ctype: client.request(target_url(), "POST", "/api/v1/elements/query", raw_body=b"{}", content_type=ctype)  # noqa: E731
        for wrong in ("text/plain", "application/x-www-form-urlencoded", "application/jsonp"):
            with self.subTest(content_type=wrong):
                self.assert_error(send(wrong), "INVALID_REQUEST", details={"reason": "content_type"})
        for right in ("application/json", "Application/JSON; charset=utf-8"):
            with self.subTest(content_type=right):
                self.assert_error(send(right), "INVALID_REQUEST", details={"field": "parent_id", "reason": "missing"})

    @needs()
    def test_t_glb_001_06_only_this_computer_s_own_names_are_served(self):
        """G-020: a web page whose host name was made to point here sends that name, and gets nothing, on any route."""
        send = lambda host, path="/api/v1/status": client.request(target_url(), "GET", path, host=host)  # noqa: E731
        for wrong in ("evil.example", "evil.example:18740", "127.0.0.1.evil.example", "localhost.evil.example:18740",
                      "127.0.0.2", "evil.example@127.0.0.1", "127.0.0.1:evil"):
            with self.subTest(host=wrong):
                self.assert_error(send(wrong), "INVALID_REQUEST", details={"reason": "host"})
        self.assert_error(send("evil.example", "/api/v1/no-such-route"), "INVALID_REQUEST", details={"reason": "host"})
        for right in ("127.0.0.1", "127.0.0.1:1", "localhost", "LocalHost:18750"):
            with self.subTest(host=right):
                self.assert_ok(send(right))

    @needs()
    def test_t_glb_001_08_only_characters_that_xml_can_hold(self):
        """G-022: Cameo saves a project as XML, which cannot hold the others. They are refused wherever they are in a body."""
        def send(text, path="/api/v1/elements"):
            body = '{"project_id": "%s", "type": "Class", "name": "a%sb", "parent_id": "no-such-parent"}' % (self.project_id(), text)
            return client.request(target_url(), "POST", path, raw_body=body.encode())

        for wrong in ("\\u0000", "\\u0001", "\\u000b", "\\u001f", "\\ud800", "\\udc00x", "\\ufffe", "\\uffff"):
            with self.subTest(refused=wrong):
                self.assert_error(send(wrong), "INVALID_REQUEST", details={"reason": "invalid_character"})
        self.assert_error(send("\\u0000", "/api/v1/elements/query"), "INVALID_REQUEST", details={"reason": "invalid_character"})
        for raw in (b'{"z\\u0000": 1}', b'{"unknown": [{"deep": "\\u0000"}]}'):
            with self.subTest(refused=raw):
                self.assert_error(client.request(target_url(), "POST", "/api/v1/elements", raw_body=raw), "INVALID_REQUEST",
                                  details={"reason": "invalid_character"})
        for right in ("\\t", "\\n", "\\r", "\\u007f", "\\ud7ff", "\\ue000", "\\ufffd", "\\ud83d\\ude00", "\U0001f600"):
            with self.subTest(accepted=right):
                self.assertIn(send(right).body["error"]["code"], ("NO_ACTIVE_PROJECT", "PARENT_NOT_FOUND"))

    @needs()
    def test_t_glb_001_11_no_text_that_java_draws_as_a_web_page(self):
        """G-031: such a text in a model makes Java fetch the pictures it names. A request that only reads may look for one."""
        def send(**body):
            return self.post("/api/v1/elements", {"project_id": self.project_id(), "type": "Class", "name": "a", "parent_id": "no-such-parent", **body})

        for wrong in ("<html>", "<HTML>x", "<hTmL lang='en'>x", " \t\r\n<html>x", "<html"):
            with self.subTest(refused=wrong):
                self.assert_error(send(name=wrong), "INVALID_REQUEST", details={"reason": "html"})
        self.assert_error(send(metaclasses=["Class", "<html>"]), "INVALID_REQUEST", details={"reason": "html"})
        self.assert_error(send(name="<html>", zzz=1), "INVALID_REQUEST", details={"reason": "html"})
        self.assert_error(send(name="<html>", project_id=" "), "INVALID_REQUEST", details={"field": "project_id", "reason": "blank"})
        for right in ("html", "<b>a</b>", "a <html>", "< html>", "&lt;html>", "<ht ml>"):
            with self.subTest(accepted=right):
                self.assertIn(send(name=right).body["error"]["code"], ("NO_ACTIVE_PROJECT", "PARENT_NOT_FOUND"))
        self.assertIn(self.post("/api/v1/elements/query", {"parent_id": "<html>"}).body["error"]["code"], ("NO_ACTIVE_PROJECT", "PARENT_NOT_FOUND", "ELEMENT_NOT_FOUND"))

    @needs(api=9)
    def test_t_glb_001_12_such_a_text_can_be_replaced(self):
        """G-031: what an item expects to be there is not stored."""
        item = {"element_id": "no-such", "field": "documentation", "expected": "<html>old", "value": "new"}
        reply = self.post("/api/v1/texts/replace", {"items": [item]})
        self.assertIn(reply.body["error"]["code"], ("NO_ACTIVE_PROJECT", "ELEMENT_NOT_FOUND"))
        for body in ({"items": [{**item, "value": "<html>new"}]}, {"items": [item], "expected": "<html>"}):
            with self.subTest(body=body):
                self.assert_error(self.post("/api/v1/texts/replace", body), "INVALID_REQUEST", details={"reason": "html"})
        self.assert_error(self.post("/api/v1/elements/no-such/stereotypes", {"stereotype": "Mine", "values": {"expected": "<html>"}}),
                          "INVALID_REQUEST", details={"reason": "html"})

    def send_body(self, headers, chunks=()):
        """A request whose size is declared or not, as the headers say; the body may be missing."""
        connection = http.client.HTTPConnection(urlsplit(target_url()).netloc, timeout=15)
        try:
            connection.putrequest("POST", "/api/v1/elements/query")
            for name, value in {"Content-Type": "application/json", TOKEN_HEADER: client.target_token(), **headers}.items():
                connection.putheader(name, value)
            connection.endheaders()
            for chunk in chunks:
                connection.send(chunk)
            reply = connection.getresponse()
            return client.Response(reply.status, client.json.loads(reply.read()), b"")
        finally:
            connection.close()

    @needs()
    def test_t_glb_001_07_large_bodies_are_refused(self):
        """G-021: at most 1 MiB, whether the size is declared or not, and a declared size is enough to refuse."""
        fits, too_long = b"{}".ljust(MAX_BODY), b"{}".ljust(MAX_BODY + 1)
        chunked = lambda body: [b"%x\r\n" % len(body) + body + b"\r\n", b"0\r\n\r\n"]  # noqa: E731
        for name, headers, chunks in (("declared", {"Content-Length": str(len(fits))}, [fits]),
                                      ("chunked", {"Transfer-Encoding": "chunked"}, chunked(fits))):
            with self.subTest(fits=name):
                self.assert_error(self.send_body(headers, chunks), "INVALID_REQUEST", details={"field": "parent_id", "reason": "missing"})
        for name, headers, chunks in (("declared", {"Content-Length": str(len(too_long))}, [too_long]),
                                      ("chunked", {"Transfer-Encoding": "chunked"}, chunked(too_long)),
                                      ("declared, never sent", {"Content-Length": str(10 ** 10)}, [])):
            with self.subTest(refused=name):
                self.assert_error(self.send_body(headers, chunks), "INVALID_REQUEST", details={"reason": "too_large"})

    def unfinished(self, sent):
        """A connection that has sent the beginning of a request and then nothing."""
        address = urlsplit(target_url())
        connection = socket.create_connection((address.hostname, address.port), timeout=REQUEST_ARRIVES_S + 10)
        self.addCleanup(connection.close)
        connection.sendall(sent)
        return connection

    @needs()
    def test_t_glb_001_09_too_many_or_stalled_requests(self):
        """G-024: 16 at once, the next is refused at once, and a client that does not finish its request is dropped."""
        head = b"POST /api/v1/elements/query HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n" \
            + f"{TOKEN_HEADER}: {client.target_token()}\r\n".encode()
        begin = time.monotonic()
        stalled = [self.unfinished(head) for _ in range(5)]                                   # these do not count yet
        body = head + b"Content-Length: 100\r\n\r\n{"
        stalled += [self.unfinished(body) for _ in range(REQUESTS_MAX - 1)]
        time.sleep(1)                                                                         # they arrive in any order
        self.assert_ok(self.get("/api/v1/status"))
        time.sleep(0.2)
        stalled.append(self.unfinished(body))
        time.sleep(0.5)
        asked = time.monotonic()
        for reply in (self.get("/api/v1/status"), self.get("/api/v1/no-such-route"),
                      client.request(target_url(), "POST", "/api/v1/elements", raw_body=b"x" * 200_000)):
            self.assert_error(reply, "BUSY", details={})
        self.assertLess(time.monotonic() - asked, 3, "a request above the limit is refused at once")
        for connection in stalled:
            try:
                left = connection.recv(1000)
            except ConnectionError:
                left = b""
            except socket.timeout:
                self.fail("a client that never finished its request was not dropped")
            self.assertEqual(left, b"", "an unfinished request gets no reply")
        waited = time.monotonic() - begin
        self.assertGreater(waited, REQUEST_ARRIVES_S - 2)
        self.assertLess(waited, REQUEST_ARRIVES_S + 5)
        self.assert_ok(self.get("/api/v1/status"))
