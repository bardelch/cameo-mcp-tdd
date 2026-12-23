"""Windows: the server command and the stdio encoding must not depend on POSIX defaults."""
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

from selfcheck import helpers  # noqa: F401  (puts the implementer package on sys.path)
from server_conformance import mcp_client

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CommandSplitTests(unittest.TestCase):
    def test_windows_paths_keep_their_backslashes(self):
        command = r'C:\venv\Scripts\python.exe -m cameo_mcp_server'
        with mock.patch.object(mcp_client.os, "name", "nt"):
            self.assertEqual(mcp_client.command_argv(command), command)

    def test_posix_commands_are_split_with_shell_rules(self):
        with mock.patch.object(mcp_client.os, "name", "posix"):
            self.assertEqual(mcp_client.command_argv('python -m "my server"'), ["python", "-m", "my server"])


class ReferenceServerStdioTests(unittest.TestCase):
    def test_utf8_and_bare_newlines_whatever_the_locale(self):
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONPATH": HERE}
        request = json.dumps({"jsonrpc": "2.0", "id": "\u00e9\U0001F600", "method": "ping"}) + "\n"
        done = subprocess.run([sys.executable, "-m", "reference_server"], input=request.encode("utf-8"),
                              capture_output=True, env=env, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(done.stdout.endswith(b"}\n") and b"\r" not in done.stdout, done.stdout)
        self.assertEqual(json.loads(done.stdout.decode("utf-8"))["id"], "\u00e9\U0001F600")


if __name__ == "__main__":
    unittest.main()
