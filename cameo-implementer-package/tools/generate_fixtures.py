"""Regenerate fixtures/*.json from the fake plugin.

These fixtures are ILLUSTRATIVE: they show the DECISION-level schema produced by the fake.
They are replaced by captures from a live Cameo once the probes behind each clause are
reviewed (contract section 2.1). Run: python -m tools.generate_fixtures --write

A fixture may have setup steps; they run first and their results are recorded under
"given". Tokens like <ROOT>, <PKG> and <A> in a later step stand for IDs created earlier.
"""
import json
import os
import sys
from typing import Any, Dict, List

from conformance import client
from contract_constants import DEFAULT_PORT, names_project
from fake_plugin.server import FakePlugin

E = "/api/v1/elements"

TREE = [  # <PKG> under the root, <A> (Class) and <B> (Class) inside it
    ("<PKG>", "POST", E, {"type": "Package", "name": "Pkg", "parent_id": "<ROOT>"}),
    ("<A>", "POST", E, {"type": "Class", "name": "A", "parent_id": "<PKG>"}),
    ("<B>", "POST", E, {"type": "Class", "name": "B", "parent_id": "<PKG>"}),
]

R, D = "/api/v1/relationships", "/api/v1/diagrams"
GEN = ("<GEN>", "POST", R, {"type": "Generalization", "source_id": "<B>", "target_id": "<A>"})
BDD = TREE[:1] + [
    ("<A>", "POST", E, {"type": "Block", "name": "A", "parent_id": "<PKG>"}),
    ("<B>", "POST", E, {"type": "Block", "name": "B", "parent_id": "<PKG>"}), GEN,
    ("<DGM>", "POST", D, {"type": "BDD", "name": "Structure", "parent_id": "<PKG>"}),
    ("<SHAPE-A>", "POST", D + "/<DGM>/shapes", {"element_id": "<A>", "x": 100, "y": 50}),
    ("<SHAPE-B>", "POST", D + "/<DGM>/shapes", {"element_id": "<B>", "x": 100, "y": 300}),
]
DRAWN = BDD + [("<PATH>", "POST", D + "/<DGM>/paths", {"relationship_id": "<GEN>"})]
MACHINE = TREE[:1] + [("<A>", "POST", E, {"type": "StateMachine", "name": "M", "parent_id": "<PKG>"}),
                      ("<REGION>", "POST", E, {"type": "Region", "name": "R", "parent_id": "<A>"}),
                      ("<OFF>", "POST", E, {"type": "State", "name": "Off", "parent_id": "<REGION>"}),
                      ("<ON>", "POST", E, {"type": "State", "name": "On", "parent_id": "<REGION>"}),
                      ("<GO>", "POST", R, {"type": "Transition", "source_id": "<OFF>", "target_id": "<ON>"})]
REQ = TREE[:1] + [("<A>", "POST", E, {"type": "Requirement", "name": "Start", "parent_id": "<PKG>"})]
# api_version -> the clauses it brings and their extra placeholders; the longest matching prefix wins.
CLAUSES_BY_API = {
    2: (("CL-REL-", "CL-DGM-"), ", <GEN>, <DGM>, <SHAPE-A>, <SHAPE-B>"),
    3: (("CL-SPC-", "CL-STR-", "CL-STM-", "CL-TRE-", "CL-PRJ-002"), ", <PART>, <REGION>, <OFF>, <ON>, <GO>"),
    4: (("CL-DGM-005", "CL-DGM-006", "CL-DGM-007", "CL-DGM-008", "CL-DGM-009", "CL-DSP-", "CL-GUI-"),
        ", <GEN>, <DGM>, <SHAPE-A>, <SHAPE-B>, <PATH>"),
    5: (("CL-REL-003", "CL-REL-004", "CL-VAL-"), ", <REQ>, <START>, <STEP>"),
    6: (("CL-ELM-004", "CL-REL-005", "CL-REL-006", "CL-REL-007", "CL-SPC-003", "CL-SPC-004", "CL-STR-003", "CL-STR-004"), ", <CASE>, <OTHER>, <STEP>, <CHOICE>"),
    7: (("CL-DGM-010", "CL-DGM-011", "CL-DGM-012", "CL-REL-008", "CL-REL-009"),
        ", <CAR>, <AXLE>, <WHEEL>, <FRONT>, <REAR>, <LEFT>, <SHAFT>, <DGM>, <SHAPE-FRONT>, <SHAPE-REAR>, <SHAPE-LEFT>"),
    8: (("CL-DGM-013", "CL-DGM-014", "CL-DGM-015", "CL-ELM-005", "CL-SPC-005"),
        ", <ACT>, <DRIVER>, <CAR>, <STEER>, <TALK>, <DGM>, <NODE>"),
    9: (("CL-LBL-", "CL-DSP-003", "CL-TXT-"), ", <FEEDS>, <DGM>, <SHAPE-A>, <SHAPE-B>, <LINE>"),
    10: (("CL-REQ-",), ", <REQ>"),
    12: (("CL-TAB-", "CL-MTX-"), ", <REQ>, <TABLE>, <MATRIX>"),
}


def api_of(clause: str) -> int:
    found = [(len(p), api) for api, (prefixes, _) in CLAUSES_BY_API.items() for p in prefixes if clause.startswith(p)]
    return max(found)[1] if found else 1

TRACED = TREE[:1] + [("<A>", "POST", E, {"type": "Block", "name": "Pump", "parent_id": "<PKG>"}),
                     ("<REQ>", "POST", E, {"type": "Requirement", "name": "Start", "parent_id": "<PKG>"})]
TABLE = {"name": "Overview", "parent_id": "<PKG>", "types": ["Requirement"], "scope_ids": ["<PKG>"], "columns": ["id", "text"]}
TABLED = TRACED + [("<TABLE>", "POST", "/api/v1/tables", TABLE)]
MATRIX = {"name": "Coverage", "parent_id": "<PKG>", "kind": "satisfy", "row_scope_ids": ["<PKG>"], "column_scope_ids": ["<PKG>"]}
CROSSED = TRACED + [("<SATISFY>", "POST", R, {"type": "Satisfy", "source_id": "<A>", "target_id": "<REQ>"}), ("<MATRIX>", "POST", "/api/v1/matrices", MATRIX)]
FLOWING = TREE[:1] + [("<A>", "POST", E, {"type": "Activity", "name": "Drive", "parent_id": "<PKG>"}),
                      ("<START>", "POST", E, {"type": "InitialNode", "name": "start", "parent_id": "<A>"}),
                      ("<STEP>", "POST", E, {"type": "OpaqueAction", "name": "step", "parent_id": "<A>"})]
CASES = TREE[:1] + [("<A>", "POST", E, {"type": "Actor", "name": "Customer", "parent_id": "<PKG>"}),
                    ("<CASE>", "POST", E, {"type": "UseCase", "name": "Buy ticket", "parent_id": "<PKG>"}),
                    ("<OTHER>", "POST", E, {"type": "UseCase", "name": "Pay for ticket", "parent_id": "<PKG>"})]
CHOOSING = FLOWING[:2] + [("<CHOICE>", "POST", E, {"type": "DecisionNode", "name": "ready?", "parent_id": "<A>"}), FLOWING[3]]
LANED = TREE[:1] + [("<ACT>", "POST", E, {"type": "Activity", "name": "Drive", "parent_id": "<PKG>"})] + [
    (t, "POST", E, {"type": k, "name": n, "parent_id": "<ACT>"}) for t, k, n in (
        ("<DRIVER>", "ActivityPartition", "Driver"), ("<CAR>", "ActivityPartition", "Car"), ("<STEER>", "OpaqueAction", "steer"))]
LANED_DGM = {"type": "ActivityDiagram", "name": "Drive", "parent_id": "<ACT>"}
TALK = TREE[:1] + [("<TALK>", "POST", E, {"type": "Interaction", "name": "Talk", "parent_id": "<PKG>"}),
                   ("<LINE>", "POST", E, {"type": "Lifeline", "name": "client", "parent_id": "<TALK>"})]
HOUSE = TREE[:2] + [("<B>", "POST", E, {"type": "Profile", "name": "House", "parent_id": "<PKG>"})]


PART_TOKENS = ("<FRONT>", "<REAR>", "<LEFT>")


def _typed(token: str, name: str, whole: str, part: str) -> tuple:
    """The token of these stands for the part, not for the Composition."""
    return (token, "POST", R, {"type": "Composition", "source_id": whole, "target_id": part, "part_name": name})


INSIDE = TREE[:1] + [(t, "POST", E, {"type": "Block", "name": n, "parent_id": "<PKG>"}) for t, n in (("<CAR>", "Car"), ("<AXLE>", "Axle"), ("<WHEEL>", "Wheel"))] + [
    _typed("<FRONT>", "front", "<CAR>", "<AXLE>"), _typed("<REAR>", "rear", "<CAR>", "<AXLE>"), _typed("<LEFT>", "left", "<AXLE>", "<WHEEL>")]
JOIN = {"type": "Connector", "source_id": "<FRONT>", "target_id": "<REAR>", "context_id": "<CAR>"}
JOINED = INSIDE + [("<SHAFT>", "POST", R, JOIN)]
IBD = INSIDE + [("<DGM>", "POST", D, {"type": "IBD", "name": "Car inside", "parent_id": "<CAR>"})] + [
    (t, "POST", D + "/<DGM>/shapes", {"element_id": e, "x": x, "y": 50, "width": 300, "height": 200})
    for t, e, x in (("<SHAPE-FRONT>", "<FRONT>", 50), ("<SHAPE-REAR>", "<REAR>", 500))]
LEFT = {"element_id": "<LEFT>", "x": 100, "y": 120, "width": 100, "height": 60, "parent_shape_id": "<SHAPE-FRONT>"}

# id, clause, scenario, setup, (method, path, body)
LABELLED = TREE[:1] + [("<A>", "POST", E, {"type": "Block", "name": "Pump", "parent_id": "<PKG>"}),
                       ("<B>", "POST", E, {"type": "Block", "name": "Tank", "parent_id": "<PKG>"}),
                       ("<FEEDS>", "POST", R, {"type": "Dependency", "source_id": "<A>", "target_id": "<B>", "name": "feeds"}),
                       ("<DGM>", "POST", D, {"type": "BDD", "name": "Water", "parent_id": "<PKG>"}),
                       ("<SHAPE-A>", "POST", D + "/<DGM>/shapes", {"element_id": "<A>", "x": 50, "y": 50}),
                       ("<SHAPE-B>", "POST", D + "/<DGM>/shapes", {"element_id": "<B>", "x": 400, "y": 50}),
                       ("<LINE>", "POST", D + "/<DGM>/paths", {"relationship_id": "<FEEDS>"})]

FIXTURES = [
    ("F-HSK-001-a", "CL-HSK-001", "sysml-project", [], ("GET", "/api/v1/status", None)),
    ("F-HSK-001-b", "CL-HSK-001", "no-project", [], ("GET", "/api/v1/status", None)),
    ("F-HSK-002-a", "CL-HSK-002", "no-project", [], ("GET", "/api/v1/capabilities", None)),
    ("F-PRJ-001-a", "CL-PRJ-001", "sysml-project", [], ("GET", "/api/v1/project", None)),
    ("F-PRJ-001-b", "CL-PRJ-001", "no-project", [], ("GET", "/api/v1/project", None)),
    ("F-ELM-001-a", "CL-ELM-001", "sysml-project", [],
     ("POST", E, {"type": "Block", "name": "Sensor", "parent_id": "<ROOT>"})),
    ("F-ELM-001-b", "CL-ELM-001", "uml-project", [],
     ("POST", E, {"type": "Block", "name": "Sensor", "parent_id": "<ROOT>"})),
    ("F-ELM-001-c", "CL-ELM-001", "sysml-project", [],
     ("POST", E, {"type": "Widget", "name": "Sensor", "parent_id": "<ROOT>"})),
    ("F-ELM-001-d", "CL-ELM-001", "sysml-project", [],
     ("POST", E, {"type": "Block", "name": "Sensor", "parent_id": "missing-parent"})),
    ("F-ELM-001-e", "CL-ELM-001", "sysml-project", [],
     ("POST", E, {"name": "Sensor", "parent_id": "<ROOT>"})),
    ("F-ELM-002-a", "CL-ELM-002", "sysml-project", TREE[:2], ("GET", E + "/<A>", None)),
    ("F-ELM-002-b", "CL-ELM-002", "sysml-project", [], ("GET", E + "/missing-id", None)),
    ("F-ELM-002-c", "CL-ELM-002", "sysml-project", TREE,
     ("POST", E + "/query", {"parent_id": "<PKG>", "limit": 1})),
    ("F-ELM-002-d", "CL-ELM-002", "sysml-project", TREE,
     ("POST", E + "/query", {"parent_id": "<PKG>", "type": "Class", "name": "B"})),
    ("F-ELM-003-a", "CL-ELM-003", "sysml-project", TREE, ("POST", E + "/<PKG>/delete", {})),
    ("F-ELM-003-b", "CL-ELM-003", "sysml-project", TREE,
     ("POST", E + "/<PKG>/delete", {"allow_write": True, "preview_token": "<PREVIEW>"})),
    ("F-ELM-003-c", "CL-ELM-003", "sysml-project", [],
     ("POST", E + "/<ROOT>/delete", {"allow_write": True, "preview_token": "any"})),
    ("F-ELM-003-d", "CL-ELM-003", "sysml-project", [],
     ("POST", E + "/missing-id/delete", {"allow_write": "true"})),
    ("F-ELM-003-e", "CL-ELM-003", "sysml-project", TREE,
     ("POST", E + "/<PKG>/delete", {"allow_write": True, "preview_token": "<PREVIEW>", "project_id": "another-project"})),
    ("F-ELM-003-f", "CL-ELM-003", "sysml-project", TREE,
     ("POST", E + "/<PKG>/delete", {"allow_write": True, "preview_token": "of-an-older-preview"})),
    ("F-ELM-003-g", "CL-ELM-003", "sysml-project", TREE, ("POST", E + "/<PKG>/delete", {"allow_write": True})),
    ("F-REL-001-a", "CL-REL-001", "sysml-project", TREE, ("POST", R, GEN[3])),
    ("F-REL-001-b", "CL-REL-001", "sysml-project", TREE,
     ("POST", R, {"type": "Composition", "source_id": "<A>", "target_id": "<B>", "part_name": "b"})),
    ("F-REL-001-c", "CL-REL-001", "sysml-project", TREE + [GEN],
     ("POST", R, {"type": "Generalization", "source_id": "<A>", "target_id": "<B>"})),
    ("F-REL-002-a", "CL-REL-002", "sysml-project", TREE + [GEN],
     ("POST", R + "/query", {"element_id": "<A>", "direction": "in"})),
    ("F-DGM-001-a", "CL-DGM-001", "sysml-project", TREE[:1], ("POST", D, BDD[4][3])),
    ("F-DGM-001-b", "CL-DGM-001", "uml-project", TREE[:1], ("POST", D, BDD[4][3])),
    ("F-DGM-002-a", "CL-DGM-002", "sysml-project", BDD[:5],
     ("POST", D + "/<DGM>/shapes", {"element_id": "<A>", "x": 100, "y": 50, "width": 200, "height": 100})),
    ("F-DGM-002-b", "CL-DGM-002", "sysml-project", BDD, ("POST", D + "/<DGM>/shapes", BDD[5][3])),
    ("F-DGM-003-a", "CL-DGM-003", "sysml-project", BDD, ("POST", D + "/<DGM>/paths", {"relationship_id": "<GEN>"})),
    ("F-DGM-003-b", "CL-DGM-003", "sysml-project", BDD[:6],
     ("POST", D + "/<DGM>/paths", {"relationship_id": "<GEN>"})),
    ("F-SPC-001-a", "CL-SPC-001", "sysml-project", REQ, ("GET", E + "/<A>/specification", None)),
    ("F-SPC-002-a", "CL-SPC-002", "sysml-project", TREE + [
        ("<PART>", "POST", E, {"type": "Property", "name": "p", "parent_id": "<A>"})],
     ("POST", E + "/<PART>/specification", {"name": "engine", "documentation": "One or two.",
                                            "properties": {"type_id": "<B>", "aggregation": "composite", "upper": 2}})),
    ("F-SPC-002-b", "CL-SPC-002", "sysml-project", TREE, ("POST", E + "/<A>/specification", {"properties": {"lower": 0}})),
    ("F-STR-001-a", "CL-STR-001", "sysml-project", REQ,
     ("POST", E + "/<A>/stereotypes", {"stereotype": "Requirement", "values": {"Id": "R-1", "Text": "It shall start."}})),
    ("F-STR-001-b", "CL-STR-001", "uml-project", TREE, ("POST", E + "/<A>/stereotypes", {"stereotype": "Block"})),
    ("F-STM-001-a", "CL-STM-001", "sysml-project", MACHINE,
     ("POST", "/api/v1/transitions/<GO>", {"guard": "fuel > 0", "triggers": [{"kind": "time", "expression": "after 5 s"}]})),
    ("F-STM-002-a", "CL-STM-002", "sysml-project", MACHINE,
     ("POST", "/api/v1/states/<ON>/behaviors", {"entry": {"language": "English", "body": "pump on"}})),
    ("F-TRE-001-a", "CL-TRE-001", "sysml-project", TREE, ("POST", E + "/tree", {"root_id": "<PKG>"})),
    ("F-DGM-005-a", "CL-DGM-005", "sysml-project", DRAWN, ("POST", D + "/<DGM>/image", {"scale": 200})),
    ("F-DGM-006-a", "CL-DGM-006", "sysml-project", DRAWN,
     ("POST", D + "/<DGM>/shapes/move", {"shapes": [{"id": "<SHAPE-B>", "x": 400, "y": 50, "width": 200, "height": 100}]})),
    ("F-DGM-006-b", "CL-DGM-006", "sysml-project", DRAWN,
     ("POST", D + "/<DGM>/shapes/move", {"shapes": [{"id": "<SHAPE-B>", "x": 400, "y": 50}, {"id": "<PATH>", "x": 0, "y": 0}]})),
    ("F-DGM-007-a", "CL-DGM-007", "sysml-project", DRAWN,
     ("POST", D + "/<DGM>/paths/route", {"paths": [{"id": "<PATH>", "points": [{"x": 400, "y": 320}, {"x": 400, "y": 80}]}]})),
    ("F-DGM-008-a", "CL-DGM-008", "sysml-project", DRAWN, ("POST", D + "/<DGM>/remove", {"ids": ["<SHAPE-B>"]})),
    ("F-DGM-009-a", "CL-DGM-009", "sysml-project", DRAWN, ("POST", D + "/<DGM>/layout", {"allow_write": True})),
    ("F-DGM-009-b", "CL-DGM-009", "sysml-project", DRAWN, ("POST", D + "/<DGM>/layout", {})),
    ("F-DSP-001-a", "CL-DSP-001", "sysml-project", DRAWN, ("POST", D + "/<DGM>/display/query", {"presentation_id": "<SHAPE-A>"})),
    ("F-DSP-002-a", "CL-DSP-002", "sysml-project", DRAWN,
     ("POST", D + "/<DGM>/display", {"presentation_id": "<SHAPE-A>", "values": {"SUPPRESS_ATTRIBUTES": True}})),
    ("F-DSP-002-b", "CL-DSP-002", "sysml-project", DRAWN,
     ("POST", D + "/<DGM>/display", {"presentation_id": "<SHAPE-A>", "values": {"FILL_COLOR": "red"}})),
    ("F-GUI-001-a", "CL-GUI-001", "sysml-project", [], ("GET", "/api/v1/ui", None)),
    ("F-REL-003-a", "CL-REL-003", "sysml-project", TRACED, ("POST", R, {"type": "Satisfy", "source_id": "<A>", "target_id": "<REQ>"})),
    ("F-REL-003-b", "CL-REL-003", "sysml-project", TRACED, ("POST", R, {"type": "Satisfy", "source_id": "<REQ>", "target_id": "<A>"})),
    ("F-REL-004-a", "CL-REL-004", "uml-project", FLOWING, ("POST", R, {"type": "ControlFlow", "source_id": "<START>", "target_id": "<STEP>"})),
    ("F-VAL-001-a", "CL-VAL-001", "sysml-project", [], ("POST", "/api/v1/validation/suites/query", {})),
    ("F-VAL-002-a", "CL-VAL-002", "sysml-project", TREE[:2],
     ("POST", "/api/v1/validation/run", {"suite_id": "fake-suite-1", "scope_id": "<A>"})),
    ("F-ELM-004-a", "CL-ELM-004", "uml-project", CASES,
     ("POST", E + "/search/query", {"root_id": "<PKG>", "name_contains": "TICKET", "type": "UseCase"})),
    ("F-ELM-004-b", "CL-ELM-004", "uml-project", [], ("POST", E + "/search/query", {})),
    ("F-REL-005-a", "CL-REL-005", "uml-project", CASES, ("POST", R, {"type": "Association", "source_id": "<A>", "target_id": "<CASE>"})),
    ("F-REL-005-b", "CL-REL-005", "sysml-project", TREE,
     ("POST", R, {"type": "DirectedAssociation", "source_id": "<A>", "target_id": "<B>", "end_name": "home", "name": "lives in"})),
    ("F-REL-006-a", "CL-REL-006", "uml-project", CASES, ("POST", R, {"type": "Include", "source_id": "<CASE>", "target_id": "<OTHER>"})),
    ("F-REL-007-a", "CL-REL-007", "uml-project", CHOOSING,
     ("POST", R, {"type": "ControlFlow", "source_id": "<CHOICE>", "target_id": "<STEP>", "guard": "speed > 0"})),
    ("F-SPC-003-a", "CL-SPC-003", "uml-project", CASES,
     ("POST", E + "/<CASE>/specification", {"properties": {"goal": "Get a ticket", "visibility": "public"}})),
    ("F-SPC-004-a", "CL-SPC-004", "uml-project", TREE[:2], ("GET", E + "/<A>/details", None)),
    ("F-STR-003-a", "CL-STR-003", "sysml-project", [], ("POST", "/api/v1/profiles/query", {})),
    ("F-STR-003-b", "CL-STR-003", "sysml-project", [], ("POST", "/api/v1/stereotypes/query", {"name_contains": "flow"})),
    ("F-STR-004-a", "CL-STR-004", "sysml-project", TREE[:2], ("POST", E + "/<A>/stereotypes", {"stereotype": "Block", "check_only": True})),
    ("F-STR-004-b", "CL-STR-004", "uml-project", HOUSE, ("POST", E + "/<PKG>/profiles", {"profile_id": "<B>", "check_only": True})),
    ("F-DGM-010-a", "CL-DGM-010", "sysml-project", INSIDE, ("POST", D, IBD[7][3])),
    ("F-DGM-010-b", "CL-DGM-010", "sysml-project", TREE[:1], ("POST", D, {"type": "IBD", "name": "d", "parent_id": "<PKG>"})),
    ("F-DGM-011-a", "CL-DGM-011", "sysml-project", IBD, ("POST", D + "/<DGM>/shapes", LEFT)),
    ("F-DGM-011-b", "CL-DGM-011", "sysml-project", IBD, ("POST", D + "/<DGM>/shapes", {"element_id": "<LEFT>", "x": 100, "y": 120})),
    ("F-DGM-012-a", "CL-DGM-012", "sysml-project", IBD + [("<SHAPE-LEFT>", "POST", D + "/<DGM>/shapes", LEFT)],
     ("POST", D + "/<DGM>/shapes/reparent", {"shape_id": "<SHAPE-LEFT>", "parent_shape_id": "<SHAPE-REAR>", "x": 550, "y": 120})),
    ("F-REL-008-a", "CL-REL-008", "sysml-project", INSIDE, ("POST", R, JOIN)),
    ("F-REL-008-b", "CL-REL-008", "sysml-project", INSIDE, ("POST", R, {**JOIN, "target_id": "<LEFT>"})),
    ("F-REL-009-a", "CL-REL-009", "sysml-project", JOINED,
     ("POST", R, {"type": "ItemFlow", "source_id": "<FRONT>", "target_id": "<REAR>", "conveyed_ids": ["<WHEEL>"], "connector_id": "<SHAFT>"})),
    ("F-DGM-013-a", "CL-DGM-013", "sysml-project", LANED[:2], ("POST", D, LANED_DGM)),
    ("F-DGM-013-b", "CL-DGM-013", "sysml-project", TREE[:1], ("POST", D, {**LANED_DGM, "parent_id": "<PKG>"})),
    ("F-DGM-014-a", "CL-DGM-014", "sysml-project", LANED + [("<DGM>", "POST", D, LANED_DGM)],
     ("POST", D + "/<DGM>/shapes", {"element_id": "<STEER>", "x": 100, "y": 100})),
    ("F-DGM-015-a", "CL-DGM-015", "sysml-project", LANED + [("<DGM>", "POST", D, LANED_DGM)],
     ("POST", D + "/<DGM>/swimlanes", {"partition_ids": ["<DRIVER>", "<CAR>"]})),
    ("F-DGM-015-b", "CL-DGM-015", "sysml-project", LANED + [("<DGM>", "POST", D, LANED_DGM),
                                                            ("<NODE>", "POST", D + "/<DGM>/shapes", {"element_id": "<STEER>", "x": 100, "y": 100})],
     ("POST", D + "/<DGM>/swimlanes", {"partition_ids": ["<DRIVER>", "<CAR>"]})),
    ("F-ELM-005-a", "CL-ELM-005", "sysml-project", TALK[:2], ("POST", E, TALK[2][3])),
    ("F-ELM-005-b", "CL-ELM-005", "sysml-project", TREE[:1], ("POST", E, {**TALK[2][3], "parent_id": "<PKG>"})),
    ("F-SPC-005-a", "CL-SPC-005", "sysml-project", LANED,
     ("POST", E + "/<STEER>/specification", {"properties": {"partition_ids": ["<DRIVER>"]}})),
    ("F-LBL-001-a", "CL-LBL-001", "sysml-project", LABELLED, ("POST", D + "/<DGM>/labels/query", {})),
    ("F-LBL-002-a", "CL-LBL-002", "sysml-project", LABELLED, ("POST", D + "/<DGM>/labels/reset", {"path_ids": ["<LINE>"]})),
    ("F-DSP-003-a", "CL-DSP-003", "sysml-project", LABELLED, ("POST", D + "/<DGM>/display/batch", {"items": [
        {"presentation_id": "<LINE>", "values": {"SHOW_NAME": False}, "expected": {"SHOW_NAME": True}},
        {"presentation_id": "<SHAPE-A>", "values": {"SUPPRESS_ATTRIBUTES": True}}]})),
    ("F-DSP-003-b", "CL-DSP-003", "sysml-project", LABELLED, ("POST", D + "/<DGM>/display/batch", {"items": [
        {"presentation_id": "<LINE>", "values": {"SHOW_NAME": True}, "expected": {"SHOW_NAME": False}}]})),
    ("F-TXT-001-a", "CL-TXT-001", "sysml-project", LABELLED, ("POST", "/api/v1/texts/replace", {"allow_write": True, "items": [
        {"element_id": "<A>", "field": "name", "expected": "Pump", "value": "Water pump"}]})),
    ("F-TXT-001-b", "CL-TXT-001", "sysml-project", LABELLED, ("POST", "/api/v1/texts/replace", {"items": [
        {"element_id": "<A>", "field": "documentation", "expected": "It pumps.", "value": "It pumps water."}]})),
    ("F-REQ-003-a", "CL-REQ-003", "sysml-project", TRACED, ("POST", "/api/v1/requirements/import", {"allow_write": True, "items": [
        {"name": "Safety", "text": "It shall stop.", "id": "S-1", "parent_id": "<PKG>"}, {"name": "Brakes", "parent_item": 0},
        {"element_id": "<REQ>", "values": {"text": "It shall start within 5 s."}, "expected": {"text": None}}]})),
    ("F-REQ-003-b", "CL-REQ-003", "sysml-project", TRACED, ("POST", "/api/v1/requirements/import", {"items": [
        {"element_id": "<REQ>", "values": {"name": "Start-up"}, "expected": {"name": "Stop"}}]})),
    ("F-TAB-001-a", "CL-TAB-001", "sysml-project", TRACED, ("POST", "/api/v1/tables", TABLE)),
    ("F-TAB-001-b", "CL-TAB-001", "sysml-project", TRACED, ("POST", "/api/v1/tables", {**TABLE, "scope_ids": ["nothing"]})),
    ("F-TAB-002-a", "CL-TAB-002", "sysml-project", TABLED, ("GET", "/api/v1/tables/<TABLE>", None)),
    ("F-TAB-003-a", "CL-TAB-003", "sysml-project", TABLED, ("GET", "/api/v1/tables/<TABLE>/rows", None)),
    ("F-MTX-001-a", "CL-MTX-001", "sysml-project", CROSSED[:-1], ("POST", "/api/v1/matrices", MATRIX)),
    ("F-MTX-001-b", "CL-MTX-001", "sysml-project", CROSSED[:-1], ("POST", "/api/v1/matrices", {**MATRIX, "kind": "allocate"})),
    ("F-MTX-002-a", "CL-MTX-002", "sysml-project", CROSSED, ("GET", "/api/v1/matrices/<MATRIX>", None)),
    ("F-MTX-003-a", "CL-MTX-003", "sysml-project", CROSSED, ("GET", "/api/v1/matrices/<MATRIX>/cells", None)),
    ("F-PRJ-002-a", "CL-PRJ-002", "sysml-project", [], ("POST", "/api/v1/project/save", {})),
]


def _replace(value: Any, mapping: Dict[str, str]) -> Any:
    if isinstance(value, str):
        for real, token in mapping.items():
            value = value.replace(real, token)
        return value
    if isinstance(value, dict):
        return {k: _replace(v, mapping) for k, v in value.items()}
    if isinstance(value, list):
        return [_replace(v, mapping) for v in value]
    return value


def _scrub(body: Any) -> Any:
    """Make a reply deterministic: fixed port, opaque cursors, no error messages (D-006)."""
    if not isinstance(body, dict):
        return body
    data = body.get("data")
    if isinstance(data, dict):
        if "port" in data:
            data["port"] = DEFAULT_PORT
        if data.get("next_cursor") is not None:
            data["next_cursor"] = "<CURSOR>"
        for field in ("shapes", "paths"):        # sorted by ID, and the fake's IDs are random: use the placeholders
            if isinstance(data.get(field), list):
                data[field].sort(key=lambda item: item["id"])
        if "preview_token" in data:
            data["preview_token"] = "<PREVIEW>"
        if "removed_ids" in data:
            data["removed_ids"].sort()
        if data.get("format") == "png":
            data["data"] = "<BASE64>"            # compressed bytes differ between zlib versions
    if isinstance(body.get("error"), dict):
        body["error"].pop("message", None)
    return body


def _meant(method: str, path: str, body: Any) -> Any:
    """G-023: a changing request names the open project, unless the fixture names another."""
    return {"project_id": "<PROJECT>", **body} if names_project(method, path) else body


def _build_one(scenario: str, setup: List[tuple], request: tuple, api_version: int = 1) -> Dict[str, Any]:
    fake = FakePlugin(scenario, api_version=api_version).start()
    try:
        tokens: Dict[str, str] = {"<PROJECT>": fake.model.project_id}          # token -> real id
        if fake.model.root_id:
            tokens["<ROOT>"] = fake.model.root_id
        given = []
        for token, method, path, body in setup:
            body = _meant(method, path, body)
            real_body = _replace(body, tokens)
            reply = client.request(fake.url, method, _replace(path, tokens), json_body=real_body)
            made = reply.body["data"]
            tokens[token] = made["part_property_id"] if token in PART_TOKENS else made["id"]
            given.append({"as": token, "request": {"method": method, "path": path, "body": body}})
        method, path, body = request
        if body and body.get("preview_token") == "<PREVIEW>":
            preview = _meant(method, path, {})
            reply = client.request(fake.url, method, _replace(path, tokens), json_body=_replace(preview, tokens))
            tokens["<PREVIEW>"] = reply.body["data"]["preview_token"]
            given.append({"as": "<PREVIEW>", "request": {"method": method, "path": path, "body": preview}})
        body = _meant(method, path, body)
        real_path = _replace(path, tokens)
        real_body = _replace(body, tokens) if body is not None else None
        reply = client.request(fake.url, method, real_path, json_body=real_body)

        reverse = {real: token for token, real in tokens.items()}
        fresh = 0
        def collect(v):
            nonlocal fresh
            if isinstance(v, dict):
                if isinstance(v.get("id"), str) and v["id"] not in reverse and v["id"].startswith("el-"):
                    fresh += 1
                    reverse[v["id"]] = f"<NEW:{fresh}>"
                for part in (v.get("part_property_id"), v.get("target_end_id"), *(v.get("created_ids") or ())):
                    if part and part not in reverse:
                        fresh += 1
                        reverse[part] = f"<NEW:{fresh}>"
                for x in v.values():
                    collect(x)
            elif isinstance(v, list):
                # A reply's shapes come sorted by the fake's random IDs: name the new ones in the order of their elements' placeholders.
                for x in sorted(v, key=lambda x: reverse.get(x.get("element_id"), "") if isinstance(x, dict) and "parent_shape_id" in x else ""):
                    collect(x)
        collect(reply.body)
        return {
            "scenario": scenario, "given": given,
            "request": {"method": method, "path": path, "body": body},
            "response": {"status": reply.status, "body": _scrub(_replace(reply.body, reverse))},
        }
    finally:
        fake.stop()


def build_all() -> Dict[str, Dict[str, Any]]:
    grouped: Dict[str, Dict[str, Any]] = {}
    for fixture_id, clause, scenario, setup, request in FIXTURES:
        doc = grouped.setdefault(clause, {
            "clause": clause,
            "provenance": ("Produced by fake_plugin from the DECISION-level contract; illustrative until "
                           "replaced by live captures (contract section 2.1)."),
            "placeholders": ("<PROJECT>, <ROOT>, <PKG>, <A>, <B>" + (CLAUSES_BY_API[api_of(clause)][1] if api_of(clause) > 1 else "") + " are IDs created by the 'given' steps" + ("; <FRONT>, <REAR> and <LEFT> are the part_property_id of theirs" if api_of(clause) == 7 else "") + "; <NEW:n> is an ID "
                             "first seen in the response; <CURSOR> is an opaque cursor; <PREVIEW> is a preview_token."),
            "notes": "error.message is omitted on purpose: messages are informative and never asserted (D-006).",
            "fixtures": [],
        })
        doc["fixtures"].append({"id": fixture_id, **_build_one(
            scenario, setup, request, api_of(clause))})
    return grouped


def main() -> None:
    target = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fixtures")
    for clause, doc in build_all().items():
        text = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
        if "--write" in sys.argv:
            with open(os.path.join(target, f"{clause}.json"), "w", encoding="utf-8") as handle:
                handle.write(text)
            print("wrote", f"fixtures/{clause}.json")
        else:
            print(text)


if __name__ == "__main__":
    main()
