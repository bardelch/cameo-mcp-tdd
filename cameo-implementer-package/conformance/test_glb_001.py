"""CL-GLB-001 Envelope and routing (G-001, G-002)."""
import http.client
import socket
import time
from urllib.parse import urlsplit

from contract_constants import REQUEST_ARRIVES_S, REQUESTS_MAX, TOKEN_HEADER

from . import client
from .base import ConformanceCase, declared_api, needs, target_url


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

    PLAIN = "R&D <b>'x' \"y\"</b> &lt; a < b <IMG SRC=x> List<String> <!DOCTYPE html><html>"      # holds HTML, but does not begin with it
    PAGE = "<html><head></head><body><p>a<br><i>b</i><u>c</u></p><ul><li>d &lt; e</li></ul><ol><li>e</li></ol><table><tr><th>f</th><td>g</td></tr></table></body></html>"
    NO_PAGES = ("<html><img src='http://x/y'></html>", "<HTML>x", " \t\r\n<Html lang='en'>", "<html><a href=\"http://x\">y</a></html>", "<html><p style='x'>y</p></html>",
                "<html><<b>img src=x></html>", "<html><script>x</script></html>", "<html", "<html><B>x</B></html>", "<html><!-- x --></html>", "<html><br/></html>")
    HIDDEN = ("a\u202ebc", "a\u2066b", "a\u2069", "a" + "".join(chr(0xe0000 + ord(c)) for c in "hi"))
    SEEN = ("\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645", "\U0001f469\u200d\U0001f527", "a\u200fb")

    def assert_refused(self, send, field, formatting=False):
        """`send` stores a text, and is given one that may not be stored after the other."""
        for reason, texts in (("html", self.NO_PAGES + (() if formatting else (self.PAGE,))), ("hidden_character", self.HIDDEN)):
            for text in texts:
                with self.subTest(text=text, field=field):
                    self.assert_error(send(text), "INVALID_REQUEST", details={"field": field, "reason": reason})

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_glb_001_11_names_are_stored_as_sent_or_refused(self):
        """G-031, G-032"""
        pkg = self.fresh_package()
        for name in (self.PLAIN, *self.SEEN):
            with self.subTest(name=name):
                made = self.create_ok("Class", name, pkg)
                self.assertEqual(made["name"], name)
                self.assertEqual([c["id"] for c in self.query_all(parent_id=pkg, name=name)], [made["id"]])
        count = len(self.query_all(parent_id=pkg))
        self.assert_refused(lambda text: self.post("/api/v1/elements", {"type": "Class", "name": text, "parent_id": pkg}), "name")
        self.assert_refused(lambda text: self.post("/api/v1/elements", {"type": "Comment", "name": text, "parent_id": pkg}), "name", formatting=True)
        self.assertEqual(len(self.query_all(parent_id=pkg)), count)
        self.assert_ok(self.post("/api/v1/elements", {"type": "Comment", "name": self.PAGE, "parent_id": pkg}))
        for text in (self.PAGE, self.HIDDEN[0]):
            self.assertEqual(self.query_all(parent_id=pkg, name=text), [], "one may look for what may not be stored")

    @needs(api=2)
    def test_t_glb_001_12_the_names_of_diagrams_and_relationships(self):
        self.assert_refused(lambda text: self.post("/api/v1/diagrams", {"type": "BDD", "name": text, "parent_id": "x"}), "name")
        ends = {"source_id": "a", "target_id": "b"}
        self.assert_refused(lambda text: self.relate(type="Composition", part_name=text, **ends), "part_name")
        if declared_api() >= 6:
            for field in ("end_name", "name"):
                self.assert_refused(lambda text: self.relate(type="DirectedAssociation", **{field: text}, **ends), field)

    @needs("uml-project", "sysml-project", mutates=True, api=3)
    def test_t_glb_001_13_texts_may_have_simple_formatting(self):
        element, note = (self.create_ok(kind, "a", self.fresh_package())["id"] for kind in ("Class", "Comment"))
        for text in (self.PLAIN, *self.SEEN, self.PAGE):
            with self.subTest(text=text):
                self.assertEqual(self.assert_ok(self.set_spec(element, documentation=text))["documentation"], text)
                self.assertEqual(self.specification(element)["documentation"], text)
                self.assertEqual(self.assert_ok(self.set_spec(note, properties={"body": text}))["properties"]["body"], text)
        self.assert_refused(lambda text: self.set_spec(element, documentation=text), "documentation", formatting=True)
        self.assert_refused(lambda text: self.set_spec(note, properties={"body": text}), "properties.body", formatting=True)
        self.assert_refused(lambda text: self.set_spec(element, name=text), "name")

    @needs("uml-project", "sysml-project", mutates=True, api=3)
    def test_t_glb_001_14_formatting_is_not_lost_by_accident(self):
        pkg, page = self.fresh_package(), "<html><b>c</b></html>"
        element, note = self.create_ok("Class", "a", pkg)["id"], self.create_ok("Comment", page, pkg)["id"]
        self.assert_ok(self.set_spec(element, documentation=page))
        for name, target, body in (("documentation", element, {"documentation": "plain"}), ("documentation", element, {"documentation": None}),
                                   ("body", note, {"properties": {"body": "plain"}})):
            with self.subTest(body=body):
                self.assert_error(self.set_spec(target, **body), "INVALID_VALUE", details={"name": name, "reason": "formatted"})
        self.assertEqual(self.specification(element)["documentation"], page)
        self.assert_ok(self.set_spec(element, documentation=page, name="b"))
        if declared_api() >= 9:
            def replace(field, expected, value):
                return self.post("/api/v1/texts/replace", {"items": [{"element_id": element, "field": field, "expected": expected, "value": value}], "allow_write": True})
            self.assert_refused(lambda text: replace("documentation", page, text), "items[0].value", formatting=True)
            self.assert_refused(lambda text: replace("name", "b", text), "items[0].value")
            self.assert_ok(replace("documentation", page, self.PLAIN))
            self.assertEqual(self.specification(element)["documentation"], self.PLAIN)

    @needs("sysml-project", mutates=True, api=3)
    def test_t_glb_001_15_the_tags_of_a_requirement(self):
        pkg = self.fresh_package()
        need = self.create_ok("Requirement", "need", pkg)["id"]
        tags = lambda: self.specification(need)["stereotypes"][0]["values"]  # noqa: E731
        apply = lambda **values: self.stereotype(need, stereotype="Requirement", values=values)  # noqa: E731
        self.assert_refused(lambda text: apply(Text=text), "values.Text", formatting=True)
        for text in (self.PLAIN, self.PAGE):
            self.assert_ok(apply(Text=text, Id="R&1"))
            self.assertEqual(tags(), {"Text": text, "Id": "R&1"})
        for text in ("plain", None):
            self.assert_error(apply(Text=text), "INVALID_VALUE", details={"name": "Text", "reason": "formatted"})
        if declared_api() >= 10:
            send = lambda **item: self.post("/api/v1/requirements/import", {"items": [item], "allow_write": True})  # noqa: E731
            old = {"element_id": need, "expected": {"text": self.PAGE}}
            self.assert_refused(lambda text: send(**old, values={"text": text}), "items[0].values.text", formatting=True)
            self.assert_refused(lambda text: send(name=text, parent_id=pkg), "items[0].name")
            self.assert_refused(lambda text: send(name="n", text=text, parent_id=pkg), "items[0].text", formatting=True)
            self.assert_ok(send(**old, values={"text": self.PLAIN}))
            self.assertEqual(tags()["Text"], self.PLAIN)

    @needs(api=3)
    def test_t_glb_001_16_runnable_text(self):
        """Checked with the rest of the body, before any switch."""
        code = lambda **more: {"language": "English", "body": "x", **more}  # noqa: E731
        transition, specification = "/api/v1/transitions/no-such", "/api/v1/elements/no-such/specification"
        cases = [(transition, "guard", lambda t: {"guard": t}), (transition, "effect.body", lambda t: {"effect": code(body=t)}),
                 (transition, "triggers[0].expression", lambda t: {"triggers": [{"kind": "change", "expression": t}]}),
                 (transition, "triggers[0].name", lambda t: {"triggers": [{"kind": "change", "expression": "x", "name": t}]}),
                 ("/api/v1/states/no-such/behaviors", "entry.language", lambda t: {"entry": code(language=t)}),
                 (specification, "properties.expression", lambda t: {"properties": {"expression": t}})]
        if declared_api() >= 6:
            cases += [(specification, "properties.goal", lambda t: {"properties": {"goal": t}}),
                      ("/api/v1/relationships", "guard", lambda t: {"type": "ControlFlow", "source_id": "a", "target_id": "b", "guard": t})]
        for path, field, body in cases:
            self.assert_refused(lambda text: self.post(path, body(text)), field)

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
