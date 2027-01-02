"""The full check: every self-check of the five packages, and the product plugin through all of layer J at each api_version.

    python3 review/full_check.py                     everything; well over an hour
    python3 review/full_check.py --only test_ver     only what has this in its name; may be given several times
    python3 review/full_check.py --list              what would run

Needs Python and a JDK 17 (CAMEO_JAVA_HOME), not Cameo. It checks a copy of the tree, so that editing may go on. Each test, or plugin version, is a process
of its own, at most three at a time (--jobs). While something listens on the plugin's default port, such as the tunnel to a live Cameo, the deliberate
mistake bad_port_means_default cannot be caught, and version 1 of the test plugin's mistakes fails; on Linux run that one under `unshare -rn`. Ends with the number of failures, and with exit code 1 if there is one.
"""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUITES = (("cameo-implementer-package", "selfcheck"), ("cameo-plugin", "selfcheck"), ("cameo-probe", "tests"),
          ("cameo-reference-server", "selfcheck"), ("cameo-test-plugin", "selfcheck"))
VERSIONS = (12, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1)      # 11 is a version of the server only
LONGEST = ("test_servers_of", "test_every_mistake", "server_suite_has_teeth", "test_layer_j")    # first, so that the end is not one long job
FIND = """import sys, unittest
def flat(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite): yield from flat(t)
        else: yield t
for t in flat(unittest.defaultTestLoader.discover(sys.argv[1], top_level_dir=".")): print(t.id())"""


def python(args, cwd, **env):
    return subprocess.run([sys.executable, *map(str, args)], cwd=cwd, capture_output=True, text=True,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **env})


def must(result):
    if result.returncode:
        sys.exit(result.stdout[-2000:] + result.stderr[-2000:])
    return result.stdout


def copy_tree(to):
    names = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    for name in filter(None, names.decode("utf-8").split("\0")):
        if (ROOT / name).is_file():                 # a deleted file is still listed
            (to / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, to / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--list", action="store_true")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="cameo-check-") as place:
        tree, built = Path(place, "tree"), Path(place, "built")
        copy_tree(tree)
        jobs = []
        for package, folder in SUITES:
            tests = must(python(["-c", FIND, folder], tree / package)).split()
            if not tests or any("FailedTest" in t for t in tests):
                sys.exit(f"{package}: its tests cannot be loaded: {tests[:5]}")
            jobs += [(package, t) for t in tests]
        jobs += [("plugin", f"plugin_at_version_{v}") for v in VERSIONS]
        jobs = [j for j in jobs if not options.only or any(o in "/".join(j) for o in options.only)]
        jobs.sort(key=lambda j: next((i for i, part in enumerate(LONGEST) if part in j[1]), len(LONGEST)))
        if options.list or not jobs:
            print(*("/".join(j) for j in jobs), sep="\n")
            return 0 if jobs else "nothing has such a name"
        implementer = tree / "cameo-implementer-package"
        if any(package == "plugin" for package, _ in jobs):
            must(python(["-m", "fake_cameo", "build", "--out", built / "fake"], implementer))
            (jar,) = (built / "fake").glob("*.jar")
            must(python(["build.py", "--cameo", jar, "--out", built / "plugin"], tree / "cameo-plugin"))

        def run(job):
            package, name = job
            began = time.monotonic()
            if package == "plugin":
                version = name.rpartition("_")[2]
                done = python(["-m", "unittest", "discover", "-s", "plugin_conformance", "-t", "."], implementer,
                              CAMEO_PLUGIN_CLASS="cameomcp.BridgePlugin", CAMEO_CONFORMANCE_API=version,
                              CAMEO_PLUGIN_CLASSPATH=str(built / "plugin/cameo.mcp.bridge/cameo-mcp-bridge.jar"),
                              CAMEO_PLUGIN_JVM_ARGS=f"-Dcameo.mcp.api={version}")
            else:
                done = python(["-m", "unittest", name], tree / package)
            last = (done.stderr.strip().splitlines() or [""])[-1]
            print("FAIL" if done.returncode else "ok  ", f"{time.monotonic() - began:4.0f} s", "/".join(job), last, flush=True)
            if done.returncode:
                print(done.stderr[-4000:], flush=True)
            return done.returncode != 0

        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", 18740)) == 0:
                print("note: something listens on port 18740, so test_every_mistake_is_caught_at_version_1 will fail (see the top of this file)")
        print(len(jobs), "checks", flush=True)
        with ThreadPoolExecutor(options.jobs) as pool:
            failed = sum(pool.map(run, jobs))
        print("failed:", failed)
        return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
