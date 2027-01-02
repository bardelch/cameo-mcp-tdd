"""Shared plumbing for the black-box conformance suite.

Target:    CAMEO_CONFORMANCE_URL        e.g. http://127.0.0.1:18740
Scenario:  CAMEO_CONFORMANCE_SCENARIO   no-project | uml-project | sysml-project
API:       CAMEO_CONFORMANCE_API        1 (default, Phase 1) | 2 (adds Phase 2) | 3 (adds Phase 3) | 4 (adds Phase 4a) | 5 (adds Phase 5) | 6 (adds release 0.2) | 7 (adds release 0.3) | 8 (adds release 0.4)
Mutation:  CAMEO_CONFORMANCE_DISPOSABLE yes   (required by tests that create elements)

Suite:     CAMEO_CONFORMANCE_SUITE_ID   optional: the ID of a validation suite, made by hand in the open project, that
                                        holds at least one rule (G-019)

Switches:  CAMEO_CONFORMANCE_SWITCHES   optional, from version 3 on: what is switched on in the target (G-025), separated by
                                        commas: save_project, runnable_text, model_suites, table_scripts,
                                        matrix_expressions

Token:     CAMEO_CONFORMANCE_TOKEN      what the plugin shows in Cameo's window (G-029); not needed for the fakes

Tests that need a different scenario are skipped, never faked. Run the suite once
per scenario to cover everything.
"""
import os
import socket
import unittest
from typing import Any, Dict, Optional

from contract_constants import ERROR_STATUS, SWITCHES, names_project

from . import client


def target_url() -> str:
    return os.environ.get("CAMEO_CONFORMANCE_URL", "")


def declared_scenario() -> str:
    return os.environ.get("CAMEO_CONFORMANCE_SCENARIO", "")


def declared_api() -> int:
    """The api_version the target claims to implement; tests of a later phase run only from its version on."""
    return int(os.environ.get("CAMEO_CONFORMANCE_API", "") or 1)


def declared_suite() -> str:
    return os.environ.get("CAMEO_CONFORMANCE_SUITE_ID", "")


def declared_switches() -> frozenset:
    found = frozenset(filter(None, os.environ.get("CAMEO_CONFORMANCE_SWITCHES", "").split(",")))
    assert found <= set(SWITCHES), f"CAMEO_CONFORMANCE_SWITCHES knows only {', '.join(SWITCHES)}"
    return found


def disposable_confirmed() -> bool:
    return os.environ.get("CAMEO_CONFORMANCE_DISPOSABLE", "") == "yes"


def non_loopback_ip() -> Optional[str]:
    """An address of this machine that is not loopback, or None when there is none."""
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            if not info[4][0].startswith("127."):
                return info[4][0]
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))  # TEST-NET-1: nothing is sent for UDP connect
            ip = probe.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None


def needs(*scenarios: str, mutates: bool = False, api: int = 1, on: str = "", off: str = ""):
    """Declare which scenarios a test can run in, whether it creates model elements, the lowest api_version, and a switch
    (G-025) that must be on, or off."""
    def decorate(fn):
        fn.conformance_needs = scenarios
        fn.conformance_mutates = mutates
        fn.conformance_api = api
        fn.conformance_on, fn.conformance_off = on, off
        return fn
    return decorate


class ConformanceCase(unittest.TestCase):
    def setUp(self) -> None:
        if not target_url():
            self.skipTest("set CAMEO_CONFORMANCE_URL (see README)")
        method = getattr(self, self._testMethodName)
        api = getattr(method, "conformance_api", 1)
        if declared_api() < api:
            self.skipTest(f"needs api_version {api}: set CAMEO_CONFORMANCE_API={api}")
        wanted = getattr(method, "conformance_needs", ())
        if wanted and declared_scenario() not in wanted:
            self.skipTest(f"needs scenario {' or '.join(wanted)}; target declares {declared_scenario() or 'none'}")
        on, off = getattr(method, "conformance_on", ""), getattr(method, "conformance_off", "")
        if on and on not in declared_switches():
            self.skipTest(f"needs {on} switched on: see CAMEO_CONFORMANCE_SWITCHES")
        if off and off in declared_switches():
            self.skipTest(f"needs {off} switched off")
        if getattr(method, "conformance_mutates", False) and not disposable_confirmed():
            self.skipTest("creates elements: set CAMEO_CONFORMANCE_DISPOSABLE=yes and use a disposable project")

    # ---- transport ----
    def get(self, path: str) -> client.Response:
        return client.request(target_url(), "GET", path)

    def post(self, path: str, body: Any = None, raw: Optional[bytes] = None) -> client.Response:
        return client.request(target_url(), "POST", path, json_body=self.meant(path, body), raw_body=raw)

    def meant(self, path: str, body: Any) -> Any:
        """G-023: a changing request names the open project, and a delete its preview. Added here, unless the test names one itself or sends raw bytes."""
        if isinstance(body, dict) and "project_id" not in body and names_project("POST", path):
            body = {**body, "project_id": self.project_id()}
        if isinstance(body, dict) and path.endswith("/delete") and body.get("allow_write") is True and "preview_token" not in body:
            # CL-ELM-003 B14: a delete repeats what its preview gave. Where the preview is refused, any token will do.
            preview = self.post(path, {"project_id": body["project_id"]})
            body = {**body, "preview_token": preview.body["data"]["preview_token"] if preview.status == 200 else "no-preview"}
        return body

    def project_id(self) -> str:
        """Asked for once per test; with no project open any ID will do."""
        if getattr(self, "_project_id", None) is None:
            reply = self.get("/api/v1/project")
            self._project_id = reply.body["data"]["project_id"] if reply.status == 200 else "no-project-is-open"
        return self._project_id

    # ---- contract assertions ----
    def assert_envelope(self, resp: client.Response) -> Dict[str, Any]:
        """G-001: every reply is {ok:true,data:{...}} or {ok:false,error:{code,message,details}}."""
        self.assertIsInstance(resp.body, dict, f"reply is not a JSON object: {resp.raw[:120]!r}")
        self.assertIsInstance(resp.body.get("ok"), bool, f"missing boolean ok: {resp.body}")
        if resp.body["ok"]:
            self.assertIsInstance(resp.body.get("data"), dict)
            self.assertNotIn("error", resp.body)
        else:
            error = resp.body.get("error")
            self.assertIsInstance(error, dict, f"missing error object: {resp.body}")
            self.assertIsInstance(error.get("code"), str)
            self.assertIsInstance(error.get("message"), str)
            self.assertIsInstance(error.get("details"), dict)
            self.assertNotIn("data", resp.body)
        return resp.body

    def assert_ok(self, resp: client.Response) -> Dict[str, Any]:
        body = self.assert_envelope(resp)
        self.assertEqual(resp.status, 200, resp.raw[:200])
        self.assertIs(body["ok"], True, body)
        return body["data"]

    def assert_error(self, resp: client.Response, code: str, details: Optional[Dict[str, Any]] = None) -> None:
        """G-002 status mapping plus G-001 envelope. Messages are never asserted (D-006)."""
        body = self.assert_envelope(resp)
        self.assertIs(body["ok"], False, body)
        self.assertEqual(body["error"]["code"], code, body)
        self.assertEqual(resp.status, ERROR_STATUS[code], body)
        if details is not None:
            self.assertEqual(body["error"]["details"], details)

    def root_id(self) -> str:
        return self.assert_ok(self.get("/api/v1/project"))["root_model_id"]

    # ---- helpers for tests that build a small tree (callers declare mutates=True) ----
    def create_ok(self, type_: str, name: str, parent_id: str) -> Dict[str, Any]:
        return self.assert_ok(self.post("/api/v1/elements", {"type": type_, "name": name, "parent_id": parent_id}))

    def fresh_package(self, prefix: str = "conf-pkg") -> str:
        """A new, empty Package under the root, so a test sees only the children it creates."""
        import uuid
        return self.create_ok("Package", f"{prefix}-{uuid.uuid4().hex[:8]}", self.root_id())["id"]

    def get_element(self, element_id: str) -> client.Response:
        import urllib.parse
        return self.get("/api/v1/elements/" + urllib.parse.quote(element_id, safe=""))

    def query(self, **body: Any) -> client.Response:
        return self.post("/api/v1/elements/query", body)

    def query_all(self, **body: Any) -> list:
        """Follow next_cursor to the end and return every item, asserting no empty trailing page."""
        items, cursor, pages = [], None, 0
        while True:
            page = self.assert_ok(self.query(**body, **({"cursor": cursor} if cursor else {})))
            pages += 1
            self.assertLess(pages, 10000, "paging did not terminate")
            if cursor is not None:
                self.assertTrue(page["items"], "a cursor led to an empty page (B9: no trailing empty page)")
            items.extend(page["items"])
            cursor = page["next_cursor"]
            if cursor is None:
                return items

    # ---- Phase 2 helpers
    def quoted(self, value: str) -> str:
        import urllib.parse
        return urllib.parse.quote(value, safe="")

    def block_type(self) -> str:
        return "Block" if declared_scenario() == "sysml-project" else "Class"

    def relate(self, **body: Any) -> client.Response:
        return self.post("/api/v1/relationships", body)

    def get_diagram(self, diagram_id: str) -> client.Response:
        return self.get("/api/v1/diagrams/" + self.quoted(diagram_id))

    def add_shape(self, diagram_id: str, **body: Any) -> client.Response:
        return self.post(f"/api/v1/diagrams/{self.quoted(diagram_id)}/shapes", body)

    def add_path(self, diagram_id: str, **body: Any) -> client.Response:
        return self.post(f"/api/v1/diagrams/{self.quoted(diagram_id)}/paths", body)

    # ---- Phase 3 helpers
    def specification(self, element_id: str) -> Dict[str, Any]:
        return self.assert_ok(self.get(f"/api/v1/elements/{self.quoted(element_id)}/specification"))

    def set_spec(self, element_id: str, **body: Any) -> client.Response:
        return self.post(f"/api/v1/elements/{self.quoted(element_id)}/specification", body)

    def stereotype(self, element_id: str, **body: Any) -> client.Response:
        return self.post(f"/api/v1/elements/{self.quoted(element_id)}/stereotypes", body)

    def pages(self, path: str, body: Dict[str, Any]) -> list:
        """Every item of a paged query, asserting no empty trailing page."""
        items, cursor = [], None
        for _ in range(10000):
            page = self.assert_ok(self.post(path, {**body, **({"cursor": cursor} if cursor else {})}))
            self.assertEqual(set(page), {"items", "next_cursor"})
            if cursor is not None:
                self.assertTrue(page["items"], "a cursor led to an empty page")
            items.extend(page["items"])
            cursor = page["next_cursor"]
            if cursor is None:
                return items
        self.fail("paging did not terminate")

    def delete(self, element_id: str, body: Any = None, raw: Optional[bytes] = None) -> client.Response:
        import urllib.parse
        path = "/api/v1/elements/" + urllib.parse.quote(element_id, safe="") + "/delete"
        return self.post(path, {} if body is None and raw is None else body, raw=raw)
