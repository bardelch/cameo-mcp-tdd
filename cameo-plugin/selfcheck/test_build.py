"""build.py against a Cameo that is laid out like a real one: tables and matrices are plugins of Cameo's own, outside lib."""
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

from . import test_lost_connection as built


def setUpModule():
    built.setUpModule()


def tearDownModule():
    built.tearDownModule()


class BuildTests(unittest.TestCase):
    def setUp(self):
        place = tempfile.TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.cameo, self.out = os.path.join(place.name, "Cameo"), os.path.join(place.name, "out")

    def lay_out(self, **folders):
        jars = {}
        for part, folder in folders.items():
            os.makedirs(os.path.join(self.cameo, folder))
            jars[part] = zipfile.ZipFile(os.path.join(self.cameo, folder, part + ".jar"), "w")
            self.addCleanup(jars[part].close)
        with zipfile.ZipFile(built._built.jar) as whole:
            for name in whole.namelist():
                part = "tables" if name.startswith("com/nomagic/generictable/") else "matrices" if "/dependencymatrix/" in name else "core"
                if part in jars:
                    jars[part].writestr(name, whole.read(name))
        for jar in jars.values():
            jar.close()

    def build(self):
        return subprocess.run([sys.executable, os.path.join(built.PLUGIN, "build.py"), "--cameo", os.path.join(self.cameo, "lib"), "--out", self.out],
                              capture_output=True, text=True)

    def test_classes_in_cameos_plugins_are_found(self):
        self.lay_out(core="lib", tables="plugins/one", matrices="plugins/two")
        done = self.build()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.count("found in Cameo's plugins"), 2)
        self.assertTrue(os.path.isfile(os.path.join(self.out, "cameo.mcp.bridge", "cameo-mcp-bridge.jar")))

    def test_what_is_nowhere_is_named(self):
        self.lay_out(core="lib", tables="plugins/one")
        done = self.build()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("dependencymatrix/persistence/PersistenceManager", done.stderr)
        self.assertNotIn("GenericTableManager", done.stderr)
        self.assertNotIn("error: package", done.stderr)


if __name__ == "__main__":
    unittest.main()
