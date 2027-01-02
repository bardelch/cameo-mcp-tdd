"""Release 0.2 of the fake: search, five more relationships, more properties, details and profiles (contract 5.8, api_version 6).

The profiles are invented, except for what the contract says of SysML. The details are a small invented choice of what
Cameo would give; no test may rely on which there are.
"""
from __future__ import annotations

import base64
import hashlib
import json
from typing import Any, Dict, List, Optional, Set, Tuple

from contract_constants import (ASSOCIATION_NAME, ASSOCIATION_TYPES, BASE_METACLASS, CONDITIONS, DETAIL_TEXT_MAX, ENDS_V6,
                                PROFILE_QUERY_FIELDS, REFUSED_EXAMPLES, QUERY_LIMIT_DEFAULT, RELATED_NAME, SEARCH_FIELDS,
                                SEARCH_SCAN_MAX, STEREOTYPE_QUERY_FIELDS, SYSML_TAGS, SYSML_TYPES, USE_CASE_TYPES)

from .common import ApiError, _boolean, _check_paging, _invalid, _json_object, _ok, _optional_string

PHASE6_FAULTS = (
    "search_is_case_sensitive", "search_misses_the_deep", "search_skips_the_root", "search_filters_with_or", "search_ignores_cursor",
    "search_without_a_filter", "association_owned_by_source", "directed_end_in_association", "unnamed_ends", "association_any_ends",
    "include_backwards", "include_cycle", "extend_cycle", "include_in_package", "dependency_on_itself", "ignores_given_name", "ignores_flow_guard",
    "ignores_end_name", "any_visibility", "condition_deletes_constraint", "condition_adds_another", "unnamed_condition", "condition_text_is_free",
    "directed_delete_keeps_block_end", "flow_guard_is_free", "check_only_writes", "details_unsorted", "hides_protection",
)
Reply = Tuple[int, Dict[str, Any]]
STANDARD, SYSML = "fake-profile-standard", "fake-profile-sysml"


def _lower_first(name: Optional[str], type_: str) -> str:
    name = name if name and name.strip() else type_                     # CL-REL-005 B2
    return name[:1].lower() + name[1:]


def _folded(text: str) -> str:
    """CL-ELM-004 B1: each character by itself. str.lower() looks at its neighbours, and can make two of one."""
    return "".join(c.lower()[0] for c in text)


def validate_search(raw: bytes, faults: frozenset) -> Dict[str, Any]:
    """CL-ELM-004 B6."""
    body = _json_object(raw, SEARCH_FIELDS)
    for field in ("root_id", "name_contains", "type", "stereotype"):
        _optional_string(body, field)
    _boolean(body, "include_used")
    _check_paging(body)
    if not {"name_contains", "type", "stereotype"} & set(body) and "search_without_a_filter" not in faults:
        raise _invalid("nothing_to_search")
    return body


class Phase6Mixin:
    """Mixed into FakeModel."""

    # -- CL-ELM-004
    def search(self, raw: bytes) -> Reply:
        body = validate_search(raw, self.faults)
        with self.lock:
            self._require_project()
            root_id = body.get("root_id", self.root_id)
            self._find(root_id)
            bound = json.dumps([root_id] + [body.get(f) for f in ("name_contains", "type", "stereotype", "include_used")])
            key = hashlib.sha256(bound.encode("utf-8")).hexdigest()[:16]
            order = self._subtree(root_id)
            start = 0
            if body.get("cursor") is not None:
                start = self._after(body["cursor"], key, order)
            if "search_ignores_cursor" in self.faults:
                start = 0 if start == 0 else len(order) - 1
            items: List[Dict[str, Any]] = []
            for at in range(start, len(order)):
                if len(items) == body.get("limit", QUERY_LIMIT_DEFAULT) or at - start == SEARCH_SCAN_MAX:
                    last = json.dumps([order[at - 1], key]).encode("utf-8")
                    return _ok({"items": items, "next_cursor": base64.urlsafe_b64encode(last).decode("ascii")})
                if self._found(order[at], body, root_id):
                    items.append({**self._public(order[at]), "child_count": len(self.elements[order[at]]["children"])})
            return _ok({"items": items, "next_cursor": None})

    @staticmethod
    def _after(cursor: str, key: str, order: List[str]) -> int:
        """B4: a cursor names the last element looked at."""
        try:
            last, bound = json.loads(base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8"))
            if bound == key:
                return order.index(last) + 1
        except (ValueError, TypeError):
            pass
        raise _invalid("invalid", "cursor")

    def _found(self, element_id: str, body: Dict[str, Any], root_id: str) -> bool:
        e, tests = self.elements[element_id], []
        if "search_skips_the_root" in self.faults and element_id == root_id:
            return False
        if "search_misses_the_deep" in self.faults and e["parent_id"] != root_id:
            return False
        if "name_contains" in body:
            fold = (lambda t: t) if "search_is_case_sensitive" in self.faults else _folded
            tests.append(e["name"] is not None and fold(body["name_contains"]) in fold(e["name"]))
        if "type" in body:
            tests.append(e["type"] == body["type"])
        if "stereotype" in body:
            tests.append(body["stereotype"] in e["stereotypes"])
        return any(tests) if "search_filters_with_or" in self.faults else all(tests)

    # -- CL-REL-005 and -006
    def _included(self, element_id: str) -> Set[str]:
        found, todo = set(), [element_id]
        while todo:
            current = todo.pop()
            if current not in found:
                found.add(current)
                todo += [r["target_id"] for r in self.relationships.values()
                         if r["type"] == "Include" and r["source_id"] == current]
        return found

    def _create_v6(self, kind: str, source_id: str, target_id: str, details: Dict[str, Any], end_name: Optional[str]) -> str:
        source, target = self.elements[source_id], self.elements[target_id]
        sources, targets = ENDS_V6[kind]
        refuse = lambda reason: ApiError("INVALID_ENDPOINTS", "these ends cannot be related", {**details, "reason": reason})  # noqa: E731
        if (source["type"] not in sources or target["type"] not in targets) and "association_any_ends" not in self.faults:
            raise refuse("type")
        if kind not in ASSOCIATION_TYPES:
            if source_id == target_id and not (kind == "Dependency" and "dependency_on_itself" in self.faults):
                raise refuse("cycle")
            if kind == "Extend" and "extend_cycle" in self.faults and any(
                    r["type"] == "Extend" and (r["source_id"], r["target_id"]) == (target_id, source_id) for r in self.relationships.values()):
                raise refuse("cycle")
            if kind == "Include" and source_id in self._included(target_id) and "include_cycle" not in self.faults:
                raise refuse("cycle")
        name = RELATED_NAME.format(source=source["name"], target=target["name"])
        home = self._nearest_package(source_id)
        if kind in USE_CASE_TYPES and "include_in_package" not in self.faults:
            home = source_id
        near = far = None
        if kind in ASSOCIATION_TYPES:
            if "ignores_end_name" in self.faults:
                end_name = None
            near, far = _lower_first(source["name"], source["type"]), end_name or _lower_first(target["name"], target["type"])
            name = ASSOCIATION_NAME.format(whole_end=near, part=far)
        rel_id = self._add("Association" if kind in ASSOCIATION_TYPES else kind, name, home)
        end_id = None
        if kind in ASSOCIATION_TYPES:
            if "unnamed_ends" in self.faults:
                far = ""
            in_source = kind == "DirectedAssociation" and "directed_end_in_association" not in self.faults
            in_source = in_source or "association_owned_by_source" in self.faults and kind == "Association"
            near_id = self._add("Property", near, rel_id)
            end_id = self._add("Property", far, source_id if in_source else rel_id)
            self.properties[near_id], self.properties[end_id] = {"type_id": source_id}, {"type_id": target_id}
        if kind == "Include" and "include_backwards" in self.faults:
            source_id, target_id = target_id, source_id
        self.relationships[rel_id] = {"type": kind, "source_id": source_id, "target_id": target_id, "part_property_id": None,
                                      "target_end_id": end_id}
        return rel_id

    # -- CL-SPC-003: a use case's conditions are owned Constraints with fixed names
    def _condition(self, element_id: str, name: str) -> Optional[str]:
        return next((c for c in self.elements[element_id]["children"]
                     if self.elements[c]["type"] == "Constraint" and self.elements[c]["name"] == CONDITIONS[name]), None)

    def _conditions(self, element_id: str, asked: Any) -> Dict[str, Any]:
        return {n: self.properties.get(self._condition(element_id, n), {}).get("expression") for n in CONDITIONS if n in asked}

    def _check_conditions(self, element_id: str, wanted: Dict[str, Any]) -> None:
        for name in sorted(set(wanted) & set(CONDITIONS)):
            constraint = self._condition(element_id, name)
            if constraint:
                self._refuse_protected(constraint)

    def _write_conditions(self, element_id: str, wanted: Dict[str, Any]) -> Dict[str, Any]:
        for name in sorted(set(wanted) & set(CONDITIONS)):
            constraint, text = self._condition(element_id, name), wanted[name]
            if text is None and constraint and "condition_deletes_constraint" in self.faults:
                self._remove(constraint, self._subtree(constraint))
                continue
            if text is not None and (constraint is None or "condition_adds_another" in self.faults):
                constraint = self._add("Constraint", "" if "unnamed_condition" in self.faults else CONDITIONS[name], element_id)
            if constraint:
                self.properties.setdefault(constraint, {})["expression"] = text
        return {n: v for n, v in wanted.items() if n not in CONDITIONS}

    # -- CL-SPC-004
    def details(self, element_id: str) -> Reply:
        self._require_project()
        with self.lock:
            e = self._find(element_id)
            found = [("ownedElementCount", "value", [str(len(e["children"]))])]
            if e["name"] is not None:
                found.append(("name", "value", [e["name"]]))
            found += [(n, "reference", [v]) for n, v in self.properties.get(element_id, {}).items()
                      if n.endswith("_id") and v is not None]
            if "details_unsorted" not in self.faults:
                found.sort()
            else:
                found.sort(reverse=True)
            return _ok({"id": element_id, "type": e["type"], "name": e["name"], "details": [
                {"name": n, "kind": k, "values": [v[:DETAIL_TEXT_MAX] for v in values],
                 "truncated": any(len(v) > DETAIL_TEXT_MAX for v in values)} for n, k, values in found]})

    # -- CL-STR-003
    def _own_profiles(self) -> Dict[str, Dict[str, Any]]:
        """Cameo's own, which are no elements of the fake's model."""
        found = {STANDARD: {"type": "Profile", "name": "UML Standard Profile"}}
        if self.sysml:
            found[SYSML] = {"type": "Profile", "name": "SysML"}
        return found

    def _all_stereotypes(self) -> List[Dict[str, Any]]:
        """Each with the ID of its profile as `in`."""
        hide = "hides_protection" in self.faults
        found = [{"id": f"{STANDARD}-{n}", "name": n, "profile": "UML Standard Profile", "metaclasses": ["Constraint"],
                  "protected": not hide, "tags": [], "in": STANDARD} for n in REFUSED_EXAMPLES]
        kinds = {"string": "text", "boolean": "boolean"}
        for name in SYSML_TYPES if self.sysml else ():
            tags = [{"name": t, "kind": kinds.get(k, "choice") if isinstance(k, str) else "choice",
                     "type": {"string": "String", "boolean": "Boolean"}.get(k, "FlowDirection") if isinstance(k, str) else "FlowDirection",
                     "choices": list(k) if isinstance(k, tuple) else None, "several": False}
                    for t, k in sorted(SYSML_TAGS.get(name, {}).items())]
            found.append({"id": f"{SYSML}-{name}", "name": name, "profile": "SysML", "metaclasses": [BASE_METACLASS[name]],
                          "protected": False, "tags": tags, "in": SYSML})
        for i, e in self.elements.items():
            if e["type"] == "Stereotype":
                home = e["parent_id"]
                while home is not None and self.elements[home]["type"] != "Profile":
                    home = self.elements[home]["parent_id"]
                found.append({"id": i, "name": e["name"], "profile": None if home is None else self.elements[home]["name"],
                              "metaclasses": self.properties.get(i, {}).get("metaclasses", []), "protected": False, "tags": [],
                              "in": home})
        return found

    def query_profiles(self, raw: bytes) -> Reply:
        body = _json_object(raw, PROFILE_QUERY_FIELDS)
        _check_paging(body)
        with self.lock:
            self._require_project()
            held = [s["in"] for s in self._all_stereotypes()]
            own = [{"id": i, "name": p["name"], "qualified_name": p["name"], "stereotype_count": held.count(i)}
                   for i, p in self._own_profiles().items()]
            for i, e in self.elements.items():
                if e["type"] == "Profile":
                    path, at = [], i
                    while at != self.root_id:
                        path.insert(0, self.elements[at]["name"])
                        at = self.elements[at]["parent_id"]
                    own.append({"id": i, "name": e["name"], "qualified_name": "::".join(path), "stereotype_count": held.count(i)})
            return self._paged(own, body, "profiles")

    def query_stereotypes(self, raw: bytes) -> Reply:
        body = _json_object(raw, STEREOTYPE_QUERY_FIELDS)
        _optional_string(body, "profile_id")
        _optional_string(body, "name_contains")
        _check_paging(body)
        with self.lock:
            self._require_project()
            wanted = body.get("profile_id")
            if wanted is not None:
                profile = self._own_profiles().get(wanted) or self.elements.get(wanted)
                if profile is None or profile["type"] != "Profile":
                    raise ApiError("INVALID_VALUE", "no such profile", {
                        "name": "profile_id", "reason": "not_found" if profile is None else "wrong_element_type"})
            part = _folded(body.get("name_contains", ""))
            hits = [{k: v for k, v in s.items() if k != "in"} for s in self._all_stereotypes()
                    if wanted in (None, s["in"]) and part in _folded(s["name"])]
            return self._paged(hits, body, "stereotypes", wanted, body.get("name_contains"))

    # -- CL-STR-004
    @staticmethod
    def _checked(element_id: str, would_change: bool) -> Reply:
        return _ok({"id": element_id, "check_only": True, "would_change": would_change})


PHASE6_ROUTES = [
    ("/api/v1/elements/search/query", {"POST": lambda m, p, raw: m.search(raw)}),
    ("/api/v1/elements/{id}/details", {"GET": lambda m, p, raw: m.details(p["id"])}),
    ("/api/v1/profiles/query", {"POST": lambda m, p, raw: m.query_profiles(raw)}),
    ("/api/v1/stereotypes/query", {"POST": lambda m, p, raw: m.query_stereotypes(raw)}),
]
