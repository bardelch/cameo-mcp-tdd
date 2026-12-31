"""The fake must refuse to invent behaviour the contract still lists as OPEN."""
import unittest

from conformance import client
from fake_plugin.server import FakePlugin


class FakeHonesty(unittest.TestCase):
    def setUp(self):
        self.fake = FakePlugin("sysml-project").start()
        self.addCleanup(self.fake.stop)

    def post(self, path, **body):
        return client.request(self.fake.url, "POST", path, json_body={"project_id": self.fake.model.project_id, **body})

    def create(self, **body):
        return self.post("/api/v1/elements", **body)

    def root(self):
        return client.request(self.fake.url, "GET", "/api/v1/project").body["data"]["root_model_id"]

    def test_unprobed_parent_pairs_are_unmodeled_b6(self):
        # B6 is LIVE for every token under the 11 probed parent kinds, and for 16 tokens under
        # 12 more; a pair that was not tried (here a UseCase in an Enumeration) still answers 501.
        root = self.root()
        enum = self.create(type="Enumeration", name="e", parent_id=root)
        self.assertEqual(enum.status, 200)
        resp = self.create(type="UseCase", name="c", parent_id=enum.body["data"]["id"])
        self.assertEqual((resp.status, resp.body["error"]["details"]), (501, {"open_item": "B6"}))

    def test_a_composition_of_an_interface_block_is_unmodeled(self):
        self.fake.stop()
        self.fake = FakePlugin("sysml-project", api_version=3).start()
        self.addCleanup(self.fake.stop)
        root = self.root()
        whole, part = (self.create(type="Class", name=n, parent_id=root).body["data"]["id"] for n in "WP")
        made = self.post("/api/v1/relationships", type="Composition", source_id=whole, target_id=part, part_name="p")
        self.assertEqual(made.status, 200)
        # Both ends had the same type when it was made (CL-REL-001 B4); one becomes an InterfaceBlock later, which no probe tried.
        applied = self.post(f"/api/v1/elements/{whole}/stereotypes", stereotype="InterfaceBlock")
        self.assertEqual(applied.status, 200)
        resp = self.post(f"/api/v1/elements/{part}/delete")
        self.assertEqual((resp.status, resp.body["error"]["details"]), (501, {"open_item": "CL-ELM-003 B3"}))


if __name__ == "__main__":
    unittest.main()


class ContractConstantsAreConsistent(unittest.TestCase):
    def test_aliases_map_to_supported_tokens(self):
        from contract_constants import CANONICAL_TYPE, SUPPORTED_TYPES
        for alias, canonical in CANONICAL_TYPE.items():
            self.assertIn(alias, SUPPORTED_TYPES)
            self.assertIn(canonical, SUPPORTED_TYPES)

    def test_error_codes_are_unique_to_one_side(self):
        from contract_constants import ERROR_STATUS, SERVER_ERRORS
        self.assertEqual(set(ERROR_STATUS) & set(SERVER_ERRORS), set())

    def test_every_route_in_the_catalogue_is_served_by_the_fake(self):
        from contract_constants import ROUTES_V8
        from fake_plugin.server import resolve
        for method, path in ROUTES_V8:
            with self.subTest(route=(method, path)):
                match = resolve(path.replace("{id}", "x"))
                self.assertIsNotNone(match)
                self.assertIn(method, match[0])
