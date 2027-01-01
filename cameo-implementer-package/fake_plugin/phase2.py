"""Phase 2 of the fake: relationships and BDDs (contract Section 5.4, api_version 2).

The fake follows the contract's DECISIONs and what live probes showed, and answers 501 UNMODELED where only Cameo can
say, such as deleting a piece of a Composition between a Block and a plain Class. Its shape sizes are invented; no test
may rely on them.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional, Set, Tuple

from contract_constants import (ASSOCIATION_NAME, ASSOCIATION_TYPES, COORDINATE_MAX, DIAGRAM_ELEMENT_TYPES, DIAGRAM_PARENT_KINDS,
                                DIAGRAM_QUERY_FIELDS, DIAGRAM_REQUEST_FIELDS, DIAGRAM_TYPES_BY_API, DIRECTIONS,
                                ENDPOINT_TYPES, ENDS_V7, PATH_REQUEST_FIELDS_BY_API, QUERY_LIMIT_DEFAULT,
                                RELATIONSHIP_FIELDS_BY_API, RELATIONSHIP_QUERY_FIELDS, RELATIONSHIP_REQUEST_FIELDS_BY_API,
                                RELATIONSHIP_TYPES_BY_API, RELATED_ENDS, ENDS_V6, FLOW_TYPES, RUNNABLE_TEXT, SHAPE_REQUEST_FIELDS_BY_API, SIZE_MAX)

from .common import (ApiError, _check_paging, _decode_cursor, _encode_cursor, _invalid, _json_object, _new_id, _ok,
                     _optional_string, _required_string, _unmodeled, stored)
from .phase7 import _nullable_string, validate_new_ends

PHASE2_FAULTS = (
    "relate_in_suite",
    "any_endpoints", "allow_generalization_cycle", "composition_without_part", "blank_association_name",
    "reversed_directions", "hide_generalization_elsewhere", "bdd_without_profile", "ignore_position",
    "shape_twice", "any_element_on_bdd", "path_without_shapes", "path_reversed", "contents_omit_paths",
    "preview_erases_shapes", "delete_keeps_shapes", "refused_bdd_loads_sysml", "composition_delete_takes_block_part",
    "composition_delete_keeps_class_part",
)
DEFAULT_SIZE = (120, 60)   # invented

Reply = Tuple[int, Dict[str, Any]]


def validate_relationship(raw: bytes, api_version: int = 2, faults: frozenset = frozenset()) -> Dict[str, Any]:
    """CL-REL-001 B7, and CL-REL-005 B5 from version 6 on."""
    body = _json_object(raw, RELATIONSHIP_REQUEST_FIELDS_BY_API[api_version])
    for field in ("type", "source_id", "target_id"):
        _required_string(body, field)
    if body["type"] == "Composition":
        _required_string(body, "part_name")
    elif "part_name" in body:
        raise _invalid("not_allowed", "part_name")
    for field, allowed in (("end_name", body["type"] in ASSOCIATION_TYPES), ("name", body["type"] != "Generalization"),
                           ("guard", body["type"] in FLOW_TYPES)):
        if field in body and not allowed:
            raise _invalid("not_allowed", field)
        _optional_string(body, field)
    for field in ("part_name", "end_name", "name", "guard"):
        if field in body:
            body[field] = stored(body[field], field, "code" if field == "guard" else "name", faults)
    if api_version >= 7:
        validate_new_ends(body, faults)
    return body


def validate_relationship_query(raw: bytes) -> Dict[str, Any]:
    """CL-REL-002 B4."""
    body = _json_object(raw, RELATIONSHIP_QUERY_FIELDS)
    _required_string(body, "element_id")
    if "direction" in body:
        if not isinstance(body["direction"], str):
            raise _invalid("wrong_type", "direction")
        if body["direction"] not in DIRECTIONS:
            raise _invalid("not_allowed", "direction")
    _optional_string(body, "type")
    _check_paging(body)
    return body


def validate_diagram(raw: bytes) -> Dict[str, Any]:
    body = _json_object(raw, DIAGRAM_REQUEST_FIELDS)
    for field in DIAGRAM_REQUEST_FIELDS:
        _required_string(body, field)
    return body


def validate_diagram_query(raw: bytes) -> Dict[str, Any]:
    body = _json_object(raw, DIAGRAM_QUERY_FIELDS)
    _optional_string(body, "type")
    _check_paging(body)
    return body


def validate_shape(raw: bytes, api_version: int = 2) -> Dict[str, Any]:
    """CL-DGM-002 B6: element_id, x, y, then width and height, which come together or not at all."""
    body = _json_object(raw, SHAPE_REQUEST_FIELDS_BY_API[api_version])
    _required_string(body, "element_id")
    sized = "width" in body or "height" in body
    for field, low, high in (("x", 0, COORDINATE_MAX), ("y", 0, COORDINATE_MAX),
                             ("width", 1, SIZE_MAX), ("height", 1, SIZE_MAX)):
        if field in ("width", "height") and not sized:
            continue
        if field not in body:
            raise _invalid("missing", field)
        value = body[field]
        if isinstance(value, bool) or not isinstance(value, int):
            raise _invalid("wrong_type", field)
        if not low <= value <= high:
            raise _invalid("out_of_range", field)
    _nullable_string(body, "parent_shape_id")
    return body


def validate_path(raw: bytes, api_version: int = 2) -> Dict[str, Any]:
    body = _json_object(raw, PATH_REQUEST_FIELDS_BY_API[api_version])
    _required_string(body, "relationship_id")
    _nullable_string(body, "source_shape_id")
    _nullable_string(body, "target_shape_id")
    return body


class Phase2Mixin:
    """Mixed into FakeModel, which owns elements, relationships, diagrams, faults and the lock."""

    # -- helpers
    def _add(self, type_: str, name: Optional[str], parent_id: str) -> str:
        new_id = _new_id()
        self.elements[new_id] = {"type": type_, "name": name, "parent_id": parent_id, "stereotypes": [],
                                 "children": []}
        self.elements[parent_id]["children"].append(new_id)
        return new_id

    def _paged(self, items: List[Dict[str, Any]], body: Dict[str, Any], *bound_to: Any) -> Reply:
        """Paging as in CL-ELM-002 B8 and B9; items come sorted by ID."""
        key = hashlib.sha256(json.dumps(bound_to).encode("utf-8")).hexdigest()[:16]
        offset = 0 if body.get("cursor") is None else _decode_cursor(body["cursor"], key)
        end = offset + body.get("limit", QUERY_LIMIT_DEFAULT)
        items = sorted(items, key=lambda i: i["id"])
        return _ok({"items": items[offset:end], "next_cursor": _encode_cursor(end, key) if end < len(items) else None})

    # -- CL-REL-001
    def _relationship(self, rel_id: str) -> Dict[str, Any]:
        r, e = self.relationships[rel_id], self.elements[rel_id]
        guard = self.transitions[rel_id]["guard"] if r["type"] == "Transition" else self.properties.get(rel_id, {}).get("guard")
        whole = {"id": rel_id, "type": r["type"], "name": e["name"], "parent_id": e["parent_id"],
                 "source_id": r["source_id"], "target_id": r["target_id"], "part_property_id": r["part_property_id"],
                 "target_end_id": r.get("target_end_id", r["part_property_id"]), "guard": guard,
                 **{f: r.get(f) for f in ("source_part_id", "target_part_id", "conveyed_ids", "connector_id")}}
        return {field: whole[field] for field in RELATIONSHIP_FIELDS_BY_API[self.api_version]}

    def _specializes(self, element_id: str, ancestor_id: str) -> bool:
        """element_id is ancestor_id, or inherits from it."""
        seen, todo = set(), [element_id]
        while todo:
            current = todo.pop()
            if current == ancestor_id:
                return True
            if current not in seen:
                seen.add(current)
                todo += [r["target_id"] for r in self.relationships.values()
                         if r["type"] == "Generalization" and r["source_id"] == current]
        return False

    def _nearest_package(self, element_id: str) -> str:
        while self.elements[element_id]["type"] not in ("Package", "Profile", "Model"):
            element_id = self.elements[element_id]["parent_id"]
        return element_id

    def create_relationship(self, raw: bytes) -> Reply:
        body = validate_relationship(raw, self.api_version, self.faults)
        with self.lock:
            self._require_project()
            self._require_switch(RUNNABLE_TEXT, "guard" in body and "flow_guard_is_free" not in self.faults)
            kind, source_id, target_id = body["type"], body["source_id"], body["target_id"]
            if kind not in RELATIONSHIP_TYPES_BY_API[self.api_version]:
                raise ApiError("UNSUPPORTED_TYPE", f"unsupported relationship type {kind!r}", {"type": kind})
            source, target = self._find(source_id), self._find(target_id)
            if "relate_in_suite" not in self.faults:
                self._refuse_protected(source_id)                                          # G-019
            details = {"type": kind, "source_type": source["type"], "target_type": target["type"]}
            made = None
            if kind == "Transition":                                                       # Phase 3, CL-STM-001 B1
                made = self._create_transition(source_id, target_id, details)
            elif kind in RELATED_ENDS:                                                     # Phase 5, CL-REL-003, -004
                made = self._create_related(kind, source_id, target_id, details)
            elif kind in ENDS_V6:                                                          # Release 0.2, CL-REL-005, -006
                made = self._create_v6(kind, source_id, target_id, details, body.get("end_name"))
            elif kind in ENDS_V7:                                                          # Release 0.3, CL-REL-008, -009
                made = self._create_v7(kind, source_id, target_id, details, body)
            if made is not None:
                return _ok(self._relationship(self._finish(made, body)))
            if "any_endpoints" not in self.faults and (
                    source["type"] != target["type"] or source["type"] not in ENDPOINT_TYPES[kind]):
                raise ApiError("INVALID_ENDPOINTS", "these ends cannot be related", {**details, "reason": "type"})
            if kind == "Generalization":
                if self._specializes(target_id, source_id) and "allow_generalization_cycle" not in self.faults:
                    raise ApiError("INVALID_ENDPOINTS", "would create a cycle", {**details, "reason": "cycle"})
                rel_id, part_id = self._add("Generalization", None, source_id), None       # B2
            else:                                                                          # B3
                whole_end = source["name"][:1].lower() + source["name"][1:]
                name = ASSOCIATION_NAME.format(whole_end=whole_end, part=body["part_name"])
                rel_id = self._add("Association", "" if "blank_association_name" in self.faults else name,
                                   self._nearest_package(source_id))
                self._add("Property", whole_end, rel_id)
                part_owner = rel_id if "composition_without_part" in self.faults else source_id
                part_id = self._add("Property", body["part_name"], part_owner)
                self.properties[part_id] = {"type_id": target_id, "aggregation": "composite"}
            self.relationships[rel_id] = {"type": kind, "source_id": source_id, "target_id": target_id,
                                          "part_property_id": part_id}
            return _ok(self._relationship(self._finish(rel_id, body)))

    def _finish(self, rel_id: str, body: Dict[str, Any]) -> str:
        """CL-REL-005 B4: the client's own name, and the guard of a flow."""
        if "name" in body and "ignores_given_name" not in self.faults:
            self.elements[rel_id]["name"] = body["name"]
        if "guard" in body and "ignores_flow_guard" not in self.faults:
            self.properties[rel_id] = {"guard": body["guard"]}
        return rel_id

    # -- CL-REL-002
    def query_relationships(self, raw: bytes) -> Reply:
        body = validate_relationship_query(raw)
        with self.lock:
            self._require_project()
            element_id, direction = body["element_id"], body.get("direction", "both")
            self._find(element_id)
            if "reversed_directions" in self.faults:
                direction = {"in": "out", "out": "in"}.get(direction, direction)
            parts = "connector_not_found_from_part" not in self.faults                     # CL-REL-008 B4
            at = lambda r, end: element_id in (r[f"{end}_id"], parts and r.get(f"{end}_part_id"))  # noqa: E731
            hits = [self._relationship(i) for i, r in self.relationships.items()
                    if (direction != "in" and at(r, "source") or direction != "out" and at(r, "target"))
                    and body.get("type", r["type"]) == r["type"]]
            return self._paged(hits, body, "relationships", element_id, body.get("direction", "both"), body.get("type"))

    # -- CL-ELM-003 B3 and B9: what a delete takes besides the target's own tree
    def _doomed_elsewhere(self, tree: List[str]) -> List[str]:
        doomed, extra = set(tree), []
        for rel_id, r in sorted(self.relationships.items()):
            touched = {r["source_id"], r["target_id"], r["part_property_id"], r.get("target_end_id"), rel_id,
                       r.get("source_part_id"), r.get("target_part_id")} & doomed
            if not touched:
                continue
            if r["type"] == "Composition" or r["type"] in ASSOCIATION_TYPES:
                extra += [i for i in self._composition_pieces(rel_id, r, doomed) if i not in doomed and i not in extra]
            elif r["type"] == "Transition" or r["type"] in RELATED_ENDS or r["type"] in ENDS_V6 or r["type"] in ENDS_V7:
                if rel_id not in doomed and "hide_related_elsewhere" not in self.faults:
                    extra.append(rel_id)
            elif rel_id not in doomed and "hide_generalization_elsewhere" not in self.faults:
                extra.append(rel_id)
        extra.sort()                                           # B9
        extra += self._flows_with_their_connector(doomed | set(extra))
        doomed |= set(extra)
        if self._referenced(doomed):
            raise _unmodeled("CL-ELM-003 B3")                  # triggers and other references to a deleted element
        return extra

    def _composition_pieces(self, rel_id: str, r: Dict[str, Any], doomed: Set[str]) -> List[str]:
        """The Association goes with any piece, and so does the source's end, but for the part of a Block when that is a Block
        or an InterfaceBlock (P-REL-008, P-REL-010, P-REL-012)."""
        whole, typed_by = (self.elements[r[end]]["type"] for end in ("source_id", "target_id"))
        part = r["part_property_id"] or r["target_end_id"]
        if self.elements.get(part, {}).get("parent_id") == rel_id:
            return self._subtree(rel_id)                       # an Association owns both its ends
        composition = r["type"] == "Composition"
        if composition and whole == "InterfaceBlock" and part not in doomed:
            raise _unmodeled("CL-ELM-003 B3")                  # not tried
        takes_part = not (composition and whole == "Block" and typed_by in ("Block", "InterfaceBlock"))
        if "composition_delete_keeps_class_part" in self.faults and composition and "Block" not in (whole, typed_by):
            takes_part = False
        if "mixed_composition_keeps_its_part" in self.faults and composition and whole != typed_by:
            takes_part = False
        if "directed_delete_keeps_block_end" in self.faults and not composition and whole == typed_by == "Block":
            takes_part = False
        takes_part = takes_part or "composition_delete_takes_block_part" in self.faults
        return self._subtree(rel_id) + (self._subtree(part) if takes_part and part not in doomed else [])

    def _erase(self, doomed: List[str]) -> None:
        """CL-DGM-004 B4: the shapes of deleted elements, and the paths attached to them, go from every diagram."""
        for d in self.diagrams.values():
            gone = self._inside(d, [s["id"] for s in d["shapes"] if s["element_id"] in doomed])
            d["shapes"] = [s for s in d["shapes"] if s["id"] not in gone]
            left = {s["id"] for s in d["shapes"]}
            d["paths"] = [p for p in d["paths"] if p["relationship_id"] not in doomed
                          and {p["source_shape_id"], p["target_shape_id"]} <= left | {None}]

    # -- CL-DGM-001
    def _diagram(self, diagram_id: str) -> Dict[str, Any]:
        e = self.elements[diagram_id]
        return {"id": diagram_id, "type": self.diagrams[diagram_id]["type"], "name": e["name"],
                "parent_id": e["parent_id"]}

    def _find_diagram(self, diagram_id: str) -> Dict[str, Any]:
        if diagram_id not in self.diagrams:
            raise ApiError("DIAGRAM_NOT_FOUND", "diagram not found", {"id": diagram_id})
        return self.diagrams[diagram_id]

    def create_diagram(self, raw: bytes) -> Reply:
        body = validate_diagram(raw)
        body["name"] = stored(body["name"], "name", "name", self.faults)
        with self.lock:
            self._require_project()
            kind, parent_id = body["type"], body["parent_id"]
            if kind not in DIAGRAM_TYPES_BY_API[self.api_version]:
                raise ApiError("UNSUPPORTED_TYPE", f"unsupported diagram type {kind!r}", {"type": kind})
            if parent_id not in self.elements:
                raise ApiError("PARENT_NOT_FOUND", "parent not found", {"parent_id": parent_id})
            self._refuse_protected(parent_id)                                              # G-019
            if kind != "BDD":                                                              # Release 0.3, CL-DGM-010
                self._check_owner(kind, parent_id)
                if "ibd_makes_a_class" in self.faults and kind == "IBD" and self.elements[parent_id]["type"] == "Package":
                    parent_id = self._add("Class", body["name"], parent_id)       # what Cameo does (P-DGM-017)
                if "activity_makes_an_owner" in self.faults and kind == "ActivityDiagram" and self.elements[parent_id]["type"] != "Activity":
                    parent_id = self._add("Activity", body["name"], parent_id)
            elif not self.sysml and "bdd_without_profile" not in self.faults:
                self.sysml = "refused_bdd_loads_sysml" in self.faults                      # what calling Cameo first does
                raise ApiError("REQUIRED_PROFILE_MISSING", "a BDD needs the SysML profile", {"diagram_type": kind})
            if kind == "BDD" and self.elements[parent_id]["type"] not in DIAGRAM_PARENT_KINDS:
                raise _unmodeled("CL-DGM-001 B3")
            diagram_id = self._add("Diagram", body["name"], parent_id)
            self.diagrams[diagram_id] = {"type": kind, "shapes": [], "paths": []}
            return _ok(self._diagram(diagram_id))

    def query_diagrams(self, raw: bytes) -> Reply:
        body = validate_diagram_query(raw)
        with self.lock:
            self._require_project()
            hits = [self._diagram(i) for i, d in self.diagrams.items() if body.get("type", d["type"]) == d["type"]]
            return self._paged(hits, body, "diagrams", body.get("type"))

    # -- CL-DGM-002
    @staticmethod
    def _shape_of(diagram: Dict[str, Any], element_id: str) -> Optional[Dict[str, Any]]:
        return next((s for s in diagram["shapes"] if s["element_id"] == element_id), None)

    def _already(self, element_id: str, presentation_id: str) -> ApiError:
        return ApiError("ALREADY_ON_DIAGRAM", "already on this diagram",
                        {"element_id": element_id, "presentation_id": presentation_id})

    def add_shape(self, diagram_id: str, raw: bytes) -> Reply:
        body = validate_shape(raw, self.api_version)
        with self.lock:
            self._require_project()
            diagram, element_id = self._find_diagram(diagram_id), body["element_id"]
            element = self._find(element_id)
            parent_shape_id = body.get("parent_shape_id")
            if self.api_version >= 7 and "any_element_on_bdd" not in self.faults:          # CL-DGM-011
                self._check_element(diagram, element)
                self._check_place(diagram_id, element_id, self._outer(diagram, parent_shape_id), body["x"], body["y"])
            elif element["type"] not in DIAGRAM_ELEMENT_TYPES[diagram["type"]] and "any_element_on_bdd" not in self.faults:
                raise self._not_allowed(element, diagram)
            existing = self._same(diagram, element_id, parent_shape_id) if self.api_version >= 7 else self._shape_of(diagram, element_id)
            if existing and "shape_twice" not in self.faults:
                raise self._already(element_id, existing["id"])
            x, y = (100, 100) if "ignore_position" in self.faults else (body["x"], body["y"])
            shape = {"id": _new_id(), "element_id": element_id, "x": x, "y": y,
                     "width": body.get("width", DEFAULT_SIZE[0]), "height": body.get("height", DEFAULT_SIZE[1]),
                     "parent_shape_id": parent_shape_id}
            diagram["shapes"].append(shape)
            return _ok(self._shape_view(shape))

    @staticmethod
    def _not_allowed(element: Dict[str, Any], diagram: Dict[str, Any]) -> ApiError:
        return ApiError("ELEMENT_NOT_ALLOWED_ON_DIAGRAM", "this element cannot be shown there",
                        {"element_type": element["type"], "diagram_type": diagram["type"]})

    # -- CL-DGM-003
    def add_path(self, diagram_id: str, raw: bytes) -> Reply:
        body = validate_path(raw, self.api_version)
        with self.lock:
            self._require_project()
            diagram, rel_id = self._find_diagram(diagram_id), body["relationship_id"]
            element = self._find(rel_id)
            if rel_id not in self.relationships:
                raise self._not_allowed(element, diagram)
            existing = next((p for p in diagram["paths"] if p["relationship_id"] == rel_id), None)
            if existing:
                raise self._already(rel_id, existing["id"])
            ends = []
            precise = self.api_version >= 7 and {self.elements[self.relationships[rel_id][f]]["type"] for f in ("source_id", "target_id")} & {"Property", "Port"}
            if self.api_version >= 7:
                self._check_drawable(rel_id)
            if precise or body.get("source_shape_id") or body.get("target_shape_id"):
                ends = self._ends_of_path(diagram, rel_id, body)
            for field in ("source_id", "target_id") if not ends else ():
                end_id = self.relationships[rel_id][field]
                shape = self._shape_of(diagram, end_id)
                if shape is None and "path_without_shapes" not in self.faults:
                    raise ApiError("ENDPOINT_NOT_ON_DIAGRAM", "an end has no shape", {"element_id": end_id})
                ends.append(shape["id"] if shape else None)
            if "path_reversed" in self.faults:
                ends.reverse()
            path = {"id": _new_id(), "relationship_id": rel_id, "source_shape_id": ends[0], "target_shape_id": ends[1]}
            if self.api_version >= 4:
                path["points"] = []                            # 5.6; where Cameo bends a new path is its own choice
            diagram["paths"].append(path)
            return _ok(dict(path))

    # -- CL-DGM-004
    def _contents(self, diagram_id: str) -> Dict[str, Any]:
        diagram = self.diagrams[diagram_id]
        paths = [] if "contents_omit_paths" in self.faults else diagram["paths"]
        return {**self._diagram(diagram_id),
                "shapes": sorted((self._shape_view(s) for s in self._listed(diagram)), key=lambda s: s["id"]),
                "paths": sorted((dict(p) for p in paths), key=lambda p: p["id"])}

    def get_diagram(self, diagram_id: str) -> Reply:
        self._require_project()
        with self.lock:
            self._find_diagram(diagram_id)
            return _ok(self._contents(diagram_id))


PHASE2_ROUTES = [
    ("/api/v1/relationships", {"POST": lambda m, p, raw: m.create_relationship(raw)}),
    ("/api/v1/relationships/query", {"POST": lambda m, p, raw: m.query_relationships(raw)}),
    ("/api/v1/diagrams", {"POST": lambda m, p, raw: m.create_diagram(raw)}),
    ("/api/v1/diagrams/query", {"POST": lambda m, p, raw: m.query_diagrams(raw)}),
    ("/api/v1/diagrams/{id}", {"GET": lambda m, p, raw: m.get_diagram(p["id"])}),
    ("/api/v1/diagrams/{id}/shapes", {"POST": lambda m, p, raw: m.add_shape(p["id"], raw)}),
    ("/api/v1/diagrams/{id}/paths", {"POST": lambda m, p, raw: m.add_path(p["id"], raw)}),
]
