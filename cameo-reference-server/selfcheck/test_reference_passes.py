import unittest

from .helpers import discover, flatten, run_suite


class ReferencePassesTheServerSuite(unittest.TestCase):
    def test_every_server_conformance_test_passes(self):
        result = run_suite()
        problems = "\n".join(f"{t.id()}\n{tb}" for t, tb in result.failures + result.errors)
        self.assertTrue(result.wasSuccessful(), problems)
        self.assertEqual(result.skipped, [], "nothing may be skipped when CAMEO_SERVER_CMD is set")
        self.assertEqual(set(result.passed), {t.id() for t in flatten(discover())})


if __name__ == "__main__":
    unittest.main()
