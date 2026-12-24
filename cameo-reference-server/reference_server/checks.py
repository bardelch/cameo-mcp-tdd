"""The version 5 checks of the reference server (contract 5.7.4 to 5.7.6, CL-VER-001 to -006).

They read through the plugin and never write. `read(method, template, path_id, body)` performs one request and
raises ToolError; everything here is plain logic over the replies.
"""
from __future__ import annotations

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
FINALS = {"ActivityFinalNode", "FlowFinalNode"}
NODES = ACTIONS | FINALS | {"DecisionNode", "MergeNode", "ForkNode", "JoinNode", "InitialNode"}

FAULTS = (
    "ignore_duplicate_ids", "words_as_substrings", "warnings_fail", "containers_need_satisfy", "flows_both_ways",
    "pins_are_nodes", "touching_is_overlap", "graph_ignores_depth", "scan_stops_at_first_page", "unfinished_passes",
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

def _pages(read: Read, path: str, body: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    cursor = None
    while True:
        page = read("POST", path, None, {**body, "limit": PAGE, **({"cursor": cursor} if cursor else {})})
        yield from page["items"]
        cursor = page["next_cursor"]
        if cursor is None:
            return


def _scan(read: Read, root_id: str, faults: FrozenSet[str]) -> Tuple[List[Dict[str, Any]], bool]:
    """The root and everything under it, up to ELEMENTS_MAX; and whether that is all (5.7.4 B2)."""
    found: Dict[str, Dict[str, Any]] = {}
    todo = deque([root_id])
    while todo:
        if len(found) >= ELEMENTS_MAX:
            return list(found.values()), False
        tree = read("POST", TREE, None, {"root_id": todo.popleft(), "depth": 20, "limit": 500})
        items = tree["items"]
        if tree["truncated"] and "scan_stops_at_first_page" not in faults:
            top = items[0]
            found[top["id"]] = top
            for child in _pages(read, QUERY, {"parent_id": top["id"]}):
                todo.append(child["id"])
                if len(found) + len(todo) > ELEMENTS_MAX:
                    return list(found.values()), False
            continue
        for item in items:
            found[item["id"]] = item
            if item["depth"] == 20 and item["child_count"]:
                todo += [c["id"] for c in _pages(read, QUERY, {"parent_id": item["id"]})]
    return list(found.values()), len(found) <= ELEMENTS_MAX


def _tag(spec: Dict[str, Any], stereotype: str, tag: str) -> Any:
    return next((s["values"].get(tag) for s in spec["stereotypes"] if s["name"] == stereotype), None)


# ---------------------------------------------------------------- results

class Report:
    def __init__(self, check: str, faults: FrozenSet[str]) -> None:
        self.check, self.faults, self.findings = check, faults, []

    def add(self, rule: str, element: Dict[str, Any], message: str, **details: Any) -> None:
        self.findings.append({"rule": rule, "severity": WARNING if rule in WARNINGS else ERROR, "element_id": element["id"],
                              "element_name": element.get("name"), "message": message, "details": details})

    def result(self, checked: int, complete: bool, root: Dict[str, Any]) -> Dict[str, Any]:
        if not checked:
            self.findings = []
            self.add("nothing_to_check", root, "there is nothing here for this check")
        self.findings.sort(key=lambda f: (f["severity"], f["rule"], f["element_id"], str(sorted(f["details"].items()))))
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
    elements, complete = _scan(read, args["root_id"], faults)
    report, by_id = Report("requirements", faults), {}
    found = [e for e in elements if e["type"] == "Requirement"]
    for e in found:
        spec = read("GET", SPEC, e["id"], None)
        number, text = ((_tag(spec, "Requirement", t) or "").strip() for t in ("Id", "Text"))
        if number:
            by_id.setdefault(number, []).append(e)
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
    for number, sharing in by_id.items():
        if len(sharing) > 1 and "ignore_duplicate_ids" not in faults:
            for e in sharing:
                report.add("id_duplicate", e, f"ID {number} is used more than once", requirement_id=number,
                           other_ids=sorted(o["id"] for o in sharing if o is not e))
    return report.result(len(found), complete, elements[0])


def traceability(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    elements, complete = _scan(read, args["root_id"], faults)
    report = Report("traceability", faults)
    containers = {e["parent_id"] for e in elements if e["type"] == "Requirement"}
    found = [e for e in elements if e["type"] == "Requirement" and (e["id"] not in containers or "containers_need_satisfy" in faults)]
    for e in found:
        kinds = {r["type"] for r in _pages(read, RELATED, {"element_id": e["id"], "direction": "in"})}
        if "Satisfy" not in kinds:
            report.add("not_satisfied", e, "nothing satisfies this requirement")
        if "Verify" not in kinds:
            report.add("not_verified", e, "nothing verifies this requirement")
    return report.result(len(found), complete, elements[0])


def _reach(start: Iterable[str], arcs: Dict[str, Set[str]]) -> Set[str]:
    seen, todo = set(start), list(start)
    while todo:
        for following in arcs.get(todo.pop(), ()):
            if following not in seen:
                seen.add(following)
                todo.append(following)
    return seen


def activity(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    elements, complete = _scan(read, args["activity_id"], faults)
    root, by_id = elements[0], {e["id"]: e for e in elements}
    if root["type"] != "Activity":
        raise NotApplicable(root["type"], "activity")
    inner = {root["id"]}                                             # not the nodes of an activity nested in this one
    for e in elements[1:]:
        if e["parent_id"] in inner and e["type"] != "Activity":
            inner.add(e["id"])
    report = Report("activity", faults)
    nodes = {i: by_id[i] for i in inner if by_id[i]["type"] in NODES}

    def node_of(element_id: str) -> str:
        parent = by_id.get(element_id, {}).get("parent_id")
        pin = by_id.get(element_id, {}).get("type") in ("InputPin", "OutputPin")
        return parent if pin and parent in nodes and "pins_are_nodes" not in faults else element_id

    after: Dict[str, Set[str]] = {}
    before: Dict[str, Set[str]] = {}
    ends = [i for i in inner if i in nodes or by_id[i]["type"] in ("InputPin", "OutputPin")]
    for end in ends:
        for r in _pages(read, RELATED, {"element_id": end, "direction": "out"}):
            if r["type"] in ("ControlFlow", "ObjectFlow"):
                a, b = node_of(r["source_id"]), node_of(r["target_id"])
                for source, target in ((a, b), (b, a)) if "flows_both_ways" in faults else ((a, b),):
                    after.setdefault(source, set()).add(target)
                    before.setdefault(target, set()).add(source)
    initial = [i for i, e in nodes.items() if e["type"] == "InitialNode"]
    final = [i for i, e in nodes.items() if e["type"] in FINALS]
    if not initial:
        report.add("no_initial_node", root, "the activity has no initial node")
    if not final:
        report.add("no_final_node", root, "the activity has no final node")
    reached, finishing = _reach(initial, after), _reach(final, before)
    for i, e in nodes.items():
        if i not in after and i not in before:
            report.add("unconnected", e, "no flow enters or leaves this node")
            continue
        if initial and i not in reached:
            report.add("unreachable", e, "no path leads here from an initial node")
        if final and i not in finishing:
            report.add("cannot_finish", e, "no path leads from here to a final node")
    return report.result(len(nodes), complete, root)


def interfaces(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    elements, complete = _scan(read, args["root_id"], faults)
    report = Report("interfaces", faults)
    blocks = [e for e in elements if e["type"] == "InterfaceBlock"]
    for block in blocks:
        flows = [e for e in elements if e["type"] == "FlowProperty" and e["parent_id"] == block["id"]]
        if not flows:
            report.add("no_flow_properties", block, "the interface block has no flow properties")
        names: Dict[str, List[Dict[str, Any]]] = {}
        for flow in flows:
            spec = read("GET", SPEC, flow["id"], None)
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
    return report.result(len(blocks), complete, elements[0])


def diagram(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    d = read("GET", DIAGRAM, args["diagram_id"], None)
    report, shapes = Report("diagram", faults), sorted(d["shapes"], key=lambda s: s["id"])
    shown = {s["element_id"] for s in shapes} - {None}
    drawn = {p["relationship_id"] for p in d["paths"]} - {None}
    for wanted in sorted(set(args.get("expected_element_ids", ())) - shown - drawn):
        report.add("element_missing", {"id": wanted}, "the diagram does not show this element")
    slack = 1 if "touching_is_overlap" in faults else 0
    for i, a in enumerate(shapes):
        for b in shapes[i + 1:]:
            if all(a[at] < b[at] + b[size] + slack and b[at] < a[at] + a[size] + slack for at, size in (("x", "width"), ("y", "height"))):
                report.add("shapes_overlap", {"id": a["element_id"]}, "two shapes overlap", shape_ids=[a["id"], b["id"]])
    for element_id in sorted(shown):
        for r in _pages(read, RELATED, {"element_id": element_id, "direction": "out"}):
            if r["target_id"] in shown and r["id"] not in drawn:
                report.add("relationship_not_drawn", {"id": element_id}, "both ends are shown but not their relationship",
                           relationship_id=r["id"], type=r["type"], target_id=r["target_id"])
    checked = len(shapes) + len(d["paths"])
    for f in report.findings:
        f["element_name"] = None
    missing = [f for f in report.findings if f["rule"] == "element_missing"]
    result = report.result(checked, True, d)
    if not checked and missing:                                      # an empty diagram also misses what was expected
        report.findings += missing
        result = report.result(1, True, d)
        result["checked_count"] = 0
    return result


def graph(read: Read, args: Dict[str, Any], faults: FrozenSet[str]) -> Dict[str, Any]:
    root = read("GET", ELEMENT, args["element_id"], None)
    direction, types = args.get("direction", "both"), args.get("types")
    depth, limit = args.get("depth", 2), args.get("limit", 100)
    nodes, edges, truncated = {root["id"]: (0, root)}, {}, False
    ring = [root["id"]]
    for distance in range(1, (50 if "graph_ignores_depth" in faults else depth) + 1):
        following = set()
        for i in ring:
            for r in _pages(read, RELATED, {"element_id": i, "direction": direction}):
                if types is None or r["type"] in types:
                    edges[r["id"]] = r
                    following |= {r["source_id"], r["target_id"]} - set(nodes)
        ring = sorted(following)
        room = limit - len(nodes)
        if len(ring) > room:
            ring, truncated = ring[:room], True
        for i in ring:
            nodes[i] = (distance, read("GET", ELEMENT, i, None))
        if truncated or not ring:
            break
    rows = [{"id": i, "type": e["type"], "name": e["name"], "distance": n} for i, (n, e) in nodes.items()]
    return {"root_id": root["id"], "nodes": sorted(rows, key=lambda n: (n["distance"], n["id"])),
            "edges": [edges[i] for i in sorted(edges) if edges[i]["source_id"] in nodes and edges[i]["target_id"] in nodes],
            "truncated": truncated}


CHECKS = {
    "cameo_check_requirements": requirements, "cameo_check_traceability": traceability, "cameo_check_activity": activity,
    "cameo_check_interfaces": interfaces, "cameo_check_diagram": diagram, "cameo_get_trace_graph": graph,
}
