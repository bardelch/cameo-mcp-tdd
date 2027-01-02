#!/usr/bin/env python3
"""The whole live test without questions, through the plugin (port 18740) and the probe shim (port 18750). Authors only.

    CAMEO_PROBE_TOKEN=... python live_remote.py --uml-file '~\\Documents\\uml.mdzip' --sysml-file '~\\Documents\\sysml.mdzip'

LIVE-TEST.md, "Without questions", says what must be running. Naming a file here says that the project is DISPOSABLE: the tests
write to it. The script opens projects but never saves or closes one, and removes only the package it made itself. P-PRJ-002, which
saves the project, is not part of it. A leading ~ is the home folder on Cameo's computer.

If the connection breaks, the script waits for it. Then it looks what became of the last request before it goes on, and never
repeats a change blindly. What it cannot restore, it leaves alone and names in summary.json.
"""
import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import time

import live_test
from live_test import HERE, Lost, Session, Stop, use_token

PROBE_FOLDER = os.path.join(os.path.dirname(HERE), "cameo-probe")
sys.path.insert(0, PROBE_FOLDER)

from cameo_probe.doctor import TOKEN_HEADER  # noqa: E402
from cameo_probe.executors import HttpExecutor  # noqa: E402
from cameo_probe.probes.common import CLEANUP  # noqa: E402
from cameo_probe.probes.followup import TOOLS  # noqa: E402
from cameo_probe.runner import PRELUDE  # noqa: E402

STAGES = ("no-project", "uml-project", "sysml-project", "deletes", "probes")
PROBES = ("P-ENV-002", "P-SPC-004", "P-REQ-001", "P-TAB-001", "P-TAB-002", "P-TAB-003", "P-TAB-006", "P-TAB-004", "P-MTX-001", "P-RPT-001", "P-MTX-002", "P-MTX-003", "P-MAP-001", "P-GUI-003", "P-GUI-004", "P-SPC-005")
OPEN_LIMIT_S = 600
TRIES = 3               # of anything that a lost connection interrupted

HOME = "return __json([home: System.getProperty('user.home')])"

# Activates the project if it is open already, else loads it. Nothing is saved or closed.
OPEN = r"""
def path = __PATH__
if (path.startsWith("~")) { path = System.getProperty("user.home") + path.substring(1) }
def file = new File(path)
if (!file.isFile()) { return __json([ok: false, error: "no such file"]) }
def manager = application.getProjectsManager()
def same = { Object p -> p.getFileName() != null && new File(p.getFileName()).getCanonicalPath().equalsIgnoreCase(file.getCanonicalPath()) }
def there = manager.getProjects().find { same(it) }
if (there == null) {
  manager.loadProject(com.nomagic.magicdraw.core.project.ProjectDescriptorsFactory.createProjectDescriptor(file.toURI()), true)
  there = manager.getProjects().find { same(it) }
}
if (there != null && !there.is(application.getProject())) { manager.setActiveProject(there) }
return __json([ok: true])
"""

ACTIVE = r"""
def path = __PATH__
if (path.startsWith("~")) { path = System.getProperty("user.home") + path.substring(1) }
return __json([active: project != null && project.getFileName() != null &&
  new File(project.getFileName()).getCanonicalPath().equalsIgnoreCase(new File(path).getCanonicalPath())])
"""

# One relationship of every kind of CL-ELM-003 B3, and a diagram with some of them.
BUILD = TOOLS + r"""
def id = null
try {
def made = inSession {
  def pkg = add("Package", __NAME__, primaryModel); id = pkg.getID()
  def vehicle = makeBlock("Vehicle", pkg); def car = makeBlock("Car", pkg); def engine = makeBlock("Engine", pkg)
  def gen = generalize(car, vehicle); compose(vehicle, engine, pkg)
  compose(makeClass("Whole", pkg), makeClass("Part", pkg), pkg)
  def need = makeClass("Need", pkg); helper.addStereotype(need, st("Requirement"))
  def satisfy = ef.createAbstractionInstance(); satisfy.setName("Engine to Need"); satisfy.getClient().add(engine); satisfy.getSupplier().add(need)
  mem.addElement(satisfy, pkg); helper.addStereotype(satisfy, st("Satisfy"))
  def sys = makeBlock("Sys", pkg)
  def parts = ["left", "right"].collect { n -> def p = add("Property", n, sys); p.setType(engine); return p }
  def link = ef.createConnectorInstance(); link.setName("link"); mem.addElement(link, sys)
  def ends = link.getEnd(); while (ends.size() < 2) { ends.add(ef.createConnectorEndInstance()) }
  ends[0].setRole(parts[0]); ends[1].setRole(parts[1])
  def drive = add("Activity", "Drive", pkg); def a = add("OpaqueAction", "read", drive); def b = add("OpaqueAction", "write", drive)
  def flow = ef.createControlFlowInstance(); flow.setName("read to write"); flow.setSource(a); flow.setTarget(b); mem.addElement(flow, drive)
  // CL-ELM-003 B3a: "read" goes with Mine, "both" with neither alone, and "spin" and a flow with Inner, which is in Yours.
  def mine = add("ActivityPartition", "Mine", drive); def yours = add("ActivityPartition", "Yours", drive); def inner = add("ActivityPartition", "Inner", yours)
  def both = add("OpaqueAction", "both", drive); def spin = add("OpaqueAction", "spin", drive)
  a.getInPartition().add(mine); both.getInPartition().add(mine); both.getInPartition().add(yours); spin.getInPartition().add(inner)
  def back = ef.createControlFlowInstance(); back.setName("write to both"); back.setSource(b); back.setTarget(both); mem.addElement(back, drive); back.getInPartition().add(inner)
  def m = add("StateMachine", "M", pkg); def r = m.getRegion().isEmpty() ? add("Region", "x", m) : m.getRegion().iterator().next(); r.setName("M region")
  def off = add("State", "Off", r); def on = add("State", "On", r)
  def t = ef.createTransitionInstance(); t.setName("Off to On"); mem.addElement(t, r); t.setSource(off); t.setTarget(on)
  def e = add("SignalEvent", "Go event", pkg); e.setSignal(add("Signal", "Go", pkg))
  def g = ef.createTriggerInstance(); g.setName("Go trigger"); g.setEvent(e); mem.addElement(g, t)
  def d = mem.createDiagram(BDD, pkg); d.setName("Overview"); def dpe = open(d)
  def top = pem.createShapeElement(vehicle, dpe, true, P(100, 50)); def low = pem.createShapeElement(car, dpe, true, P(100, 400))
  pem.createShapeElement(engine, dpe, true, P(500, 50)); pem.createShapeElement(need, dpe, true, P(500, 400))
  pem.createPathElement(gen, low, top)
}
return __json([ok: made == "ok", error: made, id: id])
} catch (Throwable t) { return fail(t) }
"""

# Only while something that was deleted is still gone: when this arrives twice, or late, it does nothing the second time.
UNDO = r"""
if (project == null || project.getElementByID(__PACKAGE__) == null) { return __json([ok: false, error: "the test package is not in the active project"]) }
if (__GONE__.tokenize(" ").every { project.getElementByID(it) != null }) { return __json([ok: true, undone: false]) }
project.getCommandHistory().undo()
return __json([ok: true, undone: true])
"""

# Every shape and path on the package's diagrams, with its place. A failed call shows as text, so the look would differ.
DRAWING = TOOLS + r"""
try {
def pkg = project.getElementByID(__ID__)
def drawn = pkg.getOwnedElement().findAll { it.eClass().getName() == "Diagram" }.collect { d ->
  [d.getName(), open(d).getPresentationElements().collect { pe -> [show(pe), isLine(pe) ? line(pe) : bounds(pe)] }.sort { String.valueOf(it) }] }
return __json([ok: true, drawn: drawn])
} catch (Throwable t) { return fail(t) }
"""

# What lies directly under the root model. The suites put a package there for nearly every test, and only undoing or deleting removes it.
ROOTS = """
return __json([ok: true, roots: primaryModel.getOwnedElement().collect { it.getID() }])
"""

# Removes up to 50 of what is new there and has a name that only the suites make: it ends in "-" and eight hexadecimal digits. In one session,
# which is undone if anything else in the project changed. What is new but has another name is somebody else's: it is named, and stays.
SWEEP = r"""
def path = __PATH__
if (path.startsWith("~")) { path = System.getProperty("user.home") + path.substring(1) }
if (project == null || project.getFileName() == null || new File(project.getFileName()).getCanonicalPath() != new File(path).getCanonicalPath()) {
  return __json([ok: false, error: "another project is active"]) }
def sm = com.nomagic.magicdraw.openapi.uml.SessionManager.getInstance()
def known = __KNOWN__.tokenize(" ") as Set
def label = { e -> e.eClass().getName() == "Comment" ? e.getBody() : e.hasProperty("name") ? e.getName() : null }
def added = { primaryModel.getOwnedElement().findAll { it.isEditable() && !known.contains(it.getID()) } }
def ours = { added().findAll { label(it) ==~ /(?s).+-[0-9a-f]{8}\s*/ } }
def ids; ids = { e, l -> l.add(e.getID() + " " + e.getOwner()?.getID()); e.getOwnedElement().each { ids(it, l) }; l }
def rest = { def mine = ours() as Set; def l = [] as TreeSet; primaryModel.getOwnedElement().findAll { !mine.contains(it) }.each { ids(it, l) }; l }
if (!ours().isEmpty()) {
  if (sm.isSessionCreated(project)) { return __json([ok: false, error: "a session is open, and it may be somebody else's"]) }
  def before = rest(); def failed = null
  sm.createSession(project, "Remove what the tests left")
  try { ours().take(50).each { com.nomagic.magicdraw.openapi.uml.ModelElementsManager.getInstance().removeElement(it) } } catch (Throwable t) { failed = String.valueOf(t) }
  sm.closeSession(project)
  if (failed != null || rest() != before) { project.getCommandHistory().undo(); return __json([ok: false, error: failed ?: "something else would have changed"]) }
}
return __json([ok: true, left: ours().size(), others: added().findAll { !ours().contains(it) }.collect { it.eClass().getName() + " " + label(it) }])
"""


def groovy(text):
    """A Groovy string literal: single-quoted, so $ means nothing."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def fill(code, **values):
    for name, value in values.items():
        code = code.replace(f"__{name}__", groovy(value))
    return code


class Ended(Stop):
    """Nothing more can be done in this run."""


def repeatable(method, path, body):
    """Whether asking twice changes nothing."""
    return method == "GET" or path.endswith("/query") or path.endswith("/delete") and (body or {}).get("allow_write") is not True


class Remote(Session):
    # Stalled clients and time limits: through a tunnel this would test the tunnel too. cameo-probe/live_session.ps1 -Limits runs it.
    LEFT_OUT = ("test_t_glb_001_09",)
    DELETE_HELP = "Now one real delete at a time, each undone through the shim."

    def __init__(self, url, out, suite_id, shim_url, token, files):
        super().__init__(url, out, suite_id)
        self.shim_url, self.token, self.files = shim_url, token, files
        self.package = self.drawing = None
        self.package_name = self.root = None
        self.reconnect_minutes, self.pause_s = 10, 5
        self.drops = []         # every time the connection was lost
        self.ended = None       # why nothing more can be done
        self.cameo_home = ""
        self.expected = None    # the file that must be the active project before anything is written

    # ---- a connection that may break

    def persist(self, work):
        """For what may be asked twice."""
        for _ in range(TRIES):
            try:
                return work()
            except Lost as exc:
                self.reconnect(exc)
        raise Stop(f"the connection was lost {TRIES} times during the same request")

    def ask(self, method, path, body=None):
        once = super().ask
        return self.persist(lambda: once(method, path, body)) if repeatable(method, path, body) else once(method, path, body)

    def shim(self, code):
        """Runs a snippet that may run twice."""
        return self.persist(lambda: self.shim_once(code))

    def both_answer(self):
        """The shim's snippet waits its turn on the Swing thread, so what came before it has finished then."""
        home = self.shim_once(HOME)["home"]
        super().ask("GET", "/status")
        return home

    def reconnect(self, why):
        print(f"CONNECTION LOST: {why}", flush=True)
        self.drops.append({"at": time.strftime("%H:%M:%S"), "why": str(why)})
        deadline = time.monotonic() + self.reconnect_minutes * 60
        while True:
            try:
                self.both_answer()
                project = super().ask("GET", "/project").body if self.project_id else None
                break
            except Stop as exc:
                if "401" in str(exc):
                    self.end("the shim was started again, with another token")
                if time.monotonic() > deadline:
                    self.end(f"the connection did not come back within {self.reconnect_minutes} minutes: {exc}")
            time.sleep(self.pause_s)
        if self.project_id and (project or {}).get("data", {}).get("project_id") != self.project_id:
            self.end("after the connection was lost another project is open, or Cameo was started again; nothing more was written")
        print("connected again", flush=True)

    def end(self, why):
        self.ended = why
        raise Ended(why)

    def shim_once(self, code):
        """Runs a snippet on Cameo's Swing thread and returns its JSON."""
        try:
            reply = HttpExecutor(self.shim_url, timeout_s=60, headers={TOKEN_HEADER: self.token}).execute(PRELUDE + code)
        except live_test.NO_REPLY as exc:
            raise Lost(f"shim: {exc}") from exc
        if reply.error_type in ("ConnectionError", "Timeout"):      # the harness's own words; Cameo's are Java class names
            raise Lost(f"shim: {reply.error_message}")
        if not reply.ok:
            raise Stop(f"shim: {reply.error_type}: {reply.error_message}")
        data = json.loads(reply.value)
        if data.get("ok") is False:
            raise Stop(f"shim: {data.get('error')}")
        return data

    def save(self, name, text):
        super().save(name, self.hide(text))

    def hide(self, text):
        if len(self.cameo_home) > 3:
            for form in (json.dumps(self.cameo_home)[1:-1], self.cameo_home, self.cameo_home.replace("\\", "/")):
                text = text.replace(form, "~")
        return text

    # ---- instead of questions

    def open_project(self, scenario):
        self.expected = self.files.get(scenario)
        self.project_id = None      # until this one is confirmed
        if not self.expected:
            raise Stop(f"no file was given for {scenario}")
        try:
            self.shim(fill(OPEN, PATH=self.expected))
        except Stop as exc:
            if isinstance(exc, Ended) or "still running" not in str(exc) and "Timeout" not in str(exc):
                raise
        deadline = time.monotonic() + OPEN_LIMIT_S
        while not self.is_active():
            if time.monotonic() > deadline:
                raise Stop(f"{scenario} did not become the active project within {OPEN_LIMIT_S} s")
            time.sleep(5)

    def is_active(self):
        try:
            return self.shim(fill(ACTIVE, PATH=self.expected))["active"]
        except Ended:
            raise
        except Stop:
            return False     # Cameo is still busy loading

    def confirm_project(self):
        if not self.is_active():
            raise Stop("the active project is not the one that was named; nothing was written")
        project = self.call("GET", "/project")
        self.project_id = project["project_id"]
        return project

    def suite(self, scenario):
        if scenario == "no-project":
            return self.suite_again(scenario)
        self.confirm_project()
        known = self.shim(ROOTS)["roots"]
        try:
            self.suite_again(scenario)
        finally:
            self.sweep(scenario, known)

    def sweep(self, scenario, known):
        """Raises nothing: what is left behind is named in the results."""
        code, left = fill(SWEEP, PATH=self.expected, KNOWN=" ".join(known)), None
        try:
            while left != 0:
                if self.ended:
                    raise Ended(self.ended)
                now = self.shim(code)
                if left is not None and now["left"] >= left:
                    raise Stop(f"{now['left']} elements are still there")
                left = now["left"]
            print("removed what the tests left; the project was not saved", flush=True)
            if now["others"]:
                print("new, but not from the tests, so it stays: " + ", ".join(now["others"]), flush=True)
        except Stop as exc:
            print(f"LEFT BEHIND: elements of the tests in {scenario}: {exc}")
            self.results.setdefault(scenario, {})["left_behind"] = str(exc)

    def suite_again(self, scenario):
        for _ in range(TRIES):
            try:
                return super().suite(scenario)
            except Lost as exc:
                self.reconnect(exc)
        raise Stop(f"the connection was lost {TRIES} times during {scenario}. If always in the same test, suspect the plugin")

    def ours(self):
        """The package this run built; the name has a random part, so it is nobody else's."""
        return [i["id"] for i in self.children(self.root) if i["name"] == self.package_name]

    def build(self):
        for _ in range(TRIES):
            try:
                return self.shim_once(fill(BUILD, NAME=self.package_name))["id"]
            except Lost as exc:
                self.reconnect(exc)
                found = self.ours()     # built in one session, so it is there whole or not at all
                if found:
                    return found[0]
        raise Stop(f"the connection was lost {TRIES} times while building the package")

    def delete_package(self, root):
        self.root = root
        self.package_name = f"Live deletes {time.strftime('%H%M%S')} {secrets.token_hex(4)}"
        self.package = self.build()
        self.drawing = self.shim(fill(DRAWING, ID=self.package))["drawn"]
        self.save("drawing.json", json.dumps(self.drawing, indent=2))
        return next(i for i in self.children(root) if i["id"] == self.package)

    def choose(self, label, others):
        print(f"Delete {label}, with {others} more")
        return ""

    def undo_once(self, gone):
        self.shim(fill(UNDO, PACKAGE=self.package, GONE=" ".join(sorted(gone))))

    def one_delete(self, package, item, label, before, preview):
        for _ in range(TRIES):
            try:
                return super().one_delete(package, item, label, before, preview)
            except Lost as exc:         # only the delete itself: everything else in there may be asked twice
                self.reconnect(exc)
                self.put_back(package, before)
        raise Stop(f"the connection was lost {TRIES} times while deleting {label}")

    def put_back(self, package, before):
        """The model as it was before a delete that may have happened, or an end to this stage."""
        now = self.tree(package)
        gone = {i["id"] for i in before} - {i["id"] for i in now}
        if gone:
            self.undo_once(gone)
            now = self.tree(package)
        if now != before:
            raise Stop("after the connection was lost the model is not as it was before the delete; nothing more was changed")
        print("  the model is as it was before the delete", flush=True)

    def look_again(self):
        return False

    def diagram_restored(self):
        now = self.shim(fill(DRAWING, ID=self.package))["drawn"]
        if now != self.drawing:
            print("  the diagram differs: " + json.dumps(now))
        return now == self.drawing

    def deletes(self):
        self.package_name = None
        try:
            super().deletes()
        finally:
            # Also when a delete went wrong. Nothing else in the project is touched.
            if self.package_name:
                self.remove_package()

    def remove_package(self):
        """Raises nothing: what is left behind is named in the results."""
        try:
            if self.ended:
                raise Ended(self.ended)
            for _ in range(TRIES):
                try:
                    for package in self.ours():
                        token = self.delete(package, {})["preview_token"]
                        self.delete(package, {"allow_write": True, "preview_token": token})
                    return
                except Lost as exc:
                    self.reconnect(exc)
            if self.ours():
                raise Stop(f"the connection was lost {TRIES} times")
        except Stop as exc:
            print(f'LEFT BEHIND: the package "{self.package_name}": {exc}')
            self.results.setdefault("deletes", {})["left_behind"] = self.package_name

    def harness(self, env, arguments):
        """One command of the probe harness. Evidence of a run that was cut off is kept apart."""
        fresh = os.path.join(self.out, "probe-run")
        for attempt in range(1, TRIES + 1):
            done = subprocess.run([sys.executable, "-m", "cameo_probe", *arguments, *(["--out", fresh] if arguments[0] == "run" else [])],
                                  cwd=PROBE_FOLDER, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                  encoding="utf-8", errors="replace")
            text = done.stdout
            for base, _, names in os.walk(fresh):
                for name in names:
                    with open(os.path.join(base, name), encoding="utf-8") as f:
                        text += f.read()
            lost = None
            if done.returncode and ("ConnectionError" in text or '"Timeout"' in text):
                lost = "during " + " ".join(arguments[-3:])
            elif done.returncode:
                try:
                    self.shim_once(HOME)
                except Lost as exc:
                    lost = str(exc)
                except Stop:
                    pass
            if os.path.isdir(fresh):
                shutil.copytree(fresh, os.path.join(self.out, f"probes-interrupted-{len(self.drops) + 1}" if lost else "probes"), dirs_exist_ok=True)
                shutil.rmtree(fresh)
            if not lost:
                break
            self.reconnect(lost)
            if attempt < TRIES:
                self.shim(CLEANUP.code)     # what the probe left; it has a name of its own (__probe_...)
        return done

    def probes(self):
        self.confirm_project()
        env = {**os.environ, "CAMEO_PROBE_TOKEN": self.token}
        lines, failed = [], []
        commands = [("doctor", ["doctor", "--url", self.shim_url, "--expect-project", "yes"])]
        commands += [(p, ["run", "--url", self.shim_url, "--probe", p, "--repeat", "3"]) for p in PROBES]
        try:
            for name, arguments in commands:
                failed.append(name)         # until it is known better
                done = self.harness(env, arguments)
                print(done.stdout.strip().splitlines()[-1] if done.stdout.strip() else name)
                lines.append(f"== {name} (exit {done.returncode})\n{done.stdout}")
                seen = done.stdout.split()[1:3] if name != "doctor" else []
                useless = name != "doctor" and not (seen and seen[0].startswith("LIVE") and seen[-1] == "stable")
                if not done.returncode and not useless:
                    failed.remove(name)
                if name == "doctor" and failed:
                    break
        finally:
            self.save("probes.txt", "\n".join(lines))
            self.results["probes"] = {"failed": failed}
            for folder in os.listdir(self.out):
                for base, _, names in os.walk(os.path.join(self.out, folder)) if folder.startswith("probes") else ():
                    for name in names:
                        path = os.path.join(base, name)
                        with open(path, encoding="utf-8") as f:
                            text = f.read()
                        with open(path, "w", encoding="utf-8", newline="\n") as f:
                            f.write(self.hide(text))

    def wait(self, minutes):
        """Until both ends of the tunnel answer."""
        deadline = time.monotonic() + minutes * 60
        while True:
            try:
                self.cameo_home = self.both_answer()
                return
            except Stop as exc:
                if "401" in str(exc) or time.monotonic() > deadline:
                    raise
                print(f"waiting: {exc}", flush=True)
                time.sleep(15)

    def run(self, stage):
        if stage == "no-project":
            self.suite(stage)          # stops by itself if a project is open
        elif stage in self.files:
            self.open_project(stage)
            self.suite(stage)
        else:
            self.open_project("sysml-project")
            getattr(self, stage)()


def main():
    parser = argparse.ArgumentParser(description="The whole live test without questions")
    parser.add_argument("--uml-file", help="a DISPOSABLE UML project without SysML, as a path on Cameo's computer")
    parser.add_argument("--sysml-file", help="a DISPOSABLE SysML project, as a path on Cameo's computer")
    parser.add_argument("--stage", action="append", choices=STAGES, help="only this stage; may be repeated")
    parser.add_argument("--url", default="http://127.0.0.1:18740")
    parser.add_argument("--shim-url", default="http://127.0.0.1:18750/probe")
    parser.add_argument("--suite-id", default="", help="ID of a validation suite made by hand in the SysML project")
    parser.add_argument("--wait", type=float, default=0, metavar="MINUTES", help="how long to wait for Cameo and the tunnel")
    parser.add_argument("--reconnect", type=float, default=10, metavar="MINUTES", help="how long to wait for a connection that broke")
    parser.add_argument("--out", default=os.path.join(HERE, "live-results"))
    args = parser.parse_args()
    token = os.environ.get("CAMEO_PROBE_TOKEN")
    if not token:
        sys.exit("set CAMEO_PROBE_TOKEN to the token that the shim printed")
    use_token()
    stages = [s for s in STAGES if s in (args.stage or STAGES)]
    out = os.path.join(os.path.abspath(args.out), time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(out)
    session = Remote(args.url, out, args.suite_id, args.shim_url, token, {"uml-project": args.uml_file, "sysml-project": args.sysml_file})
    session.reconnect_minutes = args.reconnect
    try:
        session.wait(args.wait)
        for stage in stages:
            print(f"\n=== {stage} ===", flush=True)
            try:
                session.run(stage)
            except Stop as exc:
                print(f"STOPPED: {exc}")
                session.results[stage] = {**(session.results.get(stage) or {}), "stopped": str(exc)}
            if session.ended:
                print("The other stages were not run.")
                break
    except Stop as exc:
        session.results["start"] = {"stopped": str(exc)}
    except KeyboardInterrupt:
        session.results["interrupted"] = {"stopped": "Ctrl+C"}
    finally:
        summary = json.dumps({**session.results, **({"connection_lost": session.drops} if session.drops else {})}, indent=2)
        session.save("summary.json", summary)
        print("\n" + session.hide(summary) + f"\nResults: {out}")
    clean = set(session.results) == set(stages) and not any(
        r.get("failed") or r.get("wrong") or r.get("stopped") or r.get("left_behind") for r in session.results.values())
    sys.exit(0 if clean else 1)


if __name__ == "__main__":
    main()
