"""Machine-readable extract of the contract document (v0.5).

The document is the source of truth. If this file and the document disagree,
the document wins: fix this file and log a contract defect.
"""
DEFAULT_PORT = 18740  # A-002
SCENARIOS = ("no-project", "uml-project", "sysml-project")

STATUS_FIELDS = ("plugin_version", "api_version", "cameo_version", "project_open", "port")  # CL-HSK-001 T2
# CL-HSK-001 B5: the file name (not the path) of the jar that holds com.nomagic.magicdraw.core.Application.
# A full match gives cameo_version = group 1 + "-" + group 2, e.g. core-2024.3.0-36-a3eb0400.jar -> "2024.3.0-36".
CAMEO_VERSION_JAR_RE = r"core-(\d+(?:\.\d+)*)-(\d+)-[0-9a-f]+\.jar"
PROJECT_FIELDS = ("name", "file_path", "root_model_id")                                     # CL-PRJ-001 T2
ELEMENT_FIELDS = ("id", "type", "name", "parent_id", "applied_stereotypes")                 # CL-ELM-001 7.2
REQUEST_FIELDS = ("type", "name", "parent_id", "metaclasses")                               # CL-ELM-001 7.2

# CL-ELM-001 7.2.1 (39 tokens, case-sensitive)
SUPPORTED_TYPES = (
    "Package", "Profile", "Stereotype", "Class", "Block", "Property", "FlowProperty", "Port",
    "Interface", "Activity", "UseCase", "Actor", "StateMachine", "Region", "State", "Pseudostate",
    "InitialState", "Requirement", "InterfaceBlock", "ConstraintBlock", "ValueType", "DataType",
    "Signal", "Enumeration", "Component", "Comment", "Constraint", "CallBehaviorAction",
    "OpaqueAction", "ActivityPartition", "InitialNode", "ActivityFinalNode", "FlowFinalNode",
    "DecisionNode", "MergeNode", "ForkNode", "JoinNode", "InputPin", "OutputPin", "Operation",
)
# The SysML aliases the reference names; the complete set is OPEN in the contract.
SYSML_TYPES = ("Block", "Requirement", "ConstraintBlock", "InterfaceBlock", "ValueType", "FlowProperty")

# CL-ELM-001 B4 and D-012: aliases a create response and every read report under their canonical token.
CANONICAL_TYPE = {"InitialState": "Pseudostate"}
ROOT_TYPE = "Model"  # CL-ELM-002 B5: the root model is reported as type "Model" with parent_id null
# CL-ELM-001 B6 (LIVE, P-ELM-010 r1 and r2, Cameo 2024x Refresh 3 HF3): the parent kinds addElement accepts
# for each of the 32 metaclass tokens in 7.2.1. Cameo refuses every other probed pair with
# IllegalArgumentException, which the plugin maps to 422 INVALID_PARENT_FOR_TYPE. Parent kinds outside
# PARENT_KINDS_PROBED were not probed.
PARENT_KINDS_PROBED = ("Model", "Package", "Profile", "Class", "Interface", "Component", "Activity", "StateMachine",
                       "Region", "UseCase", "OpaqueAction")
# SysML tokens and the InitialState alias take their base metaclass's row and column.
BASE_METACLASS = {"Block": "Class", "Requirement": "Class", "InterfaceBlock": "Class", "ConstraintBlock": "Class",
                  "ValueType": "DataType", "FlowProperty": "Property", "InitialState": "Pseudostate"}
PARENT_RULES = {
    "Package": frozenset({"Component", "Model", "Package", "Profile"}),
    "Profile": frozenset({"Component", "Model", "Package", "Profile"}),
    "Stereotype": frozenset({"Activity", "Class", "Component", "Interface", "Model", "Package", "Profile", "StateMachine"}),
    "Class": frozenset({"Activity", "Class", "Component", "Interface", "Model", "Package", "Profile", "StateMachine"}),
    "Property": frozenset({"Activity", "Class", "Component", "Interface", "StateMachine"}),
    "Port": frozenset({"Activity", "Class", "Component", "Interface", "StateMachine"}),
    "Interface": frozenset({"Activity", "Class", "Component", "Interface", "Model", "Package", "Profile", "StateMachine"}),
    "Activity": frozenset({"Activity", "Class", "Component", "Interface", "Model", "Package", "Profile", "StateMachine", "UseCase"}),
    "UseCase": frozenset({"Activity", "Class", "Component", "Interface", "Model", "Package", "Profile", "StateMachine", "UseCase"}),
    "Actor": frozenset({"Activity", "Class", "Component", "Interface", "Model", "Package", "Profile", "StateMachine"}),
    "StateMachine": frozenset({"Activity", "Class", "Component", "Interface", "Model", "Package", "Profile", "StateMachine", "UseCase"}),
    "State": frozenset({"Region"}),
    "Pseudostate": frozenset({"Region", "StateMachine"}),
    "DataType": frozenset({"Activity", "Class", "Component", "Interface", "Model", "Package", "Profile", "StateMachine"}),
    "Signal": frozenset({"Activity", "Class", "Component", "Interface", "Model", "Package", "Profile", "StateMachine"}),
    "Enumeration": frozenset({"Activity", "Class", "Component", "Interface", "Model", "Package", "Profile", "StateMachine"}),
    "Component": frozenset({"Activity", "Class", "Component", "Interface", "Model", "Package", "Profile", "StateMachine"}),
    "Comment": frozenset({"Activity", "Class", "Component", "Interface", "Model", "OpaqueAction", "Package", "Profile", "Region", "StateMachine", "UseCase"}),
    "Constraint": frozenset({"Activity", "Class", "Component", "Interface", "Model", "OpaqueAction", "Package", "Profile", "Region", "StateMachine", "UseCase"}),
    "CallBehaviorAction": frozenset({"Activity"}),
    "OpaqueAction": frozenset({"Activity"}),
    "ActivityPartition": frozenset({"Activity"}),
    "InitialNode": frozenset({"Activity"}),
    "ActivityFinalNode": frozenset({"Activity"}),
    "FlowFinalNode": frozenset({"Activity"}),
    "DecisionNode": frozenset({"Activity"}),
    "MergeNode": frozenset({"Activity"}),
    "ForkNode": frozenset({"Activity"}),
    "JoinNode": frozenset({"Activity"}),
    "InputPin": frozenset({"Activity", "OpaqueAction"}),
    "OutputPin": frozenset({"Activity", "OpaqueAction"}),
    "Operation": frozenset({"Activity", "Class", "Component", "Interface", "StateMachine"}),
    # Region (token added by D-030): a StateMachine accepts it (P-ELM-010's setup, every live run). Its other
    # parents are only partly probed (P-ELM-014): pairs outside this set answer 501, not 422.
    "Region": frozenset({"StateMachine"}),
}
PARENT_RULES_PARTIAL = frozenset({"Region"})
# CL-ELM-001 B12 (DECISION, D-030): pairs Cameo accepts but the bridge refuses. An initial pseudostate
# directly under a StateMachine would become a connection point, which UML allows only for entry and exit
# points; it belongs in a Region.
BRIDGE_REFUSED_PAIRS = frozenset({("Pseudostate", "StateMachine")})
# CL-ELM-001 B12: creating a StateMachine also creates this one Region inside it, in the same session.
# Its name is the machine's name plus " region" (machine "M" gives "M region"); non-blank because the
# machine's name is (B8, B10). Use DEFAULT_REGION_NAME.format(machine=name).
DEFAULT_REGION_NAME = "{machine} region"

API_VERSION = 1             # CL-HSK-002
MIN_CLIENT_API_VERSION = 1  # CL-HSK-002
CAPABILITIES_FIELDS = ("plugin_version", "api_version", "min_client_api_version", "routes", "element_types")
# CL-HSK-002 B4: exactly the routes of api_version 1. Order is not significant.
ROUTES_V1 = (
    ("GET", "/api/v1/status"),
    ("GET", "/api/v1/capabilities"),
    ("GET", "/api/v1/project"),
    ("POST", "/api/v1/elements"),
    ("GET", "/api/v1/elements/{id}"),
    ("POST", "/api/v1/elements/query"),
    ("POST", "/api/v1/elements/{id}/delete"),
)

QUERY_FIELDS = ("parent_id", "type", "name", "stereotype", "limit", "cursor")  # CL-ELM-002
QUERY_LIMIT_DEFAULT = 100
QUERY_LIMIT_MAX = 500
DELETE_FIELDS = ("allow_write",)  # CL-ELM-003
PREVIEW_LIMIT = 500               # CL-ELM-003 B7

# Raised by the Python MCP server, never by the plugin (G-012, CL-MCP-002).
SERVER_ERRORS = ("PLUGIN_INCOMPATIBLE", "PLUGIN_UNREACHABLE", "PLUGIN_OUT_OF_SYNC", "PLUGIN_PROTOCOL_ERROR")

# G-002, G-012
ERROR_STATUS = {
    "INVALID_REQUEST": 400,
    "UNSUPPORTED_TYPE": 400,
    "PARENT_NOT_FOUND": 404,
    "ELEMENT_NOT_FOUND": 404,
    "ROUTE_NOT_FOUND": 404,
    "METHOD_NOT_ALLOWED": 405,
    "NO_ACTIVE_PROJECT": 409,
    "SESSION_CONFLICT": 409,
    "REQUIRED_PROFILE_MISSING": 422,
    "INVALID_PARENT_FOR_TYPE": 422,
    "PROTECTED_ELEMENT": 422,
    "ELEMENT_READ_ONLY": 422,
    "INTERNAL_ERROR": 500,
    "TIMEOUT": 504,
}


# ---------------------------------------------------------------- Python MCP server (Section 5.3)
MCP_PROTOCOL_VERSION = "2025-06-18"      # CL-MCP-001 T2
SERVER_API_VERSION = 1                   # CL-MCP-003 T2
READ_TIMEOUT_S_DEFAULT = 10              # CL-MCP-001 T2, G-008
WRITE_TIMEOUT_S_DEFAULT = 30
SERVER_ENV = ("CAMEO_BRIDGE_PORT", "CAMEO_BRIDGE_READ_TIMEOUT_S", "CAMEO_BRIDGE_WRITE_TIMEOUT_S")

# CL-MCP-002 5.3.1: tool -> (properties, required, routes in call order, kind)
TOOLS = {
    "cameo_status": ((), (), (("GET", "/api/v1/status"), ("GET", "/api/v1/capabilities")), "read"),
    "cameo_get_capabilities": ((), (), (("GET", "/api/v1/capabilities"),), "read"),
    "cameo_get_project": ((), (), (("GET", "/api/v1/project"),), "read"),
    "cameo_create_element": (REQUEST_FIELDS, ("type", "name", "parent_id"), (("POST", "/api/v1/elements"),), "write"),
    "cameo_get_element": (("id",), ("id",), (("GET", "/api/v1/elements/{id}"),), "read"),
    "cameo_query_elements": (QUERY_FIELDS, ("parent_id",), (("POST", "/api/v1/elements/query"),), "read"),
    "cameo_delete_element": (("id", "allow_write"), ("id",), (("POST", "/api/v1/elements/{id}/delete"),), "write"),
}
STATUS_COMPATIBILITY_FIELDS = ("clientCompatible", "client_api_version", "plugin_api_version", "missing_routes")
