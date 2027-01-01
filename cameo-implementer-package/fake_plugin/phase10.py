"""Release 0.6 of the fake: importing requirements (contract 5.12.3, api_version 10).

That Cameo numbers a new Requirement when the session closes, over any Id set in it, is LIVE (P-STR-003).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from contract_constants import IMPORT_CHANGE_FIELDS, IMPORT_FIELDS, IMPORT_NEW_FIELDS, IMPORT_PARENTS, IMPORT_VALUES

from .common import ApiError, _boolean, _invalid, _json_object, _ok, stored
from .phase4 import _need, _object
from .phase9 import Reply, _changed, _list, _strings

PHASE10_FAULTS = (
    "import_without_guard", "import_ignores_expected", "import_expects_loosely", "import_none_is_empty", "import_in_part", "import_loses_ids",
    "import_flattens", "import_trims_texts", "import_renumbers", "import_counts_one_step", "import_any_element", "import_any_parent",
    "import_checks_as_it_goes", "import_without_sysml", "import_names_the_first", "import_parent_beyond",
)
TAGS = {"text": "Text", "id": "Id"}


def _string(item: Dict[str, Any], field: str, name: str, null: bool = False) -> None:
    if item[field] is None and null:
        return
    if not isinstance(item[field], str):
        raise _invalid("wrong_type", f"{name}.{field}")
    if not item[field].strip():
        raise _invalid("blank", f"{name}.{field}")


def _mapping(item: Dict[str, Any], field: str, name: str) -> Dict[str, Any]:
    _need(item, field, name)
    if not isinstance(item[field], dict):
        raise _invalid("wrong_type", f"{name}.{field}")
    return item[field]


def _check_change(item: Dict[str, Any], name: str) -> None:
    _object(item, IMPORT_CHANGE_FIELDS, name)
    _strings(name, item, "element_id")
    values = _mapping(item, "values", name)
    if not values:
        raise _invalid("nothing_to_set", f"{name}.values")
    _object(values, IMPORT_VALUES, f"{name}.values")
    fields = [f for f in IMPORT_VALUES if f in values]
    for field in fields:
        _string(values, field, f"{name}.values")
    expected = _mapping(item, "expected", name)
    beyond = sorted(set(expected) - set(values))
    if beyond:
        raise _invalid("not_allowed", f"{name}.expected.{beyond[0]}")
    for field in fields:
        _need(expected, field, f"{name}.expected")
        if not isinstance(expected[field], (str, type(None))):
            raise _invalid("wrong_type", f"{name}.expected.{field}")


def _check_new(item: Dict[str, Any], name: str, items: List[Any], index: int, faults: frozenset) -> None:
    _object(item, IMPORT_NEW_FIELDS, name)
    _need(item, "name", name)
    _string(item, "name", name)
    for field in ("text", "id"):
        if field in item:
            _string(item, field, name, null=True)
    if "parent_item" not in item:
        _need(item, "parent_id", name)
    if "parent_id" in item:
        _string(item, "parent_id", name)
    if "parent_item" in item:
        at, where = item["parent_item"], f"{name}.parent_item"
        if "parent_id" in item:
            raise _invalid("not_allowed", where)
        if isinstance(at, bool) or not isinstance(at, int):
            raise _invalid("wrong_type", where)
        if not 0 <= at < (len(items) if "import_parent_beyond" in faults else index):
            raise _invalid("out_of_range", where)
        if "element_id" in items[at]:
            raise _invalid("not_allowed", where)


def validate_import(raw: bytes, faults: frozenset) -> Tuple[bool, List[Dict[str, Any]]]:
    """CL-REQ-003 B8."""
    body = _json_object(raw, IMPORT_FIELDS)
    allow_write, items = _boolean(body, "allow_write"), _list(body, "items")
    for i, item in enumerate(items):
        name = f"items[{i}]"
        if not isinstance(item, dict):
            raise _invalid("wrong_type", name)
        if "element_id" in item:
            _check_change(item, name)
        else:
            _check_new(item, name, items, i, faults)
    known = [item.get("element_id") for item in items]
    for i, one in enumerate(known):
        if one is not None and one in known[:i]:
            raise _invalid("duplicate", f"items[{i}].element_id")
    return allow_write, items


class Phase10Mixin:
    """Mixed into FakeModel."""

    def _requirement_value(self, element_id: str, field: str) -> Optional[str]:
        """B2: an empty value is no value."""
        if field == "name":
            return self.elements[element_id]["name"] or None
        return self.tags.get(element_id, {}).get("Requirement", {}).get(TAGS[field]) or None

    def _write_requirement(self, element_id: str, field: str, value: str) -> None:
        if "import_trims_texts" in self.faults:
            value = " ".join(value.split())
        if field == "name":
            self.elements[element_id]["name"] = value
        else:
            self.tags.setdefault(element_id, {}).setdefault("Requirement", {})[TAGS[field]] = value

    def _check_import_item(self, item: Dict[str, Any]) -> None:
        """B7, for one item."""
        if "element_id" in item:
            element = self.elements[item["element_id"]]
            self._refuse_protected(item["element_id"])                                   # G-019
            if "Requirement" not in element["stereotypes"] and "import_any_element" not in self.faults:
                raise ApiError("NOT_APPLICABLE", "it is no requirement", {"type": element["type"], "name": "Requirement"})
        elif "parent_id" in item:
            self._refuse_protected(item["parent_id"])
            kind = self.elements[item["parent_id"]]["type"]
            if kind not in IMPORT_PARENTS and "import_any_parent" not in self.faults:
                raise ApiError("INVALID_PARENT_FOR_TYPE", "a requirement cannot lie there", {"type": "Requirement", "parent_type": kind})

    def _check_import_expected(self, index: int, item: Dict[str, Any]) -> None:
        for field in [f for f in ("name", "text", "id") if f in item.get("values", {})]:
            there, expected = self._requirement_value(item["element_id"], field), item["expected"][field]
            same = there == expected or "import_ignores_expected" in self.faults or (
                "import_expects_loosely" in self.faults and (there or "").split() == (expected or "").split()) or (
                "import_none_is_empty" in self.faults and not there and not expected)
            if not same:
                raise _changed(0 if "import_names_the_first" in self.faults else index, field)

    def _create_requirement(self, item: Dict[str, Any], created: Dict[int, str]) -> str:
        parent_id = created[item["parent_item"]] if "parent_item" in item else item["parent_id"]
        if "import_flattens" in self.faults and "parent_item" in item:
            parent_id = self.elements[parent_id]["parent_id"]
        new_id = self._add("Requirement", item["name"], parent_id)
        self.elements[new_id]["stereotypes"] = ["Requirement"]
        self._number(new_id)
        self._import_renumbered |= item.get("id") not in (None, self._requirement_value(new_id, "id"))
        for field in ("text", "id"):
            if item.get(field) is not None and not (field == "id" and "import_loses_ids" in self.faults):
                self._write_requirement(new_id, field, item[field])
        return new_id

    def import_requirements(self, raw: bytes) -> Reply:
        allow_write, items = validate_import(raw, self.faults)
        kept = lambda fields, where: {f: stored(v, where + f, "name" if f == "name" else "text", self.faults) if f in IMPORT_VALUES else v for f, v in fields.items()}  # noqa: E731
        items = [{**one, "values": kept(one["values"], f"items[{i}].values.")} if "values" in one else kept(one, f"items[{i}].") for i, one in enumerate(items)]
        with self.lock:
            self._require_project()
            for item in items:
                if "element_id" in item:
                    self._find(item["element_id"])
                elif "parent_id" in item and item["parent_id"] not in self.elements:
                    raise ApiError("PARENT_NOT_FOUND", "parent not found", {"parent_id": item["parent_id"]})
            new = [i for i, item in enumerate(items) if "element_id" not in item]
            if new and not self.sysml and "import_without_sysml" not in self.faults:
                raise ApiError("REQUIRED_PROFILE_MISSING", "no SysML in this project", {"stereotype": "Requirement"})
            as_it_goes = "import_checks_as_it_goes" in self.faults
            for i, item in enumerate(items):
                self._check_import_item(item)
                if as_it_goes:
                    self._check_import_expected(i, item)
            created: Dict[int, str] = {}
            self._import_renumbered = False                                              # B4: whether an Id takes a second session
            for i, item in enumerate(items):
                self._check_import_expected(i, item)
                if allow_write and "import_in_part" in self.faults:
                    self._write_import_item(i, item, created)
            writes = allow_write or "import_without_guard" in self.faults
            if writes and "import_in_part" not in self.faults:
                for i, item in enumerate(items):
                    self._write_import_item(i, item, created)
            different = bool(new) or any(item["values"] != item["expected"] for item in items)
            second = self._import_renumbered and "import_counts_one_step" not in self.faults
            return _ok({"preview": not allow_write, "created_count": len(new), "changed_count": len(items) - len(new),
                        "created_ids": [created[i] for i in new] if allow_write else [],
                        "undo_steps": (1 + second if different else 0) if allow_write else 0})

    def _write_import_item(self, index: int, item: Dict[str, Any], created: Dict[int, str]) -> None:
        if "element_id" not in item:
            created[index] = self._create_requirement(item, created)
            return
        for field, value in item["values"].items():
            self._write_requirement(item["element_id"], field, value)
        if "import_renumbers" in self.faults and "id" not in item["values"]:
            self._number(item["element_id"])


PHASE10_ROUTES = [("/api/v1/requirements/import", {"POST": lambda m, p, raw: m.import_requirements(raw)})]
