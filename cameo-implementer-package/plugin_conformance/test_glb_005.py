"""G-029: where the token comes from, and who gets to see it."""
import re

from conformance import client
from contract_constants import TEST_TOKEN, TOKEN_PATTERN

from .base import PluginCase
from .test_hsk_001 import answers


class TokenTests(PluginCase):
    def shown(self):
        """The tokens in Cameo's notification window, oldest first; they are nowhere else."""
        lines = self.cameo.output().splitlines()
        found = [re.search(rf"token=({TOKEN_PATTERN})(?![A-Za-z0-9._-])", line) for line in lines if "[notification window]" in line]
        tokens = [match.group(1) for match in found if match]
        for line in lines:
            if "[notification window]" not in line:
                self.assertFalse(any(token in line for token in tokens), "the token is also printed outside the window")
        return tokens

    def status(self, token):
        return client.request(self.cameo.url, "GET", "/api/v1/status", token=token)

    def test_t_glb_005_02_the_token_is_shown_in_cameos_window(self):
        with self.subTest("given"):
            self.launch("no-project")
            self.assertEqual(self.shown(), [TEST_TOKEN])
            self.assert_ok(self.status(TEST_TOKEN))
            self.doCleanups()
        made = []
        for _ in range(2):
            with self.subTest("made up"):
                self.launch("no-project", token=None)
                self.assertEqual(len(self.shown()), 1)
                made += self.shown()
                self.assertGreaterEqual(len(made[-1]), 32)
                self.assert_ok(self.status(made[-1]))
                self.assert_error(self.status(TEST_TOKEN), "UNAUTHORIZED", details={})
                self.doCleanups()
        self.assertEqual(len(set(made)), 2, "the token can be guessed")

    def test_t_glb_005_03_the_token_stays_when_the_plugin_is_loaded_again(self):
        cameo = self.launch("no-project", token=None)
        cameo.command("reload-plugin")
        tokens = self.shown()
        self.assertEqual((len(tokens), len(set(tokens))), (2, 1))
        self.assert_ok(self.status(tokens[0]))

    def test_t_glb_005_04_a_bad_token_serves_nothing(self):
        """As with a bad port: init() returns normally, and nothing weaker takes the token's place."""
        for name, value in (("empty", ""), ("short", "x" * 15), ("long", "x" * 201), ("a character", "x" * 20 + "/"), ("not ASCII", "é" * 20)):
            with self.subTest(token=name):
                cameo = self.launch("no-project", token=value)
                self.assertEqual(cameo.state()["sessions"], [])
                self.assertFalse(answers(cameo.port))
                self.assertEqual(self.shown(), [])
                self.doCleanups()
