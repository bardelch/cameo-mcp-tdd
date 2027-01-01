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

    SENT = "R&D <b>'x' \"y\"</b> &lt; <IMG SRC=x> <b class='c'>"
    AS_NAME = "R&amp;D &lt;b&gt;&#039;x&#039; &quot;y&quot;&lt;/b&gt; &lt; &lt;IMG SRC=x&gt; &lt;b class=&#039;c&#039;&gt;"
    AS_TEXT = "R&amp;D <b>&#039;x&#039; &quot;y&quot;</b> &lt; &lt;IMG SRC=x&gt; &lt;b class=&#039;c&#039;&gt;"

    @needs("uml-project", "sysml-project", mutates=True)
    def test_t_glb_001_11_names_are_escaped(self):
        """G-031: every character that HTML gives a meaning, once; the same name can be sent again."""
        pkg = self.fresh_package()
        for sent, stored in ((self.SENT, self.AS_NAME), (self.AS_NAME, self.AS_NAME), ("<html><img src='http://x/y'>", "&lt;html&gt;&lt;img src=&#039;http://x/y&#039;&gt;"),
                             ("&amp;lt; &copy; &#60;b&#62; &#39;", "&amp;lt; &amp;copy; &amp;#60;b&amp;#62; &amp;#39;"), ("Plain (1) - ü", "Plain (1) - ü")):
            with self.subTest(sent=sent):
                made = self.create_ok("Class", sent, pkg)
                self.assertEqual(made["name"], stored)
                self.assertEqual(self.assert_ok(self.get_element(made["id"]))["name"], stored)
        self.assertEqual(len(self.query_all(parent_id=pkg, name=self.AS_NAME)), 2)
        self.assertEqual(self.query_all(parent_id=pkg, name=self.SENT), [], "what one looks for is not escaped")

    @needs("sysml-project", mutates=True, api=2)
    def test_t_glb_001_12_the_names_of_diagrams_and_relationships(self):
        pkg = self.fresh_package()
        a, b = (self.create_ok("Class", n, pkg)["id"] for n in "ab")
        self.assertEqual(self.assert_ok(self.post("/api/v1/diagrams", {"type": "BDD", "name": self.SENT, "parent_id": pkg}))["name"], self.AS_NAME)
        part = self.assert_ok(self.relate(type="Composition", source_id=a, target_id=b, part_name=self.SENT))["part_property_id"]
        self.assertEqual(self.assert_ok(self.get_element(part))["name"], self.AS_NAME)
        if declared_api() >= 6:
            made = self.assert_ok(self.relate(type="DirectedAssociation", source_id=a, target_id=b, end_name=self.SENT, name=self.SENT))
            self.assertEqual(made["name"], self.AS_NAME)
            self.assertEqual(self.assert_ok(self.get_element(made["target_end_id"]))["name"], self.AS_NAME)

    @needs("uml-project", "sysml-project", mutates=True, api=3)
    def test_t_glb_001_13_texts_keep_simple_formatting(self):
        pkg = self.fresh_package()
        element, note = self.create_ok("Class", "a", pkg)["id"], self.create_ok("Comment", self.SENT, pkg)["id"]
        self.assertEqual(self.specification(note)["properties"]["body"], self.AS_TEXT)
        whole = "<html><head></head><body><p>a<br><i>b</i><u>c</u></p><ul><li>d</li></ul><ol><li>e</li></ol><table><tr><th>f</th><td>g</td></tr></table></body></html>"
        for sent, stored in ((self.SENT, self.AS_TEXT), (self.AS_TEXT, self.AS_TEXT), (whole, whole),
                             ("<a href=\"http://x\">y</a><script>z</script><!-- -->", "&lt;a href=&quot;http://x&quot;&gt;y&lt;/a&gt;&lt;script&gt;z&lt;/script&gt;&lt;!-- --&gt;"),
                             ("<<b>img src=x>", "&lt;<b>img src=x&gt;")):
            with self.subTest(sent=sent):
                made = self.create_ok("Class", "n", pkg)["id"]
                self.assertEqual(self.assert_ok(self.set_spec(made, documentation=sent))["documentation"], stored)
                self.assertEqual(self.specification(made)["documentation"], stored)
        self.assertEqual(self.assert_ok(self.set_spec(element, name=self.SENT))["name"], self.AS_NAME)

    @needs("uml-project", "sysml-project", mutates=True, api=3)
    def test_t_glb_001_14_formatting_is_not_lost_by_accident(self):
        pkg = self.fresh_package()
        element, note = self.create_ok("Class", "a", pkg)["id"], self.create_ok("Comment", "<b>c</b>", pkg)["id"]
        self.assert_ok(self.set_spec(element, documentation="<b>c</b>"))
        for name, target, body in (("documentation", element, {"documentation": "plain"}), ("documentation", element, {"documentation": None}),
                                   ("body", note, {"properties": {"body": "plain"}})):
            with self.subTest(body=body):
                self.assert_error(self.set_spec(target, **body), "INVALID_VALUE", details={"name": name, "reason": "formatted"})
        self.assertEqual(self.specification(element)["documentation"], "<b>c</b>")
        self.assert_ok(self.set_spec(element, documentation="<b>c</b>", name="b"))
        if declared_api() >= 9:
            item = {"element_id": element, "field": "documentation", "expected": "<b>c</b>", "value": "<i>it's</i>"}
            self.assert_ok(self.post("/api/v1/texts/replace", {"items": [item], "allow_write": True}))
            self.assertEqual(self.specification(element)["documentation"], "<i>it&#039;s</i>")
            self.assert_ok(self.post("/api/v1/texts/replace", {"items": [{"element_id": element, "field": "name", "expected": "b", "value": self.SENT}], "allow_write": True}))
            self.assertEqual(self.specification(element)["name"], self.AS_NAME)

    @needs("sysml-project", mutates=True, api=3)
    def test_t_glb_001_15_the_tags_of_a_requirement(self):
        pkg = self.fresh_package()
        need = self.create_ok("Requirement", "need", pkg)["id"]
        tags = lambda: self.specification(need)["stereotypes"][0]["values"]  # noqa: E731
        self.assert_ok(self.stereotype(need, stereotype="Requirement", values={"Text": self.SENT, "Id": "R&1"}))
        self.assertEqual(tags(), {"Text": self.AS_TEXT, "Id": "R&amp;1"})
        for text in ("plain", None):
            self.assert_error(self.stereotype(need, stereotype="Requirement", values={"Text": text}), "INVALID_VALUE", details={"name": "Text", "reason": "formatted"})
        if declared_api() >= 10:
            item = {"element_id": need, "values": {"name": self.SENT, "text": "a < b"}, "expected": {"name": "need", "text": self.AS_TEXT}}
            new = {"name": self.SENT, "text": self.SENT, "id": "N&1", "parent_id": pkg}
            made, = self.assert_ok(self.post("/api/v1/requirements/import", {"items": [item, new], "allow_write": True}))["created_ids"]
            self.assertEqual((self.specification(need)["name"], tags()["Text"]), (self.AS_NAME, "a &lt; b"))
            self.assertEqual((self.specification(made)["name"], self.specification(made)["stereotypes"][0]["values"]), (self.AS_NAME, {"Text": self.AS_TEXT, "Id": "N&amp;1"}))

    @needs(api=3)
    def test_t_glb_001_16_runnable_text_is_no_web_page(self):
        """It is stored as it is, so it must not begin like one. Checked with the rest of the body, before any switch."""
        code = lambda **more: {"language": "English", "body": "x", **more}  # noqa: E731
        cases = [("/api/v1/transitions/no-such", "guard", {"guard": " \t\r\n<HTML>"}), ("/api/v1/transitions/no-such", "effect.body", {"effect": code(body="<html>")}),
                 ("/api/v1/transitions/no-such", "triggers[0].expression", {"triggers": [{"kind": "change", "expression": "<html lang='en'>"}]}),
                 ("/api/v1/states/no-such/behaviors", "entry.language", {"entry": code(language="<html>")}),
                 ("/api/v1/elements/no-such/specification", "properties.expression", {"properties": {"expression": "<html>"}})]
        if declared_api() >= 6:
            cases += [("/api/v1/elements/no-such/specification", "properties.goal", {"properties": {"goal": "<html>"}}),
                      ("/api/v1/relationships", "guard", {"type": "ControlFlow", "source_id": "a", "target_id": "b", "guard": "<html>"})]
        for path, field, body in cases:
            with self.subTest(path=path, field=field):
                self.assert_error(self.post(path, body), "INVALID_REQUEST", details={"field": field, "reason": "html"})

    @needs("uml-project", "sysml-project", mutates=True, api=3, on="runnable_text")
    def test_t_glb_001_17_runnable_text_is_stored_as_it_is(self):
        """But what a trigger is called after it is a name."""
        machine = self.create_ok("StateMachine", "M", self.fresh_package())["id"]
        region = self.query_all(parent_id=machine)[0]["id"]
        a, b = (self.create_ok("State", n, region)["id"] for n in "ab")
        go = self.assert_ok(self.relate(type="Transition", source_id=a, target_id=b))["id"]
        made = self.assert_ok(self.post(f"/api/v1/transitions/{self.quoted(go)}", {
            "guard": "a < b && c", "triggers": [{"kind": "change", "expression": "a < b"}, {"kind": "change", "expression": "x", "name": "a < b"}]}))
        self.assertEqual(made["guard"], "a < b && c")
        self.assertEqual([(t["name"], t["expression"]) for t in made["triggers"]], [("a &lt; b", "a < b"), ("a &lt; b", "x")])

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
