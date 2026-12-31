"""Release 0.3 of the fake: structure diagrams, shapes inside shapes, connectors and item flows (contract 5.9, api_version 7).

What Cameo itself does here was seen live on 2026-12-30 (P-DGM-026 to -029, P-REL-013 to -015).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

from contract_constants import (CONNECTOR_REQUEST_FIELDS, CONTEXT_TYPES, CONVEYED_MAX, CONVEYED_TYPES, COORDINATE_MAX, DIAGRAM_PARENTS_V8 as DIAGRAM_PARENTS,
                                ENDS_V7, FLOW_REQUEST_FIELDS, INFORMATION_TYPES, INSIDE_DIAGRAMS, RELATED_NAME, REPARENT_FIELDS,
                                SHOWN_DIRECTLY_V8 as SHOWN_DIRECTLY, SHOWN_INSIDE_V8 as SHOWN_INSIDE, SYSML_DIAGRAM_TYPES_V8 as SYSML_DIAGRAM_TYPES)

from .common import ApiError, _integer, _invalid, _json_object, _new_id, _ok, _optional_string, _required_string

PHASE7_FAULTS = (
    "ibd_in_package", "ibd_makes_a_class", "ibd_without_profile", "shows_anything", "nests_anything", "nests_by_type_only",
    "ignores_inheritance", "part_twice_in_parent", "part_once_per_diagram", "hides_nested_shapes", "parent_not_reported",
    "nested_outside", "move_out_of_the_outer", "move_leaves_the_inside", "remove_leaves_the_inside", "guesses_the_shape", "any_shape_for_an_end",
    "reparent_moves_element", "reparent_in_a_circle", "reparent_leaves_the_inside", "reparent_ignores_place", "connector_in_package",
    "connector_anywhere", "connector_loses_part", "connector_not_found_from_part", "conveys_nothing", "conveys_anything",
    "item_flow_is_information_flow", "flow_off_its_connector", "refuses_a_flow_on_a_connector",
    "flow_goes_with_its_connector", "flow_keeps_what_is_gone",
)
FEATURES = ("Property", "Port")
Reply = Tuple[int, Dict[str, Any]]


def _nullable_string(body: Dict[str, Any], field: str) -> None:
    if body.get(field) is not None:
        _optional_string(body, field)


def validate_new_ends(body: Dict[str, Any], faults: frozenset) -> None:
    """CL-REL-008 B5 and CL-REL-009 B6, after CL-REL-005 B5."""
    connector, flow = body["type"] == "Connector", body["type"] in INFORMATION_TYPES
    for field in CONNECTOR_REQUEST_FIELDS:
        if field in body and not connector:
            raise _invalid("not_allowed", field)
        if field == "context_id" and connector and field not in body:
            raise _invalid("missing", field)
        _optional_string(body, field)
    if "conveyed_ids" in body and not flow:
        raise _invalid("not_allowed", "conveyed_ids")
    if flow and not ("conveys_nothing" in faults and not body.get("conveyed_ids")):
        if "conveyed_ids" not in body:
            raise _invalid("missing", "conveyed_ids")
        ids = body["conveyed_ids"]
        if not isinstance(ids, list):
            raise _invalid("wrong_type", "conveyed_ids")
        if not 1 <= len(ids) <= CONVEYED_MAX:
            raise _invalid("out_of_range", "conveyed_ids")
        for i, one in enumerate(ids):
            if not isinstance(one, str):
                raise _invalid("wrong_type", f"conveyed_ids[{i}]")
            if not one.strip():
                raise _invalid("blank", f"conveyed_ids[{i}]")
        for i, one in enumerate(ids):
            if one in ids[:i]:
                raise _invalid("duplicate", f"conveyed_ids[{i}]")
    if "connector_id" in body and not flow:
        raise _invalid("not_allowed", "connector_id")
    _optional_string(body, "connector_id")


def validate_reparent(raw: bytes) -> Dict[str, Any]:
    """CL-DGM-012."""
    body = _json_object(raw, REPARENT_FIELDS)
    _required_string(body, "shape_id")
    if "parent_shape_id" not in body:
        raise _invalid("missing", "parent_shape_id")
    _nullable_string(body, "parent_shape_id")
    for field in ("x", "y"):
        if field not in body:
            raise _invalid("missing", field)
        _integer(body, field, 0, COORDINATE_MAX)
    return body


class Phase7Mixin:
    """Mixed into FakeModel."""

    # -- what the model says: is one thing in another?
    def _generals(self, element_id: str) -> List[str]:
        """The element and everything it inherits from."""
        found, todo = [], [element_id]
        while todo:
            current = todo.pop()
            if current not in found:
                found.append(current)
                if "ignores_inheritance" not in self.faults:
                    todo += [r["target_id"] for r in self.relationships.values()
                             if r["type"] == "Generalization" and r["source_id"] == current]
        return found

    def _has_feature(self, classifier_id: Optional[str], feature_id: str) -> bool:
        return classifier_id is not None and self.elements[feature_id]["parent_id"] in self._generals(classifier_id)

    def _type_of(self, feature_id: str) -> Optional[str]:
        return self.properties.get(feature_id, {}).get("type_id")

    # -- CL-DGM-010
    def _check_owner(self, kind: str, parent_id: str) -> None:
        if not self.sysml and kind in SYSML_DIAGRAM_TYPES and not {"ibd_without_profile", "behavior_without_profile"} & self.faults:
            raise ApiError("REQUIRED_PROFILE_MISSING", f"{kind} needs the SysML profile", {"diagram_type": kind})
        parent_type = self.elements[parent_id]["type"]
        if parent_type not in DIAGRAM_PARENTS[kind] and "ibd_in_package" not in self.faults and "ibd_makes_a_class" not in self.faults \
                and not (kind == "ActivityDiagram" and "activity_makes_an_owner" in self.faults):
            raise ApiError("INVALID_PARENT_FOR_TYPE", f"a {kind} does not belong there", {"type": kind, "parent_type": parent_type})

    # -- CL-DGM-011
    def _shape_view(self, shape: Dict[str, Any]) -> Dict[str, Any]:
        view = {k: v for k, v in shape.items() if k != "parent_shape_id"}
        if self.api_version >= 7:
            view["parent_shape_id"] = None if "parent_not_reported" in self.faults else shape["parent_shape_id"]
        return view

    def _listed(self, diagram: Dict[str, Any]) -> List[Dict[str, Any]]:
        return [s for s in diagram["shapes"] if s["parent_shape_id"] is None or "hides_nested_shapes" not in self.faults]

    @staticmethod
    def _inside(diagram: Dict[str, Any], shape_ids: List[str]) -> List[str]:
        """These shapes and all that lie inside them."""
        found = list(shape_ids)
        for one in found:
            found += [s["id"] for s in diagram["shapes"] if s["parent_shape_id"] == one and s["id"] not in found]
        return found

    def _outer(self, diagram: Dict[str, Any], parent_shape_id: Optional[str]) -> Optional[Dict[str, Any]]:
        if parent_shape_id is None:
            return None
        for item in diagram["shapes"] + diagram["paths"]:
            if item["id"] == parent_shape_id:
                return item
        raise ApiError("PRESENTATION_NOT_FOUND", "not on this diagram", {"presentation_id": parent_shape_id})

    def _check_place(self, diagram_id: str, element_id: str, outer: Optional[Dict[str, Any]], x: int, y: int) -> None:
        """B2: the drawing may only say what the model says."""
        diagram, kind = self.diagrams[diagram_id], self.elements[element_id]["type"]

        def refuse(reason: str) -> ApiError:
            return ApiError("INVALID_SHAPE_PARENT", "the shape does not belong there",
                            {"parent_shape_id": outer and outer["id"], "reason": reason})
        if "nests_anything" in self.faults:
            return
        if outer is None:
            if kind not in SHOWN_DIRECTLY[diagram["type"]] and "shows_anything" not in self.faults:
                raise refuse("type")
            if diagram["type"] in INSIDE_DIAGRAMS and kind in FEATURES and "nests_by_type_only" not in self.faults \
                    and not self._has_feature(self.elements[diagram_id]["parent_id"], element_id):
                raise refuse("not_inside")
            return
        holder = outer.get("element_id")
        holder_type = holder and self.elements[holder]["type"]
        if kind not in SHOWN_INSIDE.get(diagram["type"], {}).get(holder_type, ()):
            raise refuse("type")
        if kind in FEATURES:
            fits = self._has_feature(self._type_of(holder) if holder_type == "Property" else holder, element_id)
        else:
            fits = self.elements[element_id]["parent_id"] == holder
        if not fits and "nests_by_type_only" not in self.faults:
            raise refuse("not_inside")
        within = outer["x"] <= x < outer["x"] + outer["width"] and outer["y"] <= y < outer["y"] + outer["height"]
        if not within and kind != "Port" and "nested_outside" not in self.faults:
            raise refuse("outside")

    def _check_element(self, diagram: Dict[str, Any], element: Dict[str, Any]) -> None:
        kinds = set(SHOWN_DIRECTLY[diagram["type"]]).union(*SHOWN_INSIDE.get(diagram["type"], {}).values())
        if element["type"] not in kinds and "shows_anything" not in self.faults:
            raise self._not_allowed(element, diagram)

    def _same(self, diagram: Dict[str, Any], element_id: str, parent_shape_id: Optional[str]) -> Optional[Dict[str, Any]]:
        """B3: a part or a port once in each place, everything else once on the diagram."""
        for s in diagram["shapes"]:
            per_place = self.elements[element_id]["type"] in FEATURES and "part_once_per_diagram" not in self.faults
            if s["element_id"] == element_id and (not per_place or s["parent_shape_id"] == parent_shape_id):
                return s if not (per_place and "part_twice_in_parent" in self.faults) else None
        return None

    def _ends_of_path(self, diagram: Dict[str, Any], rel_id: str, body: Dict[str, Any]) -> List[str]:
        """B6: the shapes a path joins; a guess is never made."""
        r, ends = self.relationships[rel_id], []
        by_id = {s["id"]: s for s in diagram["shapes"]}
        for end in ("source", "target"):
            element_id, part_id, field = r[f"{end}_id"], r.get(f"{end}_part_id"), f"{end}_shape_id"
            given = body.get(field)
            if given is not None and given not in by_id:
                raise ApiError("PRESENTATION_NOT_FOUND", "no such shape on this diagram", {"presentation_id": given})
            fitting = [s for s in diagram["shapes"] if s["element_id"] == element_id and (
                part_id is None or s["parent_shape_id"] and by_id[s["parent_shape_id"]]["element_id"] == part_id)]
            if not fitting:
                raise ApiError("ENDPOINT_NOT_ON_DIAGRAM", "an end has no shape", {"element_id": element_id})
            if given is not None:
                if given not in [s["id"] for s in fitting] and "any_shape_for_an_end" not in self.faults:
                    raise ApiError("INVALID_VALUE", "that shape does not show this end", {"name": field, "reason": "wrong_element"})
                ends.append(given)
                continue
            if len(fitting) > 1 and "guesses_the_shape" not in self.faults:
                raise ApiError("AMBIGUOUS_SHAPE", "several shapes show this end; name one",
                               {"field": field, "shape_ids": sorted(s["id"] for s in fitting)})
            ends.append(fitting[0]["id"])
        return ends

    def _carry(self, diagram: Dict[str, Any], shape: Dict[str, Any], dx: int, dy: int) -> None:
        """B5: what lies inside a shape goes along with it."""
        inside = self._inside(diagram, [shape["id"]])[1:]
        for s in diagram["shapes"]:
            if s["id"] in inside:
                s.update(x=max(0, s["x"] + dx), y=max(0, s["y"] + dy))

    def _still_inside(self, diagram: Dict[str, Any], moved: List[str], before: List[Dict[str, Any]]) -> None:
        """B5: a move never takes a shape out of the one it lies in; that is what reparenting is for."""
        by_id = {s["id"]: s for s in diagram["shapes"]}
        for one in moved:
            s = by_id.get(one)
            outer = s and by_id.get(s["parent_shape_id"])
            if not outer or self.elements[s["element_id"]]["type"] in ("Port", "InputPin", "OutputPin") or "move_out_of_the_outer" in self.faults:
                continue
            if not (outer["x"] <= s["x"] < outer["x"] + outer["width"] and outer["y"] <= s["y"] < outer["y"] + outer["height"]):
                for shape, old in zip(diagram["shapes"], before):
                    shape.update(old)
                raise ApiError("INVALID_SHAPE_PARENT", "the shape would leave the one it lies in", {"parent_shape_id": outer["id"], "reason": "outside"})

    # -- CL-DGM-012
    def reparent(self, diagram_id: str, raw: bytes) -> Reply:
        body = validate_reparent(raw)
        with self.lock:
            diagram = self._editable(diagram_id)
            kind, shape = self._presentation(diagram, body["shape_id"])
            if kind != "shape":
                raise ApiError("NOT_APPLICABLE", "a path has no outer shape", {"type": "path", "name": "parent_shape_id"})
            self._refuse_lanes([shape], "parent_shape_id")                              # CL-DGM-015 B4
            element_id, outer = shape["element_id"], self._outer(diagram, body["parent_shape_id"])
            self._keeps_its_subject(diagram, shape, body["parent_shape_id"])             # CL-DGM-014 B5
            if outer and outer["id"] in self._inside(diagram, [shape["id"]]):
                if "reparent_in_a_circle" not in self.faults:
                    raise ApiError("INVALID_SHAPE_PARENT", "a shape cannot lie in itself", {"parent_shape_id": outer["id"], "reason": "cycle"})
                return _ok(self._contents(diagram_id))
            self._check_place(diagram_id, element_id, outer, body["x"], body["y"])
            same = self._same(diagram, element_id, body["parent_shape_id"])
            if same and same["id"] != shape["id"]:
                raise self._already(element_id, same["id"])
            if "reparent_ignores_place" not in self.faults:
                if "reparent_leaves_the_inside" not in self.faults:
                    self._carry(diagram, shape, body["x"] - shape["x"], body["y"] - shape["y"])
                shape.update(x=body["x"], y=body["y"])
            shape["parent_shape_id"] = body["parent_shape_id"]
            if "reparent_moves_element" in self.faults:                 # what Cameo does unless it is told not to
                self._remove_child(element_id)
                self.elements[element_id]["parent_id"] = self.root_id
                self.elements[self.root_id]["children"].append(element_id)
            return _ok(self._contents(diagram_id))

    def _remove_child(self, element_id: str) -> None:
        self.elements[self.elements[element_id]["parent_id"]]["children"].remove(element_id)

    # -- CL-REL-008 and -009
    def _referred(self, name: str, element_id: Any, types: Any) -> str:
        if element_id not in self.elements:
            raise ApiError("INVALID_VALUE", "no such element", {"name": name, "reason": "not_found"})
        if self.elements[element_id]["type"] not in types:
            raise ApiError("INVALID_VALUE", "not that kind of element", {"name": name, "reason": "wrong_element_type"})
        return element_id

    def _create_v7(self, kind: str, source_id: str, target_id: str, details: Dict[str, Any], body: Dict[str, Any]) -> str:
        source, target = self.elements[source_id], self.elements[target_id]
        refuse = lambda reason: ApiError("INVALID_ENDPOINTS", "these ends cannot be joined", {**details, "reason": reason})  # noqa: E731
        values: Dict[str, Any] = {"part_property_id": None, "source_part_id": None, "target_part_id": None, "conveyed_ids": None,
                                  "connector_id": None}
        sources, targets = ENDS_V7[kind]
        name = RELATED_NAME.format(source=source["name"], target=target["name"])
        if kind == "Connector":
            context = self._referred("context_id", body["context_id"], CONTEXT_TYPES)
            self._refuse_protected(context)
            for field in ("source_part_id", "target_part_id"):
                if field in body:
                    values[field] = self._referred(field, body[field], ("Property",))
            if source["type"] not in sources or target["type"] not in targets:
                raise refuse("type")
            for role, part in ((source_id, values["source_part_id"]), (target_id, values["target_part_id"])):
                if "connector_anywhere" in self.faults:
                    break
                if not self._has_feature(context, part or role):
                    raise refuse("not_in_context")
                if part and not self._has_feature(self._type_of(part), role):
                    raise refuse("not_in_part")
            if (source_id, values["source_part_id"]) == (target_id, values["target_part_id"]):
                raise refuse("cycle")
            if "connector_loses_part" in self.faults:
                values.update(source_part_id=None, target_part_id=None)
            home = self._nearest_package(source_id) if "connector_in_package" in self.faults else context
            rel_id = self._add("Connector", name, home)
        else:
            if kind == "ItemFlow" and not self.sysml:
                raise ApiError("REQUIRED_PROFILE_MISSING", "an ItemFlow needs the SysML profile", {"stereotype": kind})
            for i, one in enumerate(body.get("conveyed_ids", ())):
                self._referred(f"conveyed_ids[{i}]", one, CONVEYED_TYPES if "conveys_anything" not in self.faults else {self.elements.get(one, {}).get("type")})
            if "connector_id" in body:
                self._referred("connector_id", body["connector_id"], ("Connector",))
            if source["type"] not in sources or target["type"] not in targets:
                raise refuse("type")
            if source_id == target_id:
                raise refuse("cycle")
            if "connector_id" in body and "flow_off_its_connector" not in self.faults:
                joined = self.relationships[body["connector_id"]]
                if {source_id, target_id} != {joined["source_id"], joined["target_id"]}:
                    raise refuse("not_at_connector")
            values.update(conveyed_ids=sorted(body.get("conveyed_ids", ())), connector_id=body.get("connector_id"))
            rel_id = self._add("InformationFlow", name, self._nearest_package(source_id))
            if kind == "ItemFlow":
                self.elements[rel_id]["stereotypes"].append("ItemFlow")
                kind = "InformationFlow" if "item_flow_is_information_flow" in self.faults else kind
        self.relationships[rel_id] = {"type": kind, "source_id": source_id, "target_id": target_id, "target_end_id": None, **values}
        return rel_id

    def _flows_with_their_connector(self, doomed: Set[str]) -> List[str]:
        """A mistake: a flow stays when only its connector goes (CL-REL-009 B7)."""
        if "flow_goes_with_its_connector" not in self.faults:
            return []
        return [i for i, r in sorted(self.relationships.items()) if i not in doomed and r.get("connector_id") in doomed]

    def _loosen_flows(self, doomed: Set[str]) -> None:
        """CL-REL-009 B7: a flow that stays forgets the connector and the conveyed types that went."""
        if "flow_keeps_what_is_gone" in self.faults:
            return
        for r in self.relationships.values():
            if r.get("connector_id") in doomed:
                r["connector_id"] = None
            if r.get("conveyed_ids"):
                r["conveyed_ids"] = [i for i in r["conveyed_ids"] if i not in doomed]

    def _check_drawable(self, rel_id: str) -> None:
        """A mistake: every flow is drawn as a line of its own (CL-REL-009 B5)."""
        r = self.relationships[rel_id]
        if r.get("connector_id") and "refuses_a_flow_on_a_connector" in self.faults:
            raise ApiError("NOT_APPLICABLE", "this flow is shown on its connector", {"type": r["type"], "name": "path"})


PHASE7_ROUTES = [("/api/v1/diagrams/{id}/shapes/reparent", {"POST": lambda m, p, raw: m.reparent(p["id"], raw)})]
