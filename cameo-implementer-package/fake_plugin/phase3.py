"""Phase 3 of the fake: specifications, stereotypes, state machines, the tree and saving (contract 5.5,
api_version 3).

As in phase2.py, this follows the contract's DECISIONs. It answers 501 UNMODELED for what only Cameo knows:
stereotypes defined in the model, and deleting something that another element refers to.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from contract_constants import (AGGREGATIONS, BASE_METACLASS, BEHAVIOR_NAME, BEHAVIOR_SLOTS, CODE_FIELDS, PARENT_RULES, PROTECTED_BY_RULE, REFUSED_EXAMPLES, PROTECTED_EXAMPLES,
                                PACKAGE_VISIBILITIES, PLAIN_TIME_RE, PROFILE_REQUEST_FIELDS, PROPERTIES_BY_API, PROPERTIES_V8, QUERY_LIMIT_DEFAULT, QUERY_LIMIT_MAX,
                                REFERENCE_TYPES, RUNNABLE_PROPERTIES, RUNNABLE_TEXT, VISIBILITIES, CHECK_ONLY, SAVE_PROJECT, SAVE_REQUEST_FIELDS, SPECIFICATION_REQUEST_FIELDS,
                                STEREOTYPE_REQUEST_FIELDS, SYSML_TAGS, SYSML_TYPES, TRANSITION_NAME,
                                TRANSITION_REQUEST_FIELDS, TREE_DEPTH_DEFAULT, TREE_DEPTH_MAX, TREE_REQUEST_FIELDS,
                                TRIGGER_FIELDS, TRIGGER_KINDS, UNNAMED_TYPES)

from .common import ApiError, _boolean, _integer, _invalid, _json_object, _ok, _optional_string, _required_string, _unmodeled, _keep_formatting, stored

PHASE3_FAULTS = (
    "protect_two_packages_only", "apply_table_stereotype",
    "ignore_unknown_property", "partial_specification", "rename_follows", "lower_above_upper", "any_reference",
    "omit_unset_properties", "apply_wrong_stereotype", "cameo_decides_the_fit", "ignore_unknown_tag", "stereotype_keeps_type",
    "transition_across_regions", "unnamed_transition", "triggers_append", "behaviors_clear_unspecified",
    "tree_ignores_depth", "save_without_guard",
    "new_requirement_loses_id", "list_tagged_values", "guard_left_behind", "list_documentation", "list_profile_bookkeeping",
    "apply_protected_stereotype", "edit_rules", "mixed_composition_keeps_its_part",
)
SWITCH_FAULTS = ("ignores_switches", "constraint_text_is_free", "any_time_is_plain", "previews_a_save_when_off", "says_nothing_is_on")
Reply = Tuple[int, Dict[str, Any]]
DEFAULTS = {"aggregation": "none", "lower": 1, "upper": 1, "is_abstract": False, "is_conjugated": False,
            "is_derived": False, "is_read_only": False, "is_ordered": False, "is_unique": True, "is_service": True,
            "is_behavior": False, "visibility": "public", "metaclasses": [], "subject_ids": [], "partition_ids": []}


# ---------------------------------------------------------------- validation (needs no model)

def _nullable_text(body: Dict[str, Any], key: str, field: str) -> None:
    if key in body and body[key] is not None:
        if not isinstance(body[key], str):
            raise _invalid("wrong_type", field)
        if not body[key].strip():
            raise _invalid("blank", field)


def _something(body: Dict[str, Any]) -> Dict[str, Any]:
    if not body:
        raise _invalid("nothing_to_set")
    return body


def _check_property(name: str, value: Any) -> None:
    """CL-SPC-002 B6: the JSON form of one property value."""
    kind, field = PROPERTIES_V8[name][0], "properties." + name
    number = isinstance(value, int) and not isinstance(value, bool)
    if kind == "text":
        return _nullable_text({name: value}, name, field)
    strings = isinstance(value, list) and all(isinstance(v, str) for v in value)
    fits = {"boolean": isinstance(value, bool), "aggregation": isinstance(value, str), "lower": number,
            "upper": number or isinstance(value, str), "reference": value is None or isinstance(value, str),
            "references": strings, "names": strings, "visibility": isinstance(value, str)}[kind]
    if not fits:
        raise _invalid("wrong_type", field)
    if kind == "aggregation" and value not in AGGREGATIONS or kind == "visibility" and value not in VISIBILITIES:
        raise _invalid("not_allowed", field)
    if (number and value > 2 ** 31 - 1 or kind == "lower" and value < 0
            or kind == "upper" and value != "*" and (not number or value < 1)):
        raise _invalid("out_of_range", field)


def validate_specification(raw: bytes, faults: frozenset, known: Dict[str, Any]) -> Dict[str, Any]:
    body = _json_object(raw, SPECIFICATION_REQUEST_FIELDS)
    _optional_string(body, "name")
    _nullable_text(body, "documentation", "documentation")
    for field in sorted({"name", "documentation"} & set(body), reverse=True):
        body[field] = stored(body[field], field, "name" if field == "name" else "text", faults)
    if "properties" in body:
        if not isinstance(body["properties"], dict):
            raise _invalid("wrong_type", "properties")
        for name in sorted(body["properties"]):
            if name not in known:
                if "ignore_unknown_property" in faults:
                    continue
                raise _invalid("unknown", "properties." + name)
        for name in sorted(set(body["properties"]) & set(known)):
            _check_property(name, body["properties"][name])
            if name == "body":
                body["properties"][name] = stored(body["properties"][name], "properties.body", "text", faults)
            elif name in RUNNABLE_PROPERTIES:
                stored(body["properties"][name], "properties." + name, "code", faults)
    return _something({k: v for k, v in body.items() if k != "properties" or v})


def _checkable(fields: Tuple[str, ...], api_version: int) -> Tuple[str, ...]:
    return fields + ((CHECK_ONLY,) if api_version >= 6 else ())            # CL-STR-004


def validate_stereotype(raw: bytes, api_version: int = 3, faults: frozenset = frozenset()) -> Dict[str, Any]:
    body = _json_object(raw, _checkable(STEREOTYPE_REQUEST_FIELDS, api_version))
    _required_string(body, "stereotype")
    _optional_string(body, "profile")
    if not isinstance(body.get("values", {}), dict):
        raise _invalid("wrong_type", "values")
    for tag, value in sorted(body.get("values", {}).items()):
        if isinstance(value, list):
            body["values"][tag] = [stored(one, "values." + tag, "text", faults) for one in value]
        else:
            body["values"][tag] = stored(value, "values." + tag, "text", faults)
    _boolean(body, CHECK_ONLY)
    return body


def _check_code(body: Dict[str, Any], key: str, faults: frozenset = frozenset()) -> None:
    """An opaque behaviour: null, or {language, body}, both non-blank."""
    value = body.get(key)
    if value is None:
        return
    if not isinstance(value, dict):
        raise _invalid("wrong_type", key)
    unknown = sorted(set(value) - set(CODE_FIELDS))
    if unknown:
        raise _invalid("unknown", f"{key}.{unknown[0]}")
    for field in CODE_FIELDS:
        _nested_strings(value, key, (field,))
        stored(value[field], f"{key}.{field}", "code", faults)


def _nested_strings(value: Dict[str, Any], prefix: str, required: Tuple[str, ...]) -> None:
    for field in required:
        where = f"{prefix}.{field}"
        if field not in value:
            raise _invalid("missing", where)
        if not isinstance(value[field], str):
            raise _invalid("wrong_type", where)
        if not value[field].strip():
            raise _invalid("blank", where)


def validate_transition(raw: bytes, faults: frozenset = frozenset()) -> Dict[str, Any]:
    body = _json_object(raw, TRANSITION_REQUEST_FIELDS)
    if "triggers" in body:
        if not isinstance(body["triggers"], list):
            raise _invalid("wrong_type", "triggers")
        for i, trigger in enumerate(body["triggers"]):
            where = f"triggers[{i}]"
            if not isinstance(trigger, dict):
                raise _invalid("wrong_type", where)
            unknown = sorted(set(trigger) - set(TRIGGER_FIELDS))
            if unknown:
                raise _invalid("unknown", f"{where}.{unknown[0]}")
            _nested_strings(trigger, where, ("kind",))
            if trigger["kind"] not in TRIGGER_KINDS:
                raise _invalid("not_allowed", where + ".kind")
            wanted, other = ("signal_id", "expression") if trigger["kind"] == "signal" else ("expression", "signal_id")
            _nested_strings(trigger, where, (wanted,))
            stored(trigger.get("expression"), where + ".expression", "code", faults)
            if "name" in trigger:
                _nested_strings(trigger, where, ("name",))
                trigger["name"] = stored(trigger["name"], where + ".name", "name", faults)
            if other in trigger:
                raise _invalid("not_allowed", f"{where}.{other}")
    _nullable_text(body, "guard", "guard")
    stored(body.get("guard"), "guard", "code", faults)
    _check_code(body, "effect", faults)
    return _something(body)


def validate_behaviors(raw: bytes, faults: frozenset = frozenset()) -> Dict[str, Any]:
    body = _json_object(raw, BEHAVIOR_SLOTS)
    for slot in BEHAVIOR_SLOTS:
        _check_code(body, slot, faults)
    return _something(body)


def _is_plain_time(expression: str) -> bool:
    return re.fullmatch(PLAIN_TIME_RE, expression) is not None


def validate_tree(raw: bytes) -> Dict[str, Any]:
    body = _json_object(raw, TREE_REQUEST_FIELDS)
    _required_string(body, "root_id")
    _integer(body, "depth", 1, TREE_DEPTH_MAX)
    _integer(body, "limit", 1, QUERY_LIMIT_MAX)
    return body


def _bad_value(name: str, reason: str) -> ApiError:
    return ApiError("INVALID_VALUE", f"{name}: {reason}", {"name": name, "reason": reason})


def _not_applicable(element: Dict[str, Any], name: str) -> ApiError:
    return ApiError("NOT_APPLICABLE", f"a {element['type']} has no {name}", {"type": element["type"], "name": name})


class Phase3Mixin:
    """Mixed into FakeModel, which owns properties, documentation, tags, transitions and behaviors."""

    def _needs_switch(self, name: str, value: Any) -> bool:
        free = {"constraint_text_is_free": ("expression",), "condition_text_is_free": RUNNABLE_PROPERTIES[2:],
                "flow_guard_is_free": ("guard",)}
        return name in RUNNABLE_PROPERTIES and value is not None and not any(
            name in names for fault, names in free.items() if fault in self.faults)

    def _require_switch(self, name: str, needed: bool = True) -> None:
        """G-025."""
        if needed and name not in self.switches and "ignores_switches" not in self.faults:
            raise ApiError("SWITCHED_OFF", f"{name} is off; only whoever starts Cameo can switch it on", {"switch": name})

    def _number(self, element_id: str) -> None:
        """CL-STR-001 B6: Cameo gives a new Requirement an Id of its own."""
        self.numbered = getattr(self, "numbered", 0) + 1
        self.tags.setdefault(element_id, {}).setdefault("Requirement", {})["Id"] = str(self.numbered)

    def _referenced(self, doomed: Set[str]) -> bool:
        """Does an element that stays refer to one of these?"""
        for owner, values in self.properties.items():
            for name, value in values.items():
                if owner not in doomed and name not in ("type_id", "partition_ids") and name.endswith(("_id", "_ids")):
                    if doomed & set(value if isinstance(value, list) else [value]):
                        return True
        return any(t["signal_id"] in doomed for i, x in self.transitions.items() if i not in doomed for t in x["triggers"])

    # -- CL-SPC-001
    def _specification(self, element_id: str) -> Dict[str, Any]:
        e = self.elements[element_id]
        values = self.properties.get(element_id, {})
        properties = {n: json.loads(json.dumps(values.get(n, DEFAULTS.get(n))))
                      for n, (_, types) in PROPERTIES_BY_API[self.api_version].items() if e["type"] in types}
        properties.update(self._conditions(element_id, properties))
        if "omit_unset_properties" in self.faults:
            properties = {n: v for n, v in properties.items() if n in values}
        tags = self.tags.get(element_id, {})
        stereotypes = [{"name": s, "profile": "MagicDraw Profile" if s in PROTECTED_BY_RULE else
                        "Validation Profile" if s in PROTECTED_EXAMPLES else "SysML",
                        "values": {t: tags.get(s, {}).get(t) for t in SYSML_TAGS.get(s, {})}}
                       for s in sorted(e["stereotypes"])]
        return {"id": element_id, "type": e["type"], "name": e["name"],
                "documentation": self.documentation.get(element_id), "properties": properties, "stereotypes": stereotypes}

    def get_specification(self, element_id: str) -> Reply:
        self._require_project()
        with self.lock:
            self._find(element_id)
            return _ok(self._specification(element_id))

    # -- CL-SPC-002
    def _check_references(self, name: str, value: Any, of: str) -> None:
        if "any_reference" in self.faults or of == "Lifeline" and value is None:
            return
        for target in value if isinstance(value, list) else [value]:
            if target is None:
                continue
            if target not in self.elements:
                raise _bad_value(name, "not_found")
            if self.elements[target]["type"] not in REFERENCE_TYPES[name] and of != "Lifeline":
                raise _bad_value(name, "wrong_element_type")

    def set_specification(self, element_id: str, raw: bytes) -> Reply:
        known = PROPERTIES_BY_API[self.api_version]
        body = validate_specification(raw, self.faults, known)
        with self.lock:
            self._require_project()
            self._require_switch(RUNNABLE_TEXT, any(self._needs_switch(n, v) for n, v in body.get("properties", {}).items()))
            element = self._find(element_id)
            if "edit_rules" not in self.faults:
                self._refuse_protected(element_id)                         # G-019
            wanted = {k: v for k, v in body.get("properties", {}).items() if k in known}
            if "partial_specification" in self.faults and "name" in body:
                element["name"] = body["name"]                             # written before everything is checked
            if "name" in body and element["type"] in UNNAMED_TYPES:
                raise _not_applicable(element, "name")
            for name in sorted(wanted):
                if element["type"] not in known[name][1]:
                    raise _not_applicable(element, name)
            for name in sorted(wanted):
                if name in REFERENCE_TYPES:
                    self._check_references(name, wanted[name], element["type"])
                if name == "metaclasses" and not set(wanted[name]) <= set(PARENT_RULES):
                    raise _bad_value(name, "not_found")
            self._check_new_references(element_id, wanted)                                    # CL-SPC-005
            if wanted.get("visibility", "public") not in PACKAGE_VISIBILITIES and "any_visibility" not in self.faults:   # CL-SPC-003 B2
                if self.elements[element["parent_id"]]["type"] in ("Model", "Package", "Profile"):
                    raise _bad_value("visibility", "not_in_package")
            self._check_conditions(element_id, wanted)
            after = {**DEFAULTS, **self.properties.get(element_id, {}), **wanted}
            if {"lower", "upper"} & set(wanted) and "lower_above_upper" not in self.faults:
                if after["upper"] != "*" and after["lower"] > after["upper"]:
                    raise _bad_value("lower", "above_upper")
            if "documentation" in body:
                _keep_formatting("documentation", self.documentation.get(element_id), body["documentation"], self.faults)
            if "body" in wanted:
                _keep_formatting("body", self.properties.get(element_id, {}).get("body"), wanted["body"], self.faults)
            # Everything is checked: write.
            if "name" in body:
                if "rename_follows" in self.faults:
                    for child in element["children"]:
                        self.elements[child]["name"] = (self.elements[child]["name"] or "").replace(element["name"], body["name"])
                element["name"] = body["name"]
            if "documentation" in body:
                self.documentation.pop(element_id, None)
                if body["documentation"] is not None:
                    self.documentation[element_id] = body["documentation"]
                    if "list_documentation" in self.faults:
                        self._add("Comment", None, element_id)             # CL-ELM-002 B13 keeps it out
            if "metaclasses" in wanted:
                wanted["metaclasses"] = sorted(set(wanted["metaclasses"]))
                if "list_profile_bookkeeping" in self.faults:
                    self._add("Extension", "", element_id)
            for name in {"subject_ids", "partition_ids"} & set(wanted):
                wanted[name] = sorted(set(wanted[name]))
            wanted = self._write_conditions(element_id, wanted)
            if wanted:
                self.properties.setdefault(element_id, {}).update(wanted)
            return _ok(self._specification(element_id))

    # -- CL-STR-001
    def _check_tag(self, stereotype: str, tag: str, value: Any) -> None:
        kind = SYSML_TAGS.get(stereotype, {}).get(tag)
        if kind is None:
            if "ignore_unknown_tag" in self.faults:
                return
            raise _bad_value(tag, "unknown_tag")
        if value is None:
            return
        if not isinstance(value, bool if kind == "boolean" else str):
            raise _bad_value(tag, "wrong_type")
        if isinstance(kind, tuple) and value not in kind:
            raise _bad_value(tag, "unknown_literal")

    def apply_stereotype(self, element_id: str, raw: bytes) -> Reply:
        body = validate_stereotype(raw, self.api_version, self.faults)
        with self.lock:
            self._require_project()
            element, name = self._find(element_id), body["stereotype"]
            if any(e["type"] == "Stereotype" and e["name"] == name for e in self.elements.values()):
                raise _unmodeled("CL-STR-001 B3")                          # a stereotype defined in the model
            self._refuse_protected(element_id)                             # G-019
            if name in REFUSED_EXAMPLES and "profile" not in body:
                missed = ("protect_two_packages_only" in self.faults and name in PROTECTED_BY_RULE
                          or "apply_table_stereotype" in self.faults and name not in PROTECTED_EXAMPLES)
                if "apply_protected_stereotype" not in self.faults and not missed:
                    raise ApiError("PROTECTED_STEREOTYPE", "it could make Cameo run text from the model",
                                   {"stereotype": name, "id": None})
                element["stereotypes"].append(name)
                return _ok(self._specification(element_id))
            if not self.sysml or name not in SYSML_TYPES or body.get("profile", "SysML") != "SysML":
                raise ApiError("STEREOTYPE_NOT_FOUND", "no such stereotype",
                               {"stereotype": name, "profile": body.get("profile")})
            fits = element["type"] in (name, BASE_METACLASS[name])         # CL-STR-001 B3: narrower than Cameo's own check
            if "cameo_decides_the_fit" in self.faults:
                fits = fits or (BASE_METACLASS[name], element["type"]) in {("Class", "Activity"), ("DataType", "Enumeration"), ("Property", "Port")}
            if not fits and "apply_wrong_stereotype" not in self.faults:
                raise _not_applicable(element, name)
            values = body.get("values", {})
            for tag in sorted(values):
                self._check_tag(name, tag, values[tag])
                if SYSML_TAGS.get(name, {}).get(tag) == "string":
                    _keep_formatting(tag, self.tags.get(element_id, {}).get(name, {}).get(tag), values[tag], self.faults)
            new = name not in element["stereotypes"]
            if body.get(CHECK_ONLY) and "check_only_writes" not in self.faults:                # CL-STR-004
                return self._checked(element_id, new or bool(values))
            if new:
                element["stereotypes"].append(name)
                if name == "Requirement":
                    self._number(element_id)
                if "stereotype_keeps_type" not in self.faults:
                    element["type"] = name                                 # CL-ELM-002 B5
            if new and "new_requirement_loses_id" in self.faults:
                values = {t: v for t, v in values.items() if t != "Id"}
            self.tags.setdefault(element_id, {}).setdefault(name, {}).update(values)
            if values and "list_tagged_values" in self.faults:
                self._add("StringTaggedValue", None, element_id)
            return _ok(self._specification(element_id))

    # -- CL-STR-002
    def apply_profile(self, element_id: str, raw: bytes) -> Reply:
        body = _json_object(raw, _checkable(PROFILE_REQUEST_FIELDS, self.api_version))
        _required_string(body, "profile_id")
        _boolean(body, CHECK_ONLY)
        with self.lock:
            self._require_project()
            element = self._find(element_id)
            self._refuse_protected(element_id)                             # G-019
            if element["type"] not in ("Model", "Package", "Profile"):
                raise _not_applicable(element, "profile_id")
            profile = self.elements.get(body["profile_id"], self._own_profiles().get(body["profile_id"]))
            if profile is None:
                raise _bad_value("profile_id", "not_found")
            if profile["type"] != "Profile":
                raise _bad_value("profile_id", "wrong_element_type")
            applied = element.setdefault("profiles", set())
            if body.get(CHECK_ONLY):
                return self._checked(element_id, body["profile_id"] not in applied)
            applied.add(body["profile_id"])
            return _ok({"id": element_id, "applied_profile_ids": sorted(applied)})

    # -- CL-STM-001
    def _create_transition(self, source_id: str, target_id: str, details: Dict[str, Any]) -> str:
        source, target = self.elements[source_id], self.elements[target_id]
        if source["type"] not in ("State", "Pseudostate") or target["type"] != "State":
            raise ApiError("INVALID_ENDPOINTS", "these ends cannot be related", {**details, "reason": "type"})
        if source["parent_id"] != target["parent_id"] and "transition_across_regions" not in self.faults:
            raise ApiError("INVALID_ENDPOINTS", "the ends are in different regions", {**details, "reason": "region"})
        name = "" if "unnamed_transition" in self.faults else TRANSITION_NAME.format(source=source["name"], target=target["name"])
        rel_id = self._add("Transition", name, source["parent_id"])
        self.relationships[rel_id] = {"type": "Transition", "source_id": source_id, "target_id": target_id,
                                      "part_property_id": None}
        self.transitions[rel_id] = {"triggers": [], "guard": None, "effect": None}
        return rel_id

    def _find_transition(self, element_id: str) -> Dict[str, Any]:
        element = self._find(element_id)
        if element_id not in self.transitions:
            raise _not_applicable(element, "transition")
        return self.transitions[element_id]

    def _transition(self, element_id: str) -> Dict[str, Any]:
        r = self.relationships[element_id]
        return json.loads(json.dumps({"id": element_id, "name": self.elements[element_id]["name"], "source_id": r["source_id"],
                                      "target_id": r["target_id"], **self.transitions[element_id]}))

    def get_transition(self, element_id: str) -> Reply:
        self._require_project()
        with self.lock:
            self._find_transition(element_id)
            return _ok(self._transition(element_id))

    def set_transition(self, element_id: str, raw: bytes) -> Reply:
        body = validate_transition(raw, self.faults)
        with self.lock:
            self._require_project()
            plain = lambda t: t["kind"] == "signal" or t["kind"] == "time" and (    # noqa: E731
                "any_time_is_plain" in self.faults or _is_plain_time(t["expression"]))
            self._require_switch(RUNNABLE_TEXT, body.get("guard") is not None or body.get("effect") is not None
                                 or not all(plain(t) for t in body.get("triggers", [])))
            self._find(element_id)
            self._refuse_protected(element_id)                             # G-019
            transition = self._find_transition(element_id)
            triggers = []
            for i, t in enumerate(body.get("triggers", [])):
                signal = self.elements.get(t.get("signal_id"))
                if t["kind"] == "signal" and (signal is None or signal["type"] != "Signal"):
                    raise _bad_value(f"triggers[{i}].signal_id", "not_found" if signal is None else "wrong_element_type")
                default = signal["name"] if signal else t["expression"]
                triggers.append({"kind": t["kind"], "name": t.get("name", default), "signal_id": t.get("signal_id"),
                                 "expression": t.get("expression")})
            if "triggers" in body:
                transition["triggers"] = (transition["triggers"] if "triggers_append" in self.faults else []) + triggers
            if "guard" in body and transition["guard"] is not None and "guard_left_behind" in self.faults:
                self._add("Constraint", "old guard", element_id)
            for field in ("guard", "effect"):
                if field in body:
                    transition[field] = body[field]
            return _ok(self._transition(element_id))

    # -- CL-STM-002
    def _behaviors(self, element_id: str) -> Dict[str, Any]:
        element = self._find(element_id)
        if element["type"] != "State":
            raise _not_applicable(element, "behaviors")
        return self.behaviors.setdefault(element_id, {slot: None for slot in BEHAVIOR_SLOTS})

    def _behaviors_reply(self, element_id: str) -> Reply:
        return _ok({"id": element_id, **json.loads(json.dumps(self.behaviors[element_id]))})

    def get_behaviors(self, element_id: str) -> Reply:
        self._require_project()
        with self.lock:
            self._behaviors(element_id)
            return self._behaviors_reply(element_id)

    def set_behaviors(self, element_id: str, raw: bytes) -> Reply:
        body = validate_behaviors(raw, self.faults)
        with self.lock:
            self._require_project()
            self._require_switch(RUNNABLE_TEXT, any(body.get(slot) is not None for slot in BEHAVIOR_SLOTS))
            self._find(element_id)
            self._refuse_protected(element_id)                             # G-019
            behaviors, state = self._behaviors(element_id), self.elements[element_id]["name"]
            for slot in BEHAVIOR_SLOTS:
                if slot in body or "behaviors_clear_unspecified" in self.faults:
                    code = body.get(slot)
                    behaviors[slot] = None if code is None else {"name": BEHAVIOR_NAME.format(state=state, slot=slot), **code}
            return self._behaviors_reply(element_id)

    # -- CL-TRE-001
    def tree(self, raw: bytes) -> Reply:
        body = validate_tree(raw)
        with self.lock:
            self._require_project()
            root_id = body["root_id"]
            self._find(root_id)
            deepest = 10 ** 6 if "tree_ignores_depth" in self.faults else body.get("depth", TREE_DEPTH_DEFAULT)
            found: List[Dict[str, Any]] = []

            def walk(element_id: str, depth: int) -> None:
                found.append({**self._public(element_id), "depth": depth,
                              "child_count": len(self.elements[element_id]["children"])})
                if depth < deepest:
                    for child in self.elements[element_id]["children"]:
                        walk(child, depth + 1)

            walk(root_id, 0)
            limit = body.get("limit", QUERY_LIMIT_DEFAULT)
            return _ok({"items": found[:limit], "truncated": len(found) > limit})

    # -- CL-PRJ-002. The fake writes no file; it has one only when started with file_path.
    def save_project(self, raw: bytes) -> Reply:
        allow_write = _boolean(_json_object(raw, SAVE_REQUEST_FIELDS), "allow_write")
        with self.lock:
            self._require_project()
            self._require_switch(SAVE_PROJECT, allow_write or "previews_a_save_when_off" not in self.faults)
            if self.file_path is None:
                raise ApiError("PROJECT_NOT_SAVABLE", "the project has no file", {"reason": "no_file"})
            if allow_write or "save_without_guard" in self.faults:
                self.unsaved = False
            return _ok({"preview": not allow_write, "saved": allow_write, "file_path": self.file_path,
                        "unsaved_changes": self.unsaved})


PHASE3_ROUTES = [
    ("/api/v1/elements/{id}/specification", {"GET": lambda m, p, raw: m.get_specification(p["id"]),
                                             "POST": lambda m, p, raw: m.set_specification(p["id"], raw)}),
    ("/api/v1/elements/{id}/stereotypes", {"POST": lambda m, p, raw: m.apply_stereotype(p["id"], raw)}),
    ("/api/v1/elements/{id}/profiles", {"POST": lambda m, p, raw: m.apply_profile(p["id"], raw)}),
    ("/api/v1/transitions/{id}", {"GET": lambda m, p, raw: m.get_transition(p["id"]),
                                  "POST": lambda m, p, raw: m.set_transition(p["id"], raw)}),
    ("/api/v1/states/{id}/behaviors", {"GET": lambda m, p, raw: m.get_behaviors(p["id"]),
                                       "POST": lambda m, p, raw: m.set_behaviors(p["id"], raw)}),
    ("/api/v1/elements/tree", {"POST": lambda m, p, raw: m.tree(raw)}),
    ("/api/v1/project/save", {"POST": lambda m, p, raw: m.save_project(raw)}),
]
