"""Release 0.5 of the fake: labels of lines, many settings at once, and texts (contract 5.11, api_version 9).

That labels are shapes in their line, what hides them and what a reset does is LIVE (P-DGM-047, -048); where they lie is invented.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from contract_constants import BATCH_FIELDS, BATCH_ITEM_FIELDS, ITEMS_MAX, REPLACE_FIELDS, REPLACE_ITEM_FIELDS, TEXT_FIELDS

from .common import ApiError, _boolean, _invalid, _json_object, _ok, _optional_string, _required_string, stored
from .phase3 import UNNAMED_TYPES
from .phase4 import SETTINGS, _array, _need, _object, _named

PHASE9_FAULTS = (
    "labels_ignore_the_filter", "labels_unsorted", "hidden_labels_are_listed", "labels_of_shapes", "reset_straightens", "reset_shows_names",
    "batch_in_part", "batch_checks_as_it_goes", "batch_ignores_expected", "batch_replies_with_everything", "batch_names_the_first",
    "texts_without_guard", "texts_ignore_expected", "texts_expect_loosely", "texts_in_part", "texts_rename_children", "texts_tell_what_is_there",
    "any_requirement_text",
)
Reply = Tuple[int, Dict[str, Any]]
LABEL_HEIGHT, LETTER = 15, 8


def _list(body: Dict[str, Any], field: str) -> List[Any]:
    items = _array(body, field, field, ITEMS_MAX)
    if not items:
        raise _invalid("nothing_to_set")
    return items


def _strings(prefix: str, item: Dict[str, Any], *fields: str) -> None:
    for field in fields:
        _named(prefix, lambda: _required_string(item, field))


def validate_paths(raw: bytes, required: bool) -> Optional[List[str]]:
    """CL-LBL-001 B4."""
    body = _json_object(raw, ("path_ids",))
    if "path_ids" not in body and not required:
        return None
    ids = _list(body, "path_ids")
    for i, one in enumerate(ids):
        _optional_string({f"path_ids[{i}]": one}, f"path_ids[{i}]")
    for i, one in enumerate(ids):
        if one in ids[:i]:
            raise _invalid("duplicate", f"path_ids[{i}]")
    return ids


def validate_batch(raw: bytes) -> List[Dict[str, Any]]:
    """CL-DSP-003 B4."""
    items = _list(_json_object(raw, BATCH_FIELDS), "items")
    for i, item in enumerate(items):
        name = f"items[{i}]"
        _object(item, BATCH_ITEM_FIELDS, name)
        _need(item, "presentation_id", name)
        if item["presentation_id"] is not None:
            _strings(name, item, "presentation_id")
        _need(item, "values", name)
        if not isinstance(item["values"], dict):
            raise _invalid("wrong_type", f"{name}.values")
        if not item["values"]:
            raise _invalid("nothing_to_set", f"{name}.values")
        if not isinstance(item.get("expected", {}), dict):
            raise _invalid("wrong_type", f"{name}.expected")
        beyond = sorted(set(item.get("expected", {})) - set(item["values"]))
        if beyond:
            raise _invalid("not_allowed", f"{name}.expected.{beyond[0]}")
    ids = [item["presentation_id"] for item in items]
    for i, one in enumerate(ids):
        if one in ids[:i]:
            raise _invalid("duplicate", f"items[{i}].presentation_id")
    return items


def validate_texts(raw: bytes) -> Tuple[bool, List[Dict[str, Any]]]:
    """CL-TXT-001 B7."""
    body = _json_object(raw, REPLACE_FIELDS)
    allow_write, items = _boolean(body, "allow_write"), _list(body, "items")
    for i, item in enumerate(items):
        name = f"items[{i}]"
        _object(item, REPLACE_ITEM_FIELDS, name)
        _strings(name, item, "element_id")
        _need(item, "field", name)
        if not isinstance(item["field"], str):
            raise _invalid("wrong_type", f"{name}.field")
        if item["field"] not in TEXT_FIELDS:
            raise _invalid("not_allowed", f"{name}.field")
        _need(item, "expected", name)
        if not isinstance(item["expected"], str):
            raise _invalid("wrong_type", f"{name}.expected")
        _strings(name, item, "value")
    seen = [(item["element_id"], item["field"]) for item in items]
    for i, one in enumerate(seen):
        if one in seen[:i]:
            raise _invalid("duplicate", f"items[{i}].field")
    return allow_write, items


def _same(a: Any, b: Any) -> bool:
    return type(a) is type(b) and a == b                       # JSON true is not 1


def _changed(index: int, name: str, **more: Any) -> ApiError:
    return ApiError("VALUE_CHANGED", "something else is there now", {"index": index, "name": name, **more})


class Phase9Mixin:
    """Mixed into FakeModel."""

    # -- CL-LBL-001 and -002
    def _labels(self, diagram: Dict[str, Any], path: Dict[str, Any]) -> Dict[str, Any]:
        name = self.elements.get(path["relationship_id"], {}).get("name") or None
        shown = self.display.get(path["id"], {}).get("SHOW_NAME", True)
        labels = []
        if name and (shown or "hidden_labels_are_listed" in self.faults):
            ends = [s for s in diagram["shapes"] if s["id"] in (path["source_shape_id"], path["target_shape_id"])]
            x = sum(s["x"] + s["width"] // 2 for s in ends) // len(ends)
            y = sum(s["y"] + s["height"] // 2 for s in ends) // len(ends)
            right, down = self.moved_labels.get(path["id"], (0, 0))
            labels.append({"id": path["id"] + "-name", "text": name, "x": x + 5 + right, "y": y + 5 + down, "width": LETTER * len(name),
                           "height": LABEL_HEIGHT})
        return {"id": path["id"], "name": name, "name_shown": shown, "labels": labels}

    def _lines(self, diagram: Dict[str, Any], ids: Optional[List[str]]) -> List[Dict[str, Any]]:
        if ids is None or "labels_ignore_the_filter" in self.faults:
            return diagram["paths"]
        if "labels_of_shapes" in self.faults:
            return [p for p in diagram["paths"] if p["id"] in ids]
        return self._targets(diagram, ids, "path", "labels")

    def _label_reply(self, diagram_id: str, diagram: Dict[str, Any], ids: Optional[List[str]]) -> Reply:
        paths = [self._labels(diagram, p) for p in self._lines(diagram, ids)]
        if "labels_unsorted" not in self.faults:
            paths.sort(key=lambda p: p["id"])
        else:
            paths.sort(key=lambda p: p["id"], reverse=True)
        return _ok({"diagram_id": diagram_id, "paths": paths})

    def get_labels(self, diagram_id: str, raw: bytes) -> Reply:
        ids = validate_paths(raw, required=False)
        with self.lock:
            self._require_project()
            return self._label_reply(diagram_id, self._find_diagram(diagram_id), ids)

    def reset_labels(self, diagram_id: str, raw: bytes) -> Reply:
        ids = validate_paths(raw, required=True)
        with self.lock:
            diagram = self._editable(diagram_id)
            for path in self._lines(diagram, ids):
                self.moved_labels.pop(path["id"], None)
                if "reset_straightens" in self.faults:
                    path["points"] = []
                if "reset_shows_names" in self.faults:
                    self.display.setdefault(path["id"], {})["SHOW_NAME"] = True
            return self._label_reply(diagram_id, diagram, ids)

    # -- CL-DSP-003
    def set_display_batch(self, diagram_id: str, raw: bytes) -> Reply:
        items = validate_batch(raw)
        with self.lock:
            diagram = self._editable(diagram_id)
            write = lambda item: self.display.setdefault(item["presentation_id"] or diagram_id, {}).update(item["values"])  # noqa: E731
            if "batch_checks_as_it_goes" not in self.faults:
                for item in items:
                    if item["presentation_id"] is not None:
                        self._presentation(diagram, item["presentation_id"])
            now = []
            for item in items:
                kind, reply = self._settings(diagram_id, item["presentation_id"])
                now.append({s["id"]: s["value"] for s in reply["settings"]})
                self._check_settings(kind, item["values"])
                if "batch_in_part" in self.faults:
                    write(item)
            for i, item in enumerate(items):
                for name, value in sorted(item.get("expected", {}).items()):
                    if not _same(now[i][name], value) and "batch_ignores_expected" not in self.faults:
                        raise _changed(0 if "batch_names_the_first" in self.faults else i, name)
            for item in items:
                write(item)
            replies = []
            for item in items:
                settings = self._settings(diagram_id, item["presentation_id"])[1]["settings"]
                replies.append({"presentation_id": item["presentation_id"], "values": {
                    s["id"]: s["value"] for s in settings if s["id"] in item["values"] or "batch_replies_with_everything" in self.faults}})
            return _ok({"diagram_id": diagram_id, "items": replies})

    def _check_settings(self, kind: str, values: Dict[str, Any]) -> None:
        """CL-DSP-002 B4."""
        for name in sorted(values):
            if name not in SETTINGS[kind]:
                raise ApiError("NOT_APPLICABLE", "no such setting", {"type": kind, "name": name})
        for name in sorted(values):
            reason = self._misfit(values[name], *SETTINGS[kind][name][1::2])
            if reason:
                raise ApiError("INVALID_VALUE", "the value does not fit", {"name": name, "reason": reason})

    # -- CL-TXT-001
    def _text(self, element_id: str, field: str) -> Optional[str]:
        if field == "name":
            return self.elements[element_id]["name"]
        if field == "documentation":
            return self.documentation.get(element_id)
        return self.tags.get(element_id, {}).get("Requirement", {}).get("Text")

    def _write_text(self, element_id: str, field: str, value: str) -> None:
        if field == "name":
            if "texts_rename_children" in self.faults:
                for child in self.elements[element_id]["children"]:
                    self.elements[child]["name"] = value
            self.elements[element_id]["name"] = value
        elif field == "documentation":
            self.documentation[element_id] = value
        else:
            self.tags.setdefault(element_id, {}).setdefault("Requirement", {})["Text"] = value

    def replace_texts(self, raw: bytes) -> Reply:
        allow_write, items = validate_texts(raw)
        items = [{**one, "value": stored(one["value"], f"items[{i}].value", "name" if one["field"] == "name" else "text", self.faults)} for i, one in enumerate(items)]
        with self.lock:
            self._require_project()
            for item in items:
                self._find(item["element_id"])
            for item in items:
                element, field = self.elements[item["element_id"]], item["field"]
                self._refuse_protected(item["element_id"])                                   # G-019
                if field == "name" and element["type"] in UNNAMED_TYPES or (
                        field == "requirement_text" and "Requirement" not in element["stereotypes"] and "any_requirement_text" not in self.faults):
                    raise ApiError("NOT_APPLICABLE", "it has no such text", {"type": element["type"], "name": field})
            for i, item in enumerate(items):
                there, expected = self._text(item["element_id"], item["field"]), item["expected"]
                same = there == expected or "texts_ignore_expected" in self.faults or (
                    "texts_expect_loosely" in self.faults and (there or "").split() == expected.split())
                if not same:
                    raise _changed(i, item["field"], **({"value": there} if "texts_tell_what_is_there" in self.faults else {}))
                if allow_write and "texts_in_part" in self.faults:
                    self._write_text(item["element_id"], item["field"], item["value"])
            if allow_write or "texts_without_guard" in self.faults:
                for item in items:
                    self._write_text(item["element_id"], item["field"], item["value"])
            return _ok({"preview": not allow_write, "count": len(items)})


PHASE9_ROUTES = [
    ("/api/v1/diagrams/{id}/labels/query", {"POST": lambda m, p, raw: m.get_labels(p["id"], raw)}),
    ("/api/v1/diagrams/{id}/labels/reset", {"POST": lambda m, p, raw: m.reset_labels(p["id"], raw)}),
    ("/api/v1/diagrams/{id}/display/batch", {"POST": lambda m, p, raw: m.set_display_batch(p["id"], raw)}),
    ("/api/v1/texts/replace", {"POST": lambda m, p, raw: m.replace_texts(raw)}),
]
