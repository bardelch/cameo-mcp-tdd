import unittest

from .helpers import discover, flatten, run_suite


class ReferencePassesTheServerSuite(unittest.TestCase):
    def test_every_server_conformance_test_passes(self):
        result = run_suite()
        problems = "\n".join(f"{t.id()}\n{tb}" for t, tb in result.failures + result.errors)
        self.assertTrue(result.wasSuccessful(), problems)
        self.assertEqual(result.skipped, [], "nothing may be skipped when CAMEO_SERVER_CMD is set")
        self.assertEqual(set(result.passed), {t.id() for t in flatten(discover())})

    def test_older_servers_pass_and_skip_only_the_later_tests(self):
        latest = ["t_mcp_002_20"]
        phase5 = sorted(t.id().rsplit(".test_", 1)[1][:12] for t in flatten(discover("test_ver.py")))
        phase4 = ["t_mcp_002_15", "t_mcp_002_16", "t_mcp_002_17"]
        phase3 = ["t_mcp_002_13", "t_mcp_002_14"]
        phase2 = ["t_mcp_002_11", "t_mcp_002_12", "t_mcp_003_09", "t_mcp_003_10", "t_mcp_003_11"]
        for api, skipped in ((1, phase2 + phase3 + phase4 + phase5 + latest), (2, phase3 + phase4 + phase5 + latest),
                             (3, phase4 + phase5 + latest), (4, phase5 + latest), (5, latest)):
            with self.subTest(api=api):
                result = run_suite(api=api)
                problems = "\n".join(f"{t.id()}\n{tb}" for t, tb in result.failures + result.errors)
                self.assertTrue(result.wasSuccessful(), problems)
                self.assertEqual(sorted(t.id().rsplit(".test_", 1)[1][:12] for t, _ in result.skipped), sorted(skipped))


if __name__ == "__main__":
    unittest.main()
