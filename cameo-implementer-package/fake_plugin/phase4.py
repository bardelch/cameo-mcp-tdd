"""Phase 4a of the fake: editing a diagram, its image, display settings and the UI state (contract 5.6,
api_version 4).

As in phase2.py, this follows the contract's DECISIONs. The display settings below, the layout and the look
of the image are invented: no test may rely on them.
"""
from __future__ import annotations

import base64
import re
import struct
import zlib
from typing import Any, Callable, Dict, List, Optional, Tuple

from contract_constants import (COLOR_RE, COORDINATE_MAX, DISPLAY_QUERY_FIELDS, DISPLAY_REQUEST_FIELDS, IMAGE_BYTES_MAX,
                                IMAGE_PIXELS_MAX, IMAGE_REQUEST_FIELDS, IMAGE_SCALE_DEFAULT, IMAGE_SCALE_MAX,
                                IMAGE_SCALE_MIN, ITEMS_MAX, LAYOUT_ITEMS_MAX, LAYOUT_REQUEST_FIELDS, MOVE_FIELDS, MOVE_REQUEST_FIELDS, POINT_FIELDS, POINTS_MAX,
                                REMOVE_REQUEST_FIELDS, ROUTE_FIELDS, ROUTE_REQUEST_FIELDS, SETTING_MAX, SIZE_MAX)

from .common import ApiError, _boolean, _integer, _invalid, _json_object, _ok, _optional_string

PHASE4_FAULTS = (
    "partial_move", "move_resets_size", "move_skips_paths", "route_ignores_points", "remove_deletes_element",
    "remove_keeps_paths", "layout_does_nothing", "layout_without_guard", "image_ignores_scale", "stale_image", "unlimited_image",
    "ignore_unknown_setting", "convert_setting_values", "editing_opens_diagram",
)
Reply = Tuple[int, Dict[str, Any]]
MARGIN = 20
# Invented: id -> (label, kind, default, choices)
SETTINGS = {
    "shape": {"AUTOSIZE": ("Autosize", "boolean", False, None), "FILL_COLOR": ("Fill Color", "color", "#FFFFCC", None),
              "FONT": ("Font", "other", None, None), "SUPPRESS_ATTRIBUTES": ("Suppress Attributes", "boolean", False, None)},
    "path": {"SHOW_NAME": ("Show Name", "boolean", True, None),                          # this one is Cameo's (P-DGM-047)
             "SHOW_NAME_OF_INFORMATION_FLOW": ("Show Name Of Information Flow", "boolean", False, None),
             "LINE_COLOR": ("Line Color", "color", "#000000", None),
             "LINE_STYLE": ("Path Style", "choice", "Oblique", ["Bezier", "Oblique", "Rectilinear"])},
    "diagram": {"GRID_SIZE": ("Grid Size", "integer", 7, None), "SHOW_GRID": ("Show Grid", "boolean", False, None)},
}


# ---------------------------------------------------------------- validation (needs no model)

def _array(body: Dict[str, Any], field: str, name: str, high: int) -> List[Any]:
    if field not in body:
        raise _invalid("missing", name)
    if not isinstance(body[field], list):
        raise _invalid("wrong_type", name)
    if len(body[field]) > high:
        raise _invalid("out_of_range", name)
    return body[field]


def _object(value: Any, allowed: Tuple[str, ...], name: str) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise _invalid("wrong_type", name)
    unknown = sorted(set(value) - set(allowed))
    if unknown:
        raise _invalid("unknown", f"{name}.{unknown[0]}")
    return value


def _named(prefix: str, check: Callable[[], None]) -> None:
    """Run a check of common.py on a nested object and report its field by path."""
    try:
        check()
    except ApiError as exc:
        raise _invalid(exc.details["reason"], f"{prefix}.{exc.details['field']}")


def _need(item: Dict[str, Any], field: str, name: str) -> None:
    if field not in item:
        raise _invalid("missing", f"{name}.{field}")


def _items(raw: bytes, fields: Tuple[str, ...], check: Callable[[Any, str], str]) -> List[Any]:
    """5.6 shared rules: one array of 1 to 500 items; each item in turn; then a repeated ID."""
    field, = fields
    items = _array(_json_object(raw, fields), field, field, ITEMS_MAX)
    if not items:
        raise _invalid("nothing_to_set")
    seen = set()
    ids = [check(item, f"{field}[{i}]") for i, item in enumerate(items)]
    for i, one in enumerate(ids):
        if one in seen:
            raise _invalid("duplicate", f"{field}[{i}]" + ("" if field == "ids" else ".id"))
        seen.add(one)
    return items


def _check_id(item: Dict[str, Any], name: str) -> None:
    _need(item, "id", name)
    _named(name, lambda: _optional_string(item, "id"))


def _check_move(item: Any, name: str) -> str:
    _object(item, MOVE_FIELDS, name)
    _check_id(item, name)
    sized = "width" in item or "height" in item
    for field, low, high in (("x", 0, COORDINATE_MAX), ("y", 0, COORDINATE_MAX), ("width", 1, SIZE_MAX), ("height", 1, SIZE_MAX)):
        if field in ("x", "y") or sized:
            _need(item, field, name)
            _named(name, lambda: _integer(item, field, low, high))
    return item["id"]


def _check_route(item: Any, name: str) -> str:
    _object(item, ROUTE_FIELDS, name)
    _check_id(item, name)
    for i, point in enumerate(_array(item, "points", f"{name}.points", POINTS_MAX)):
        where = f"{name}.points[{i}]"
        _object(point, POINT_FIELDS, where)
        for field in POINT_FIELDS:
            _need(point, field, where)
            _named(where, lambda: _integer(point, field, 0, COORDINATE_MAX))
    return item["id"]


def _check_removed(item: Any, name: str) -> str:
    if not isinstance(item, str):
        raise _invalid("wrong_type", name)
    if not item.strip():
        raise _invalid("blank", name)
    return item


def validate_display(raw: bytes) -> Dict[str, Any]:
    body = _json_object(raw, DISPLAY_REQUEST_FIELDS)
    _optional_string(body, "presentation_id")
    if "values" not in body:
        raise _invalid("missing", "values")
    if not isinstance(body["values"], dict):
        raise _invalid("wrong_type", "values")
    if not body["values"]:
        raise _invalid("nothing_to_set")
    return body


# ---------------------------------------------------------------- a small PNG writer

def _png(width: int, height: int, boxes: List[Tuple[int, int, int, int]]) -> bytes:
    """White, 8-bit grayscale, with each box (x, y, width, height) filled light gray."""
    rows = []
    for y in range(height):
        row = bytearray(b"\xff" * width)
        for bx, by, bw, bh in boxes:
            if by <= y < by + bh:
                right = min(bx + bw, width)
                row[bx:right] = b"\xcc" * (right - bx)
        rows.append(b"\0" + bytes(row))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))  # noqa: E731
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 6)) + chunk(b"IEND", b""))


class Phase4Mixin:
    """Mixed into FakeModel."""

    # -- helpers
    def _editable(self, diagram_id: str) -> Dict[str, Any]:
        self._require_project()
        diagram = self._find_diagram(diagram_id)
        if "editing_opens_diagram" in self.faults:
            self.active_diagram_id = diagram_id
        return diagram

    @staticmethod
    def _presentation(diagram: Dict[str, Any], presentation_id: str) -> Tuple[str, Dict[str, Any]]:
        for kind, items in (("shape", diagram["shapes"]), ("path", diagram["paths"])):
            for item in items:
                if item["id"] == presentation_id:
                    return kind, item
        raise ApiError("PRESENTATION_NOT_FOUND", "not on this diagram", {"presentation_id": presentation_id})

    def _targets(self, diagram: Dict[str, Any], ids: List[str], wanted: str, name: str) -> List[Dict[str, Any]]:
        """Every ID must be on the diagram, then every one must be of the wanted kind."""
        found = [self._presentation(diagram, i) for i in ids]
        for kind, _ in found:
            if kind != wanted and "move_skips_paths" not in self.faults:
                raise ApiError("NOT_APPLICABLE", f"a {kind} has no {name}", {"type": kind, "name": name})
        return [item if kind == wanted else {} for kind, item in found]

    # -- CL-DGM-006
    def move_shapes(self, diagram_id: str, raw: bytes) -> Reply:
        moves = _items(raw, MOVE_REQUEST_FIELDS, _check_move)
        with self.lock:
            diagram = self._editable(diagram_id)
            if "partial_move" in self.faults:
                known = {s["id"] for s in diagram["shapes"]}
                for move in moves:
                    if move["id"] in known:
                        self._presentation(diagram, move["id"])[1].update(move)
            targets = self._targets(diagram, [m["id"] for m in moves], "shape", "bounds")
            self._refuse_lanes(targets, "bounds")                                        # CL-DGM-015 B4
            named = [m["id"] for m in moves]
            before = [dict(s) for s in diagram["shapes"]]
            for shape, move in zip(targets, moves):
                inside = [] if not shape or "move_leaves_the_inside" in self.faults else self._inside(diagram, [shape["id"]])
                for one in named:                          # CL-DGM-011 B5: but what is named itself goes where it is told
                    if one in inside[1:]:
                        inside = [i for i in inside if i not in self._inside(diagram, [one])]
                for s in diagram["shapes"]:
                    if s["id"] in inside[1:]:
                        s.update(x=max(0, s["x"] + move["x"] - shape["x"]), y=max(0, s["y"] + move["y"] - shape["y"]))
                shape.update(move)
                if "move_resets_size" in self.faults and "width" not in move:
                    shape.update(width=50, height=50)
            self._still_inside(diagram, named, before)
            return _ok(self._contents(diagram_id))

    # -- CL-DGM-007
    def route_paths(self, diagram_id: str, raw: bytes) -> Reply:
        routes = _items(raw, ROUTE_REQUEST_FIELDS, _check_route)
        with self.lock:
            diagram = self._editable(diagram_id)
            for path, route in zip(self._targets(diagram, [r["id"] for r in routes], "path", "points"), routes):
                path["points"] = [] if "route_ignores_points" in self.faults else route["points"]
            return _ok(self._contents(diagram_id))

    # -- CL-DGM-008
    def remove_presentations(self, diagram_id: str, raw: bytes) -> Reply:
        ids = _items(raw, REMOVE_REQUEST_FIELDS, _check_removed)
        with self.lock:
            diagram = self._editable(diagram_id)
            found = [self._presentation(diagram, i) for i in ids]
            ids = self._whole_swimlane(diagram, ids)
            gone = set(ids if "remove_leaves_the_inside" in self.faults else self._inside(diagram, ids))
            if "remove_keeps_paths" not in self.faults:
                gone |= {p["id"] for p in diagram["paths"] if {p["source_shape_id"], p["target_shape_id"]} & gone}
            diagram["shapes"] = [s for s in diagram["shapes"] if s["id"] not in gone]
            diagram["paths"] = [p for p in diagram["paths"] if p["id"] not in gone]
            for one in gone:
                self.display.pop(one, None)
            if "remove_deletes_element" in self.faults:
                for kind, item in found:
                    if kind == "shape":
                        self._remove(item["element_id"], [item["element_id"]])
            return _ok({**self._contents(diagram_id), "removed_ids": sorted(gone)})

    # -- CL-DGM-009: one row, left to right (invented)
    def layout(self, diagram_id: str, raw: bytes) -> Reply:
        allow_write = _boolean(_json_object(raw, LAYOUT_REQUEST_FIELDS), "allow_write")
        with self.lock:
            diagram = self._editable(diagram_id)
            self._refuse_layout(diagram)
            shapes, paths = len(diagram["shapes"]), len(diagram["paths"])
            if shapes + paths > LAYOUT_ITEMS_MAX:                                            # B3
                raise ApiError("DIAGRAM_TOO_LARGE", "too much on this diagram",
                               {"limit": LAYOUT_ITEMS_MAX, "count": shapes + paths})
            if not allow_write and "layout_without_guard" not in self.faults:                # B4
                return _ok({"diagram_id": diagram_id, "preview": True, "shape_count": shapes, "path_count": paths})
            x = MARGIN
            for shape in diagram["shapes"] if "layout_does_nothing" not in self.faults and not self._lanes(diagram) else ():
                shape.update(x=x, y=MARGIN)
                x += shape["width"] + 3 * MARGIN
            for path in diagram["paths"]:
                path["points"] = []
            return _ok({**self._contents(diagram_id), "preview": False})

    # -- CL-DGM-005
    def image(self, diagram_id: str, raw: bytes) -> Reply:
        body = _json_object(raw, IMAGE_REQUEST_FIELDS)
        _integer(body, "scale", IMAGE_SCALE_MIN, IMAGE_SCALE_MAX)
        scale = body.get("scale", IMAGE_SCALE_DEFAULT)
        with self.lock:
            diagram = self._editable(diagram_id)
            # An empty diagram has a picture too, of its frame (B5).
            shapes = [dict(s) for s in diagram["shapes"]] or [{"x": 0, "y": 0, "width": 260, "height": 40}]
            if "stale_image" in self.faults:
                shapes = diagram.setdefault("rendered", shapes)
        left, top = min(s["x"] for s in shapes), min(s["y"] for s in shapes)
        drawn = 100 if "image_ignores_scale" in self.faults else scale
        px = lambda n: n * drawn // 100  # noqa: E731
        width = px(max(s["x"] + s["width"] for s in shapes) - left + 2 * MARGIN)
        height = px(max(s["y"] + s["height"] for s in shapes) - top + 2 * MARGIN)
        if width * height > IMAGE_PIXELS_MAX:
            if "unlimited_image" not in self.faults:
                raise ApiError("IMAGE_TOO_LARGE", "too many pixels", {"reason": "pixels", "limit": IMAGE_PIXELS_MAX})
            width = height = 100                                    # the fault must not exhaust the memory
        data = _png(width, height, [(px(s["x"] - left + MARGIN), px(s["y"] - top + MARGIN), px(s["width"]), px(s["height"]))
                                    for s in shapes])
        if len(data) > IMAGE_BYTES_MAX:
            raise ApiError("IMAGE_TOO_LARGE", "too many bytes", {"reason": "bytes", "limit": IMAGE_BYTES_MAX})
        return _ok({"id": diagram_id, "format": "png", "scale": scale, "width": width, "height": height,
                    "data": base64.b64encode(data).decode("ascii")})

    # -- CL-DSP-001 and -002
    def _settings(self, diagram_id: str, presentation_id: Optional[str]) -> Tuple[str, Dict[str, Any]]:
        kind = "diagram" if presentation_id is None else self._presentation(self.diagrams[diagram_id], presentation_id)[0]
        changed = self.display.get(presentation_id or diagram_id, {})
        settings = [{"id": i, "name": name, "kind": k, "value": changed.get(i, default), "choices": choices}
                    for i, (name, k, default, choices) in sorted(SETTINGS[kind].items())]
        return kind, {"diagram_id": diagram_id, "presentation_id": presentation_id, "settings": settings}

    def get_display(self, diagram_id: str, raw: bytes) -> Reply:
        body = _json_object(raw, DISPLAY_QUERY_FIELDS)
        _optional_string(body, "presentation_id")
        with self.lock:
            self._require_project()
            self._find_diagram(diagram_id)
            return _ok(self._settings(diagram_id, body.get("presentation_id"))[1])

    def set_display(self, diagram_id: str, raw: bytes) -> Reply:
        body = validate_display(raw)
        presentation_id, values = body.get("presentation_id"), dict(body["values"])
        with self.lock:
            self._editable(diagram_id)
            kind = self._settings(diagram_id, presentation_id)[0]
            for name in sorted(values):
                if name not in SETTINGS[kind]:
                    if "ignore_unknown_setting" not in self.faults:
                        raise ApiError("NOT_APPLICABLE", "no such setting", {"type": kind, "name": name})
                    del values[name]
            for name in sorted(values):
                reason = self._misfit(values[name], *SETTINGS[kind][name][1::2])
                if reason and "convert_setting_values" in self.faults:
                    values[name] = SETTINGS[kind][name][2]
                elif reason:
                    raise ApiError("INVALID_VALUE", "the value does not fit", {"name": name, "reason": reason})
            self.display.setdefault(presentation_id or diagram_id, {}).update(values)
            return _ok(self._settings(diagram_id, presentation_id)[1])

    @staticmethod
    def _misfit(value: Any, kind: str, choices: Optional[List[str]]) -> Optional[str]:
        if kind == "other":
            return "read_only"
        if kind == "boolean":
            return None if isinstance(value, bool) else "wrong_type"
        if kind == "integer":
            if not isinstance(value, int) or isinstance(value, bool):
                return "wrong_type"
            return None if 0 <= value <= SETTING_MAX else "out_of_range"                     # D-091
        if not isinstance(value, str):
            return "wrong_type"
        if kind == "color" and not re.fullmatch(COLOR_RE, value):
            return "not_a_color"
        return "unknown_choice" if kind == "choice" and value not in choices else None

    # -- CL-GUI-001
    def ui_state(self) -> Reply:
        with self.lock:
            self._require_project()
            active = self.active_diagram_id if self.active_diagram_id in self.diagrams else None
            return _ok({"active_diagram": active and self._diagram(active), "selected_element_ids": [],
                        "selected_presentation_ids": []})


PHASE4_ROUTES = [
    ("/api/v1/ui", {"GET": lambda m, p, raw: m.ui_state()}),
    ("/api/v1/diagrams/{id}/image", {"POST": lambda m, p, raw: m.image(p["id"], raw)}),
    ("/api/v1/diagrams/{id}/shapes/move", {"POST": lambda m, p, raw: m.move_shapes(p["id"], raw)}),
    ("/api/v1/diagrams/{id}/paths/route", {"POST": lambda m, p, raw: m.route_paths(p["id"], raw)}),
    ("/api/v1/diagrams/{id}/remove", {"POST": lambda m, p, raw: m.remove_presentations(p["id"], raw)}),
    ("/api/v1/diagrams/{id}/layout", {"POST": lambda m, p, raw: m.layout(p["id"], raw)}),
    ("/api/v1/diagrams/{id}/display", {"POST": lambda m, p, raw: m.set_display(p["id"], raw)}),
    ("/api/v1/diagrams/{id}/display/query", {"POST": lambda m, p, raw: m.get_display(p["id"], raw)}),
]
