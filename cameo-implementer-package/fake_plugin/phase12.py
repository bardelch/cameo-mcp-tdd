"""Release 0.6, second part, of the fake: tables (contract 5.14, api_version 12).

That a table is made and read while closed, and which columns it has at first, is LIVE (P-TAB-001, P-TAB-003). The fake has no
tables that a person set up in Cameo, so it never answers NOT_READABLE: layer J tests that.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from contract_constants import (REQUIREMENT_TABLE_COLUMNS, TABLE_COLUMNS, TABLE_DIAGRAM_TYPE, TABLE_FIRST_COLUMNS, TABLE_PARENTS,
                                TABLE_REQUEST_FIELDS, TABLE_SCOPES_MAX, TABLE_TYPES)

from .common import ApiError, _invalid, _json_object, _ok, _required_string, stored

PHASE12_FAULTS = (
    "table_in_the_root", "table_any_parent", "table_any_scope", "table_checks_scope_first", "table_without_sysml", "table_text_of_blocks",
    "table_drops_columns", "table_sorts_columns", "table_ignores_scope", "table_rows_flat", "table_one_scope", "table_one_type",
    "table_stays_as_made", "table_empty_is_text", "table_owner_as_name", "table_any_diagram", "table_repeats_columns", "table_not_listed",
)
Reply = Tuple[int, Dict[str, Any]]


def _choices(body: Dict[str, Any], field: str, low: int, high: int, allowed: Tuple[str, ...] = ()) -> List[str]:
    items = body[field]
    if not isinstance(items, list):
        raise _invalid("wrong_type", field)
    if not low <= len(items) <= high:
        raise _invalid("out_of_range", field)
    for i, one in enumerate(items):
        if not isinstance(one, str):
            raise _invalid("wrong_type", f"{field}[{i}]")
        if not allowed and not one.strip():
            raise _invalid("blank", f"{field}[{i}]")
        if allowed and one not in allowed:
            raise _invalid("not_allowed", f"{field}[{i}]")
    for i, one in enumerate(items):
        if one in items[:i]:
            raise _invalid("duplicate", f"{field}[{i}]")
    return items


def validate_table(raw: bytes, faults: frozenset) -> Dict[str, Any]:
    """CL-TAB-001 B6."""
    body = _json_object(raw, TABLE_REQUEST_FIELDS)
    for field in ("name", "parent_id"):
        _required_string(body, field)
    for field, high, allowed in (("types", len(TABLE_TYPES), TABLE_TYPES), ("scope_ids", TABLE_SCOPES_MAX, ())):
        if field not in body:
            raise _invalid("missing", field)
        _choices(body, field, 1, high, allowed)
    body.setdefault("columns", [])
    fitting = tuple(c for c in TABLE_COLUMNS if c not in REQUIREMENT_TABLE_COLUMNS or "Requirement" in body["types"] or "table_text_of_blocks" in faults)
    if "table_repeats_columns" in faults and isinstance(body["columns"], list):
        body["columns"] = list(dict.fromkeys(c for c in body["columns"] if isinstance(c, str))) or body["columns"]
    _choices(body, "columns", 0, len(TABLE_COLUMNS), fitting)
    return body


class Phase12Mixin:
    """Mixed into FakeModel. A table is a diagram whose entry also has the key "table"."""

    def _table_view(self, diagram_id: str) -> Dict[str, Any]:
        element, table = self.elements[diagram_id], self.diagrams[diagram_id].get("table", {"types": [], "scope_ids": [], "columns": []})
        return {"id": diagram_id, "name": element["name"], "parent_id": element["parent_id"], "types": sorted(table["types"]),
                "scope_ids": sorted(i for i in table["scope_ids"] if i in self.elements), "columns": table["columns"], "readable": True, "reasons": []}

    def _find_table(self, diagram_id: str) -> Dict[str, Any]:
        """CL-TAB-002 B2."""
        self._require_project()
        if diagram_id not in self.diagrams:
            raise ApiError("DIAGRAM_NOT_FOUND", "diagram not found", {"id": diagram_id})
        kind = self.diagrams[diagram_id]["type"]
        if "table" not in self.diagrams[diagram_id] and "table_any_diagram" not in self.faults:
            raise ApiError("UNSUPPORTED_TYPE", "this diagram is no table", {"type": kind})
        return self._table_view(diagram_id)

    def create_table(self, raw: bytes) -> Reply:
        body = validate_table(raw, self.faults)
        body["name"] = stored(body["name"], "name", "name", self.faults)
        with self.lock:
            self._require_project()
            parent_id, types = body["parent_id"], body["types"]
            if "table_checks_scope_first" in self.faults:
                self._check_scope(body["scope_ids"])
            if parent_id not in self.elements:
                raise ApiError("PARENT_NOT_FOUND", "parent not found", {"parent_id": parent_id})
            self._refuse_protected(parent_id)                                                # G-019
            if not self.sysml and "table_without_sysml" not in self.faults:
                raise ApiError("REQUIRED_PROFILE_MISSING", "no SysML in this project", {"stereotype": types[0]})
            kind = self.elements[parent_id]["type"]
            if kind not in TABLE_PARENTS and "table_any_parent" not in self.faults:
                raise ApiError("INVALID_PARENT_FOR_TYPE", "a table cannot lie there", {"type": "Table", "parent_type": kind})
            self._check_scope(body["scope_ids"])
            columns = [] if "table_drops_columns" in self.faults else [TABLE_COLUMNS[c] for c in body["columns"]]
            if "table_sorts_columns" in self.faults:
                columns.sort()
            new_id = self._add("Diagram", body["name"], self.root_id if "table_in_the_root" in self.faults else parent_id)
            table = {"types": types[:1] if "table_one_type" in self.faults else types, "columns": [*TABLE_FIRST_COLUMNS, *columns],
                     "scope_ids": body["scope_ids"][:1] if "table_one_scope" in self.faults else body["scope_ids"]}
            self.diagrams[new_id] = {"type": "BDD" if "table_not_listed" in self.faults else TABLE_DIAGRAM_TYPE, "shapes": [], "paths": [], "table": table}
            table["made"] = self._table_rows(table)
            return _ok(self._table_view(new_id))

    def _check_scope(self, scope_ids: List[str]) -> None:
        for i, one in enumerate(scope_ids):
            if one not in self.elements and "table_any_scope" not in self.faults:
                raise ApiError("INVALID_VALUE", "no such element", {"name": f"scope_ids[{i}]", "reason": "not_found"})

    def get_table(self, diagram_id: str) -> Reply:
        with self.lock:
            return _ok(self._find_table(diagram_id))

    def _table_rows(self, table: Dict[str, Any]) -> List[Dict[str, Any]]:
        scope = [self.root_id] if "table_ignores_scope" in self.faults else [i for i in table["scope_ids"] if i in self.elements]
        under = [i for one in scope for i in (self.elements[one]["children"] if "table_rows_flat" in self.faults else self._subtree(one)[1:])]
        rows = []
        for element_id in dict.fromkeys(under):
            element = self.elements[element_id]
            if not set(table["types"]) & set(element["stereotypes"]):
                continue
            tags = self.tags.get(element_id, {}).get("Requirement", {})
            nothing = "" if "table_empty_is_text" in self.faults else None
            owner = {"element_ids": [element["parent_id"]]}
            if "table_owner_as_name" in self.faults:
                owner = self.elements[element["parent_id"]]["name"]
            cells = {"_NUMBER_": str(len(rows) + 1), "QPROP:Element:name": element["name"] or nothing, "QPROP:Element:owner": owner,
                     "QPROP:Element:Id": tags.get("Id") or nothing, "QPROP:Element:Text": tags.get("Text") or nothing}
            rows.append({"element_id": element_id, "cells": [cells[c] for c in table["columns"]]})
        return rows

    def get_table_rows(self, diagram_id: str) -> Reply:
        with self.lock:
            view = self._find_table(diagram_id)
            table = self.diagrams[diagram_id].get("table", {"types": [], "scope_ids": [], "columns": [], "made": []})
            rows = table["made"] if "table_stays_as_made" in self.faults else self._table_rows(table)
            return _ok({"id": diagram_id, "columns": view["columns"], "row_count": len(rows), "rows": rows})


PHASE12_ROUTES = [
    ("/api/v1/tables", {"POST": lambda m, p, raw: m.create_table(raw)}),
    ("/api/v1/tables/{id}", {"GET": lambda m, p, raw: m.get_table(p["id"])}),
    ("/api/v1/tables/{id}/rows", {"GET": lambda m, p, raw: m.get_table_rows(p["id"])}),
]
