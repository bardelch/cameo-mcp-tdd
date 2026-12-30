"""Phase 5 of the fake: trace and flow relationships, and native validation (contract 5.7, api_version 5).

The validation suites and their rules are invented. What Cameo's own suites find is not the contract's business,
so no test may rely on a particular finding.
"""
from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple

from contract_constants import (FLOW_TYPES, MODEL_SUITES, QUERY_LIMIT_DEFAULT, QUERY_LIMIT_MAX, RELATED_ENDS, RELATED_NAME, SEVERITIES,
                                SUITE_QUERY_FIELDS, TRACE_METACLASS, VALIDATION_REQUEST_FIELDS)

from .common import ApiError, _check_paging, _integer, _invalid, _json_object, _ok, _optional_string, _required_string

PHASE5_FAULTS = (
    "trace_backwards", "trace_without_profile", "trace_any_ends", "derive_cycle", "unnamed_trace", "flow_across_activities",
    "validation_ignores_severity", "validation_ignores_scope", "validation_count_is_page", "runs_any_suite",
    "hide_related_elsewhere",
)
Reply = Tuple[int, Dict[str, Any]]
SUITES = [{"id": f"fake-suite-{n}", "name": name, "qualified_name": f"Fake Profile::{name}"}
          for n, name in enumerate(("Completeness", "Correctness"), 1)]


def validate_run(raw: bytes) -> Dict[str, Any]:
    body = _json_object(raw, VALIDATION_REQUEST_FIELDS)
    _required_string(body, "suite_id")
    _optional_string(body, "scope_id")
    if "minimum_severity" in body:
        if not isinstance(body["minimum_severity"], str):
            raise _invalid("wrong_type", "minimum_severity")
        if body["minimum_severity"] not in SEVERITIES:
            raise _invalid("not_allowed", "minimum_severity")
    _integer(body, "limit", 1, QUERY_LIMIT_MAX)
    return body


class Phase5Mixin:
    """Mixed into FakeModel."""

    # -- CL-REL-003 and -004
    def _activity_of(self, element_id: str) -> Any:
        while element_id is not None and self.elements[element_id]["type"] != "Activity":
            element_id = self.elements[element_id]["parent_id"]
        return element_id

    def _derived_from(self, element_id: str) -> Set[str]:
        found, todo = set(), [element_id]
        while todo:
            current = todo.pop()
            if current not in found:
                found.add(current)
                todo += [r["target_id"] for r in self.relationships.values()
                         if r["type"] == "DeriveReqt" and r["source_id"] == current]
        return found

    def _create_related(self, kind: str, source_id: str, target_id: str, details: Dict[str, Any]) -> str:
        flow = kind in FLOW_TYPES
        if not flow and not self.sysml and "trace_without_profile" not in self.faults:
            raise ApiError("REQUIRED_PROFILE_MISSING", f"{kind} needs the SysML profile", {"stereotype": kind})
        source, target = self.elements[source_id], self.elements[target_id]
        refuse = lambda reason: ApiError("INVALID_ENDPOINTS", "these ends cannot be related", {**details, "reason": reason})  # noqa: E731
        sources, targets = RELATED_ENDS[kind]
        if (source["type"] not in sources or target["type"] not in targets) and "trace_any_ends" not in self.faults:
            raise refuse("type")
        activity = self._activity_of(source_id) if flow else None
        if flow and activity != self._activity_of(target_id) and "flow_across_activities" not in self.faults:
            raise refuse("activity")
        if not flow and source_id == target_id:
            raise refuse("cycle")
        if kind == "DeriveReqt" and source_id in self._derived_from(target_id) and "derive_cycle" not in self.faults:
            raise refuse("cycle")
        name = "" if "unnamed_trace" in self.faults else RELATED_NAME.format(source=source["name"], target=target["name"])
        rel_id = self._add(kind if flow else TRACE_METACLASS, name, activity or self._nearest_package(source_id))
        if not flow:
            self.elements[rel_id]["stereotypes"] = [kind]
        if "trace_backwards" in self.faults:
            source_id, target_id = target_id, source_id
        self.relationships[rel_id] = {"type": kind, "source_id": source_id, "target_id": target_id, "part_property_id": None}
        return rel_id

    # -- CL-VAL-001
    def _suites(self) -> List[Dict[str, Any]]:
        own = [] if self.suite_id not in self.elements else [
            {"id": self.suite_id, "name": self.elements[self.suite_id]["name"],
             "qualified_name": self.elements[self.suite_id]["name"]}]
        return [dict(s) for s in SUITES] + own

    def query_suites(self, raw: bytes) -> Reply:
        body = _json_object(raw, SUITE_QUERY_FIELDS)
        _check_paging(body)
        with self.lock:
            self._require_project()
            return self._paged(self._suites(), body, "suites")

    # -- CL-VAL-002
    def _native_findings(self, scope: List[str]) -> List[Dict[str, Any]]:
        """Invented: a repeated sibling name is an error, a missing documentation an info."""
        found = []
        for i in scope:
            e = self.elements[i]
            rows = [("info", "documentation")] if i not in self.documentation else []
            siblings = self.elements[e["parent_id"]]["children"] if e["parent_id"] else []
            if e["name"] and sum(self.elements[s]["name"] == e["name"] for s in siblings) > 1:
                rows.append(("error", "distinct names"))
            found += [{"severity": s, "message": f"{e['name']}: {rule}", "rule_id": "fake-rule-" + rule.replace(" ", "-"),
                       "rule_name": rule, "element_id": i} for s, rule in rows]
        return found

    def run_validation(self, raw: bytes) -> Reply:
        body = validate_run(raw)
        with self.lock:
            self._require_project()
            if body["suite_id"] not in {s["id"] for s in self._suites()}:
                raise ApiError("SUITE_NOT_FOUND", "no such suite", {"suite_id": body["suite_id"]})
            if body["suite_id"] == self.suite_id and "runs_any_suite" not in self.faults:              # B5
                self._require_switch(MODEL_SUITES)
            scope_id = body.get("scope_id", self.root_id)
            self._find(scope_id)
            found = self._native_findings(self._subtree(self.root_id if "validation_ignores_scope" in self.faults else scope_id))
            lowest = SEVERITIES.index(body.get("minimum_severity", SEVERITIES[0]))
            if "validation_ignores_severity" not in self.faults:
                found = [f for f in found if SEVERITIES.index(f["severity"]) >= lowest]
            found.sort(key=lambda f: (-SEVERITIES.index(f["severity"]), f["element_id"] or "", f["rule_id"] or "", f["message"]))
            limit = body.get("limit", QUERY_LIMIT_DEFAULT)
            count = min(len(found), limit) if "validation_count_is_page" in self.faults else len(found)
            return _ok({"suite_id": body["suite_id"], "scope_id": scope_id, "finding_count": count,
                        "findings": found[:limit], "truncated": len(found) > limit})


PHASE5_ROUTES = [
    ("/api/v1/validation/suites/query", {"POST": lambda m, p, raw: m.query_suites(raw)}),
    ("/api/v1/validation/run", {"POST": lambda m, p, raw: m.run_validation(raw)}),
]
