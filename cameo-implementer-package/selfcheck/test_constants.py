"""The contract's executable constants mean what the contract says."""
import re
import unittest

from contract_constants import CAMEO_VERSION_JAR_RE


def cameo_version(jar_file_name):
    match = re.fullmatch(CAMEO_VERSION_JAR_RE, jar_file_name)
    return None if match is None else f"{match.group(1)}-{match.group(2)}"


class CameoVersionPatternTests(unittest.TestCase):
    """CL-HSK-001 B6 (D-025), with the jar name observed live on Cameo 2024x Refresh 3 HF3."""

    def test_the_observed_jar_name_gives_the_build(self):
        self.assertEqual(cameo_version("core-2024.3.0-36-a3eb0400.jar"), "2024.3.0-36")

    def test_anything_else_gives_null(self):
        for name in ("core-2024.3.0-36.jar", "other-2024.3.0-36-a3eb0400.jar", "core-2024.3.0-36-a3eb0400.jar.bak",
                     "lib/core-2024.3.0-36-a3eb0400.jar", "core-2024x-36-a3eb0400.jar", ""):
            with self.subTest(name=name):
                self.assertIsNone(cameo_version(name))


if __name__ == "__main__":
    unittest.main()
