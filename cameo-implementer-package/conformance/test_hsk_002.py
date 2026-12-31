"""CL-HSK-002 Capabilities and compatibility (plugin side).

T-HSK-002-05 (the Python server refuses non-status tools when a route is missing) is a
layer-C test of the Python MCP server and is not part of this black-box suite.
"""
from contract_constants import (CAPABILITIES_FIELDS_BY_API, DIAGRAM_TYPES_BY_API, MIN_CLIENT_API_VERSION,
                                RELATIONSHIP_TYPES_BY_API, ROUTES_BY_API, SUPPORTED_TYPES_BY_API, SWITCHES_BY_API)

from .base import ConformanceCase, declared_api, declared_switches, needs

DUMMY_ID = "conformance-dummy-id"


class CapabilitiesTests(ConformanceCase):
    def capabilities(self):
        return self.assert_ok(self.get("/api/v1/capabilities"))

    @needs()
    def test_t_hsk_002_01_schema(self):
        data = self.capabilities()
        self.assertEqual(set(data), set(CAPABILITIES_FIELDS_BY_API[declared_api()]))
        self.assertIsInstance(data["plugin_version"], str)
        self.assertIs(type(data["api_version"]), int)
        self.assertIs(type(data["min_client_api_version"]), int)
        self.assertLessEqual(data["min_client_api_version"], data["api_version"])
        self.assertIsInstance(data["routes"], list)
        for route in data["routes"]:
            with self.subTest(route=route):
                self.assertEqual(set(route), {"method", "path"})
                self.assertIsInstance(route["method"], str)
                self.assertIsInstance(route["path"], str)
        self.assertIsInstance(data["element_types"], list)

    @needs()
    def test_t_hsk_002_02_every_listed_route_is_served(self):
        """B4: no route is listed that the plugin does not serve. Probes are non-mutating:
        templated IDs are a dummy and every POST body is {} (invalid or preview-only)."""
        for route in self.capabilities()["routes"]:
            with self.subTest(route=route):
                path = route["path"].replace("{id}", DUMMY_ID)
                resp = self.get(path) if route["method"] == "GET" else self.post(path, {})
                body = self.assert_envelope(resp)
                code = (body.get("error") or {}).get("code")
                self.assertNotIn(code, ("ROUTE_NOT_FOUND", "METHOD_NOT_ALLOWED"), body)

    @needs()
    def test_t_hsk_002_03_routes_are_exactly_the_catalogue(self):
        data = self.capabilities()
        listed = [(r["method"], r["path"]) for r in data["routes"]]
        self.assertEqual(len(listed), len(set(listed)), "duplicate routes")
        self.assertEqual(set(listed), set(ROUTES_BY_API[declared_api()]))
        self.assertEqual(data["api_version"], declared_api())
        self.assertEqual(data["min_client_api_version"], MIN_CLIENT_API_VERSION)

    @needs()
    def test_t_hsk_002_04_element_types_are_the_create_tokens(self):
        types = self.capabilities()["element_types"]
        self.assertEqual(len(types), len(set(types)), "duplicate tokens")
        self.assertEqual(set(types), set(SUPPORTED_TYPES_BY_API[declared_api()]))

    @needs(api=2)
    def test_t_hsk_002_06_relationship_and_diagram_types(self):
        data = self.capabilities()
        for field, tokens in (("relationship_types", RELATIONSHIP_TYPES_BY_API[declared_api()]), ("diagram_types", DIAGRAM_TYPES_BY_API[declared_api()])):
            with self.subTest(field=field):
                self.assertEqual(sorted(data[field]), sorted(tokens))

    @needs(api=3)
    def test_t_hsk_002_07_switches_say_what_is_on(self):
        self.assertEqual(self.capabilities()["switches"], {name: name in declared_switches() for name in SWITCHES_BY_API[declared_api()]})
