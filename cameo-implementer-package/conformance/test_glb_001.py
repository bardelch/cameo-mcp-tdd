"""CL-GLB-001 Envelope and routing (G-001, G-002)."""
from . import client
from .base import ConformanceCase, needs, target_url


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
