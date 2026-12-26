"""The bridge's own checks (5.7.4, 5.7.5): plain rules over what the read routes return.

Every function takes a `read(route, element_id=None, body=None)` callable that sends one read request and returns its
data or raises ToolError; the first failure ends the check (CL-MCP-002 B11).
"""
import json
import re

from . import catalogue as cat
from .errors import ToolError, invalid, protocol_error

ELEMENTS_MAX = 5000
FINDINGS_MAX = 500
PAGE = 500
TREE_DEPTH = 20

ACTIONS = frozenset({"CallBehaviorAction", "OpaqueAction"})
CONTROL_NODES = frozenset({"DecisionNode", "MergeNode", "ForkNode", "JoinNode"})
FINAL_NODES = frozenset({"ActivityFinalNode", "FlowFinalNode"})
ACTIVITY_NODES = ACTIONS | CONTROL_NODES | FINAL_NODES | {"InitialNode"}
PINS = frozenset({"InputPin", "OutputPin"})
FLOWS = frozenset({"ControlFlow", "ObjectFlow"})

DIRECTIVES = frozenset({"shall", "must", "will"})
VAGUE_TERMS = ("adequate", "and or", "appropriate", "as possible", "easy", "easily", "efficient", "etc", "fast",
               "flexible", "quickly", "robust", "sufficient", "tbc", "tbd", "user friendly")


# ---------------------------------------------------------------- reading

def _get(data, key, kinds, optional=False):
    """A field of a plugin reply, which must be there with the right type."""
    value = data.get(key) if isinstance(data, dict) else None
    if value is None and optional:
        return None
    if not isinstance(value, kinds) or (isinstance(value, bool) and bool not in (
            kinds if isinstance(kinds, tuple) else (kinds,))):
        raise protocol_error(200, "The plugin's reply has no proper %r" % key)
    return value


def _pages(read, route, body):
    """Every item of a paged query."""
    cursor, used = None, set()
    while True:
        data = read(route, body=dict(body, limit=PAGE) if cursor is None else dict(body, limit=PAGE, cursor=cursor))
        for item in _get(data, "items", list):
            _get(item, "id", str)
            yield item
        cursor = _get(data, "next_cursor", str, optional=True)
        if cursor is None:
            return
        if cursor in used:
            raise protocol_error(200, "The plugin repeats a cursor")
        used.add(cursor)


def _relationships(read, element_id, direction, only_type=None):
    body = {"element_id": element_id, "direction": direction}
    if only_type is not None:
        body["type"] = only_type
    for item in _pages(read, cat.RELATED, body):
        for key in ("type", "source_id", "target_id"):
            _get(item, key, str)
        yield item


class _Element:
    def __init__(self, item):
        self.id = _get(item, "id", str)
        self.type = _get(item, "type", str)
        self.name = _get(item, "name", str, optional=True)
        self.parent_id = _get(item, "parent_id", str, optional=True)
        self.child_count = _get(item, "child_count", int, optional=True)  # a query does not tell it
        self.listed = []  # its children in the same reply


class _Scope:
    """An element and what is under it: at most ELEMENTS_MAX elements (5.7.4 B2).

    Read depth first; only where a parent has more children than one tree reply holds, the rest of its children are
    all read before anything below them, so that a scope beyond the cap is recognised early.
    """

    def __init__(self, read, root_id, accept_root=None):
        self._read = read
        self.elements = {}  # id -> _Element, in reading order
        self.complete = True
        self.root = self._tree(root_id)
        if accept_root:
            accept_root(self.root)
        self._walk()
        self.children = {}
        for element in self.elements.values():
            if element is not self.root:
                self.children.setdefault(element.parent_id, []).append(element)

    def _tree(self, element_id):
        data = self._read(cat.TREE, body={"root_id": element_id, "depth": TREE_DEPTH, "limit": PAGE})
        root, elements = None, {}
        for item in _get(data, "items", list):
            element = _Element(item)
            _get(item, "child_count", int)
            elements[element.id] = element
            if root is None:
                root = element
                root.id = element_id  # what was asked for; the first item is the root (CL-TRE-001)
            elif element.parent_id in elements:
                owner = elements[element.parent_id]
                element.parent_id = owner.id
                owner.listed.append(element)
            else:
                raise protocol_error(200, "The plugin's tree lists an element before its parent")
        if root is None:
            raise protocol_error(200, "The plugin's tree is empty")
        return root

    def _walk(self):
        # What is still to be visited, last first: a function each, so that nothing is requested before its turn.
        todo = [lambda: self._visit(self.root, todo, fresh=True)]
        while todo and self.complete:
            todo.pop()()

    def _full(self):
        """Called before an element is added: with the cap reached, this one is the first beyond it."""
        if len(self.elements) >= ELEMENTS_MAX:
            self.complete = False
        return not self.complete

    def _visit(self, element, todo, fresh):
        """`fresh`: the element was the root of its reply, so asking for its tree again would show no more."""
        if element.id in self.elements or self._full():
            return
        self.elements[element.id] = element
        self._push_children(element, todo, fresh)

    def _push_children(self, element, todo, fresh):
        if len(element.listed) < element.child_count:
            if not element.listed and not fresh:  # below the depth limit, or the last of a cut reply
                todo.append(lambda: self._push_children(self._tree(element.id), todo, True))
                return
            # More children than one reply holds. The tree has no cursor, so page through them (CL-TRE-001).
            todo.append(lambda: self._read_children(element, todo))
        for child in reversed(element.listed):
            todo.append(lambda child=child: self._visit(child, todo, False))

    def _read_children(self, parent, todo):
        """The children the tree did not list, then what is under each of them."""
        found = []
        for item in _pages(self._read, cat.QUERY, {"parent_id": parent.id}):
            if item["id"] not in self.elements:
                if self._full():
                    return
                child = _Element(item)
                child.parent_id = parent.id
                self.elements[child.id] = child
                found.append(child)
        for child in reversed(found):
            todo.append(lambda child=child: self._explore(child, todo))

    def _explore(self, element, todo):
        seen = self._tree(element.id)
        element.child_count, element.listed = seen.child_count, seen.listed
        self._push_children(element, todo, True)

    def of_type(self, name):
        return [element for element in self.elements.values() if element.type == name]

    def children_of(self, element):
        return self.children.get(element.id, [])

    def cut_inside(self, element):
        """True when the cap left, or may have left, some of the element's children unread."""
        return not self.complete and (element.child_count is None
                                      or len(self.children_of(element)) < element.child_count)


# ---------------------------------------------------------------- findings

class _Findings:
    def __init__(self):
        self._items = []

    def add(self, severity, rule, element_id, element_name, message, details=None):
        self._items.append({"rule": rule, "severity": severity, "element_id": element_id, "element_name": element_name,
                            "message": message, "details": details or {}})

    def error(self, rule, element, message, details=None):
        self.add("error", rule, element.id, element.name, message, details)

    def warning(self, rule, element, message, details=None):
        self.add("warning", rule, element.id, element.name, message, details)

    def result(self, check, complete, checked_count):
        ordered = sorted(self._items, key=lambda item: (
            item["severity"] != "error", item["rule"], item["element_id"] is not None, item["element_id"] or "",
            json.dumps(item["details"], sort_keys=True, ensure_ascii=False)))
        failed = any(item["severity"] == "error" for item in ordered)
        return {"check": check, "passed": complete and not failed, "complete": complete, "checked_count": checked_count,
                "finding_count": len(ordered), "findings": ordered[:FINDINGS_MAX]}


def _blank(text):
    return text is None or not text.strip()


def _same(elements, key):
    """id -> sorted IDs of the other elements with the same key; elements whose key is None are left out."""
    groups = {}
    for element in elements:
        if key(element) is not None:
            groups.setdefault(key(element), []).append(element.id)
    return {own: sorted(other for other in ids if other != own)
            for ids in groups.values() if len(ids) > 1 for own in ids}


def _tag(specification, stereotype, tag):
    """A tagged value: from the SysML stereotype, or else from the first one that has a value for the tag."""
    applied = _get(specification, "stereotypes", list)
    for item in applied:
        if _get(item, "name", str) == stereotype and item.get("profile") == "SysML":
            return _get(item, "values", dict).get(tag)
    for item in applied:
        value = _get(item, "values", dict).get(tag)
        if value is not None:
            return value
    return None


# ---------------------------------------------------------------- the checks

def requirements(read, arguments):
    scope = _Scope(read, arguments["root_id"])
    found = _Findings()
    checked = scope.of_type("Requirement")
    ids, texts = {}, {}
    for requirement in checked:
        specification = read(cat.SPECIFICATION, element_id=requirement.id)
        for values, tag in ((ids, "Id"), (texts, "Text")):
            value = _tag(specification, "Requirement", tag)
            values[requirement.id] = None if value is None else str(value).strip() or None
    duplicates = _same(checked, lambda requirement: ids[requirement.id])
    for requirement in checked:
        own_id, text = ids[requirement.id], texts[requirement.id]
        if own_id is None:
            found.error("id_missing", requirement, "The requirement has no Id")
        elif requirement.id in duplicates:
            found.error("id_duplicate", requirement, "Another requirement has the Id %s too" % own_id,
                        {"requirement_id": own_id, "other_ids": duplicates[requirement.id]})
        if text is None:
            found.error("text_missing", requirement, "The requirement has no text")
            continue
        words = [word.lower() for word in re.findall(r"[A-Za-z0-9]+", text)]
        if DIRECTIVES.isdisjoint(words):
            found.warning("no_directive", requirement, "The text has none of the words shall, must, will")
        if not re.search(r"[0-9]", text):
            found.warning("no_number", requirement, "The text has no number to measure against")
        joined = " %s " % " ".join(words)
        for term in VAGUE_TERMS:
            if " %s " % term in joined:
                found.warning("vague_term", requirement, "The text has the vague term '%s'" % term, {"term": term})
    if not checked:
        found.error("nothing_to_check", scope.root, "There is no requirement here")
    return found.result("requirements", scope.complete, len(checked))


def traceability(read, arguments):
    scope = _Scope(read, arguments["root_id"])
    found = _Findings()
    not_judged = set()  # groups, and requirements whose members may lie beyond the cap
    for element in scope.elements.values():
        if element.type == "Requirement" or scope.cut_inside(element):
            if scope.cut_inside(element):
                not_judged.add(element.id)
            owner = element.parent_id if element is not scope.root else None
            while owner in scope.elements and owner not in not_judged:
                not_judged.add(owner)
                owner = scope.elements[owner].parent_id if scope.elements[owner] is not scope.root else None
    checked = [element for element in scope.of_type("Requirement") if element.id not in not_judged]
    for requirement in checked:
        wanted = {"Satisfy", "Verify"}
        for item in _relationships(read, requirement.id, "in"):
            if item["target_id"] == requirement.id:
                wanted.discard(item["type"])
                if not wanted:
                    break
        if "Satisfy" in wanted:
            found.error("not_satisfied", requirement, "Nothing satisfies the requirement")
        if "Verify" in wanted:
            found.warning("not_verified", requirement, "Nothing verifies the requirement")
    if not scope.of_type("Requirement"):  # beyond the cap there may be some, none of them judged
        found.error("nothing_to_check", scope.root, "There is no requirement to judge here")
    return found.result("traceability", scope.complete, len(checked))


def _reach(starts, edges):
    seen, todo = set(starts), list(starts)
    while todo:
        for following in edges.get(todo.pop(), ()):
            if following not in seen:
                seen.add(following)
                todo.append(following)
    return seen


def activity(read, arguments):
    def is_activity(root):
        if root.type != "Activity":
            raise ToolError("NOT_APPLICABLE", "The element is of type %s, not an Activity" % root.type,
                            {"type": root.type, "name": "activity"})

    scope = _Scope(read, arguments["activity_id"], is_activity)
    found = _Findings()
    nodes, stands_for = [], {}  # a pin stands for its action
    todo = [scope.root]
    while todo:
        for element in scope.children_of(todo.pop()):
            if element.type == "Activity":
                continue
            if element.type in ACTIVITY_NODES:
                nodes.append(element)
            elif element.type in PINS:
                owner = scope.elements.get(element.parent_id)
                stands_for[element.id] = owner.id if owner is not None and owner.type in ACTIONS else element.id
            todo.append(element)
    if not nodes:
        found.error("nothing_to_check", scope.root, "The Activity has no nodes")
        return found.result("activity", scope.complete, 0)

    forward, backward, connected = {}, {}, set()
    for end in [node.id for node in nodes] + list(stands_for):
        for flow in _relationships(read, end, "both"):
            if flow["type"] in FLOWS:
                source = stands_for.get(flow["source_id"], flow["source_id"])
                target = stands_for.get(flow["target_id"], flow["target_id"])
                forward.setdefault(source, set()).add(target)
                backward.setdefault(target, set()).add(source)
                connected.update((source, target))
    initial = [node.id for node in nodes if node.type == "InitialNode"]
    final = [node.id for node in nodes if node.type in FINAL_NODES]
    if not initial:
        found.error("no_initial_node", scope.root, "The Activity has no InitialNode")
    if not final:
        found.error("no_final_node", scope.root, "The Activity has no final node")
    reachable, finishing = _reach(initial, forward), _reach(final, backward)
    for node in nodes:
        if node.id not in connected:
            found.error("unconnected", node, "No flow enters or leaves the node")
            continue
        if initial and node.id not in reachable:
            found.error("unreachable", node, "No path leads from an InitialNode to the node")
        if final and node.id not in finishing:
            found.warning("cannot_finish", node, "No path leads from the node to a final node")
    return found.result("activity", scope.complete, len(nodes))


def interfaces(read, arguments):
    scope = _Scope(read, arguments["root_id"])
    found = _Findings()
    blocks = scope.of_type("InterfaceBlock")
    for block in blocks:
        flows = [child for child in scope.children_of(block) if child.type == "FlowProperty"]
        if not flows and not scope.cut_inside(block):
            found.warning("no_flow_properties", block, "The InterfaceBlock has no flow properties")
        duplicates = _same(flows, lambda flow: None if _blank(flow.name) else flow.name)
        for flow in flows:
            specification = read(cat.SPECIFICATION, element_id=flow.id)
            if _blank(flow.name):
                found.error("name_missing", flow, "The flow property has no name")
            elif flow.id in duplicates:
                found.error("name_duplicate", flow, "Another flow property of this InterfaceBlock has the same name",
                            {"other_ids": duplicates[flow.id]})
            if _tag(specification, "FlowProperty", "direction") is None:
                found.error("direction_missing", flow, "The flow property has no direction")
            if _get(specification, "properties", dict).get("type_id") is None:
                found.warning("type_missing", flow, "The flow property has no type")
    if not blocks:
        found.error("nothing_to_check", scope.root, "There is no InterfaceBlock here")
    return found.result("interfaces", scope.complete, len(blocks))


def diagram(read, arguments):
    diagram_id = arguments["diagram_id"]
    data = read(cat.DIAGRAM, element_id=diagram_id)
    shapes, paths = _get(data, "shapes", list), _get(data, "paths", list)
    for shape in shapes:
        _get(shape, "id", str)
        _get(shape, "element_id", str, optional=True)
        for key in ("x", "y", "width", "height"):
            _get(shape, key, (int, float))
    shapes = sorted(shapes, key=lambda shape: shape["id"])
    shown = {shape["element_id"] for shape in shapes} - {None}
    drawn = {_get(path, "relationship_id", str, optional=True) for path in paths} - {None}
    found = _Findings()
    for expected in dict.fromkeys(arguments.get("expected_element_ids", ())):
        if expected not in shown and expected not in drawn:
            found.add("error", "element_missing", expected, None, "The diagram does not show it")
    if not shapes and not paths:
        found.add("error", "nothing_to_check", diagram_id, None, "The diagram is empty")
    for index, one in enumerate(shapes):
        for other in shapes[index + 1:]:
            if (one["x"] < other["x"] + other["width"] and other["x"] < one["x"] + one["width"]
                    and one["y"] < other["y"] + other["height"] and other["y"] < one["y"] + one["height"]):
                found.add("warning", "shapes_overlap", one["element_id"], None, "Two shapes overlap",
                          {"shape_ids": [one["id"], other["id"]]})
    for element_id in sorted(shown):
        for item in _relationships(read, element_id, "out"):
            if (item["source_id"] == element_id and item["target_id"] in shown
                    and item["id"] not in drawn and item["id"] not in shown):
                found.add("warning", "relationship_not_drawn", element_id, None,
                          "Both ends of a %s are shown, but it is not" % item["type"],
                          {"relationship_id": item["id"], "type": item["type"], "target_id": item["target_id"]})
    return found.result("diagram", True, len(shapes) + len(paths))


def trace_graph(read, arguments):
    root_id = arguments["element_id"]
    direction = arguments.get("direction", "both")
    types = arguments.get("types")
    depth, limit = arguments.get("depth", 2), arguments.get("limit", 100)
    wanted = None if types is None else frozenset(types)
    only_type = next(iter(wanted)) if wanted is not None and len(wanted) == 1 else None
    nodes, edges = {}, {}

    def add_node(node_id, distance):
        data = read(cat.ELEMENT, element_id=node_id)
        nodes[node_id] = {"id": node_id, "type": _get(data, "type", str),
                          "name": _get(data, "name", str, optional=True), "distance": distance}

    add_node(root_id, 0)
    level, distance, truncated = [root_id], 0, False
    while level and distance < depth and not truncated and wanted != frozenset():
        distance += 1
        neighbours = set()
        for node_id in level:
            for item in _relationships(read, node_id, direction, only_type):
                if wanted is not None and item["type"] not in wanted:
                    continue
                edges[item["id"]] = item
                if direction != "in" and item["source_id"] == node_id:
                    neighbours.add(item["target_id"])
                if direction != "out" and item["target_id"] == node_id:
                    neighbours.add(item["source_id"])
        level = sorted(neighbours.difference(nodes))
        room = limit - len(nodes)
        if len(level) > room:
            truncated = True
            level = level[:room]
        for node_id in level:
            add_node(node_id, distance)
    return {"root_id": root_id,
            "nodes": sorted(nodes.values(), key=lambda node: (node["distance"], node["id"])),
            "edges": [edges[key] for key in sorted(edges)
                      if edges[key]["source_id"] in nodes and edges[key]["target_id"] in nodes],
            "truncated": truncated}


# ---------------------------------------------------------------- arguments (CL-MCP-002 B12)

def _check_strings(field, value):
    if not isinstance(value, list):
        raise invalid(field, "wrong_type")
    for index, item in enumerate(value):
        if not isinstance(item, str):
            raise invalid("%s[%d]" % (field, index), "wrong_type")
        if not item.strip():
            raise invalid("%s[%d]" % (field, index), "blank")


def _check_range(low, high):
    def check(field, value):
        if type(value) is not int:
            raise invalid(field, "wrong_type")
        if not low <= value <= high:
            raise invalid(field, "out_of_range")
    return check


def _check_direction(field, value):
    if not isinstance(value, str):
        raise invalid(field, "wrong_type")
    if value not in ("out", "in", "both"):
        raise invalid(field, "not_allowed")


_VALIDATORS = {"expected_element_ids": _check_strings, "direction": _check_direction, "types": _check_strings,
               "depth": _check_range(1, 5), "limit": _check_range(1, 500)}


def validate_optional(tool, arguments):
    """The arguments after the required ID, in table order."""
    for field in tool.properties:
        if field in arguments and field not in tool.required:
            _VALIDATORS[field](field, arguments[field])


CHECKS = {
    "cameo_check_requirements": requirements,
    "cameo_check_traceability": traceability,
    "cameo_check_activity": activity,
    "cameo_check_interfaces": interfaces,
    "cameo_check_diagram": diagram,
    "cameo_get_trace_graph": trace_graph,
}
