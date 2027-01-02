"""Release 0.6, second part, of the fake: dependency matrices (contract 5.14.4 to 5.14.6, api_version 12).

That Cameo's own kind of matrix is made and filled while closed is LIVE (P-MTX-002). The fake has no matrices that a person set up
in Cameo, so it never answers NOT_READABLE: layer J tests that.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from contract_constants import MATRIX_KINDS, MATRIX_PARENTS, MATRIX_REQUEST_FIELDS, TABLE_SCOPES_MAX

from .common import ApiError, _invalid, _json_object, _ok, _required_string, stored
from .phase12 import _choices

MATRIX_FAULTS = (
    "matrix_in_the_root", "matrix_any_parent", "matrix_any_scope", "matrix_checks_scope_first", "matrix_without_sysml", "matrix_any_kind",
    "matrix_one_scope", "matrix_swaps_scopes", "matrix_scopes_exclude", "matrix_not_listed", "matrix_any_diagram", "matrix_turned",
    "matrix_cells_flat", "matrix_every_relationship", "matrix_first_relationship", "matrix_lists_empty_cells", "matrix_only_linked_rows",
    "matrix_ignores_scope", "matrix_stays_as_made",
)
Reply = Tuple[int, Dict[str, Any]]


def validate_matrix(raw: bytes, faults: frozenset) -> Dict[str, Any]:
    """CL-MTX-001 B6."""
    body = _json_object(raw, MATRIX_REQUEST_FIELDS)
    for field in ("name", "parent_id", "kind"):
        _required_string(body, field)
    if body["kind"] not in MATRIX_KINDS:
        if "matrix_any_kind" not in faults:
            raise _invalid("not_allowed", "kind")
        body["kind"] = "satisfy"
    for field in ("row_scope_ids", "column_scope_ids"):
        if field not in body:
            raise _invalid("missing", field)
        _choices(body, field, 1, TABLE_SCOPES_MAX)
    if "matrix_scopes_exclude" in faults and set(body["row_scope_ids"]) & set(body["column_scope_ids"]):
        raise _invalid("duplicate", "column_scope_ids")
    return body


class MatrixMixin:
    """Mixed into FakeModel. A matrix is a diagram whose entry also has the key "matrix"."""

    def _matrix_view(self, diagram_id: str) -> Dict[str, Any]:
        element, diagram = self.elements[diagram_id], self.diagrams[diagram_id]
        matrix = diagram.get("matrix", {"row_types": [], "column_types": [], "row_scope_ids": [], "column_scope_ids": []})
        scopes = {f: sorted(i for i in matrix[f] if i in self.elements) for f in ("row_scope_ids", "column_scope_ids")}
        return {"id": diagram_id, "name": element["name"], "parent_id": element["parent_id"], "type": diagram["type"],
                "row_types": matrix["row_types"], "column_types": matrix["column_types"], **scopes, "readable": True, "reasons": []}

    def _find_matrix(self, diagram_id: str) -> Dict[str, Any]:
        """CL-MTX-002 B2."""
        self._require_project()
        if diagram_id not in self.diagrams:
            raise ApiError("DIAGRAM_NOT_FOUND", "diagram not found", {"id": diagram_id})
        if "matrix" not in self.diagrams[diagram_id] and "matrix_any_diagram" not in self.faults:
            raise ApiError("UNSUPPORTED_TYPE", "this diagram is no matrix", {"type": self.diagrams[diagram_id]["type"]})
        return self._matrix_view(diagram_id)

    def create_matrix(self, raw: bytes) -> Reply:
        body = validate_matrix(raw, self.faults)
        body["name"] = stored(body["name"], "name", "name", self.faults)
        with self.lock:
            self._require_project()
            parent_id, kind = body["parent_id"], MATRIX_KINDS[body["kind"]]
            if "matrix_checks_scope_first" in self.faults:
                self._check_matrix_scopes(body)
            if parent_id not in self.elements:
                raise ApiError("PARENT_NOT_FOUND", "parent not found", {"parent_id": parent_id})
            self._refuse_protected(parent_id)                                                # G-019
            if not self.sysml and "matrix_without_sysml" not in self.faults:
                raise ApiError("REQUIRED_PROFILE_MISSING", "no SysML in this project", {"stereotype": kind["row_type"]})
            parent_type = self.elements[parent_id]["type"]
            if parent_type not in MATRIX_PARENTS and "matrix_any_parent" not in self.faults:
                raise ApiError("INVALID_PARENT_FOR_TYPE", "a matrix cannot lie there", {"type": "Matrix", "parent_type": parent_type})
            self._check_matrix_scopes(body)
            rows, columns = body["row_scope_ids"], body["column_scope_ids"]
            if "matrix_swaps_scopes" in self.faults:
                rows, columns = columns, rows
            if "matrix_one_scope" in self.faults:
                rows, columns = rows[:1], columns[:1]
            new_id = self._add("Diagram", body["name"], self.root_id if "matrix_in_the_root" in self.faults else parent_id)
            matrix = {"row_types": [kind["row_type"]], "column_types": [kind["column_type"]], "relationship": kind["relationship"],
                      "row_scope_ids": rows, "column_scope_ids": columns}
            self.diagrams[new_id] = {"type": "BDD" if "matrix_not_listed" in self.faults else kind["diagram_type"], "shapes": [], "paths": [], "matrix": matrix}
            matrix["made"] = self._matrix_cells(matrix)
            return _ok(self._matrix_view(new_id))

    def _check_matrix_scopes(self, body: Dict[str, Any]) -> None:
        for field in ("row_scope_ids", "column_scope_ids"):
            for i, one in enumerate(body[field]):
                if one not in self.elements and "matrix_any_scope" not in self.faults:
                    raise ApiError("INVALID_VALUE", "no such element", {"name": f"{field}[{i}]", "reason": "not_found"})

    def get_matrix(self, diagram_id: str) -> Reply:
        with self.lock:
            return _ok(self._find_matrix(diagram_id))

    def _matrix_side(self, matrix: Dict[str, Any], side: str) -> List[str]:
        scope = [self.root_id] if "matrix_ignores_scope" in self.faults else [i for i in matrix[f"{side}_scope_ids"] if i in self.elements]
        under = [i for one in scope for i in (self.elements[one]["children"] if "matrix_cells_flat" in self.faults else self._subtree(one)[1:])]
        return [i for i in dict.fromkeys(under) if set(matrix[f"{side}_types"]) & set(self.elements[i]["stereotypes"])]

    def _matrix_cells(self, matrix: Dict[str, Any]) -> Dict[str, Any]:
        rows, columns = self._matrix_side(matrix, "row"), self._matrix_side(matrix, "column")
        source, target = ("target_id", "source_id") if "matrix_turned" in self.faults else ("source_id", "target_id")
        cells = []
        for row in rows:
            for column in columns:
                found = sorted(i for i, r in self.relationships.items() if (r[source], r[target]) == (row, column)
                               and (r["type"] == matrix["relationship"] or "matrix_every_relationship" in self.faults))
                if found or "matrix_lists_empty_cells" in self.faults:
                    cells.append({"row_id": row, "column_id": column,
                                  "relationship_ids": found[:1] if "matrix_first_relationship" in self.faults else found})
        if "matrix_only_linked_rows" in self.faults:
            rows = [i for i in rows if any(c["row_id"] == i for c in cells)]
        return {"row_ids": rows, "column_ids": columns, "cell_count": len(cells), "cells": cells}

    def get_matrix_cells(self, diagram_id: str) -> Reply:
        with self.lock:
            self._find_matrix(diagram_id)
            matrix = self.diagrams[diagram_id].get("matrix")
            if matrix is None:
                return _ok({"id": diagram_id, "row_ids": [], "column_ids": [], "cell_count": 0, "cells": []})
            return _ok({"id": diagram_id, **(matrix["made"] if "matrix_stays_as_made" in self.faults else self._matrix_cells(matrix))})


MATRIX_ROUTES = [
    ("/api/v1/matrices", {"POST": lambda m, p, raw: m.create_matrix(raw)}),
    ("/api/v1/matrices/{id}", {"GET": lambda m, p, raw: m.get_matrix(p["id"])}),
    ("/api/v1/matrices/{id}/cells", {"GET": lambda m, p, raw: m.get_matrix_cells(p["id"])}),
]
