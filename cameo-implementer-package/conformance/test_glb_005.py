"""G-029: every request carries the token that the plugin shows in Cameo's window."""
from contract_constants import ROUTES_BY_API

from . import client
from .base import ConformanceCase, declared_api, needs, target_url


class TokenTests(ConformanceCase):
    @needs()
    def test_t_glb_005_01_every_request_needs_the_token(self):
        """Checked before size, routing and body, so a stranger learns nothing but that a token is missing."""
        right = client.target_token()
        # By name, so that a failure does not print most of the token.
        wrong = {"none": "", "short": "x", "same length": "x" * len(right), "one less": right[:-1], "one more": right + "x",
                 "other case": right.swapcase(), "long": "x" * 5000}
        self.assertFalse(right in wrong.values(), "a token without letters cannot be tested")
        asked = [*ROUTES_BY_API[declared_api()], ("GET", "/api/v1/no-such-route"), ("DELETE", "/api/v1/status"), ("GET", "/")]
        for method, path in asked:
            for name in wrong if path == "/api/v1/status" else ("none", "short"):
                with self.subTest(route=f"{method} {path}", token=name):
                    body = {} if method == "POST" else None
                    self.assert_error(client.request(target_url(), method, path.replace("{id}", "x"), body, token=wrong[name]), "UNAUTHORIZED", details={})
        for name, sent in (("too large", {"raw_body": b"x" * 1_048_577}), ("not JSON", {"raw_body": b"{", "content_type": "text/plain"})):
            with self.subTest(body=name):
                self.assert_error(client.request(target_url(), "POST", "/api/v1/elements/query", token="", **sent), "UNAUTHORIZED", details={})
        self.assert_error(client.request(target_url(), "GET", "/api/v1/status", token="", host="example.com"), "INVALID_REQUEST",
                          details={"reason": "host"})
        for path in ("/api/v1/status", "/api/v1/capabilities"):
            with self.subTest(reply=path):
                reply = self.get(path)
                self.assert_ok(reply)
                self.assertFalse(right.encode() in reply.raw, "a reply holds the token")
