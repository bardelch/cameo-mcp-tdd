"""Release 0.4 of the fake: behavior diagrams, swimlanes, interactions and lifelines (contract 5.10, api_version 8).

What Cameo itself does with swimlanes, states in states and subjects is LIVE (P-DGM-035 to -042).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from contract_constants import (LANES_MAX, LIFELINE_REPRESENTS, NEW_DIAGRAM_TYPES_V8, NEW_ELEMENT_TYPES_V8, NODE_TYPES, ORIENTATIONS,
                                PARENT_RULES_V8, PIN_TYPES, STATE_TYPES, SUBJECT_TYPES, SWIMLANES_FIELDS)

from .common import ApiError, _invalid, _json_object, _new_id, _ok, _optional_string, _unmodeled

PHASE8_FAULTS = (
    "activity_makes_an_owner", "behavior_without_profile", "shows_foreign_nodes", "any_lane", "ignores_lanes_below", "moves_into_a_lane",
    "any_pin", "any_state_inside", "guesses_the_region", "case_without_its_subject", "lanes_on_any_diagram", "lanes_over_shapes",
    "lanes_sorted", "lanes_ignore_orientation", "any_partition", "partition_from_elsewhere", "lane_moves_alone", "one_lane_goes",
    "partition_leaves_its_nodes", "partition_takes_shared_nodes",
    "pins_not_drawn", "pin_goes_alone", "layout_tears_lanes", "case_leaves_its_subject",
    "node_in_foreign_partition", "lifeline_anywhere", "lifeline_stands_for_anything",
)
Reply = Tuple[int, Dict[str, Any]]
LANE = (200, 600)                                            # CL-DGM-015 B3
CORNER = 40


def validate_swimlanes(raw: bytes) -> Dict[str, Any]:
    """CL-DGM-015 B5."""
    body = _json_object(raw, SWIMLANES_FIELDS)
    if "partition_ids" not in body:
        raise _invalid("missing", "partition_ids")
    ids = body["partition_ids"]
    if not isinstance(ids, list):
        raise _invalid("wrong_type", "partition_ids")
    if not 1 <= len(ids) <= LANES_MAX:
        raise _invalid("out_of_range", "partition_ids")
    for i, one in enumerate(ids):
        if not isinstance(one, str):
            raise _invalid("wrong_type", f"partition_ids[{i}]")
        if not one.strip():
            raise _invalid("blank", f"partition_ids[{i}]")
    for i, one in enumerate(ids):
        if one in ids[:i]:
            raise _invalid("duplicate", f"partition_ids[{i}]")
    _optional_string(body, "orientation")
    if body.get("orientation", ORIENTATIONS[0]) not in ORIENTATIONS:
        raise _invalid("not_allowed", "orientation")
    return body


def _within(shape: Dict[str, Any], x: int, y: int) -> bool:
    return shape["x"] <= x < shape["x"] + shape["width"] and shape["y"] <= y < shape["y"] + shape["height"]


class Phase8Mixin:
    """Mixed into FakeModel, before the older parts that it adds to."""

    # -- CL-ELM-005
    def _check_new_parent(self, kind: str, parent_type: str) -> None:
        if kind == "Lifeline":
            if parent_type not in PARENT_RULES_V8[kind] and "lifeline_anywhere" not in self.faults:
                raise ApiError("INVALID_PARENT_FOR_TYPE", "a Lifeline belongs in an Interaction", {"type": kind, "parent_type": parent_type})
        elif parent_type not in PARENT_RULES_V8[kind]:
            raise _unmodeled("CL-ELM-005 B1")

    # -- CL-SPC-005
    def _check_new_references(self, element_id: str, wanted: Dict[str, Any]) -> None:
        element = self.elements[element_id]

        def bad(name: str, reason: str) -> ApiError:
            return ApiError("INVALID_VALUE", f"{name}: {reason}", {"name": name, "reason": reason})
        for one in wanted.get("partition_ids", ()):
            if self._activity_around(one) != element["parent_id"] and "node_in_foreign_partition" not in self.faults:
                raise bad("partition_ids", "other_activity")
        if element["type"] == "Lifeline" and wanted.get("represents_id"):
            if self.elements[wanted["represents_id"]]["type"] not in LIFELINE_REPRESENTS and "lifeline_stands_for_anything" not in self.faults:
                raise bad("represents_id", "wrong_element_type")

    def _activity_around(self, partition_id: str) -> str:
        """The nearest owner that is no partition itself."""
        owner = self.elements[partition_id]["parent_id"]
        while self.elements[owner]["type"] == "ActivityPartition":
            owner = self.elements[owner]["parent_id"]
        return owner

    # -- CL-DGM-014
    def _is_lane(self, shape: Dict[str, Any]) -> bool:
        return self.elements[shape["element_id"]]["type"] == "ActivityPartition"

    def _lanes(self, diagram: Dict[str, Any]) -> List[Dict[str, Any]]:
        return [s for s in diagram["shapes"] if self._is_lane(s)]

    def _in_region_of(self, owner_id: str, state_id: str) -> Optional[str]:
        """Why this state cannot be drawn in that owner, or None."""
        regions = [c for c in self.elements[owner_id]["children"] if self.elements[c]["type"] == "Region"]
        if self.elements[state_id]["parent_id"] not in regions:
            return None if "any_state_inside" in self.faults else "not_inside"
        return "several_regions" if len(regions) > 1 and "guesses_the_region" not in self.faults else None

    def _check_place(self, diagram_id: str, element_id: str, outer: Optional[Dict[str, Any]], x: int, y: int) -> None:
        diagram, element = self.diagrams[diagram_id], self.elements[element_id]
        if diagram["type"] not in NEW_DIAGRAM_TYPES_V8:
            return super()._check_place(diagram_id, element_id, outer, x, y)

        def refuse(reason: str) -> ApiError:
            return ApiError("INVALID_SHAPE_PARENT", "the shape does not belong there",
                            {"parent_shape_id": outer and outer["id"], "reason": reason})
        kind, home = element["type"], self.elements[diagram_id]["parent_id"]
        if outer is None:
            if kind in PIN_TYPES:
                raise refuse("type")
            if kind in STATE_TYPES:
                reason = self._in_region_of(home, element_id)
                if reason and not (reason == "not_inside" and "shows_foreign_nodes" in self.faults):
                    raise refuse(reason)
            elif diagram["type"] != "UseCaseDiagram" and element["parent_id"] != home and "shows_foreign_nodes" not in self.faults:
                raise refuse("not_inside")
            if any(_within(lane, x, y) for lane in self._lanes(diagram)) and "ignores_lanes_below" not in self.faults:
                raise refuse("in_lane")
            return
        holder = outer.get("element_id")
        holder_type = holder and self.elements[holder]["type"]
        reason = None
        if holder_type == "ActivityPartition" and kind in NODE_TYPES:
            inside = holder in self.properties.get(element_id, {}).get("partition_ids", ())
            reason = None if inside or "any_lane" in self.faults else "not_inside"
        elif holder_type in ("OpaqueAction", "CallBehaviorAction") and kind in PIN_TYPES:
            reason = None if element["parent_id"] == holder or "any_pin" in self.faults else "not_inside"
        elif holder_type == "State" and kind in STATE_TYPES:
            reason = self._in_region_of(holder, element_id)
        elif holder_type in SUBJECT_TYPES and kind == "UseCase":
            subjects = self.properties.get(element_id, {}).get("subject_ids", ())
            reason = None if holder in subjects or "case_without_its_subject" in self.faults else "not_inside"
        else:
            reason = "type"
        if reason:
            raise refuse(reason)
        if kind not in PIN_TYPES and not _within(outer, x, y):
            raise refuse("outside")

    def _still_inside(self, diagram: Dict[str, Any], moved: List[str], before: List[Dict[str, Any]]) -> None:
        super()._still_inside(diagram, moved, before)
        if "moves_into_a_lane" in self.faults:
            return
        for s in diagram["shapes"]:
            if s["id"] in moved and s["parent_shape_id"] is None and any(_within(lane, s["x"], s["y"]) for lane in self._lanes(diagram)):
                for shape, old in zip(diagram["shapes"], before):
                    shape.update(old)
                raise ApiError("INVALID_SHAPE_PARENT", "the shape would come to lie in a lane", {"parent_shape_id": None, "reason": "in_lane"})

    # -- CL-DGM-014 B3: an action shows its pins, also those it gets later
    def _find_diagram(self, diagram_id: str) -> Dict[str, Any]:
        diagram = super()._find_diagram(diagram_id)
        self._draw_pins(diagram)
        return diagram

    def _draw_pins(self, diagram: Dict[str, Any]) -> None:
        if self.api_version < 8 or diagram["type"] != "ActivityDiagram" or "pins_not_drawn" in self.faults:
            return
        for s in list(diagram["shapes"]):
            for i, pin in enumerate(self.elements.get(s["element_id"], {}).get("children", ())):
                if self.elements[pin]["type"] in PIN_TYPES and not self._same(diagram, pin, s["id"]):
                    diagram["shapes"].append({"id": _new_id(), "element_id": pin, "parent_shape_id": s["id"], "width": 12, "height": 12,
                                              "x": s["x"] + 10 + 20 * i, "y": s["y"] + s["height"]})

    def add_shape(self, diagram_id: str, raw: bytes) -> Reply:
        with self.lock:
            reply = super().add_shape(diagram_id, raw)
            self._draw_pins(self.diagrams[diagram_id])
            return reply

    def _refuse_layout(self, diagram: Dict[str, Any]) -> None:
        """CL-DGM-015 B4: Cameo would move the lanes and leave the nodes behind."""
        if self.api_version >= 8 and self._lanes(diagram) and "layout_tears_lanes" not in self.faults:
            raise ApiError("NOT_APPLICABLE", "a layout would tear lanes and nodes apart", {"type": "ActivityPartition", "name": "layout"})

    def _keeps_its_subject(self, diagram: Dict[str, Any], shape: Dict[str, Any], outer_id: Optional[str]) -> None:
        """CL-DGM-014 B5: taken out of its subject's shape, Cameo would take the subject away."""
        if self.api_version >= 8 and self.elements.get(shape["element_id"], {}).get("type") == "UseCase" and shape["parent_shape_id"] \
                and outer_id != shape["parent_shape_id"] and "case_leaves_its_subject" not in self.faults:
            raise ApiError("NOT_APPLICABLE", "remove this shape and add it anew", {"type": "UseCase", "name": "parent_shape_id"})

    # -- CL-ELM-003 B3: a node goes with the last partition it is in
    def _doomed_elsewhere(self, tree: List[str]) -> List[str]:
        if "partition_leaves_its_nodes" in self.faults:
            return super()._doomed_elsewhere(tree)
        doomed, nodes = list(tree), []
        for i in sorted(self.elements):
            lanes = self.properties.get(i, {}).get("partition_ids")
            if lanes and i not in doomed and (any if "partition_takes_shared_nodes" in self.faults else all)(p in tree for p in lanes):
                nodes += self._subtree(i)
                doomed += self._subtree(i)
        extra = super()._doomed_elsewhere(doomed)
        return sorted(nodes + extra) if nodes else extra

    # -- CL-DGM-015
    def _refuse_lanes(self, shapes: List[Dict[str, Any]], what: str) -> None:
        if "lane_moves_alone" not in self.faults and any(s and self._is_lane(s) for s in shapes):
            raise ApiError("NOT_APPLICABLE", "a lane moves only with its swimlane", {"type": "ActivityPartition", "name": what})

    def _whole_swimlane(self, diagram: Dict[str, Any], ids: List[str]) -> List[str]:
        lanes = [s["id"] for s in self._lanes(diagram)]
        for s in diagram["shapes"]:
            kind = self.elements.get(s["element_id"], {}).get("type")
            if self.api_version >= 8 and s["id"] in ids and kind in PIN_TYPES and s["parent_shape_id"] not in self._inside(diagram, [i for i in ids if i != s["id"]]) \
                    and "pin_goes_alone" not in self.faults:
                raise ApiError("NOT_APPLICABLE", "a pin is drawn with its action", {"type": kind, "name": "ids"})
        return ids + [i for i in lanes if i not in ids] if set(ids) & set(lanes) and "one_lane_goes" not in self.faults else ids

    def add_swimlanes(self, diagram_id: str, raw: bytes) -> Reply:
        body = validate_swimlanes(raw)
        with self.lock:
            diagram, ids = self._editable(diagram_id), body["partition_ids"]
            if diagram["type"] != "ActivityDiagram" and "lanes_on_any_diagram" not in self.faults:
                raise ApiError("NOT_APPLICABLE", "only an activity diagram has lanes", {"type": diagram["type"], "name": "swimlanes"})
            for i, one in enumerate(ids):
                name = f"partition_ids[{i}]"
                if one not in self.elements:
                    raise ApiError("INVALID_VALUE", "no such element", {"name": name, "reason": "not_found"})
                if self.elements[one]["type"] != "ActivityPartition" and "any_partition" not in self.faults:
                    raise ApiError("INVALID_VALUE", "not a partition", {"name": name, "reason": "wrong_element_type"})
                if self.elements[one]["parent_id"] != self.elements[diagram_id]["parent_id"] and "partition_from_elsewhere" not in self.faults:
                    raise ApiError("INVALID_VALUE", "not directly in this activity", {"name": name, "reason": "other_activity"})
            if diagram["shapes"] and "lanes_over_shapes" not in self.faults:
                raise ApiError("DIAGRAM_NOT_EMPTY", "lanes come first", {"shape_count": len(diagram["shapes"])})
            upright = body.get("orientation", ORIENTATIONS[0]) == ORIENTATIONS[0] or "lanes_ignore_orientation" in self.faults
            for i, one in enumerate(sorted(ids, key=lambda i: self.elements[i]["name"]) if "lanes_sorted" in self.faults else ids):
                width, height = LANE if upright else LANE[::-1]
                diagram["shapes"].append({"id": _new_id(), "element_id": one, "parent_shape_id": None, "width": width, "height": height,
                                          "x": CORNER + (i * width if upright else 0), "y": CORNER + (0 if upright else i * height)})
            return _ok(self._contents(diagram_id))


PHASE8_ROUTES = [("/api/v1/diagrams/{id}/swimlanes", {"POST": lambda m, p, raw: m.add_swimlanes(p["id"], raw)})]
