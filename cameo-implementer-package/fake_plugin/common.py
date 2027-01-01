"""Helpers shared by the fake's Phase 1 (server.py) and Phase 2 (phase2.py) halves."""
from __future__ import annotations

import base64
import json
import re
import uuid
from typing import Any, Dict, Iterable, Tuple

from contract_constants import ERROR_STATUS, QUERY_LIMIT_MAX


def _new_id() -> str:
    return "el-" + uuid.uuid4().hex[:12]


class ApiError(Exception):
    def __init__(self, code: str, message: str, details: Dict[str, Any] = None, status: int = None):
        super().__init__(message)
        self.code, self.message, self.details = code, message, details or {}
        self.status = status if status is not None else ERROR_STATUS[code]

    def payload(self) -> Dict[str, Any]:
        return {"ok": False, "error": {"code": self.code, "message": self.message, "details": self.details}}


def _ok(data: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    return 200, {"ok": True, "data": data}


def _unmodeled(item: str) -> ApiError:
    return ApiError("UNMODELED", f"not modeled by the fake: contract item {item} is OPEN",
                    {"open_item": item}, status=501)


def _invalid(reason: str, field: str = None) -> ApiError:
    details = {"reason": reason} if field is None else {"field": field, "reason": reason}
    return ApiError("INVALID_REQUEST", f"invalid request: {reason}", details)


# ---------------------------------------------------------------- validation (G-014)

_NOT_XML = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")

def _storable(value: Any) -> bool:
    """G-022: only what XML 1.0 can hold, because Cameo saves a project as XML."""
    if isinstance(value, dict):
        return all(_storable(k) and _storable(v) for k, v in value.items())
    if isinstance(value, list):
        return all(map(_storable, value))
    return not isinstance(value, str) or not _NOT_XML.search(value)


_HTML = re.compile("[ \t\r\n]*<html", re.IGNORECASE)

def _holds_html(value: Any, faults: frozenset, depth: int = 0) -> bool:
    """G-031: a text that Java would draw as a web page. What an item expects to be there, items[n].expected, is not stored."""
    if isinstance(value, dict):
        return any(_holds_html(v, faults, depth + 1) for k, v in value.items()
                   if k != "expected" or depth != 2 and "expected_anywhere_may_be_html" not in faults or "expected_cannot_be_html" in faults)
    if isinstance(value, list):
        return "flat_html_check" not in faults and any(_holds_html(v, faults, depth + 1) for v in value)
    return isinstance(value, str) and (value.startswith("<html>") if "exact_html_check" in faults else bool(_HTML.match(value)))


def _any_object(raw: bytes, faults: frozenset = frozenset()) -> Dict[str, Any]:
    """A JSON object, with only characters that Cameo can save."""
    try:
        body = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise _invalid("not_a_json_object")
    if not isinstance(body, dict):
        raise _invalid("not_a_json_object")
    checked = [v for v in body.values() if isinstance(v, str)] if "flat_character_check" in faults else body
    if "any_character" not in faults and not _storable(checked):
        raise _invalid("invalid_character")
    return body


def _take_project_id(raw: bytes, faults: frozenset = frozenset()) -> Tuple[Any, bytes]:
    """G-023: the project a changing request is meant for, and the rest of its body. Checked before any other field."""
    body = _any_object(raw, faults)
    if "project_id" in body or "project_id_optional" not in faults:
        _required_string(body, "project_id")
    if "any_html" not in faults and _holds_html(body, faults):
        raise _invalid("html")
    return body.pop("project_id", None), json.dumps(body).encode("utf-8")


def _json_object(raw: bytes, allowed: Iterable[str], faults: frozenset = frozenset()) -> Dict[str, Any]:
    """Body must be a JSON object; the alphabetically first unknown field is reported (G-014)."""
    body = _any_object(raw, faults)
    unknown = sorted(k for k in body if k not in allowed)
    if unknown:
        raise _invalid("unknown", unknown[0])
    return body


def _required_string(body: Dict[str, Any], field: str) -> None:
    if field not in body:
        raise _invalid("missing", field)
    _optional_string(body, field)


def _optional_string(body: Dict[str, Any], field: str) -> None:
    if field in body:
        if not isinstance(body[field], str):
            raise _invalid("wrong_type", field)
        if not body[field].strip():
            raise _invalid("blank", field)


def _boolean(body: Dict[str, Any], field: str) -> bool:
    """An optional JSON boolean that defaults to false."""
    value = body.get(field, False)
    if not isinstance(value, bool):
        raise _invalid("wrong_type", field)
    return value


def _integer(body: Dict[str, Any], field: str, low: int, high: int) -> None:
    if field in body:
        value = body[field]
        if isinstance(value, bool) or not isinstance(value, int):
            raise _invalid("wrong_type", field)
        if not low <= value <= high:
            raise _invalid("out_of_range", field)


def _check_paging(body: Dict[str, Any]) -> None:
    """limit, then cursor (CL-ELM-002 B10 steps 5 and 6)."""
    _integer(body, "limit", 1, QUERY_LIMIT_MAX)
    if body.get("cursor") is not None and not isinstance(body["cursor"], str):
        raise _invalid("wrong_type", "cursor")


def _encode_cursor(offset: int, key: str) -> str:
    return base64.urlsafe_b64encode(json.dumps({"o": offset, "q": key}).encode("utf-8")).decode("ascii")


def _decode_cursor(cursor: str, key: str) -> int:
    try:
        data = json.loads(base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8"))
        offset = data["o"]
        if data["q"] != key or not isinstance(offset, int) or isinstance(offset, bool) or offset < 1:
            raise ValueError
        return offset
    except Exception:
        raise _invalid("invalid", "cursor")
