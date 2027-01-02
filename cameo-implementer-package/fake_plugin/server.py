"""A contract-derived fake of the Cameo plugin's HTTP boundary (test layer C).

Use it to build and test the Python MCP server without Cameo. Every behaviour cites
the contract clause it implements. Behaviour the contract still lists as OPEN answers
501 UNMODELED instead of guessing, so nothing here can be mistaken for evidence.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple
from urllib.parse import unquote, urlparse

from contract_constants import (TEST_TOKEN, TOKEN_HEADER, API_VERSION, API_VERSION_2, API_VERSION_3, API_VERSION_12, BASE_METACLASS, BRIDGE_REFUSED_PAIRS, CANONICAL_TYPE, DEFAULT_REGION_NAME, DELETE_FIELDS, DIAGRAM_TYPES_BY_API,
                                MIN_CLIENT_API_VERSION, PREVIEW_LIMIT, PROTECTED_EXAMPLES, QUERY_FIELDS, QUERY_LIMIT_DEFAULT, REQUEST_ARRIVES_S, REQUESTS_MAX,
                                MORE_PARENTS, MORE_PARENTS_TRIED, PARENT_KINDS_PROBED, PARENT_RULES, PARENT_RULES_PARTIAL, REQUEST_FIELDS, RELATIONSHIP_TYPES_BY_API, ROOT_TYPE, ROUTES_BY_API, SCENARIOS,
                                NEW_ELEMENT_TYPES_V8, SUPPORTED_TYPES_BY_API, SWITCHES, SWITCHES_BY_API, SYSML_TYPES, names_project)

from .common import (ApiError, _check_paging, _decode_cursor, _encode_cursor, _invalid, _json_object, _new_id, _ok,
                     _optional_string, _required_string, _take_project_id, _unmodeled, STORED_FAULTS, stored)
from .phase2 import PHASE2_FAULTS, PHASE2_ROUTES, Phase2Mixin
from .phase3 import PHASE3_FAULTS, PHASE3_ROUTES, SWITCH_FAULTS, Phase3Mixin
from .phase4 import PHASE4_FAULTS, PHASE4_ROUTES, Phase4Mixin
from .phase5 import PHASE5_FAULTS, PHASE5_ROUTES, Phase5Mixin
from .phase6 import PHASE6_FAULTS, PHASE6_ROUTES, Phase6Mixin
from .phase7 import PHASE7_FAULTS, PHASE7_ROUTES, Phase7Mixin
from .phase8 import PHASE8_FAULTS, PHASE8_ROUTES, Phase8Mixin
from .phase9 import PHASE9_FAULTS, PHASE9_ROUTES, Phase9Mixin
from .phase10 import PHASE10_FAULTS, PHASE10_ROUTES, Phase10Mixin
from .phase12 import PHASE12_FAULTS, PHASE12_ROUTES, Phase12Mixin
from .phase12_matrices import MATRIX_FAULTS, MATRIX_ROUTES, MatrixMixin

# Deliberate defects, used by selfcheck/ to prove the conformance suite catches them.
FAULTS = (
    # v0.2
    "accept_any_type", "sysml_without_profile_ok", "check_parent_before_type",
    "html_404", "ignore_metaclasses", "bind_unknown_metaclass", "trim_names", "bind_all_interfaces",
    # v0.4
    "capabilities_missing_route", "decode_before_split", "template_shadows_literal",
    "get_omits_stereotypes", "type_filter_follows_subtyping", "child_count_zero", "query_trailing_empty_page",
    "preview_commits", "preview_allows_root", "truthy_allow_write", "delete_keeps_children",
    "any_content_type", "any_host", "host_by_prefix", "no_token_needed", "status_without_token", "token_by_prefix", "token_after_routing", "any_size", "declared_size_only", "any_character", "flat_character_check",
    "any_number_at_once", "busy_after_waiting", "stalled_clients_stay", "stalled_headers_stay",
    "any_project", "project_id_optional", "any_project_for_previews", "project_id_changes",
    "preview_token_optional", "preview_token_ignored", "preview_token_counts_only", "preview_token_from_shown",
    # v0.5
    "create_in_suite", "comment_text_lost", "comment_text_as_name", "reject_duplicate_names", "accept_any_parent", "no_default_region", "unnamed_default_region", "fixed_region_name", "initial_state_in_machine",
) + STORED_FAULTS + PHASE2_FAULTS + PHASE3_FAULTS + SWITCH_FAULTS + PHASE4_FAULTS + PHASE5_FAULTS + PHASE6_FAULTS + PHASE7_FAULTS + PHASE8_FAULTS + PHASE9_FAULTS + PHASE10_FAULTS + PHASE12_FAULTS + MATRIX_FAULTS

# Only used by the type_filter_follows_subtyping fault.
_CLASS_SUBTYPES = {"Block", "ConstraintBlock", "InterfaceBlock", "Requirement"}


def validate_create(raw: bytes, api_version: int = 1, faults: frozenset = frozenset()) -> Dict[str, Any]:
    """CL-ELM-001 B10: object, unknown field, then type/name/parent_id (missing, wrong_type, blank),
    then metaclasses."""
    body = _json_object(raw, REQUEST_FIELDS, faults)
    for field in ("type", "name", "parent_id"):
        _required_string(body, field)
        if field == "name":
            body["name"] = stored(body["name"], "name", "text" if body["type"] == "Comment" else "name", faults)
    if "metaclasses" in body:
        if body["type"] != "Stereotype":
            raise _invalid("not_allowed", "metaclasses")
        value = body["metaclasses"]
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise _invalid("wrong_type", "metaclasses")
        if value and api_version < 3 and "ignore_metaclasses" not in faults:
            raise _invalid("not_supported", "metaclasses")             # B13 (D-067)
    return body


def validate_query(raw: bytes) -> Dict[str, Any]:
    """CL-ELM-002 B10: object, unknown field, parent_id, type, name, stereotype, limit, cursor."""
    body = _json_object(raw, QUERY_FIELDS)
    _required_string(body, "parent_id")
    for field in ("type", "name", "stereotype"):
        _optional_string(body, field)
    _check_paging(body)
    return body


def validate_delete(raw: bytes, faults: frozenset) -> Tuple[bool, Optional[str]]:
    """CL-ELM-003 B10: object, unknown field, allow_write must be a JSON boolean, preview_token with a commit and only then."""
    body = _json_object(raw, DELETE_FIELDS)
    value = body.get("allow_write", False)
    if "truthy_allow_write" in faults:
        value = bool(value)
    if not isinstance(value, bool):
        raise _invalid("wrong_type", "allow_write")
    if value and "preview_token_optional" not in faults:
        _required_string(body, "preview_token")
    elif not value and "preview_token" in body:
        raise _invalid("not_allowed", "preview_token")
    return value, body.get("preview_token")


# ---------------------------------------------------------------- the model

class FakeModel(Phase12Mixin, MatrixMixin, Phase10Mixin, Phase9Mixin, Phase8Mixin, Phase2Mixin, Phase3Mixin, Phase4Mixin, Phase5Mixin, Phase6Mixin, Phase7Mixin):
    def __init__(self, scenario: str, faults: Iterable[str] = (), api_version: int = API_VERSION,
                 file_path: Optional[str] = None, with_suite: bool = False,
                 switches: Iterable[str] = SWITCHES) -> None:
        if scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario {scenario!r}; expected one of {SCENARIOS}")
        self.faults = frozenset(faults)
        unknown = self.faults - set(FAULTS)
        if unknown:
            raise ValueError(f"unknown faults {sorted(unknown)}")
        if api_version not in ROUTES_BY_API:
            raise ValueError(f"unknown api_version {api_version!r}")
        self.api_version = api_version
        self.switches = frozenset(switches)                  # G-025: what is on; here everything, unless told otherwise
        self.file_path, self.unsaved = file_path, False
        self.scenario = scenario
        self.project_open = scenario != "no-project"
        self.sysml = scenario == "sysml-project"
        self.port = 0
        self.lock = threading.RLock()
        self.elements: Dict[str, Dict[str, Any]] = {}
        self.relationships: Dict[str, Dict[str, Any]] = {}   # Phase 2: by relationship element ID
        self.diagrams: Dict[str, Dict[str, Any]] = {}        # Phase 2: by Diagram element ID
        self.properties: Dict[str, Dict[str, Any]] = {}      # Phase 3: values set, by element ID
        self.documentation: Dict[str, str] = {}
        self.tags: Dict[str, Dict[str, Dict[str, Any]]] = {} # element ID -> stereotype -> tag values
        self.transitions: Dict[str, Dict[str, Any]] = {}
        self.behaviors: Dict[str, Dict[str, Any]] = {}
        self.moved_labels: Dict[str, Tuple[int, int]] = {}  # Release 0.5: how far somebody moved a path's label
        self.display: Dict[str, Dict[str, Any]] = {}         # Phase 4a: settings changed, by presentation or diagram ID
        self.active_diagram_id: Optional[str] = None         # nobody is at the fake's screen
        self.root_id: Optional[str] = None
        self.project_id = _new_id()                          # G-023
        self.token_key = secrets.token_bytes(32)             # CL-ELM-003 B14
        self.meant_for = threading.local()                   # .project_id: what the request on this thread names
        if self.project_open:
            self.root_id = _new_id()
            self.elements[self.root_id] = {"type": ROOT_TYPE, "name": "Model", "parent_id": None,
                                           "stereotypes": [], "children": []}
        self.suite_id: Optional[str] = None                  # G-019: a suite somebody made by hand in Cameo
        if self.project_open and with_suite:
            self.suite_id = self._add("Package", "House rules", self.root_id)
            self.elements[self.suite_id]["stereotypes"] = ["validationSuite"]
            rule_id = self._add("Constraint", "Has an owner", self.suite_id)
            self.elements[rule_id]["stereotypes"] = ["validationRule"]

    # -- helpers
    def _refuse_protected(self, element_id: str) -> None:
        """G-019: nothing may change an element that has a protected stereotype, or anything inside one."""
        current: Optional[str] = element_id
        while current is not None:
            held = sorted(set(self.elements[current]["stereotypes"]) & set(PROTECTED_EXAMPLES))
            if held:
                raise ApiError("PROTECTED_STEREOTYPE", "part of a validation rule, a suite or a customization",
                               {"stereotype": held[0], "id": current})
            current = self.elements[current]["parent_id"]

    def _require_project(self) -> None:
        if not self.project_open:
            raise ApiError("NO_ACTIVE_PROJECT", "no project is open")
        meant = getattr(self.meant_for, "project_id", None)
        if meant not in (None, self.project_id) and "any_project" not in self.faults:                  # G-023
            raise ApiError("PROJECT_CHANGED", "another project is open now; read the project and its elements again")

    def _public(self, element_id: str) -> Dict[str, Any]:
        e = self.elements[element_id]
        stereotypes = sorted(e["stereotypes"])  # CL-ELM-002 B7: sorted by name
        return {"id": element_id, "type": e["type"], "name": e["name"], "parent_id": e["parent_id"],
                "applied_stereotypes": stereotypes}

    def _find(self, element_id: str) -> Dict[str, Any]:
        if element_id not in self.elements:
            raise ApiError("ELEMENT_NOT_FOUND", "element not found", {"id": element_id})
        return self.elements[element_id]

    def _subtree(self, element_id: str) -> List[str]:
        """Target first, then owned elements depth-first in containment order (CL-ELM-003 B9)."""
        order = [element_id]
        for child in self.elements[element_id]["children"]:
            order.extend(self._subtree(child))
        return order

    # -- CL-HSK-001
    def status(self) -> Tuple[int, Dict[str, Any]]:
        return _ok({"plugin_version": "fake-0.2.0", "api_version": self.api_version, "cameo_version": None,
                    "project_open": self.project_open, "port": self.port})

    # -- CL-HSK-002
    def capabilities(self) -> Tuple[int, Dict[str, Any]]:
        routes = [{"method": m, "path": p} for m, p in ROUTES_BY_API[self.api_version]]
        if "capabilities_missing_route" in self.faults:
            routes = [r for r in routes if not r["path"].endswith("/delete")]
        data = {"plugin_version": "fake-0.2.0", "api_version": self.api_version,
                "min_client_api_version": MIN_CLIENT_API_VERSION, "routes": routes,
                "element_types": list(SUPPORTED_TYPES_BY_API[self.api_version])}
        if self.api_version >= API_VERSION_2:
            data.update(relationship_types=list(RELATIONSHIP_TYPES_BY_API[self.api_version]), diagram_types=list(DIAGRAM_TYPES_BY_API[self.api_version]))
        if self.api_version >= API_VERSION_3:
            data["switches"] = {name: name in self.switches and "says_nothing_is_on" not in self.faults
                                for name in SWITCHES_BY_API[self.api_version]}
        return _ok(data)

    # -- CL-PRJ-001
    def project(self) -> Tuple[int, Dict[str, Any]]:
        self._require_project()
        project_id = _new_id() if "project_id_changes" in self.faults else self.project_id
        return _ok({"name": "Fake Project", "file_path": self.file_path, "root_model_id": self.root_id, "project_id": project_id})

    # -- CL-ELM-001
    def create_element(self, raw: bytes) -> Tuple[int, Dict[str, Any]]:
        body = validate_create(raw, self.api_version, self.faults)                       # B10, and B11 step 1
        with self.lock:                                   # B9: writes are serialized
            self._require_project()                       # B11 step 2
            kind, parent_id = body["type"], body["parent_id"]
            name = body["name"]

            def check_type():                             # B11 step 3
                if "accept_any_type" not in self.faults and kind not in SUPPORTED_TYPES_BY_API[self.api_version]:
                    raise ApiError("UNSUPPORTED_TYPE", f"unsupported type {kind!r}", {"type": kind})

            def check_parent():                           # B11 step 4
                if parent_id not in self.elements:
                    raise ApiError("PARENT_NOT_FOUND", "parent not found", {"parent_id": parent_id})

            order = (check_parent, check_type) if "check_parent_before_type" in self.faults else (check_type, check_parent)
            for check in order:
                check()
            if "create_in_suite" not in self.faults:
                self._refuse_protected(parent_id)         # G-019
            if kind in SYSML_TYPES and not self.sysml and "sysml_without_profile_ok" not in self.faults:
                # B1 / B11 step 5: never fall back to a plain UML element.
                raise ApiError("REQUIRED_PROFILE_MISSING", f"profile for {kind} is not available",
                               {"stereotype": kind})
            if not set(body.get("metaclasses", [])) <= set(PARENT_RULES) and "bind_unknown_metaclass" not in self.faults:
                raise ApiError("INVALID_VALUE", "no such metaclass", {"name": "metaclasses", "reason": "not_found"})   # B13
            parent = self.elements[parent_id]
            child_meta = BASE_METACLASS.get(kind, kind)               # B6: SysML tokens use their base row
            parent_meta = BASE_METACLASS.get(parent["type"], parent["type"])
            more = parent_meta in MORE_PARENTS and child_meta in MORE_PARENTS_TRIED
            new = kind in NEW_ELEMENT_TYPES_V8                        # CL-ELM-005
            if new:
                self._check_new_parent(kind, parent["type"])
            elif child_meta not in PARENT_RULES or (parent_meta not in PARENT_KINDS_PROBED and not more):
                raise _unmodeled("B6")                    # this pair has not been probed
            if not new and not more and child_meta in PARENT_RULES_PARTIAL and parent_meta not in PARENT_RULES[child_meta]:
                raise _unmodeled("B6")                    # row only partly probed (P-ELM-014)
            refused = (child_meta, parent_meta) in BRIDGE_REFUSED_PAIRS and "initial_state_in_machine" not in self.faults
            accepted = new or child_meta in MORE_PARENTS[parent_meta] if new or more else parent_meta in PARENT_RULES[child_meta]
            if (not accepted or refused) and "accept_any_parent" not in self.faults:
                raise ApiError("INVALID_PARENT_FOR_TYPE", f"a {kind} cannot be owned by a {parent['type']}",
                               {"type": kind, "parent_type": parent["type"]})
            if "reject_duplicate_names" in self.faults and any(self.elements[c]["name"] == name for c in parent["children"]):
                raise ApiError("INVALID_REQUEST", "duplicate name", {"field": "name", "reason": "duplicate"})  # fault only: B5 allows duplicates
            kept_name = name.strip() if "trim_names" in self.faults else name   # 7.2: stored exactly as given
            new_id = _new_id()
            self.elements[new_id] = {
                "type": CANONICAL_TYPE.get(kind, kind),   # B4, D-012
                "name": kept_name, "parent_id": parent_id,
                "stereotypes": [kind] if kind in SYSML_TYPES and self.sysml else [],
                "children": [],
            }
            parent["children"].append(new_id)
            if "Requirement" in self.elements[new_id]["stereotypes"]:
                self._number(new_id)
            if kind == "Comment" and "comment_text_as_name" not in self.faults:    # B8 (D-070): its text, for it has no name
                self.elements[new_id]["name"] = None
                if "comment_text_lost" not in self.faults:
                    self.properties[new_id] = {"body": kept_name}
            if body.get("metaclasses"):
                self.properties[new_id] = {"metaclasses": sorted(set(body["metaclasses"]))}
            if kind == "StateMachine" and "no_default_region" not in self.faults:
                # B12 (D-030): a new StateMachine comes with one Region, created in the same session.
                region_id = _new_id()
                if "unnamed_default_region" in self.faults:
                    region_name = ""
                elif "fixed_region_name" in self.faults:
                    region_name = "Region"
                else:
                    region_name = DEFAULT_REGION_NAME.format(machine=kept_name)
                self.elements[region_id] = {"type": "Region", "name": region_name, "parent_id": new_id,
                                            "stereotypes": [], "children": []}
                self.elements[new_id]["children"].append(region_id)
            return _ok(self._public(new_id))

    # -- CL-ELM-002
    def get_element(self, element_id: str) -> Tuple[int, Dict[str, Any]]:
        self._require_project()
        self._find(element_id)
        data = self._public(element_id)
        if "get_omits_stereotypes" in self.faults:
            data["applied_stereotypes"] = []
        return _ok(data)

    @staticmethod
    def _query_key(body: Dict[str, Any]) -> str:
        """What a cursor is bound to (B8): the parent and the filters, not the limit."""
        key = json.dumps([body["parent_id"], body.get("type"), body.get("name"), body.get("stereotype")])
        return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]

    def query(self, raw: bytes) -> Tuple[int, Dict[str, Any]]:
        body = validate_query(raw)                                    # B10 (INVALID_REQUEST first)
        self._require_project()                                       # G-010
        with self.lock:
            parent_id = body["parent_id"]
            if parent_id not in self.elements:                        # B4
                raise ApiError("PARENT_NOT_FOUND", "parent not found", {"parent_id": parent_id})
            key = self._query_key(body)
            offset = 0 if body.get("cursor") is None else _decode_cursor(body["cursor"], key)
            limit = body.get("limit", QUERY_LIMIT_DEFAULT)

            def matches(element_id: str) -> bool:
                e = self.elements[element_id]
                if "type" in body:
                    wanted = body["type"]
                    if "type_filter_follows_subtyping" in self.faults and wanted == "Class":
                        if e["type"] not in ({"Class"} | _CLASS_SUBTYPES):
                            return False
                    elif e["type"] != wanted:                         # B5: exact, no subtyping
                        return False
                if "name" in body and e["name"] != body["name"]:      # exact, case-sensitive
                    return False
                if "stereotype" in body and body["stereotype"] not in e["stereotypes"]:
                    return False
                return True

            hits = [c for c in self.elements[parent_id]["children"] if matches(c)]
            page = hits[offset:offset + limit]
            end = offset + limit
            more = end <= len(hits) if "query_trailing_empty_page" in self.faults else end < len(hits)
            children = lambda i: 0 if "child_count_zero" in self.faults else len(self.elements[i]["children"])  # noqa: E731
            return _ok({"items": [{**self._public(i), "child_count": children(i)} for i in page],
                        "next_cursor": _encode_cursor(end, key) if more else None})   # B9

    # -- CL-ELM-003
    def delete_element(self, element_id: str, raw: bytes) -> Tuple[int, Dict[str, Any]]:
        allow_write, token = validate_delete(raw, self.faults)        # B10
        if not allow_write and "any_project_for_previews" in self.faults:
            self.meant_for.project_id = None
        self._require_project()
        with self.lock:                                               # G-004: serialized with writes
            self._find(element_id)                                    # B6
            is_root = element_id == self.root_id
            if is_root and not ("preview_allows_root" in self.faults and not allow_write):
                raise ApiError("PROTECTED_ELEMENT", "the root model cannot be deleted", {"id": element_id})
            doomed = self._subtree(element_id)
            doomed += self._doomed_elsewhere(doomed)                  # B3, B9: outside the tree, after it
            now = self._preview_token(doomed)                         # B14: compared before anything is touched
            if token is not None and not hmac.compare_digest(token.encode("utf-8"), now.encode("ascii")) \
                    and "preview_token_ignored" not in self.faults:
                raise ApiError("PREVIEW_OUTDATED", "this is not what the preview showed; preview again")
            if allow_write or "preview_commits" in self.faults:
                self._remove(element_id, doomed)
            elif "preview_erases_shapes" in self.faults:              # what cancelling a real deletion does
                self._erase(doomed)
            if not allow_write:                                       # B1: preview by default
                listed = [{"id": i, "type": self.elements[i]["type"] if i in self.elements else "?",
                           "name": self.elements[i]["name"] if i in self.elements else None}
                          for i in doomed[:PREVIEW_LIMIT]]
                return _ok({"preview": True, "would_delete": listed, "count": len(doomed),
                            "truncated": len(doomed) > PREVIEW_LIMIT, "preview_token": now})
            return _ok({"preview": False, "deleted_count": len(doomed)})

    def _preview_token(self, doomed: List[str]) -> str:
        """B14: covers the project and all that would go, also beyond the 500 entries shown."""
        listed = [[i] + [self.elements[i][k] for k in ("type", "name", "parent_id")] for i in doomed]
        if "preview_token_counts_only" in self.faults:
            listed = [doomed[0], len(doomed)]
        elif "preview_token_from_shown" in self.faults:
            listed = listed[:PREVIEW_LIMIT]
        return hmac.new(self.token_key, json.dumps([self.project_id, listed]).encode("utf-8"), "sha256").hexdigest()

    def _remove(self, element_id: str, doomed: List[str]) -> None:
        parent_id = self.elements[element_id]["parent_id"]
        if parent_id is not None:
            self.elements[parent_id]["children"].remove(element_id)
        targets = [element_id] if "delete_keeps_children" in self.faults else doomed
        for i in targets:
            gone = self.elements.pop(i, None)
            if gone and gone["parent_id"] in self.elements and i in self.elements[gone["parent_id"]]["children"]:
                self.elements[gone["parent_id"]]["children"].remove(i)   # owned by a surviving element
            self.relationships.pop(i, None)
            for values in self.properties.values():                      # CL-ELM-003 B3: what it typed has no type now
                if values.get("type_id") == i:
                    values["type_id"] = None
                if i in values.get("partition_ids", ()):                 # a node that is in another one too (B3a)
                    values["partition_ids"] = [p for p in values["partition_ids"] if p != i]
            for table in (self.diagrams, self.properties, self.documentation, self.tags, self.transitions, self.behaviors):
                table.pop(i, None)
        self._loosen_flows(set(doomed))
        if "delete_keeps_shapes" not in self.faults:
            self._erase(doomed)


# ---------------------------------------------------------------- routing (G-011)

Handler = Callable[[FakeModel, Dict[str, str], bytes], Tuple[int, Dict[str, Any]]]
ROUTES: List[Tuple[str, Dict[str, Handler]]] = [
    ("/api/v1/status", {"GET": lambda m, p, raw: m.status()}),
    ("/api/v1/capabilities", {"GET": lambda m, p, raw: m.capabilities()}),
    ("/api/v1/project", {"GET": lambda m, p, raw: m.project()}),
    ("/api/v1/elements", {"POST": lambda m, p, raw: m.create_element(raw)}),
    ("/api/v1/elements/query", {"POST": lambda m, p, raw: m.query(raw)}),
    ("/api/v1/elements/{id}", {"GET": lambda m, p, raw: m.get_element(p["id"])}),
    ("/api/v1/elements/{id}/delete", {"POST": lambda m, p, raw: m.delete_element(p["id"], raw)}),
]
ROUTE_TABLES = {1: ROUTES, 2: ROUTES + PHASE2_ROUTES, 3: ROUTES + PHASE2_ROUTES + PHASE3_ROUTES,
                4: ROUTES + PHASE2_ROUTES + PHASE3_ROUTES + PHASE4_ROUTES,
                5: ROUTES + PHASE2_ROUTES + PHASE3_ROUTES + PHASE4_ROUTES + PHASE5_ROUTES}
ROUTE_TABLES[6] = ROUTE_TABLES[5] + PHASE6_ROUTES
ROUTE_TABLES[7] = ROUTE_TABLES[6] + PHASE7_ROUTES
ROUTE_TABLES[8] = ROUTE_TABLES[7] + PHASE8_ROUTES
ROUTE_TABLES[9] = ROUTE_TABLES[8] + PHASE9_ROUTES
ROUTE_TABLES[10] = ROUTE_TABLES[9] + PHASE10_ROUTES
ROUTE_TABLES[11] = ROUTE_TABLES[10]                                  # 5.13: only the MCP server is new
ROUTE_TABLES[12] = ROUTE_TABLES[10] + PHASE12_ROUTES + MATRIX_ROUTES


def _segments(raw_path: str, faults: frozenset) -> List[str]:
    """Split the RAW path on '/', then percent-decode each segment (G-011)."""
    if "decode_before_split" in faults:
        return unquote(raw_path).split("/")[1:]
    return [unquote(s) for s in raw_path.split("/")[1:]]


def resolve(raw_path: str, faults: frozenset = frozenset(), api_version: int = API_VERSION_12) -> Optional[Tuple[Dict[str, Handler], Dict[str, str]]]:
    """Exact, case-sensitive match. A literal segment beats a {param} at the first position where
    two matching templates differ (G-011)."""
    segs = _segments(raw_path, faults)
    found = []
    for template, methods in ROUTE_TABLES[api_version]:
        parts = template.split("/")[1:]
        if len(parts) != len(segs):
            continue
        params, rank = {}, []
        for part, seg in zip(parts, segs):
            if part.startswith("{"):
                if not seg:
                    break
                params[part[1:-1]] = seg
                rank.append(1)
            elif part == seg:
                rank.append(0)
            else:
                break
        else:
            found.append((rank, methods, params))
    if not found:
        return None
    found.sort(key=lambda f: f[0], reverse="template_shadows_literal" in faults)
    _, methods, params = found[0]
    return methods, params


def check_token(value: Optional[str], expected: str, path: str, faults: frozenset = frozenset()) -> None:
    """G-029: every request, status included, carries the token."""
    if "no_token_needed" in faults or "status_without_token" in faults and path == "/api/v1/status":
        return
    given, wanted = (value or "").encode("latin-1", "replace"), expected.encode("ascii")
    if not hmac.compare_digest(given, wanted) and not ("token_by_prefix" in faults and given and wanted.startswith(given)):
        raise ApiError("UNAUTHORIZED", "the request does not carry the token that the plugin shows in Cameo's window")


def own_host(value: Optional[str], faults: frozenset = frozenset()) -> bool:
    """G-020: 127.0.0.1 or localhost, with or without a port, which may be a tunnel's."""
    if "any_host" in faults:
        return True
    if "host_by_prefix" in faults:
        return (value or "").lower().startswith(("127.0.0.1", "localhost"))
    return re.fullmatch(r"(127\.0\.0\.1|localhost)(:[0-9]{1,5})?", value or "", re.IGNORECASE | re.ASCII) is not None


MAX_BODY = 1_048_576    # G-021


def read_body(headers: Any, stream: Any, faults: frozenset = frozenset()) -> bytes:
    """The body, declared or chunked. Never holds more than the limit."""
    limit = 10 ** 9 if "any_size" in faults else MAX_BODY
    if (headers.get("Transfer-Encoding") or "").strip().lower() != "chunked":
        length = int(headers.get("Content-Length") or 0)
        if length > limit:
            raise _invalid("too_large")
        return stream.read(length) if length else b""
    if "declared_size_only" in faults:
        limit = 10 ** 9
    body, too_large = b"", False
    while True:
        size = int(stream.readline(100).split(b";")[0], 16)
        if size > limit:
            raise _invalid("too_large")
        chunk = stream.read(size)
        stream.readline(100)
        if size == 0:
            break
        too_large = too_large or len(body) + size > limit
        body = b"" if too_large else body + chunk
    if too_large:
        raise _invalid("too_large")
    return body


class _Handler(BaseHTTPRequestHandler):
    server_version = "FakeCameoPlugin/0.2"

    def _send(self, status: int, content_type: str, data: bytes) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def handle(self) -> None:
        """G-024: a request that has not arrived in time is dropped."""
        self._arriving = threading.Timer(REQUEST_ARRIVES_S, self._drop)
        self._arriving.daemon = True
        if "stalled_headers_stay" not in self.server.model.faults:
            self._arriving.start()
        try:
            super().handle()
        except (ConnectionResetError, BrokenPipeError):
            pass
        finally:
            self._arriving.cancel()

    def _drop(self) -> None:
        try:
            self.connection.shutdown(socket.SHUT_RDWR)      # wakes a blocked read
        except OSError:
            pass

    def _dispatch(self, method: str) -> None:
        faults, places = self.server.model.faults, self.server.places
        if "stalled_clients_stay" in faults:
            self._arriving.cancel()
        entered = places.acquire(timeout=REQUEST_ARRIVES_S / 2 if "busy_after_waiting" in faults else 0)
        try:
            self._serve(method, entered or "any_number_at_once" in faults)
        finally:
            if entered:
                places.release()

    def _serve(self, method: str, entered: bool) -> None:
        model = self.server.model
        raw_path = urlparse(self.path).path
        try:
            if not entered:
                raise ApiError("BUSY", "too many requests at once; nothing was done, so try again")
            if not own_host(self.headers.get("Host"), model.faults):
                raise _invalid("host")
            if "token_after_routing" not in model.faults or resolve(raw_path, model.faults, model.api_version) is not None:
                check_token(self.headers.get(TOKEN_HEADER), self.server.token, raw_path, model.faults)
            raw = read_body(self.headers, self.rfile, model.faults)
            self._arriving.cancel()
            match = resolve(raw_path, model.faults, model.api_version)
            if match is None:
                if "html_404" in model.faults:
                    return self._send(404, "text/html", b"<html><body>404 Not Found</body></html>")
                raise ApiError("ROUTE_NOT_FOUND", f"no route {raw_path}")
            methods, params = match
            if method not in methods:
                raise ApiError("METHOD_NOT_ALLOWED", f"{method} is not allowed on {raw_path}")
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if raw and ctype != "application/json" and "any_content_type" not in model.faults:   # G-013
                raise _invalid("content_type")
            model.meant_for.project_id = None
            if names_project(method, raw_path):
                model.meant_for.project_id, raw = _take_project_id(raw, model.faults)
            status, payload = methods[method](model, params, raw)
            if method == "POST" and not raw_path.endswith(("/query", "/tree", "/save", "/image", "/run")) and payload["data"].get("preview") is not True \
                    and "check_only" not in payload["data"]:
                model.unsaved = True
        except ApiError as exc:
            status, payload = exc.status, exc.payload()
        except Exception:  # the contract promises INTERNAL_ERROR, never a stack trace
            status, payload = 500, ApiError("INTERNAL_ERROR", "unexpected failure").payload()
        self._send(status, "application/json", json.dumps(payload).encode("utf-8"))
        if payload.get("error", {}).get("details") == {"reason": "too_large"} or status == 401 or not entered:
            self._discard_rest()

    def _discard_rest(self) -> None:
        """G-021: a client that is still sending would otherwise lose the reply when the connection closes."""
        left = 2 * MAX_BODY
        try:
            self.wfile.flush()
            self.connection.settimeout(5)
            while left > 0:
                got = len(self.rfile.read1(65536))
                if not got:
                    return
                left -= got
        except OSError:
            pass

    def do_GET(self): self._dispatch("GET")
    def do_POST(self): self._dispatch("POST")
    def do_PUT(self): self._dispatch("PUT")
    def do_DELETE(self): self._dispatch("DELETE")
    def do_PATCH(self): self._dispatch("PATCH")

    def log_message(self, *args) -> None:
        pass


class FakePlugin:
    def __init__(self, scenario: str = "sysml-project", port: int = 0, faults: Iterable[str] = (),
                 api_version: int = API_VERSION, file_path: Optional[str] = None, with_suite: bool = False,
                 switches: Iterable[str] = SWITCHES, token: str = TEST_TOKEN) -> None:
        self.model = FakeModel(scenario, faults, api_version, file_path, with_suite, switches)
        host = "0.0.0.0" if "bind_all_interfaces" in self.model.faults else "127.0.0.1"  # A-004
        self._server = ThreadingHTTPServer((host, port), _Handler)
        self._server.model = self.model
        self._server.token = token
        self._server.places = threading.Semaphore(REQUESTS_MAX)       # G-024
        self.model.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.model.port}"

    def start(self) -> "FakePlugin":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)
