"""The version 5 checks of the reference server (contract 5.7.4 to 5.7.6, CL-VER-001 to -006).

They read through the plugin and never write. `read(method, template, path_id, body)` performs one request and
raises ToolError, BadReply or OutOfTime; everything here is plain logic over the replies.
"""
from __future__ import annotations

import json
import re
from collections import deque
from typing import Any, Callable, Dict, FrozenSet, Iterable, List, Optional, Set, Tuple

TREE, QUERY = "/api/v1/elements/tree", "/api/v1/elements/query"
ELEMENT, SPEC = "/api/v1/elements/{id}", "/api/v1/elements/{id}/specification"
RELATED, DIAGRAM = "/api/v1/relationships/query", "/api/v1/diagrams/{id}"
ELEMENTS_MAX, FINDINGS_MAX, PAGE = 5000, 500, 500

ERROR, WARNING = "error", "warning"
WARNINGS = {"no_directive", "no_number", "vague_term", "not_verified", "cannot_finish", "no_flow_properties", "type_missing",
            "shapes_overlap", "relationship_not_drawn"}
DIRECTIVES = ("shall", "must", "will")
VAGUE_TERMS = ("adequate", "and or", "appropriate", "as possible", "easy", "easily", "efficient", "etc", "fast", "flexible",
               "quickly", "robust", "sufficient", "tbc", "tbd", "user friendly")
ACTIONS = {"CallBehaviorAction", "OpaqueAction"}
PINS = {"InputPin", "OutputPin"}
FINALS = {"ActivityFinalNode", "FlowFinalNode"}
NODES = ACTIONS | FINALS | {"DecisionNode", "MergeNode", "ForkNode", "JoinNode", "InitialNode"}

FAULTS = (
    "ignore_duplicate_ids", "words_as_substrings", "warnings_fail", "containers_need_satisfy", "flows_both_ways",
    "pins_are_nodes", "touching_is_overlap", "inside_is_overlap", "flow_on_a_connector_is_exempt", "graph_ignores_depth", "scan_stops_at_first_page", "unfinished_passes",
    # after blind build 2
    "ids_untrimmed", "judge_unread_groups", "empty_when_unfinished", "asks_for_every_leaf", "nulls_last", "ignore_other_nodes",
    "limit_reached_is_truncated", "no_check_limit", "unverified_replies",
)
Read = Callable[[str, str, Optional[str], Any], Dict[str, Any]]


class BadArgument(Exception):
    def __init__(self, field: str, reason: str) -> None:
        super().__init__(field, reason)
        self.field, self.reason = field, reason


class NotApplicable(Exception):
    def __init__(self, type_: str, name: str) -> None:
        super().__init__(type_, name)
        self.type, self.name = type_, name


# ---------------------------------------------------------------- arguments (5.7.6)

def _string(args: Dict[str, Any], field: str) -> None:
    if field not in args:
        raise BadArgument(field, "missing")
    if not isinstance(args[field], str):
        raise BadArgument(field, "wrong_type")
    if not args[field].strip():
        raise BadArgument(field, "blank")


def _strings(args: Dict[str, Any], field: str) -> None:
    if field in args:
        if not isinstance(args[field], list):
            raise BadArgument(field, "wrong_type")
        for i, value in enumerate(args[field]):
            if not isinstance(value, str):
                raise BadArgument(f"{field}[{i}]", "wrong_type")
            if not value.strip():
                raise BadArgument(f"{field}[{i}]", "blank")


def _integer(args: Dict[str, Any], field: str, high: int) -> None:
    if field in args:
        if isinstance(args[field], bool) or not isinstance(args[field], int):
            raise BadArgument(field, "wrong_type")
        if not 1 <= args[field] <= high:
            raise BadArgument(field, "out_of_range")


def validate(name: str, args: Dict[str, Any], properties: Iterable[str]) -> None:
    unknown = sorted(set(args) - set(properties))
    if unknown:
        raise BadArgument(unknown[0], "unknown")
    _string(args, next(iter(properties)))
    if name == "cameo_check_diagram":
        _strings(args, "expected_element_ids")
    if name == "cameo_get_trace_graph":
        if "direction" in args:
            if not isinstance(args["direction"], str):
                raise BadArgument("direction", "wrong_type")
            if args["direction"] not in ("out", "in", "both"):
                raise BadArgument("direction", "not_allowed")
        _strings(args, "types")
        _integer(args, "depth", 5)
        _integer(args, "limit", 500)


# ---------------------------------------------------------------- reading

class BadReply(Exception):
    """A success envelope whose data breaks its clause (5.7.6 B11)."""


class OutOfTime(Exception):
    """The check's own time limit has passed (5.7.6 B12)."""


class _Full(Exception):
    pass


NULLABLE = (str, type(None))
_ITEM = {"id": str, "type": str, "name": NULLABLE, "parent_id": NULLABLE}
_COUNTED = {**_ITEM, "child_count": int}
_RELATION = {"id": str, "type": str, "source_id": str, "target_id": str}
_SHAPE = {"id": str, "element_id": NULLABLE, **{f: (int, float) for f in ("x", "y", "width", "height")}}
# template -> (what data holds, list field -> what its items hold)
SHAPES: Dict[str, Any] = {
    TREE: ({"truncated": bool}, {"items": {**_COUNTED, "depth": int}}),
    QUERY: ({"next_cursor": NULLABLE}, {"items": _COUNTED}),
    ELEMENT: (_ITEM, {}),
    SPEC: ({"properties": dict}, {"stereotypes": {"name": str, "values": dict}}),
    RELATED: ({"next_cursor": NULLABLE}, {"items": _RELATION}),
    DIAGRAM: ({"id": str}, {"shapes": _SHAPE, "paths": {"relationship_id": NULLABLE}}),
}


def _holds(value: Any, fields: Dict[str, Any]) -> bool:
    return isinstance(value, dict) and all(f in value and isinstance(value[f], kind) for f, kind in fields.items())


def verify(template: str, body: Any, data: Dict[str, Any]) -> None:
    """Raise BadReply unless a check can use this reply."""
    fields, lists = SHAPES[template]
    good = _holds(data, {**fields, **{name: list for name in lists}}) and all(
        _holds(item, wanted) for name, wanted in lists.items() for item in data[name])
    if not good or (template == TREE and [i["id"] for i in data["items"][:1]] != [body["root_id"]]):
        raise BadReply(template)


def _pages(read: Read, path: str, body: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    cursor, used = None, set()
    while True:
        page = read("POST", path, None, {**body, "limit": PAGE, **({"cursor": cursor} if cursor is not None else {})})
        yield from page["items"]
        cursor = page["next_cursor"]
        if cursor is None:
            return
        if cursor in used:
            raise BadReply(path)
        used.add(cursor)


class Scope:
    """The root and what is under it: the first ELEMENTS_MAX elements in depth-first order (5.7.4 B2)."""

    def __init__(self, read: Read, root_id: str, faults: FrozenSet[str]) -> None:
        self.read, self.faults = read, faults
        self.by_id: Dict[str, Dict[str, Any]] = {}
        self.children: Dict[Optional[str], List[Dict[str, Any]]] = {}
        self.complete = True
        try:
            self._visit(root_id)
        except _Full:
            self.complete = False
        except OutOfTime:
            if not self.by_id:
                raise
            self.complete = False
        self.root = self.by_id[root_id]

    def _add(self, item: Dict[str, Any]) -> None:
        if item["id"] not in self.by_id:
            if len(self.by_id) >= ELEMENTS_MAX:
                raise _Full
            self.by_id[item["id"]] = item
            self.children.setdefault(item["parent_id"], []).append(item)

    def unread(self, item: Dict[str, Any]) -> bool:
        """Whether children of this element were left out."""
        return not self.complete and len(self.children.get(item["id"], ())) < item["child_count"]

    def _visit(self, element_id: str) -> None:
        tree = self.read("POST", TREE, None, {"root_id": element_id, "depth": 20, "limit": 500})
        above: List[Dict[str, Any]] = []                              # the last item's owners, then the item itself
        for item in tree["items"]:
            self._add(item)
            above = above[:item["depth"]] + [item]
            if item["depth"] == 20 and item["child_count"]:
                self._visit(item["id"])
        if not tree["truncated"] or "scan_stops_at_first_page" in self.faults:
            return
        # The reply was cut: go on where it stopped, with the children still missing, from the innermost owner out.
        for owner in reversed(above):
            if len(self.children.get(owner["id"], ())) < owner["child_count"]:
                for child in _pages(self.read, QUERY, {"parent_id": owner["id"]}):
                    if child["id"] in self.by_id:
                        continue
                    if child["child_count"] or "asks_for_every_leaf" in self.faults:
                        self._visit(child["id"])
                    else:
                        self._add(child)

    def of_type(self, type_: str) -> List[Dict[str, Any]]:
        return [e for e in self.by_id.values() if e["type"] == type_]

    def each(self, items: Iterable[Dict[str, Any]], fetch: Callable[[Dict[str, Any]], Any]) -> Iterable[Tuple[Dict[str, Any], Any]]:
        """Each item with what `fetch` reads for it, until the time is up."""
        for item in items:
            try:
                fetched = fetch(item)
            except OutOfTime:
                self.complete = False
                return
            yield item, fetched


def _tag(spec: Dict[str, Any], stereotype: str, tag: str) -> Optional[str]:
    """The SysML stereotype's tag, or else that of the first stereotype which has one (a specialised requirement)."""
    own = [s for s in spec["stereotypes"] if s["name"] == stereotype and s.get("profile") == "SysML"]
    values = [s["values"][tag] for s in own or spec["stereotypes"] if s["values"].get(tag) is not None]
    return str(values[0]) if values else None


# ---------------------------------------------------------------- results

class Report:
    def __init__(self, check: str, faults: FrozenSet[str]) -> None:
        self.check, self.faults, self.findings = check, faults, []

    def add(self, rule: str, element: Dict[str, Any], message: str, **details: Any) -> None:
        self.findings.append({"rule": rule, "severity": WARNING if rule in WARNINGS else ERROR, "element_id": element["id"],
                              "element_name": element.get("name"), "message": message, "details": details})

    def result(self, checked: int, complete: bool, root: Dict[str, Any]) -> Dict[str, Any]:
        if not checked and (complete or "empty_when_unfinished" in self.faults):
            self.add("nothing_to_check", root, "there is nothing here for this check")
        first = "nulls_last" in self.faults
        self.findings.sort(key=lambda f: (f["severity"], f["rule"], (f["element_id"] is None) == first, f["element_id"] or "",
                                          json.dumps(f["details"], sort_keys=True, ensure_ascii=False)))
        bad = [f for f in self.findings if f["severity"] == ERROR or "warnings_fail" in self.faults]
        return {"check": self.check, "passed": not bad and (complete or "unfinished_passes" in self.faults), "complete": complete,
                "checked_count": checked, "finding_count": len(self.findings), "findings": self.findings[:FINDINGS_MAX]}


# ---------------------------------------------------------------- the checks

def _words(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _has(text: str, phrase: str, faults: FrozenSet[str]) -> bool:
    if "words_as_substrings" in faults:
        return phrase in text.lower()
    words, wanted = _words(text), phrase.split()
    return any(words[i:i + len(wanted)] == wanted for i in range(len(words)))


def requirements(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    scope = Scope(read, args["root_id"], faults)
    report, by_number, checked = Report("requirements", faults), {}, 0
    for e, spec in scope.each(scope.of_type("Requirement"), lambda e: read("GET", SPEC, e["id"], None)):
        checked += 1
        number, text = (_tag(spec, "Requirement", t) or "" for t in ("Id", "Text"))
        number, text = number if "ids_untrimmed" in faults else number.strip(), text.strip()
        if number:
            by_number.setdefault(number, []).append(e)
        else:
            report.add("id_missing", e, "the requirement has no ID")
        if not text:
            report.add("text_missing", e, "the requirement has no text")
            continue
        if not any(_has(text, d, faults) for d in DIRECTIVES):
            report.add("no_directive", e, "the text has no shall, must or will")
        if not re.search(r"[0-9]", text):
            report.add("no_number", e, "the text has no number to measure against")
        for term in VAGUE_TERMS:
            if _has(text, term, faults):
                report.add("vague_term", e, f"'{term}' cannot be verified", term=term)
    for number, sharing in by_number.items():
        if len(sharing) > 1 and "ignore_duplicate_ids" not in faults:
            for e in sharing:
                report.add("id_duplicate", e, f"ID {number} is used more than once", requirement_id=number,
                           other_ids=sorted(o["id"] for o in sharing if o is not e))
    return report.result(checked, scope.complete, scope.root)


def traceability(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    scope = Scope(read, args["root_id"], faults)
    report, checked = Report("traceability", faults), 0

    def judged(e: Dict[str, Any]) -> bool:
        group = any(c["type"] == "Requirement" for c in scope.children.get(e["id"], ()))
        unknown = scope.unread(e) and "judge_unread_groups" not in faults
        return not (group or unknown) or "containers_need_satisfy" in faults

    def kinds(e: Dict[str, Any]) -> Set[str]:
        return {r["type"] for r in _pages(read, RELATED, {"element_id": e["id"], "direction": "in"})}

    for e, found in scope.each([e for e in scope.of_type("Requirement") if judged(e)], kinds):
        checked += 1
        if "Satisfy" not in found:
            report.add("not_satisfied", e, "nothing satisfies this requirement")
        if "Verify" not in found:
            report.add("not_verified", e, "nothing verifies this requirement")
    return report.result(checked, scope.complete, scope.root)


def _reach(start: Iterable[str], arcs: Dict[str, Set[str]]) -> Set[str]:
    seen, todo = set(start), list(start)
    while todo:
        for following in arcs.get(todo.pop(), ()):
            if following not in seen:
                seen.add(following)
                todo.append(following)
    return seen


def activity(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    scope = Scope(read, args["activity_id"], faults)
    root, by_id = scope.root, scope.by_id
    if root["type"] != "Activity":
        raise NotApplicable(root["type"], "activity")
    report = Report("activity", faults)
    if not scope.complete:                                           # an Activity is judged whole or not at all
        return report.result(0, False, root)
    inner = {root["id"]}                                             # not the nodes of an activity nested in this one
    for e in by_id.values():
        if e["parent_id"] in inner and e["type"] != "Activity":
            inner.add(e["id"])
    nodes = {i: by_id[i] for i in by_id if i in inner and by_id[i]["type"] in NODES}

    def is_pin(element_id: str) -> bool:
        return by_id.get(element_id, {}).get("type") in PINS

    def node_of(element_id: str) -> str:
        owner = by_id[element_id]["parent_id"] if is_pin(element_id) else None
        return owner if owner in inner and owner != root["id"] and "pins_are_nodes" not in faults else element_id

    after: Dict[str, Set[str]] = {}
    before: Dict[str, Set[str]] = {}
    todo = deque(i for i in by_id if i in nodes or (i in inner and is_pin(i)))
    asked = set(todo)
    while todo:
        try:
            flows = [r for r in _pages(read, RELATED, {"element_id": todo.popleft(), "direction": "both"})
                     if r["type"] in ("ControlFlow", "ObjectFlow")]
        except OutOfTime:
            return report.result(0, False, root)
        for r in flows:
            a, b = node_of(r["source_id"]), node_of(r["target_id"])
            for source, target in ((a, b), (b, a)) if "flows_both_ways" in faults else ((a, b),):
                after.setdefault(source, set()).add(target)
                before.setdefault(target, set()).add(source)
            for end in {a, b} - asked:                               # not a node of ours: flows may lead on from it
                asked.add(end)
                todo.append(end)
    others = set() if "ignore_other_nodes" in faults else (set(after) | set(before)) - set(nodes)
    initial = [i for i, e in nodes.items() if e["type"] == "InitialNode"]
    final = [i for i, e in nodes.items() if e["type"] in FINALS]
    if nodes and not initial:
        report.add("no_initial_node", root, "the activity has no initial node")
    if nodes and not final:
        report.add("no_final_node", root, "the activity has no final node")
    reached = _reach(initial + [i for i in others if i not in before], after)
    finishing = _reach(final + [i for i in others if i not in after], before)
    for i, e in nodes.items():
        if i not in after and i not in before:
            report.add("unconnected", e, "no flow enters or leaves this node")
            continue
        if initial and i not in reached:
            report.add("unreachable", e, "no path leads here from an initial node")
        if final and i not in finishing:
            report.add("cannot_finish", e, "no path leads from here to a final node")
    return report.result(len(nodes), True, root)


def interfaces(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    scope = Scope(read, args["root_id"], faults)
    report, checked = Report("interfaces", faults), 0

    def flows_of(block: Dict[str, Any]) -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
        return [(f, read("GET", SPEC, f["id"], None)) for f in scope.children.get(block["id"], ()) if f["type"] == "FlowProperty"]

    for block, flows in scope.each(scope.of_type("InterfaceBlock"), flows_of):
        checked += 1
        if not flows and not scope.unread(block):
            report.add("no_flow_properties", block, "the interface block has no flow properties")
        names: Dict[str, List[Dict[str, Any]]] = {}
        for flow, spec in flows:
            if (flow["name"] or "").strip():
                names.setdefault(flow["name"], []).append(flow)
            else:
                report.add("name_missing", flow, "the flow property has no name")
            if _tag(spec, "FlowProperty", "direction") is None:
                report.add("direction_missing", flow, "the flow property has no direction")
            if spec["properties"].get("type_id") is None:
                report.add("type_missing", flow, "the flow property has no type")
        for same in names.values():
            for flow in same if len(same) > 1 else ():
                report.add("name_duplicate", flow, "another flow property of this interface block has the same name",
                           other_ids=sorted(o["id"] for o in same if o is not flow))
    return report.result(checked, scope.complete, scope.root)


def diagram(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    d = read("GET", DIAGRAM, args["diagram_id"], None)
    report, shapes = Report("diagram", faults), sorted(d["shapes"], key=lambda s: s["id"])
    shown = {s["element_id"] for s in shapes} - {None}
    drawn = {p["relationship_id"] for p in d["paths"]} - {None}
    for wanted in sorted(set(args.get("expected_element_ids", ())) - shown - drawn):
        report.add("element_missing", {"id": wanted}, "the diagram does not show this element")
    slack = 1 if "touching_is_overlap" in faults else 0
    outer = {s["id"]: s.get("parent_shape_id") for s in shapes}                 # absent before version 7

    def around(shape_id: str) -> Set[str]:
        """Every shape this one lies in."""
        found: Set[str] = set()
        while outer.get(shape_id) is not None and outer[shape_id] not in found and "inside_is_overlap" not in faults:
            shape_id = outer[shape_id]
            found.add(shape_id)
        return found
    for i, a in enumerate(shapes):
        for b in shapes[i + 1:]:
            if a["id"] in around(b["id"]) or b["id"] in around(a["id"]):
                continue
            if all(a[at] < b[at] + b[size] + slack and b[at] < a[at] + a[size] + slack for at, size in (("x", "width"), ("y", "height"))):
                report.add("shapes_overlap", {"id": a["element_id"]}, "two shapes overlap", shape_ids=[a["id"], b["id"]])
    complete = True
    for element_id in sorted(shown):
        try:
            leaving = list(_pages(read, RELATED, {"element_id": element_id, "direction": "out"}))
        except OutOfTime:
            complete = False
            break
        for r in leaving:
            if r["target_id"] in shown and r["id"] not in drawn and not (r.get("connector_id") and "flow_on_a_connector_is_exempt" in faults):
                report.add("relationship_not_drawn", {"id": element_id}, "both ends are shown but not their relationship",
                           relationship_id=r["id"], type=r["type"], target_id=r["target_id"])
    return report.result(len(shapes) + len(d["paths"]), complete, {"id": d["id"]})


def graph(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    root = read("GET", ELEMENT, args["element_id"], None)
    direction, types = args.get("direction", "both"), args.get("types")
    depth, limit = args.get("depth", 2), args.get("limit", 100)
    nodes, edges, truncated = {root["id"]: (0, root)}, {}, False
    ring = [root["id"]]
    try:
        for distance in range(1, (50 if "graph_ignores_depth" in faults else depth) + 1):
            following = set()
            for i in ring:
                for r in _pages(read, RELATED, {"element_id": i, "direction": direction}):
                    if types is None or r["type"] in types:
                        edges[r["id"]] = r
                        following |= {r["source_id"], r["target_id"]} - set(nodes)
            ring = sorted(following)
            room = limit - len(nodes)
            if len(ring) > room or (ring and len(ring) == room and "limit_reached_is_truncated" in faults):
                ring, truncated = ring[:room], True
            for i in ring:
                nodes[i] = (distance, read("GET", ELEMENT, i, None))
            if truncated or not ring:
                break
    except OutOfTime:
        truncated = True
    rows = [{"id": i, "type": e["type"], "name": e["name"], "distance": n} for i, (n, e) in nodes.items()]
    return {"root_id": root["id"], "nodes": sorted(rows, key=lambda n: (n["distance"], n["id"])),
            "edges": [edges[i] for i in sorted(edges) if edges[i]["source_id"] in nodes and edges[i]["target_id"] in nodes],
            "truncated": truncated}


CHECKS = {
    "cameo_check_requirements": requirements, "cameo_check_traceability": traceability, "cameo_check_activity": activity,
    "cameo_check_interfaces": interfaces, "cameo_check_diagram": diagram, "cameo_get_trace_graph": graph,
}
