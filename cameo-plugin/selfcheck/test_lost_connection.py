"""live_remote.py when the tunnel breaks: the plugin in the fake Cameo, a stand-in for the probe shim, and a tunnel that can be cut.

    python -m unittest discover -s selfcheck -t . -v        (from cameo-plugin; needs a JDK, not Cameo)

The stand-in knows only the snippets live_remote.py sends and does with the fake Cameo what they do in the real one. It runs no Groovy.
"""
import glob
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PLUGIN)

import live_remote  # noqa: E402
from live_remote import Ended, Remote  # noqa: E402
from contract_constants import TEST_TOKEN  # noqa: E402
from fake_cameo.cameo import FakeCameo  # noqa: E402
from plugin_conformance.base import free_port  # noqa: E402

IMPLEMENTER = os.path.join(os.path.dirname(PLUGIN), "cameo-implementer-package")
_built = None


def setUpModule():
    global _built
    _built = tempfile.TemporaryDirectory()
    jars, dist = os.path.join(_built.name, "cameo"), os.path.join(_built.name, "dist")
    subprocess.run([sys.executable, "-m", "fake_cameo", "build", "--out", jars], cwd=IMPLEMENTER, check=True, stdout=subprocess.DEVNULL)
    jar = glob.glob(os.path.join(jars, "*.jar"))[0]
    subprocess.run([sys.executable, os.path.join(PLUGIN, "build.py"), "--cameo", jar, "--out", dist], check=True, stdout=subprocess.DEVNULL)
    _built.jar, _built.plugin = jar, os.path.join(dist, "cameo.mcp.bridge", "cameo-mcp-bridge.jar")


def tearDownModule():
    _built.cleanup()


class Shim:
    """What live_remote.py asks of the probe shim, done with the fake Cameo's commands."""

    def __init__(self, cameo):
        self.cameo, self.undone, self.lock = cameo, 0, threading.Lock()
        self.swept, self.stuck = [], None
        shim = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                code = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["code"]
                with shim.lock:
                    raw = json.dumps({"ok": True, "result": json.dumps(shim.run(code))}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def roots(self):
        return [e["id"] for e in self.cameo.state()["elements"] if e["owner"] == self.cameo.root_id]

    def run(self, code):
        if "user.home" in code and "home:" in code:
            return {"home": "C:\\Users\\someone"}
        if "loadProject" in code:
            return {"ok": True}
        if "active:" in code:
            return {"active": True}
        if "def drawn" in code:
            return {"ok": True, "drawn": []}
        if "Overview" in code:
            name = re.search(r'add\("Package", \'([^\']*)\'', code).group(1)
            before = {e["id"] for e in self.cameo.state()["elements"]}
            made = next(e for e in self.cameo.command("relations")["elements"] if e["id"] not in before and e["name"] == "Wired")
            # The fake's commands take single words, so the tests put the name into what the plugin says (Quick.children).
            self.package = (made["id"], name)
            return {"ok": True, "id": made["id"]}
        if "undone: true" in code:
            package = re.search(r"getElementByID\('([^']*)'\)", code).group(1)
            gone = re.search(r"'([^']*)'\.tokenize", code).group(1)
            there = {e["id"] for e in self.cameo.state()["elements"]}
            if package not in there:
                return {"ok": False, "error": "the test package is not in the active project"}
            if set(gone.split()) <= there:
                return {"ok": True, "undone": False}
            self.cameo.command("undo")
            self.undone += 1
            return {"ok": True, "undone": True}
        if "roots:" in code:
            return {"ok": True, "roots": self.roots()}
        if "Remove what the tests left" in code:
            known = re.search(r"def known = '([^']*)'", code).group(1).split()
            new = set(self.roots()) - set(known)
            self.swept.append([e for e in self.cameo.state()["elements"] if e["id"] in new])
            return {"ok": True, "left": max(0, 2 - len(self.swept)) if self.stuck is None else self.stuck, "others": []}
        if "probe cleanup" in code:
            return {"ok": True, "removed": []}
        raise AssertionError("a snippet the stand-in does not know: " + code[-300:])


class Tunnel:
    """Forwards both ports. `cut(rule)` breaks it at the first request that fits the rule: before the request arrives,
    or after the request was carried out and before its reply. Then nothing gets through for `down_s`."""

    def __init__(self, *targets):
        self.rule = None
        self.down_until = 0.0
        self.cuts = 0
        self.seen = []
        self.servers, self.ports = [], []
        for target in targets:
            server = socket.create_server(("127.0.0.1", 0))
            self.servers.append(server)
            self.ports.append(server.getsockname()[1])
            threading.Thread(target=self.accept, args=(server, target), daemon=True).start()

    def cut(self, rule, when, down_s=0.3, on_cut=None, times=1):
        self.rule, self.when, self.down_s, self.on_cut, self.times, self.cuts = rule, when, down_s, on_cut, times, 0

    def accept(self, server, target):
        while True:
            try:
                connection, _ = server.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(connection, target), daemon=True).start()

    def broken(self):
        self.cuts += 1
        self.down_until = time.monotonic() + self.down_s
        if self.cuts >= self.times:
            self.rule = None
        if self.on_cut:
            self.on_cut()

    def serve(self, connection, target):
        with connection:
            try:
                if time.monotonic() < self.down_until:
                    return
                data = b""
                while b"\r\n\r\n" not in data:
                    part = connection.recv(65536)
                    if not part:
                        return
                    data += part
                head, body = data.split(b"\r\n\r\n", 1)
                length = re.search(rb"content-length: *(\d+)", head, re.I)
                while length and len(body) < int(length.group(1)) < 100_000:     # the rules look at small requests
                    part = connection.recv(65536)
                    if not part:
                        break
                    body += part
                request = head.split(b"\r\n")[0].decode() + " " + body.decode("utf-8", "replace")
                self.seen.append(request)
                hit = self.rule is not None and self.rule(request)
                if hit and self.when == "before":
                    return self.broken()
                with socket.create_connection(("127.0.0.1", target)) as plugin:
                    # The plugin checks its own port in Host (G-020); a real tunnel uses the same number at both ends.
                    plugin.sendall(re.sub(rb"(?i)host: 127\.0\.0\.1:\d+", b"Host: 127.0.0.1:%d" % target, head) + b"\r\n\r\n" + body)
                    if hit:
                        while plugin.recv(65536):       # carried out, and the reply is lost
                            pass
                        return self.broken()
                    threading.Thread(target=self.pump, args=(connection, plugin), daemon=True).start()
                    while part := plugin.recv(65536):
                        connection.sendall(part)
            except OSError:
                pass

    @staticmethod
    def pump(source, target):
        """What the client still sends, for example the rest of a chunked body."""
        try:
            while part := source.recv(65536):
                target.sendall(part)
        except OSError:
            pass

    def close(self):
        for server in self.servers:
            server.close()


def plugin_request(*parts):
    return lambda request: all(p in request for p in parts)


RULES = {
    "reading the tree": plugin_request("/elements/query"),
    "building": plugin_request("Overview"),
    "the drawing": plugin_request("def drawn"),
    "a preview": lambda r: "/delete " in r and "allow_write" not in r,
    "a delete": plugin_request("/delete ", '"allow_write": true'),
    "an undo": plugin_request("undone: true"),
}


class Bench(unittest.TestCase):
    """The plugin in the fake Cameo, the stand-in for the shim, and the tunnel to both."""
    scenario, jvm_args = "sysml-project", ()

    def setUp(self):
        self.cameo = FakeCameo(_built.jar, "cameomcp.BridgePlugin", _built.plugin, free_port(), self.scenario, jvm_args=self.jvm_args)
        self.addCleanup(self.cameo.stop)
        self.shim = Shim(self.cameo)
        self.addCleanup(self.shim.server.server_close)
        self.addCleanup(self.shim.server.shutdown)
        self.tunnel = Tunnel(self.cameo.port, self.shim.port)
        self.addCleanup(self.tunnel.close)
        self.out = tempfile.TemporaryDirectory()
        self.addCleanup(self.out.cleanup)

    def session(self):
        test = self

        class Quick(Remote):
            """Tries every sixth element only, and knows the package by the name the stand-in would have given it."""
            asked = 0

            def choose(self, label, others):
                self.asked += 1
                return "" if self.asked % 6 == 1 else "s"

            def children(self, parent):
                items = super().children(parent)
                made = getattr(test.shim, "package", None)
                for item in items:
                    if made and item["id"] == made[0]:
                        item["name"] = made[1]
                return items

        remote = Quick(f"http://127.0.0.1:{self.tunnel.ports[0]}", self.out.name, "",
                       f"http://127.0.0.1:{self.tunnel.ports[1]}/probe", "token", {"sysml-project": "x", "uml-project": "y"})
        remote.reconnect_minutes, remote.pause_s = 0.2, 0.05
        remote.expected = "x"
        return remote

    def quietly(self, work):
        self.said = io.StringIO()
        with redirect_stdout(self.said):
            return work()

    def adopt(self, url, out, suite_id, shim_url, token, files):
        remote = self.session()
        remote.out, remote.files = out, files
        return remote


class LostConnectionTests(Bench):
    def model(self):
        return self.cameo.state()["elements"]

    def test_a_cut_at_any_kind_of_request_changes_nothing(self):
        """Every delete is still tried and undone once, and the model is in the end as it was before the stage."""
        for name, rule in RULES.items():
            for when in ("before", "after"):
                for which in ("first", "a later"):
                    with self.subTest(cut_at=f"{which} request for {name}", when=when):
                        left = [1 if which == "first" else 3]
                        if which != "first" and name in ("building", "the drawing"):
                            left = [1 if name == "building" else 2]

                        def nth(request):
                            left[0] -= rule(request)
                            return left[0] == 0 and rule(request)

                        before = self.model()
                        self.tunnel.cut(nth, when)
                        remote = self.session()
                        self.quietly(remote.deletes)
                        self.assertEqual(self.tunnel.cuts, 1, "the test did not cut anything")
                        self.assertEqual(len(remote.drops), 1)
                        self.assertEqual(remote.results["deletes"]["wrong"], [])
                        self.assertGreater(remote.results["deletes"]["tried"], 3)
                        self.assertNotIn("left_behind", remote.results["deletes"])
                        self.assertEqual(self.model(), before)

    def test_a_cut_while_the_package_is_removed(self):
        for when in ("before", "after"):
            with self.subTest(when=when):
                before = self.model()
                remote = self.session()
                self.tunnel.cut(lambda r: "/delete " in r and '"allow_write": true' in r and remote.results.get("deletes", {}).get("tried"), when)
                self.quietly(remote.deletes)
                self.assertEqual((self.tunnel.cuts, len(remote.drops)), (1, 1))
                self.assertNotIn("left_behind", remote.results["deletes"])
                self.assertEqual(self.model(), before)

    def test_a_connection_that_does_not_come_back(self):
        """The stage ends, says what it left behind, and has changed nothing else."""
        before = {e["id"] for e in self.model()}
        self.tunnel.cut(RULES["a delete"], "after", down_s=60)
        remote = self.session()
        remote.reconnect_minutes = 0.01
        with self.assertRaises(Ended):
            self.quietly(remote.deletes)
        self.assertEqual(remote.results["deletes"]["left_behind"], remote.package_name)
        self.assertLessEqual(before, {e["id"] for e in self.model()})

    def test_another_project_after_the_cut(self):
        """Nothing is written to it, and nothing is undone in it."""
        self.tunnel.cut(RULES["a delete"], "after", on_cut=lambda: self.cameo.command("switch-project"))
        remote = self.session()
        with self.assertRaisesRegex(Ended, "another project"):
            self.quietly(remote.deletes)
        self.assertEqual(self.shim.undone, 0)
        self.assertEqual(remote.results["deletes"]["left_behind"], remote.package_name)
        writes = [r for r in self.tunnel.seen if '"allow_write": true' in r]
        self.assertEqual(len(writes), 1, "no write after the cut")

    def test_a_change_by_somebody_else_during_the_cut(self):
        """The model is not what the script recorded: it does not guess."""
        def meddle():
            package = self.shim.package[0]
            child = next(e for e in self.model() if e["owner"] == package and e["name"])
            self.cameo.command("rename", child["id"], "Meddled")

        self.tunnel.cut(RULES["a delete"], "before", on_cut=meddle)
        remote = self.session()
        with self.assertRaisesRegex(live_remote.Stop, "not as it was before"):
            self.quietly(remote.deletes)
        self.assertEqual(self.shim.undone, 0)

    def test_an_undo_that_arrives_twice(self):
        self.tunnel.cut(RULES["an undo"], "after")
        remote = self.session()
        self.quietly(remote.deletes)
        asked = sum("undone: true" in r for r in self.tunnel.seen)
        self.assertEqual((asked, self.shim.undone), (remote.results["deletes"]["tried"] + 1, remote.results["deletes"]["tried"]))

    def test_a_suite_that_is_cut_runs_again(self):
        """A lost connection is not a failed test."""
        for times, passes in ((1, True), (3, False)):
            with self.subTest(cuts=times):
                self.tunnel.cut(lambda r: "GET /api/v1/elements/" in r, "before", times=times)
                remote = self.session()
                run = lambda: self.quietly(lambda: remote.suite("sysml-project"))  # noqa: E731
                with mock.patch("sys.stdout", io.StringIO()):
                    if passes:
                        run()
                        self.assertEqual(remote.results["sysml-project"]["failed"], [])
                        self.assertGreater(remote.results["sysml-project"]["passed"], 50)
                        self.assertEqual(remote.results["sysml-project"]["left_out"], ["test_t_glb_001_09"])
                    else:
                        with self.assertRaisesRegex(live_remote.Stop, "3 times"):
                            run()
                        self.assertNotIn("sysml-project", remote.results)
                self.assertEqual(len(remote.drops), times)

    def test_a_suite_leaves_nothing_behind(self):
        """Whatever the suite adds under the root has a name that only it makes, so the sweep finds it; it stops when nothing more goes."""
        remote = self.session()
        with mock.patch("sys.stdout", io.StringIO()):
            self.quietly(lambda: remote.suite("sysml-project"))
        self.assertEqual(len(self.shim.swept), 2)
        self.assertGreater(len(self.shim.swept[0]), 20)
        for element in self.shim.swept[0]:
            if element["kind"] != "Comment":
                self.assertRegex(element["name"], r"(?s)^.+-[0-9a-f]{8}\s*$")
        self.assertNotIn("left_behind", remote.results["sysml-project"])
        self.shim.stuck = 7
        self.quietly(lambda: remote.sweep("sysml-project", []))
        self.assertEqual(remote.results["sysml-project"]["left_behind"], "7 elements are still there")

    def test_a_probe_that_is_cut_runs_again(self):
        runs = []

        def harness(command, **_):
            runs.append(command)
            if "run" not in command:
                return subprocess.CompletedProcess(command, 0, "18 passed\n")
            probe = command[command.index("--probe") + 1]
            folder = command[command.index("--out") + 1]
            cut = probe == "P-REL-011" and sum("P-REL-011" in c for c in runs) == 1
            os.makedirs(folder)
            with open(os.path.join(folder, probe + ".json"), "w", encoding="utf-8") as f:
                f.write('{"error_type": "ConnectionError"}' if cut else '{"at": "C:/Users/someone/x"}')
            return subprocess.CompletedProcess(command, int(cut), f"{probe} {'INCONCLUSIVE unstable' if cut else 'LIVE stable'} x\n")

        remote = self.session()
        remote.cameo_home = "C:\\Users\\someone"
        probes = ("P-REL-010", "P-REL-011", "P-ENV-002")                    # whatever is waiting for a live run now
        with mock.patch("live_remote.subprocess.run", harness), mock.patch.object(live_remote, "PROBES", probes):
            self.quietly(remote.probes)
        self.assertEqual(remote.results["probes"], {"failed": []})
        self.assertEqual(len(remote.drops), 1)
        self.assertEqual(sorted(os.listdir(os.path.join(self.out.name, "probes"))), sorted(p + ".json" for p in probes))
        self.assertEqual(os.listdir(os.path.join(self.out.name, "probes-interrupted-1")), ["P-REL-011.json"])
        self.assertEqual(sum("probe cleanup" in r for r in self.tunnel.seen), 1)
        with open(os.path.join(self.out.name, "probes", "P-REL-010.json"), encoding="utf-8") as f:
            self.assertIn("~/x", f.read())

    def test_the_whole_script(self):
        """The summary names every loss; a run that recovered is clean, and one that ended early runs nothing more."""
        for down_s, code in ((0.3, 0), (60, 1)):
            with self.subTest(down_s=down_s):
                out = os.path.join(self.out.name, str(code))
                self.tunnel.cut(RULES["a preview"], "after", down_s=down_s)
                with mock.patch.dict(os.environ, CAMEO_PROBE_TOKEN="token", CAMEO_BRIDGE_TOKEN=TEST_TOKEN), \
                        mock.patch.object(live_remote, "Remote", lambda *a: self.adopt(*a)), \
                        mock.patch("sys.argv", ["live_remote.py", "--sysml-file", "x", "--stage", "deletes", "--out", out, "--reconnect", "0.01",
                                                *(["--stage", "probes"] if code else [])]), \
                        self.assertRaises(SystemExit) as ended:
                    self.quietly(live_remote.main)
                self.assertEqual(ended.exception.code, code, self.said.getvalue())
                with open(glob.glob(os.path.join(out, "*", "summary.json"))[0], encoding="utf-8") as f:
                    summary = json.load(f)
                self.assertEqual(len(summary["connection_lost"]), 1)
                self.assertEqual("left_behind" in summary["deletes"], bool(code))
                self.assertNotIn("probes", summary)


if __name__ == "__main__":
    unittest.main()
