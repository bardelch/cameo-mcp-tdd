"""The shim side of cameo-plugin/live_remote.py against the stub Cameo (token t, SYSML=yes). The plugin side runs in the fake Cameo.

The "projects" are two files of this folder, which the container sees as /w. Nothing is written to them.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "cameo-plugin"))
import live_remote as r  # noqa: E402

bad = 0


def check(name, good, got=""):
    global bad
    print("ok  " if good else "FAIL", name, "" if good else got)
    bad += not good


def refused(work):
    try:
        work()
    except r.Stop as exc:
        return str(exc)
    return None


SHIM = "http://127.0.0.1:18750/probe"
FILES = {"uml-project": "/w/run_shim.groovy", "sysml-project": "/w/run_all.sh"}
with tempfile.TemporaryDirectory() as out:
    s = r.Remote("http://127.0.0.1:1", out, "", SHIM, "t", FILES)
    s.call = lambda method, path, body=None: {"root_model_id": "root"}
    check("home folder", s.shim(r.HOME)["home"])
    check("wrong token", "401" in (refused(lambda: r.Remote("", out, "", SHIM, "x", {}).shim(r.HOME)) or ""))
    s.files["missing"] = "~\\no such $file's.mdzip"
    check("missing file", "no such file" in (refused(lambda: s.open_project("missing")) or ""))
    s.open_project("uml-project")
    count = "return __json([n: application.getProjectsManager().getProjects().size()])"
    before = s.shim(count)["n"]
    s.open_project("sysml-project")
    s.expected = FILES["uml-project"]
    check("another active project is noticed", "nothing was written" in (refused(s.confirm_project) or ""))
    s.open_project("uml-project")
    s.open_project("sysml-project")
    check("an open project is not loaded twice", s.shim(count)["n"] == before + 1)
    s.children = lambda root: [{"id": i} for i in s.shim("return __json([ids: primaryModel.getOwnedElement().collect { it.getID() }])")["ids"]]
    package = s.delete_package("root")["id"]
    drawn = s.drawing
    check("one diagram with four shapes and a line", len(drawn) == 1 and len(drawn[0][1]) == 5, drawn)
    check("no failed call in the drawing", "threw" not in str(drawn), drawn)
    check("same drawing twice", s.diagram_restored())
    s.shim(r.TOOLS + r.fill("""
def pkg = project.getElementByID(__ID__)
def x = inSession { mem.removeElement(pkg.getOwnedElement().find { named.isInstance(it) && it.getName() == "Vehicle" }) }
return __json([ok: x == "ok", error: x])""", ID=package))
    check("a deleted block changes the drawing", not s.diagram_restored())
    s.undo_once(1)
    check("one undo restores it", s.diagram_restored())
    s.probes()
    check("both probes run and are stable", s.results["probes"]["failed"] == [], open(os.path.join(out, "probes.txt")).read()[-1500:])
sys.exit(1 if bad else 0)
