"""Snapshots of a part of the model, and what changed between two (contract 5.13, CL-SNP-001 and -002).

They live in this process and nowhere else: nothing here opens a file. Everything here reads.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from typing import Any, Dict, FrozenSet, List, NamedTuple, Optional, Tuple

from .checks import ELEMENTS_MAX, NULLABLE, PROJECT, SPEC, BadArgument, BadReply, OutOfTime, Read, Scope, _holds, _string

SNAPSHOTS_MAX, LABEL_MAX, LISTED_MAX, VALUE_MAX = 10, 200, 500, 500
FAULTS = (
    "snapshots_drop_the_oldest", "snapshot_ids_come_back", "snapshots_of_a_part", "snapshots_of_what_was_reached", "snapshots_trust_the_project",
    "snapshots_on_disk", "snapshot_labels_of_any_length", "diffs_match_names", "diffs_miss_moves", "diffs_miss_tags", "diffs_mix_profiles",
    "diffs_keep_the_present", "diffs_show_long_values", "diffs_cut_silently", "diffs_count_what_they_list", "diffs_of_other_roots", "diffs_of_other_projects",
)
Key = Tuple[str, Optional[str], Optional[str]]                              # field, stereotype, name
ORDER = ("name", "type", "parent_id", "documentation", "property", "stereotype", "tag")


class Refused(Exception):
    """An error of the server's own, with its code."""

    def __init__(self, code: str, **details: Any) -> None:
        super().__init__(code)
        self.code, self.details = code, details


class Snapshot(NamedTuple):
    info: Dict[str, Any]
    elements: Dict[str, Dict[Key, Any]]                                     # in depth-first order


def _optional(args: Dict[str, Any], field: str) -> None:
    if field in args:
        _string(args, field)


def validate(name: str, args: Dict[str, Any], properties: Any, faults: FrozenSet[str]) -> None:
    unknown = sorted(set(args) - set(properties))
    if unknown:
        raise BadArgument(unknown[0], "unknown")
    if name == "cameo_create_snapshot":
        _string(args, "root_id")
        _optional(args, "label")
        if len(args.get("label", "")) > LABEL_MAX and "snapshot_labels_of_any_length" not in faults:
            raise BadArgument("label", "out_of_range")
    if name == "cameo_diff_snapshots":
        _string(args, "before_id")
        _optional(args, "after_id")
        if args.get("after_id") == args["before_id"]:
            raise BadArgument("after_id", "not_allowed")
    if name == "cameo_delete_snapshot":
        _string(args, "snapshot_id")


def _facts(item: Dict[str, Any], spec: Dict[str, Any], faults: FrozenSet[str]) -> Dict[Key, Any]:
    if not _holds(spec, {"name": NULLABLE, "documentation": NULLABLE}) or not all(isinstance(s.get("profile"), NULLABLE) for s in spec["stereotypes"]):
        raise BadReply(SPEC)
    facts: Dict[Key, Any] = {("name", None, None): spec["name"], ("type", None, None): item["type"], ("parent_id", None, None): item["parent_id"],
                             ("documentation", None, None): spec["documentation"]}
    facts.update({("property", None, name): value for name, value in spec["properties"].items()})
    for one in spec["stereotypes"]:
        known = one["name"] if one.get("profile") is None or "diffs_mix_profiles" in faults else f"{one['profile']}::{one['name']}"
        facts["stereotype", known, None] = True
        facts.update({("tag", known, tag): value for tag, value in one["values"].items()})
    return facts


def take(read: Read, root_id: str, faults: FrozenSet[str], label: Optional[str] = None) -> Snapshot:
    """B1, B2: all of the scope or nothing, from one project."""
    project = read("GET", PROJECT, None, None)["project_id"]
    scope = Scope(read, root_id, faults)
    elements = {}
    if scope.complete or "snapshots_of_a_part" in faults:
        elements = {e["id"]: _facts(e, spec, faults) for e, spec in scope.each(scope.by_id.values(), lambda e: read("GET", SPEC, e["id"], None))}
        if len(elements) < len(scope.by_id) and "snapshots_of_what_was_reached" not in faults:
            raise OutOfTime
    elif len(scope.by_id) >= ELEMENTS_MAX:
        raise BadArgument("root_id", "too_large")
    else:
        raise OutOfTime
    if "snapshots_of_what_was_reached" not in faults and "snapshots_trust_the_project" not in faults:
        if read("GET", PROJECT, None, None)["project_id"] != project:
            raise Refused("PROJECT_CHANGED")
    made = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return Snapshot({"snapshot_id": None, "label": label, "project_id": project, "root_id": root_id, "root_name": scope.root["name"], "made_at": made,
                     "element_count": len(elements)}, elements)


def _same(a: Any, b: Any) -> bool:
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)       # so true is not 1


def _short(value: Any, faults: FrozenSet[str]) -> Tuple[Any, bool]:
    """B5"""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)
    if len(text) <= VALUE_MAX or "diffs_show_long_values" in faults:
        return value, False
    return text[:VALUE_MAX], "diffs_cut_silently" not in faults


def _changes(old: Dict[Key, Any], new: Dict[Key, Any], faults: FrozenSet[str]) -> List[Dict[str, Any]]:
    changes = []
    for key in sorted(old.keys() | new.keys(), key=lambda k: (ORDER.index(k[0]), k[1] or "", k[2] or "")):
        field, stereotype, name = key
        nothing = False if field == "stereotype" else None
        before, after = old.get(key, nothing), new.get(key, nothing)
        if _same(before, after) or field == "tag" and "diffs_miss_tags" in faults or field == "parent_id" and "diffs_miss_moves" in faults:
            continue
        (before, cut), (after, also) = _short(before, faults), _short(after, faults)
        changes.append({"field": field, "stereotype": stereotype, "name": name, "before": before, "after": after, "cut": cut or also})
    return changes


def compare(before: Snapshot, after: Snapshot, faults: FrozenSet[str]) -> Dict[str, Any]:
    def element(element_id: str, facts: Dict[Key, Any]) -> Dict[str, Any]:
        return {"id": element_id, **{f: facts[f, None, None] for f in ("type", "name", "parent_id")}}

    old, new = before.elements, after.elements
    if "diffs_match_names" in faults:
        named = {facts["name", None, None]: i for i, facts in new.items()}
        old = {i if i in new else named.get(facts["name", None, None], i): facts for i, facts in old.items()}
    added = [element(i, facts) for i, facts in new.items() if i not in old]
    removed = [element(i, facts) for i, facts in old.items() if i not in new]
    changed = [{**element(i, facts), "changes": changes} for i, facts in new.items() if i in old for changes in [_changes(old[i], facts, faults)] if changes]
    lists = {"added": added, "removed": removed, "changed": changed}
    count = (lambda l: min(len(l), LISTED_MAX)) if "diffs_count_what_they_list" in faults else len
    return {"before": before.info, "after": after.info, **{f"{k}_count": count(l) for k, l in lists.items()}, **{k: l[:LISTED_MAX] for k, l in lists.items()}}


class Store:
    """The snapshots of this process."""

    def __init__(self, faults: FrozenSet[str]) -> None:
        self.faults, self.kept, self.made = faults, {}, 0

    def _find(self, snapshot_id: str) -> Snapshot:
        if snapshot_id not in self.kept:
            raise Refused("SNAPSHOT_NOT_FOUND", id=snapshot_id)
        return self.kept[snapshot_id]

    def _keep(self, snapshot: Snapshot) -> Dict[str, Any]:
        self.made = len(self.kept) + 1 if "snapshot_ids_come_back" in self.faults else self.made + 1
        info = {**snapshot.info, "snapshot_id": f"snapshot-{self.made}"}
        self.kept[info["snapshot_id"]] = Snapshot(info, snapshot.elements)
        if "snapshots_on_disk" in self.faults:
            with open(os.path.join(tempfile.gettempdir(), info["snapshot_id"]), "w", encoding="utf-8") as file:
                file.write(str(snapshot.elements))
        return info

    def create(self, read: Read, args: Dict[str, Any]) -> Dict[str, Any]:
        if len(self.kept) >= SNAPSHOTS_MAX:
            if "snapshots_drop_the_oldest" not in self.faults:
                raise Refused("SNAPSHOT_LIMIT", limit=SNAPSHOTS_MAX)
            del self.kept[next(iter(self.kept))]
        return self._keep(take(read, args["root_id"], self.faults, args.get("label")))

    def list(self, read: Read, args: Dict[str, Any]) -> Dict[str, Any]:
        return {"limit": SNAPSHOTS_MAX, "snapshots": [s.info for s in self.kept.values()]}

    def delete(self, read: Read, args: Dict[str, Any]) -> Dict[str, Any]:
        self._find(args["snapshot_id"])
        del self.kept[args["snapshot_id"]]
        return {"snapshot_id": args["snapshot_id"], "deleted": True}

    def diff(self, read: Read, args: Dict[str, Any]) -> Dict[str, Any]:
        before = self._find(args["before_id"])
        if "after_id" in args:
            after = self._find(args["after_id"])
            if after.info["project_id"] != before.info["project_id"] and "diffs_of_other_projects" not in self.faults:
                raise BadArgument("after_id", "other_project")
            if after.info["root_id"] != before.info["root_id"] and "diffs_of_other_roots" not in self.faults:
                raise BadArgument("after_id", "other_root")
        else:
            if read("GET", PROJECT, None, None)["project_id"] != before.info["project_id"] and "diffs_of_other_projects" not in self.faults:
                raise Refused("PROJECT_CHANGED")                            # before a missing root is blamed on the model
            after = take(read, before.info["root_id"], self.faults)
            if after.info["project_id"] != before.info["project_id"] and "diffs_of_other_projects" not in self.faults:
                raise Refused("PROJECT_CHANGED")
            if "diffs_keep_the_present" in self.faults:
                self._keep(after)
        return compare(before, after, self.faults)

    def run(self, name: str, read: Read, args: Dict[str, Any]) -> Dict[str, Any]:
        return TOOLS[name](self, read, args)


TOOLS = {"cameo_create_snapshot": Store.create, "cameo_list_snapshots": Store.list, "cameo_diff_snapshots": Store.diff,
         "cameo_delete_snapshot": Store.delete}
