import unittest

from .helpers import discover, flatten, run_suite


class ReferencePassesTheServerSuite(unittest.TestCase):
    def test_every_server_conformance_test_passes(self):
        result = run_suite()
        problems = "\n".join(f"{t.id()}\n{tb}" for t, tb in result.failures + result.errors)
        self.assertTrue(result.wasSuccessful(), problems)
        self.assertEqual(result.skipped, [], "nothing may be skipped when CAMEO_SERVER_CMD is set")
        self.assertEqual(set(result.passed), {t.id() for t in flatten(discover())})

    def older_servers_pass(self, *versions):
        """And they skip only the later tests."""
        latest = ["t_mcp_002_27"] + [f"t_ver_010_0{i}" for i in range(1, 7)]
        snapshots = ["t_mcp_002_26"] + [f"t_snp_001_0{i}" for i in range(1, 7)] + [f"t_snp_002_0{i}" for i in range(1, 5)]
        release6 = ["t_mcp_002_25", "t_req_001_01", "t_req_001_02"] + [f"t_req_002_0{i}" for i in range(1, 6)]
        release5 = ["t_mcp_002_24"] + [f"t_ver_008_0{i}" for i in range(1, 7)]
        release4 = ["t_mcp_002_23"]
        release3 = ["t_mcp_002_21", "t_mcp_002_22", "t_ver_005_03"]
        release2 = ["t_mcp_002_20"]
        phase5 = sorted(t.id().rsplit(".test_", 1)[1][:12] for t in flatten(discover("test_ver.py")) if "t_ver_005_03" not in t.id())
        phase4 = ["t_mcp_002_15", "t_mcp_002_16", "t_mcp_002_17"]
        phase3 = ["t_mcp_002_13", "t_mcp_002_14"]
        phase2 = ["t_mcp_002_11", "t_mcp_002_12", "t_mcp_003_09", "t_mcp_003_10", "t_mcp_003_11"]
        older = [phase2, phase3, phase4, phase5, release2, release3, release4, release5, release6, snapshots, latest]                # what each version adds, from 2 on
        for api, skipped in [(v, sum(older[v - 1:], [])) for v in versions]:
            with self.subTest(api=api):
                result = run_suite(api=api)
                problems = "\n".join(f"{t.id()}\n{tb}" for t, tb in result.failures + result.errors)
                self.assertTrue(result.wasSuccessful(), problems)
                self.assertEqual(sorted(t.id().rsplit(".test_", 1)[1][:12] for t, _ in result.skipped), sorted(skipped))

    def test_servers_of_version_1_to_4_pass(self):
        self.older_servers_pass(1, 2, 3, 4)

    def test_servers_of_version_5_to_8_pass(self):
        self.older_servers_pass(5, 6, 7, 8)

    def test_servers_of_version_9_to_11_pass(self):
        self.older_servers_pass(9, 10, 11)


if __name__ == "__main__":
    unittest.main()
