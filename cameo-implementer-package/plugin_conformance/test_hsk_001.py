"""CL-HSK-001 Status, where only control of Cameo can show it."""
import os
import shutil
import socket
import tempfile
import time

from contract_constants import DEFAULT_PORT

from .base import PluginCase, cameo_jar


def answers(port):
    try:
        socket.create_connection(("127.0.0.1", port), timeout=5).close()
        return True
    except OSError:
        return False


class StatusTests(PluginCase):
    def test_t_hsk_001_03_status_answers_while_the_edt_is_blocked(self):
        """B2, T5: under a second, and without a session."""
        for scenario in ("no-project", "sysml-project"):
            with self.subTest(scenario=scenario):
                cameo = self.launch(scenario)
                cameo.command("hold-edt")
                self.wait_until_held("edt")
                begin = time.monotonic()
                data = self.assert_ok(self.get("/api/v1/status"))
                self.assertLess(time.monotonic() - begin, 1.0)
                self.assertIs(data["project_open"], scenario != "no-project")
                self.assertEqual(data["port"], cameo.port)
                self.assertEqual(cameo.state()["sessions"], [])

    def version(self, **launch):
        self.launch("no-project", **launch)
        return self.assert_ok(self.get("/api/v1/status"))["cameo_version"]

    def test_t_hsk_001_07_version_comes_from_the_jar_name(self):
        """B6"""
        with tempfile.TemporaryDirectory() as root:
            # The folder's name would match, and must not count: B6 reads the file name, not the path.
            folder = os.path.join(root, "core-2023.1.0-9-abcdef01.jar")
            os.mkdir(folder)
            for name, expected in (("core-2024.3.0-36-a3eb0400.jar", "2024.3.0-36"), ("core-2024.3.0-36.jar", None),
                                   ("other-2024.3.0-36-a3eb0400.jar", None), ("core-2024.3.0-36-a3eb0400.jar.jar", None)):
                with self.subTest(name=name):
                    jar = os.path.join(folder, name)
                    shutil.copyfile(cameo_jar(), jar)
                    self.assertEqual(self.version(jar=jar), expected)
                    self.doCleanups()          # stops Cameo, so that Windows lets go of the jar

    def test_t_hsk_001_07b_no_version_when_the_jar_cannot_be_found(self):
        """B6: a class with no code source, or an error while reading it, never fails the status call."""
        with self.subTest("no code source"):
            self.assertIsNone(self.version(boot=True))
        with self.subTest("the lookup throws"):
            self.assertIsNone(self.version(jvm_args=["-Djava.security.manager=fakecameo.DenyCodeSource"]))

    def starts(self, **launch):
        try:
            return self.launch("no-project", **launch)
        except RuntimeError as exc:
            self.fail(f"Cameo could not start the plugin: {exc}")

    def test_t_hsk_001_08_a_port_it_cannot_use_does_not_disturb_cameo(self):
        """A-006: init() returns normally, and nobody is told another port."""
        with self.subTest("taken"), socket.socket() as other:
            other.bind(("127.0.0.1", 0))
            other.listen()
            cameo = self.starts(port=other.getsockname()[1])
            self.assertEqual(cameo.state()["sessions"], [])
            self.doCleanups()
        busy = answers(DEFAULT_PORT)               # by something else on this machine
        for value in ("abc", "0", "-1", "65536", "18740.5", ""):
            with self.subTest(port=value):
                cameo = self.starts(jvm_args=[f"-Dcameo.mcp.port={value}"])     # the later one counts
                self.assertEqual(cameo.state()["sessions"], [])
                if not busy:
                    self.assertFalse(answers(DEFAULT_PORT), "a bad value must not mean the default port")
                self.doCleanups()

    def test_t_hsk_001_09_closing_frees_the_port(self):
        """A-006"""
        cameo = self.launch("no-project")
        self.assert_ok(self.get("/api/v1/status"))
        cameo.command("close-plugin")
        self.assertFalse(answers(cameo.port))
