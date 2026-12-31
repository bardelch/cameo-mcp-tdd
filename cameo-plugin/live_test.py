#!/usr/bin/env python3
"""Guided live test of the installed plugin. LIVE-TEST.md says what to prepare.

    python live_test.py                    every stage, in order; answer its questions
    python live_test.py --stage deletes    only that stage, for example after a restart (may be repeated)

Results go to live-results/<time>/ and nowhere else, with the home folder written as ~.
"""
import argparse
import getpass
import http.client
import json
import os
import sys
import time
import unittest
from unittest import mock
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "cameo-implementer-package"))

from conformance.client import request, target_token  # noqa: E402
from conformance.runner import Recorder, discover  # noqa: E402

PREPARE = {
    "no-project": "Start Cameo and close every project.",
    "uml-project": "Open a disposable UML project WITHOUT the SysML profile.",
    "sysml-project": "Open a disposable SysML project.",
    "deletes": 'In that SysML project, have the package "Live deletes" ready (LIVE-TEST.md, section 4).',
}
PACKAGE = "Live deletes"
NO_REPLY = (OSError, http.client.HTTPException)     # refused, dropped, cut off half-way, or too late


class Stop(Exception):
    """This stage cannot go on."""


class Lost(Stop):
    """The connection broke before a reply came: what was asked for may have been done, or not."""


def without(suite, names):
    """The suite, less the tests whose name has one of these parts."""
    kept = unittest.TestSuite()
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            kept.addTest(without(item, names))
        elif not any(name in item.id() for name in names):
            kept.addTest(item)
    return kept


class Session:
    LEFT_OUT = ()       # tests that are run in another way
    DELETE_HELP = "Now one real delete at a time, each undone by you with Ctrl+Z ONCE. Enter: delete, s: skip, q: stop here."

    def __init__(self, url, out, suite_id):
        self.url, self.out, self.suite_id = url, out, suite_id
        self.results = {}
        self.project_id = None      # of the project that was confirmed; every write names it, so none can reach another one
        self.seen = {}              # project ID -> the situation it was seen in

    def ask(self, method, path, body=None):
        try:
            return request(self.url, method, "/api/v1" + path, body, timeout=40)
        except NO_REPLY as exc:
            raise Lost(f"no answer from the plugin at {self.url}: {exc}") from exc

    def answers(self):
        try:
            return bool(request(self.url, "GET", "/api/v1/status", timeout=10))
        except NO_REPLY:
            return False

    def call(self, method, path, body=None):
        reply = self.ask(method, path, body)
        if not isinstance(reply.body, dict) or reply.body.get("ok") is not True:
            raise Stop(f"{method} {path}: {reply.status} {reply.raw.decode('utf-8', 'replace')[:500]}")
        return reply.body["data"]

    def save(self, name, text):
        home = os.path.expanduser("~")
        for form in (json.dumps(home)[1:-1], home, home.replace("\\", "/")):
            text = text.replace(form, "~") if len(home) > 3 else text
        text = text.replace(target_token(), "<token>")
        with open(os.path.join(self.out, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    # ---- the contract's tests

    def switched_on(self, version):
        """What the suite may expect to be on (G-025). It would save the project if that were on, so then nothing runs."""
        on = [name for name, value in self.call("GET", "/capabilities")["switches"].items() if value] if version >= 3 else []
        if "save_project" in on:
            raise Stop("saving is switched on (cameo.mcp.allow.save_project), and the suite would save this project. Switch it off first")
        return ",".join(on)

    def suite(self, scenario):
        status = self.call("GET", "/status")
        self.save(f"status-{scenario}.json", json.dumps(status, indent=2))
        if status["project_open"] is not (scenario != "no-project"):
            raise Stop(f"needed: {scenario}, but project_open is {status['project_open']}")
        env = {"CAMEO_CONFORMANCE_URL": self.url, "CAMEO_CONFORMANCE_SCENARIO": scenario, "CAMEO_CONFORMANCE_DISPOSABLE": "yes",
               "CAMEO_CONFORMANCE_API": str(status["api_version"]), "CAMEO_CONFORMANCE_SWITCHES": self.switched_on(status["api_version"]),
               "CAMEO_CONFORMANCE_SUITE_ID": self.suite_id if scenario == "sysml-project" else ""}
        if scenario != "no-project":
            self.confirm_project()
            if self.seen.setdefault(self.project_id, scenario) != scenario:
                raise Stop(f"this project has the same project_id as the one of {self.seen[self.project_id]} (G-023); nothing was written")
        lost = []       # the test during which the plugin stopped answering

        def watched(*args, **kwargs):
            try:
                return request(*args, **kwargs)
            except NO_REPLY:
                if not lost and not self.answers():
                    lost.append("")
                raise

        class Watching(Recorder):
            def stopTest(self, test):
                super().stopTest(test)
                if lost:
                    lost[0] = lost[0] or test.id()
                    self.stop()     # the rest could only fail too

        with mock.patch.dict(os.environ, env), mock.patch("conformance.client.request", watched):
            result = unittest.TextTestRunner(stream=sys.stdout, resultclass=Watching, verbosity=1).run(without(discover(), self.LEFT_OUT))
        bad = result.failures + result.errors
        if bad and not lost and not self.answers():
            lost.append(bad[-1][0].id())
        self.save(f"tests-{scenario}{'-interrupted' if lost else ''}.txt", "\n".join(
            [f"passed   {name}" for name in result.passed] + [f"skipped  {t.id()}: {why}" for t, why in result.skipped] +
            [f"FAILED   {t.id()}\n{trace}" for t, trace in bad]) + "\n")
        if lost:
            raise Lost(f"the connection was lost during {lost[0]}; this says nothing about the tests, so run {scenario} again")
        self.results[scenario] = {"api_version": status["api_version"], "passed": len(result.passed), "skipped": len(result.skipped), "failed": [t.id() for t, _ in bad],
                                  **({"left_out": list(self.LEFT_OUT)} if self.LEFT_OUT else {})}

    def confirm_project(self):
        project = self.call("GET", "/project")
        print("Open project: " + json.dumps(project))
        if input("The tests write to it. Is it disposable? Type yes to go on: ").strip().lower() != "yes":
            raise Stop("not confirmed; nothing was written")
        self.project_id = project["project_id"]
        return project

    # ---- deletes

    def children(self, parent):
        items, cursor = [], None
        while True:
            page = self.call("POST", "/elements/query", {"parent_id": parent, "limit": 100, "cursor": cursor})
            items += page["items"]
            cursor = page["next_cursor"]
            if cursor is None:
                return items

    def tree(self, parent):
        """Everything inside the parent, owners first."""
        found = []
        for item in self.children(parent):
            found.append(item)
            if item["child_count"]:
                found += self.tree(item["id"])
        return found

    def exists(self, element):
        return self.ask("GET", "/elements/" + quote(element, safe="")).status == 200

    def delete(self, element, body):
        return self.call("POST", "/elements/" + quote(element, safe="") + "/delete", {**body, "project_id": self.project_id})

    def deletes(self):
        root = self.confirm_project()["root_model_id"]
        package = self.delete_package(root)
        before = self.tree(package["id"])
        log = []
        self.results["deletes"] = {"tried": 0, "wrong": []}
        # Previews change nothing, so all of them are recorded first.
        previews = {i["id"]: self.delete(i["id"], {}) for i in before}
        self.save("previews.json", json.dumps({"elements": before, "previews": previews}, indent=2))
        if self.tree(package["id"]) != before:
            raise Stop("a preview changed the model")
        print(f"{len(before)} elements previewed; the model is unchanged.\n" + self.DELETE_HELP)
        try:
            for item in before:
                label = f"{item['type']} {item['name'] or '(no name)'}"
                answer = self.choose(label, previews[item["id"]]["count"] - 1)
                if answer == "q":
                    break
                if answer != "s":
                    log.append(self.one_delete(package["id"], item, label, before, previews[item["id"]]))
        finally:
            self.results["deletes"] = {"tried": len(log), "wrong": [e for e in log if e["wrong"]]}
            self.save("deletes.json", json.dumps(log, indent=2))

    # What a person does at the screen; live_remote.py does the same through the probe shim.

    def delete_package(self, root):
        package = next((i for i in self.children(root) if i["name"] == PACKAGE), None)
        if package is None:
            raise Stop(f'no package "{PACKAGE}" directly in the model')
        return package

    def choose(self, label, others):
        return input(f"\nDelete {label}, with {others} more? ").strip().lower()

    def undo_once(self, gone):
        input(f"  Gone: {len(gone)}. Press Ctrl+Z once in Cameo, then Enter here. ")

    def look_again(self):
        return input("  The model is not as before. Enter: look again, n: record that one undo was not enough. ").strip().lower() != "n"

    def diagram_restored(self):
        return input("  Model restored. Does the diagram look as before? Enter: yes, n: no. ").strip().lower() != "n"

    def one_delete(self, package, item, label, before, preview):
        names = {i["id"]: f"{i['type']} {i['name'] or '(no name)'}" for i in before}
        announced = {i["id"] for i in preview["would_delete"]}
        reply = self.delete(item["id"], {"allow_write": True, "preview_token": preview["preview_token"]})
        gone = set(names) - {i["id"] for i in self.tree(package)}
        gone |= {i for i in announced - set(names) if not self.exists(i)}
        wrong = [f"went without being announced: {names.get(i, i)}" for i in sorted(gone - announced)]
        stayed = [f"announced but stayed: {names.get(i, i)}" for i in sorted(announced - gone)]
        if reply["deleted_count"] != len(announced & gone):
            wrong.append(f"deleted_count {reply['deleted_count']}, but {len(announced & gone)} of the announced went")
        for line in wrong + stayed:
            print("  " + line)
        self.undo_once(gone)
        while self.tree(package) != before:
            if not self.look_again():
                wrong.append("one undo did not restore the model")
                break
        else:
            if not self.diagram_restored():
                wrong.append("the diagram was not restored")
        entry = {"deleted": label, "id": item["id"], "count": preview["count"], "deleted_count": reply["deleted_count"],
                 "wrong": wrong, "stayed": stayed}
        if "one undo did not restore the model" in wrong:
            self.save("last-delete.json", json.dumps(entry, indent=2))
            raise Stop(f"after deleting {label} the model was not restored, so later deletes would prove nothing")
        return entry


def use_token(ask=False):
    """The plugin's token (G-029): from CAMEO_BRIDGE_TOKEN, as for the Python server, or typed in. It is never recorded."""
    token = os.environ.get("CAMEO_BRIDGE_TOKEN") or (getpass.getpass("The token that the plugin shows in Cameo's window: ").strip() if ask else "")
    if not token:
        sys.exit("set CAMEO_BRIDGE_TOKEN to the token that the plugin shows in Cameo's window")
    os.environ["CAMEO_CONFORMANCE_TOKEN"] = token


def main():
    parser = argparse.ArgumentParser(description="Guided live test of the Cameo MCP bridge plugin")
    parser.add_argument("--url", default="http://127.0.0.1:18740")
    parser.add_argument("--stage", action="append", choices=list(PREPARE), help="only this stage; may be repeated")
    parser.add_argument("--suite-id", default="", help="ID of a validation suite made by hand in the SysML project")
    parser.add_argument("--out", default=os.path.join(HERE, "live-results"))
    args = parser.parse_args()
    use_token(ask=True)
    out = os.path.join(args.out, time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(out)
    session = Session(args.url, out, args.suite_id)
    try:
        for stage in args.stage or PREPARE:
            print(f"\n=== {stage} ===\n{PREPARE[stage]}")
            if input("Enter when ready, s to skip: ").strip().lower() == "s":
                session.results[stage] = "skipped"
                continue
            try:
                session.deletes() if stage == "deletes" else session.suite(stage)
            except Stop as exc:
                print(f"STOPPED: {exc}")
                session.results[stage] = {**(session.results.get(stage) or {}), "stopped": str(exc)}
    except (EOFError, KeyboardInterrupt):
        print("\nInterrupted; what was recorded is kept.")
    finally:
        session.save("summary.json", json.dumps(session.results, indent=2))
        print("\n" + json.dumps(session.results, indent=2) + f"\nResults: {out}")
    clean = len(session.results) == len(args.stage or PREPARE) and all(
        isinstance(r, dict) and not (r.get("failed") or r.get("wrong") or r.get("stopped")) for r in session.results.values())
    sys.exit(0 if clean else 1)


if __name__ == "__main__":
    main()
