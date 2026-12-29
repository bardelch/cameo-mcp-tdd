#!/usr/bin/env python3
"""The whole live test without questions, through the plugin (port 18740) and the probe shim (port 18750). Authors only.

    CAMEO_PROBE_TOKEN=... python live_remote.py --uml-file '~\\Documents\\uml.mdzip' --sysml-file '~\\Documents\\sysml.mdzip'

LIVE-TEST.md, "Without questions", says what must be running. Naming a file here says that the project is DISPOSABLE: the tests
write to it. The script opens projects but never saves or closes one, and removes only the package it made itself. P-PRJ-002, which
saves the project, is not part of it. A leading ~ is the home folder on Cameo's computer.
"""
import argparse
import json
import os
import subprocess
import sys
import time

import live_test
from live_test import HERE, Session, Stop

PROBE_FOLDER = os.path.join(os.path.dirname(HERE), "cameo-probe")
sys.path.insert(0, PROBE_FOLDER)

from cameo_probe.doctor import TOKEN_HEADER  # noqa: E402
from cameo_probe.executors import HttpExecutor  # noqa: E402
from cameo_probe.probes.followup import TOOLS  # noqa: E402
from cameo_probe.runner import PRELUDE  # noqa: E402

STAGES = ("no-project", "uml-project", "sysml-project", "deletes", "probes")
PROBES = ("P-REL-010", "P-REL-011", "P-DGM-024", "P-ENV-002")
OPEN_LIMIT_S = 600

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

UNDO = "project.getCommandHistory().undo(); return __json([ok: true])"

# Every shape and path on the package's diagrams, with its place. A failed call shows as text, so the look would differ.
DRAWING = TOOLS + r"""
try {
def pkg = project.getElementByID(__ID__)
def drawn = pkg.getOwnedElement().findAll { it.eClass().getName() == "Diagram" }.collect { d ->
  [d.getName(), open(d).getPresentationElements().collect { pe -> [show(pe), isLine(pe) ? line(pe) : bounds(pe)] }.sort { String.valueOf(it) }] }
return __json([ok: true, drawn: drawn])
} catch (Throwable t) { return fail(t) }
"""


def groovy(text):
    """A Groovy string literal: single-quoted, so $ means nothing."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def fill(code, **values):
    for name, value in values.items():
        code = code.replace(f"__{name}__", groovy(value))
    return code


class Remote(Session):
    DELETE_HELP = "Now one real delete at a time, each undone through the shim."

    def __init__(self, url, out, suite_id, shim_url, token, files):
        super().__init__(url, out, suite_id)
        self.shim_url, self.token, self.files = shim_url, token, files
        self.package = self.drawing = None
        self.cameo_home = ""
        self.expected = None    # the file that must be the active project before anything is written

    def shim(self, code):
        """Runs a snippet on Cameo's Swing thread and returns its JSON."""
        reply = HttpExecutor(self.shim_url, timeout_s=60, headers={TOKEN_HEADER: self.token}).execute(PRELUDE + code)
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
        if not self.expected:
            raise Stop(f"no file was given for {scenario}")
        try:
            self.shim(fill(OPEN, PATH=self.expected))
        except Stop as exc:
            if "still running" not in str(exc) and "Timeout" not in str(exc):
                raise
        deadline = time.monotonic() + OPEN_LIMIT_S
        while not self.is_active():
            if time.monotonic() > deadline:
                raise Stop(f"{scenario} did not become the active project within {OPEN_LIMIT_S} s")
            time.sleep(5)

    def is_active(self):
        try:
            return self.shim(fill(ACTIVE, PATH=self.expected))["active"]
        except Stop:
            return False     # Cameo is still busy loading

    def confirm_project(self):
        if not self.is_active():
            raise Stop("the active project is not the one that was named; nothing was written")
        project = self.call("GET", "/project")
        self.project_id = project["project_id"]
        return project

    def delete_package(self, root):
        name = "Live deletes " + time.strftime("%H%M%S")
        self.package = self.shim(fill(BUILD, NAME=name))["id"]
        self.drawing = self.shim(fill(DRAWING, ID=self.package))["drawn"]
        self.save("drawing.json", json.dumps(self.drawing, indent=2))
        return next(i for i in self.children(root) if i["id"] == self.package)

    def choose(self, label, others):
        print(f"Delete {label}, with {others} more")
        return ""

    def undo_once(self, gone):
        self.shim(UNDO)

    def look_again(self):
        return False

    def diagram_restored(self):
        now = self.shim(fill(DRAWING, ID=self.package))["drawn"]
        if now != self.drawing:
            print("  the diagram differs: " + json.dumps(now))
        return now == self.drawing

    def deletes(self):
        try:
            super().deletes()
        finally:
            # Also when a delete went wrong. Nothing else in the project is touched.
            if self.package and self.exists(self.package):
                token = self.delete(self.package, {})["preview_token"]
                self.delete(self.package, {"allow_write": True, "preview_token": token})

    def probes(self):
        self.confirm_project()
        env = {**os.environ, "CAMEO_PROBE_TOKEN": self.token}
        folder = os.path.join(self.out, "probes")
        lines, failed = [], []
        commands = [("doctor", ["doctor", "--url", self.shim_url, "--expect-project", "yes"])]
        commands += [(p, ["run", "--url", self.shim_url, "--probe", p, "--repeat", "3", "--out", folder]) for p in PROBES]
        for name, arguments in commands:
            done = subprocess.run([sys.executable, "-m", "cameo_probe", *arguments], cwd=PROBE_FOLDER, env=env, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            print(done.stdout.strip().splitlines()[-1] if done.stdout.strip() else name)
            lines.append(f"== {name} (exit {done.returncode})\n{done.stdout}")
            seen = done.stdout.split()[1:3] if name != "doctor" else []
            useless = name != "doctor" and not (seen and seen[0].startswith("LIVE") and seen[-1] == "stable")
            if done.returncode or useless:
                failed.append(name)
            if name == "doctor" and failed:
                break
        self.save("probes.txt", "\n".join(lines))
        for base, _, names in os.walk(folder):
            for name in names:
                path = os.path.join(base, name)
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(self.hide(text))
        self.results["probes"] = {"failed": failed}

    def wait(self, minutes):
        """Until both ends of the tunnel answer."""
        deadline = time.monotonic() + minutes * 60
        while True:
            try:
                self.cameo_home = self.shim(HOME)["home"]
                self.call("GET", "/status")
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
    parser.add_argument("--out", default=os.path.join(HERE, "live-results"))
    args = parser.parse_args()
    token = os.environ.get("CAMEO_PROBE_TOKEN")
    if not token:
        sys.exit("set CAMEO_PROBE_TOKEN to the token that the shim printed")
    stages = [s for s in STAGES if s in (args.stage or STAGES)]
    out = os.path.join(os.path.abspath(args.out), time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(out)
    session = Remote(args.url, out, args.suite_id, args.shim_url, token, {"uml-project": args.uml_file, "sysml-project": args.sysml_file})
    try:
        session.wait(args.wait)
        for stage in stages:
            print(f"\n=== {stage} ===", flush=True)
            try:
                session.run(stage)
            except Stop as exc:
                print(f"STOPPED: {exc}")
                session.results[stage] = {**(session.results.get(stage) or {}), "stopped": str(exc)}
    except Stop as exc:
        session.results["start"] = {"stopped": str(exc)}
    except KeyboardInterrupt:
        session.results["interrupted"] = {"stopped": "Ctrl+C"}
    finally:
        session.save("summary.json", json.dumps(session.results, indent=2))
        print("\n" + session.hide(json.dumps(session.results, indent=2)) + f"\nResults: {out}")
    clean = set(session.results) == set(stages) and not any(
        r.get("failed") or r.get("wrong") or r.get("stopped") for r in session.results.values())
    sys.exit(0 if clean else 1)


if __name__ == "__main__":
    main()
