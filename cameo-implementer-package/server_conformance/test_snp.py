"""CL-SNP-001 and -002: snapshots of a part of the model, held by the server (contract 5.13, version 11 servers)."""
import os
import re
import tempfile
from datetime import datetime, timezone

from contract_constants import (CHECK_ELEMENTS_MAX, CHECK_TIMEOUT_ENV, SNAPSHOT_CHANGE_FIELDS, SNAPSHOT_DIFF_FIELDS, SNAPSHOT_ELEMENT_FIELDS,
                                SNAPSHOT_FIELDS, SNAPSHOT_LABEL_MAX, SNAPSHOT_LISTED_MAX, SNAPSHOT_VALUE_MAX, SNAPSHOTS_MAX)

from .base import needs_api
from .stub_plugin import error
from .test_ver import CheckCase

CREATE, LIST, DIFF, DELETE = "cameo_create_snapshot", "cameo_list_snapshots", "cameo_diff_snapshots", "cameo_delete_snapshot"
SPEC, PROJECT, TREE = "/api/v1/elements/{id}/specification", "/api/v1/project", "/api/v1/elements/tree"
READS = {("GET", "/api/v1/capabilities"), ("GET", PROJECT), ("POST", TREE), ("POST", "/api/v1/elements/query"), ("GET", SPEC),
         ("GET", "/api/v1/elements/{id}")}
MODEL = [("p", "Package", None, "P"), ("a", "Block", "p", "A"), ("b", "Block", "p", "B"), ("c", "Property", "a", "C")]


def ok(data):
    return 200, {"ok": True, "data": data}, "application/json"


def stereotype(name, profile="SysML", **values):
    return {"name": name, "profile": profile, "values": values}


class SnapshotCase(CheckCase):
    def start(self, elements=MODEL, specs=None, **env):
        self.project = "one"
        self.big_model(elements, **env)
        self.become(elements, specs)

    def become(self, elements=MODEL, specs=None):
        """The model as it is from now on. specs: ID -> fields of the specification that are not empty."""
        from .stub_plugin import serve_model
        serve_model(self.plugin, elements)
        rows = {e[0]: e for e in elements}

        def specification(seen):
            row = rows[seen.raw_path.split("/")[4]]
            return ok({"id": row[0], "type": row[1], "name": row[3], "documentation": None, "properties": {}, "stereotypes": [], **(specs or {}).get(row[0], {})})
        self.plugin.overrides[SPEC] = specification
        self.plugin.overrides[PROJECT] = lambda seen: ok({"name": "Stub", "file_path": None, "root_model_id": "root", "project_id": self.project})

    def call(self, tool, **args):
        return self.assert_tool_ok(self.client.call_tool(tool, args))

    def refused(self, code, details, tool, **args):
        self.assert_tool_error(self.client.call_tool(tool, args), code, details)

    def invalid(self, field, reason, tool, **args):
        self.refused("INVALID_REQUEST", {"field": field, "reason": reason}, tool, **args)

    def take(self, root_id="p", **args):
        made = self.call(CREATE, root_id=root_id, **args)
        self.assertEqual(set(made), set(SNAPSHOT_FIELDS))
        return made["snapshot_id"]

    def diff(self, before, after=None):
        result = self.call(DIFF, before_id=before, **({"after_id": after} if after else {}))
        self.assertEqual(set(result), set(SNAPSHOT_DIFF_FIELDS))
        self.assertEqual(result["before"]["snapshot_id"], before)
        self.assertEqual(result["after"]["snapshot_id"], after)
        for kind in ("added", "removed", "changed"):
            self.assertEqual(len(result[kind]), min(result[kind + "_count"], SNAPSHOT_LISTED_MAX))
            for item in result[kind]:
                self.assertEqual(set(item), {*SNAPSHOT_ELEMENT_FIELDS, *(["changes"] if kind == "changed" else [])})
                for change in item.get("changes", ()):
                    self.assertEqual(set(change), set(SNAPSHOT_CHANGE_FIELDS))
        return result

    def changes(self, result):
        """element ID -> its changes as tuples in the order of the fields."""
        return {i["id"]: [tuple(c[f] for f in SNAPSHOT_CHANGE_FIELDS) for c in i["changes"]] for i in result["changed"]}


class KeepTests(SnapshotCase):
    @needs_api(11)
    def test_t_snp_001_01_make_list_and_delete(self):
        self.start()
        before = datetime.now(timezone.utc).replace(microsecond=0)
        made = self.call(CREATE, root_id="a", label="first one")
        self.assertEqual({k: made[k] for k in ("label", "project_id", "root_id", "root_name", "element_count")},
                         {"label": "first one", "project_id": "one", "root_id": "a", "root_name": "A", "element_count": 2})
        self.assertTrue(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", made["made_at"]), made)
        at = datetime.strptime(made["made_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        self.assertTrue(before <= at <= datetime.now(timezone.utc), made)
        self.assertIsNone(self.call(CREATE, root_id="p")["label"])
        ids = [made["snapshot_id"]] + [s["snapshot_id"] for s in self.call(LIST)["snapshots"][1:]] + [self.take() for _ in range(SNAPSHOTS_MAX - 2)]
        self.assertEqual(len(set(ids)), SNAPSHOTS_MAX)
        listed = self.call(LIST)
        self.assertEqual((set(listed), listed["limit"], listed["snapshots"][0]), ({"limit", "snapshots"}, SNAPSHOTS_MAX, made))
        sent = len(self.plugin.seen)
        self.refused("SNAPSHOT_LIMIT", {"limit": SNAPSHOTS_MAX}, CREATE, root_id="p")
        self.assertEqual(len(self.plugin.seen), sent, "B3: refused before the model is read")
        self.assertEqual([s["snapshot_id"] for s in self.call(LIST)["snapshots"]], ids, "none was dropped for it")
        self.assertEqual(self.call(DELETE, snapshot_id=ids[-1]), {"snapshot_id": ids[-1], "deleted": True})
        self.refused("SNAPSHOT_NOT_FOUND", {"id": ids[-1]}, DELETE, snapshot_id=ids[-1])
        self.assertNotIn(self.take(), ids, "an ID never comes back")
        self.assertLessEqual({(s.method, t) for s in self.plugin.seen for t in READS_OF(s)}, READS)

    @needs_api(11)
    def test_t_snp_001_02_all_of_it_or_none(self):
        self.start([("p", "Package", None, "P")] + [(f"e{i}", "Block", "p", "E") for i in range(CHECK_ELEMENTS_MAX)])
        self.invalid("root_id", "too_large", CREATE, root_id="p")
        self.assertEqual(self.call(LIST)["snapshots"], [])
        self.refused("ELEMENT_NOT_FOUND", {"id": "gone"}, CREATE, root_id="gone")

    @needs_api(11)
    def test_t_snp_001_03_time_runs_out(self):
        self.start([("p", "Package", None, "P")] + [(f"e{i}", "Block", "p", "E") for i in range(30)], **{CHECK_TIMEOUT_ENV: "1"})
        self.plugin.delays[SPEC] = 0.1
        self.refused("TIMEOUT", {"timeout_s": 1.0}, CREATE, root_id="p")
        self.assertEqual(self.call(LIST)["snapshots"], [])

    @needs_api(11)
    def test_t_snp_001_04_another_project_while_it_reads(self):
        self.start()
        plain = self.plugin.overrides[SPEC]

        def switch(seen):
            self.project = "two"
            return plain(seen)
        self.plugin.overrides[SPEC] = switch
        self.refused("PROJECT_CHANGED", {}, CREATE, root_id="p")
        self.assertEqual(self.call(LIST)["snapshots"], [])
        self.plugin.overrides[SPEC] = error("INTERNAL_ERROR", 500)
        self.refused("INTERNAL_ERROR", {}, CREATE, root_id="p")
        self.plugin.overrides[SPEC] = lambda seen: ok({"properties": {}, "stereotypes": [], "name": 1, "documentation": None})
        self.refused("PLUGIN_PROTOCOL_ERROR", {"http_status": 200}, CREATE, root_id="p")

    @needs_api(11)
    def test_t_snp_001_05_nothing_on_disk(self):
        with tempfile.TemporaryDirectory() as folder:
            self.start(**dict.fromkeys(("TMPDIR", "TEMP", "TMP", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "XDG_CACHE_HOME", "XDG_DATA_HOME"), folder))
            self.diff(self.take())
            self.assertEqual(os.listdir(folder), [])
            self.client.close()
            self.assertEqual(os.listdir(folder), [])

    @needs_api(11)
    def test_t_snp_001_06_arguments(self):
        self.start()
        sent = len(self.plugin.seen)
        for field, reason, args in (("extra", "unknown", {"root_id": "p", "extra": 1}), ("root_id", "missing", {}), ("root_id", "wrong_type", {"root_id": 1}),
                                    ("root_id", "blank", {"root_id": " "}), ("label", "wrong_type", {"root_id": "p", "label": 1}),
                                    ("label", "blank", {"root_id": "p", "label": " "}), ("label", "out_of_range", {"root_id": "p", "label": "x" * (SNAPSHOT_LABEL_MAX + 1)})):
            self.invalid(field, reason, CREATE, **args)
        self.invalid("root_id", "unknown", LIST, root_id="p")
        self.invalid("snapshot_id", "missing", DELETE)
        for field, reason, args in (("before_id", "missing", {}), ("before_id", "blank", {"before_id": ""}), ("after_id", "wrong_type", {"before_id": "x", "after_id": 1}),
                                    ("after_id", "not_allowed", {"before_id": "x", "after_id": "x"})):
            self.invalid(field, reason, DIFF, **args)
        self.assertEqual(len(self.plugin.seen), sent)
        self.take(label="x" * SNAPSHOT_LABEL_MAX)


def READS_OF(seen):
    from .stub_plugin import template_of
    return [template_of(seen.raw_path)]


class DiffTests(SnapshotCase):
    @needs_api(11)
    def test_t_snp_002_01_what_was_added_removed_and_changed(self):
        self.start(specs={"a": {"documentation": "Old.", "properties": {"is_abstract": False, "visibility": "public"}, "stereotypes": [stereotype("Block")]},
                          "b": {"stereotypes": [stereotype("Block"), stereotype("Mark", "Own", Level="1", Kept="k"), stereotype("Mark", "Other", Level="1")]}})
        first = self.take()
        same = self.diff(first)
        self.assertEqual((same["added_count"], same["removed_count"], same["changed_count"]), (0, 0, 0))
        self.become([("p", "Package", None, "P"), ("a", "Class", "p", "A2"), ("c", "Property", "b", "C"), ("b", "Block", "p", "B"), ("d", "Block", "p", "A"), ("e", "Port", "d", "E")],
                    {"a": {"properties": {"is_abstract": True, "visibility": "public", "is_active": False}},
                     "b": {"stereotypes": [stereotype("Mark", "Own", Level="2", Kept="k"), stereotype("Mark", "Other", Level="1"), stereotype("New", None, Tag=["x"])]}})
        result = self.diff(first)
        self.assertEqual(self.changes(result), {
            "a": [("name", None, None, "A", "A2", False), ("type", None, None, "Block", "Class", False), ("documentation", None, None, "Old.", None, False),
                  ("property", None, "is_abstract", False, True, False), ("property", None, "is_active", None, False, False),
                  ("stereotype", "SysML::Block", None, True, False, False)],
            "c": [("parent_id", None, None, "a", "b", False)],
            "b": [("stereotype", "New", None, False, True, False), ("stereotype", "SysML::Block", None, True, False, False),
                  ("tag", "New", "Tag", None, ["x"], False), ("tag", "Own::Mark", "Level", "1", "2", False)]})
        self.assertEqual(result["added"], [{"id": "d", "type": "Block", "name": "A", "parent_id": "p"}, {"id": "e", "type": "Port", "name": "E", "parent_id": "d"}])
        self.assertEqual((result["removed"], result["after"]["element_count"], result["after"]["label"]), ([], 6, None))
        self.assertEqual(len(self.call(LIST)["snapshots"]), 1, "B2: the present is not kept")
        second = self.take()
        self.assertEqual(self.diff(first, second)["changed"], result["changed"])
        sent = len(self.plugin.seen)
        back = self.diff(second, first)
        self.assertEqual(len(self.plugin.seen), sent, "B2: two kept ones need no reading")
        self.assertEqual((back["added"], back["removed"]), ([], result["added"]))
        self.assertEqual(self.changes(back)["c"], [("parent_id", None, None, "b", "a", False)])

    @needs_api(11)
    def test_t_snp_002_02_long_values_are_cut(self):
        long, listed = "x" * SNAPSHOT_VALUE_MAX, ["y" * SNAPSHOT_VALUE_MAX]
        self.start(specs={"a": {"documentation": long}, "b": {"documentation": long + "1"}, "c": {"properties": {"many": []}}})
        first = self.take()
        self.become(specs={"a": {}, "b": {"documentation": long + "2"}, "c": {"properties": {"many": listed}}})
        self.assertEqual(self.changes(self.diff(first)), {
            "a": [("documentation", None, None, long, None, False)], "b": [("documentation", None, None, long, long, True)],
            "c": [("property", None, "many", [], '["' + "y" * (SNAPSHOT_VALUE_MAX - 2), True)]})

    @needs_api(11)
    def test_t_snp_002_03_all_are_counted_and_500_listed(self):
        many = [(f"e{i:04}", "Block", "p", "E") for i in range(SNAPSHOT_LISTED_MAX + 3)]
        self.start([("p", "Package", None, "P")])
        empty = self.take()
        self.become([("p", "Package", None, "P")] + many)
        full = self.take()
        result = self.diff(empty, full)
        self.assertEqual((result["added_count"], [e["id"] for e in result["added"]]), (len(many), [e[0] for e in many[:SNAPSHOT_LISTED_MAX]]))
        self.assertEqual(self.diff(full, empty)["removed_count"], len(many))
        self.become([("p", "Package", None, "P")] + [(*e[:3], "F") for e in many])
        self.assertEqual(self.diff(full)["changed_count"], len(many))

    @needs_api(11)
    def test_t_snp_002_04_what_cannot_be_compared(self):
        self.start()
        whole, part = self.take(), self.take("a")
        self.invalid("after_id", "other_root", DIFF, before_id=whole, after_id=part)
        self.refused("SNAPSHOT_NOT_FOUND", {"id": "x"}, DIFF, before_id="x", after_id="y")
        self.refused("SNAPSHOT_NOT_FOUND", {"id": "y"}, DIFF, before_id=whole, after_id="y")
        self.project = "two"
        self.refused("PROJECT_CHANGED", {}, DIFF, before_id=whole)
        self.invalid("after_id", "other_project", DIFF, before_id=whole, after_id=self.take())
        self.project = "one"
        self.become(MODEL[:1])
        self.refused("ELEMENT_NOT_FOUND", {"id": "a"}, DIFF, before_id=part)
