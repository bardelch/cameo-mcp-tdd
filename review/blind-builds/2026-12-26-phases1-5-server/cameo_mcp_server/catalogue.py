"""The tools (5.3.1, 5.4.6, 5.5.8, 5.6.8, 5.7.6) and the routes they need."""

API_VERSION = 5

STATUS = ("GET", "/api/v1/status")
CAPABILITIES = ("GET", "/api/v1/capabilities")
ELEMENT = ("GET", "/api/v1/elements/{id}")
QUERY = ("POST", "/api/v1/elements/query")
RELATED = ("POST", "/api/v1/relationships/query")
DIAGRAM = ("GET", "/api/v1/diagrams/{id}")
SPECIFICATION = ("GET", "/api/v1/elements/{id}/specification")
TREE = ("POST", "/api/v1/elements/tree")

PHASE_1_ROUTES = (
    STATUS,
    CAPABILITIES,
    ("GET", "/api/v1/project"),
    ("POST", "/api/v1/elements"),
    ELEMENT,
    QUERY,
    ("POST", "/api/v1/elements/{id}/delete"),
)

READ, WRITE, CHECK = "read", "write", "check"

# A GET whose ID would be a literal segment of another route (CL-MCP-002 B3): route -> (IDs, error code).
RESERVED_IDS = {
    ELEMENT: (("query", "tree"), "ELEMENT_NOT_FOUND"),
    DIAGRAM: (("query",), "DIAGRAM_NOT_FOUND"),
}


def _string(description):
    return {"type": "string", "description": description}


def _integer(description):
    return {"type": "integer", "description": description}


def _boolean(description):
    return {"type": "boolean", "description": description}


def _object(description):
    return {"type": "object", "description": description}


def _array(item_type, description):
    return {"type": "array", "items": {"type": item_type}, "description": description}


def _or_null(schema):
    return dict(schema, type=[schema["type"], "null"])


class Tool:
    """`path_id` names the argument that becomes the route's {id}; it then never travels in the body."""

    def __init__(self, name, kind, routes, properties, required, description, path_id=None, slow=False, types=()):
        self.name, self.kind, self.routes = name, kind, routes
        self.properties, self.required = properties, required
        self.description, self.path_id = description, path_id
        self.write_limit = kind == WRITE or slow
        self.relationship_types = types  # what the plugin must know besides the routes (CL-MCP-003 B11)

    def listing(self):
        return {"name": self.name, "description": self.description,
                "inputSchema": {"type": "object", "properties": self.properties, "required": list(self.required),
                                "additionalProperties": False}}


_ID = _string("Element ID, as another tool returned it")
_DIAGRAM_ID = _string("Diagram ID, from cameo_list_diagrams or cameo_create_diagram")
_LIMIT = _integer("Page size, 1 to 500; default 100")
_CURSOR = _or_null(_string("next_cursor of the previous page; leave out for the first page"))
_ROOT_ID = _string("The element to check together with everything under it, for example a Package")
_CHECK_RESULT = (" Returns passed, complete, checked_count, finding_count and up to 500 findings, each with its rule, "
                 "severity (error or warning) and element. Read only.")
_CODE = "an object with language and body, or null to remove it"

TOOLS = (
    # Phase 1
    Tool("cameo_status", READ, (STATUS, CAPABILITIES), {}, (),
         "Is the Cameo plugin alive, is a project open, and does the plugin match this server? Call it first, and again "
         "after the plugin was redeployed."),
    Tool("cameo_get_capabilities", READ, (CAPABILITIES,), {}, (),
         "The plugin's API version, routes, element types, relationship types and diagram types."),
    Tool("cameo_get_project", READ, (("GET", "/api/v1/project"),), {}, (),
         "Name and file of the open project, and root_model_id, the first parent for new elements."),
    Tool("cameo_create_element", WRITE, (("POST", "/api/v1/elements"),),
         {"type": _string("Type token, case-sensitive, for example Package, Block, Requirement, Activity"),
          "name": _string("Name of the new element, not blank"),
          "parent_id": _string("ID of the element that will own it"),
          "metaclasses": _array("string", "Only for type Stereotype: the UML metaclasses it extends")},
         ("type", "name", "parent_id"),
         "Create one model element. Repeating the call creates another one."),
    Tool("cameo_get_element", READ, (ELEMENT,), {"id": _ID}, ("id",),
         "Type, name, parent and stereotypes of one element.", path_id="id"),
    Tool("cameo_query_elements", READ, (QUERY,),
         {"parent_id": _string("List the direct children of this element"),
          "type": _string("Only this exact type"), "name": _string("Only this exact name"),
          "stereotype": _string("Only elements with this stereotype"), "limit": _LIMIT, "cursor": _CURSOR},
         ("parent_id",), "List an element's direct children, with optional exact filters, in pages."),
    Tool("cameo_delete_element", WRITE, (("POST", "/api/v1/elements/{id}/delete"),),
         {"id": _ID, "allow_write": _boolean("true deletes; without it the call only previews")}, ("id",),
         "Delete an element and everything it owns. Without allow_write true it lists what would go and changes nothing.",
         path_id="id"),
    # Phase 2
    Tool("cameo_create_relationship", WRITE, (("POST", "/api/v1/relationships"),),
         {"type": _string("Generalization, Composition, Transition, Satisfy, Verify, DeriveReqt, Refine, Trace, "
                          "Allocate, ControlFlow or ObjectFlow, as far as the plugin offers it"),
          "source_id": _string("The specific element, the whole, or the element the arrow starts at"),
          "target_id": _string("The general element, the part, or the element the arrow points to"),
          "part_name": _string("Only for Composition, and required there: name of the part property")},
         ("type", "source_id", "target_id"),
         "Relate two existing elements in the model. Repeating the call creates another relationship."),
    Tool("cameo_get_relationships", READ, (RELATED,),
         {"element_id": _ID, "direction": _string("out, in or both; default both"),
          "type": _string("Only this relationship type"), "limit": _LIMIT, "cursor": _CURSOR},
         ("element_id",), "List the relationships an element is an end of, in pages."),
    Tool("cameo_create_diagram", WRITE, (("POST", "/api/v1/diagrams"),),
         {"type": _string("BDD, a SysML block definition diagram"), "name": _string("Name of the diagram, not blank"),
          "parent_id": _string("ID of the owner, a Package or the root model")},
         ("type", "name", "parent_id"), "Create an empty diagram."),
    Tool("cameo_list_diagrams", READ, (("POST", "/api/v1/diagrams/query"),),
         {"type": _string("Only this diagram type"), "limit": _LIMIT, "cursor": _CURSOR}, (),
         "List the project's diagrams, in pages."),
    Tool("cameo_get_diagram", READ, (DIAGRAM,), {"diagram_id": _DIAGRAM_ID}, ("diagram_id",),
         "The shapes and paths on a diagram, with their positions and presentation IDs.", path_id="diagram_id"),
    Tool("cameo_add_to_diagram", WRITE, (("POST", "/api/v1/diagrams/{id}/shapes"),),
         {"diagram_id": _DIAGRAM_ID, "element_id": _string("The element to show"),
          "x": _integer("Left edge, 0 to 100000"), "y": _integer("Top edge, 0 to 100000, growing downward"),
          "width": _integer("Minimum width, 1 to 10000; only together with height"),
          "height": _integer("Minimum height, 1 to 10000; only together with width")},
         ("diagram_id", "element_id", "x", "y"), "Show an existing element on a diagram. The model does not change.",
         path_id="diagram_id"),
    Tool("cameo_add_diagram_path", WRITE, (("POST", "/api/v1/diagrams/{id}/paths"),),
         {"diagram_id": _DIAGRAM_ID, "relationship_id": _string("The relationship to draw")},
         ("diagram_id", "relationship_id"),
         "Draw an existing relationship on a diagram that already shows both of its ends.", path_id="diagram_id"),
    # Phase 3
    Tool("cameo_get_specification", READ, (SPECIFICATION,), {"id": _ID}, ("id",),
         "An element's documentation, properties, stereotypes and tagged values.", path_id="id"),
    Tool("cameo_set_specification", WRITE, (("POST", "/api/v1/elements/{id}/specification"),),
         {"id": _ID, "name": _string("New name"), "documentation": _or_null(_string("New text, or null to clear it")),
          "properties": _object("Property names and values as cameo_get_specification shows them; null clears one")},
         ("id",), "Change an element's name, documentation or properties. What is not given stays as it is.", path_id="id"),
    Tool("cameo_apply_stereotype", WRITE, (("POST", "/api/v1/elements/{id}/stereotypes"),),
         {"id": _ID, "stereotype": _string("Name of the stereotype"),
          "profile": _string("Name of its profile, needed when several have that stereotype"),
          "values": _object("Tag names and values to set; null clears one. A Requirement has the tags Id and Text")},
         ("id", "stereotype"), "Apply a stereotype unless it is applied already, and set its tagged values.", path_id="id"),
    Tool("cameo_apply_profile", WRITE, (("POST", "/api/v1/elements/{id}/profiles"),),
         {"id": _string("ID of a Package, a Profile or the root model"), "profile_id": _string("ID of the Profile")},
         ("id", "profile_id"), "Apply a profile to a package.", path_id="id"),
    Tool("cameo_get_transition", READ, (("GET", "/api/v1/transitions/{id}"),),
         {"id": _string("ID of a Transition")}, ("id",), "A Transition's ends, triggers, guard and effect.", path_id="id"),
    Tool("cameo_set_transition", WRITE, (("POST", "/api/v1/transitions/{id}"),),
         {"id": _string("ID of a Transition"),
          "triggers": _array("object", "Replaces all triggers. Each has kind (signal, change or time), signal_id for a "
                                       "signal or expression for the others, and optionally name"),
          "guard": _or_null(_string("Guard text, or null to remove it")),
          "effect": _or_null(_object("The effect: " + _CODE))},
         ("id",), "Set a Transition's triggers, guard or effect. What is not given stays as it is.", path_id="id"),
    Tool("cameo_get_state_behaviors", READ, (("GET", "/api/v1/states/{id}/behaviors"),),
         {"id": _string("ID of a State")}, ("id",), "A State's entry, do and exit behaviors.", path_id="id"),
    Tool("cameo_set_state_behaviors", WRITE, (("POST", "/api/v1/states/{id}/behaviors"),),
         {"id": _string("ID of a State"), "entry": _or_null(_object("Entry behavior: " + _CODE)),
          "do": _or_null(_object("Do behavior: " + _CODE)), "exit": _or_null(_object("Exit behavior: " + _CODE))},
         ("id",), "Set a State's entry, do or exit behavior. What is not given stays as it is.", path_id="id"),
    Tool("cameo_get_containment_tree", READ, (TREE,),
         {"root_id": _string("Where the tree starts"), "depth": _integer("Levels below the root, 1 to 20; default 2"),
          "limit": _integer("Most elements to list, 1 to 500; default 100")},
         ("root_id",), "An element and what it contains, depth first. truncated says whether the list was cut."),
    Tool("cameo_save_project", WRITE, (("POST", "/api/v1/project/save"),),
         {"allow_write": _boolean("true saves; without it the call only previews")}, (),
         "Save the open project to its own file, including changes the user made. Without allow_write true it only says "
         "whether there is something to save."),
    # Phase 4a
    Tool("cameo_get_diagram_image", READ, (("POST", "/api/v1/diagrams/{id}/image"),),
         {"diagram_id": _DIAGRAM_ID, "scale": _integer("Percent, 25 to 400; default 100")}, ("diagram_id",),
         "A PNG picture of a diagram as it is now.", path_id="diagram_id", slow=True),
    Tool("cameo_move_shapes", WRITE, (("POST", "/api/v1/diagrams/{id}/shapes/move"),),
         {"diagram_id": _DIAGRAM_ID,
          "shapes": _array("object", "1 to 500 objects with id (a shape's presentation ID), x, y and optionally width "
                                     "with height")},
         ("diagram_id", "shapes"), "Move and resize shapes, all or none. Returns the whole diagram.", path_id="diagram_id"),
    Tool("cameo_route_paths", WRITE, (("POST", "/api/v1/diagrams/{id}/paths/route"),),
         {"diagram_id": _DIAGRAM_ID,
          "paths": _array("object", "1 to 500 objects with id (a path's presentation ID) and points, a list of {x, y} "
                                    "from source to target without the ends; an empty list makes the path straight")},
         ("diagram_id", "paths"), "Set the bend points of paths, all or none. Returns the whole diagram.",
         path_id="diagram_id"),
    Tool("cameo_remove_from_diagram", WRITE, (("POST", "/api/v1/diagrams/{id}/remove"),),
         {"diagram_id": _DIAGRAM_ID, "ids": _array("string", "Presentation IDs of the shapes and paths to remove")},
         ("diagram_id", "ids"), "Take shapes and paths off a diagram. The model keeps the elements.", path_id="diagram_id"),
    Tool("cameo_layout_diagram", WRITE, (("POST", "/api/v1/diagrams/{id}/layout"),),
         {"diagram_id": _DIAGRAM_ID}, ("diagram_id",),
         "Let Cameo arrange the whole diagram. This replaces positions chosen by hand.", path_id="diagram_id"),
    Tool("cameo_get_display_settings", READ, (("POST", "/api/v1/diagrams/{id}/display/query"),),
         {"diagram_id": _DIAGRAM_ID,
          "presentation_id": _string("A shape or path on it; leave out for the diagram's own settings")},
         ("diagram_id",), "List the display settings (colors, compartments and so on) of a shape, a path or a diagram.",
         path_id="diagram_id"),
    Tool("cameo_set_display_settings", WRITE, (("POST", "/api/v1/diagrams/{id}/display"),),
         {"diagram_id": _DIAGRAM_ID,
          "presentation_id": _string("A shape or path on it; leave out for the diagram's own settings"),
          "values": _object("Setting IDs from cameo_get_display_settings, with their new values")},
         ("diagram_id", "values"), "Change display settings of one shape, one path or the diagram.", path_id="diagram_id"),
    Tool("cameo_get_ui_state", READ, (("GET", "/api/v1/ui"),), {}, (),
         "Which diagram the user has in front, and what is selected in it and in the containment tree."),
    # Phase 5
    Tool("cameo_list_validation_suites", READ, (("POST", "/api/v1/validation/suites/query"),),
         {"limit": _LIMIT, "cursor": _CURSOR}, (), "List Cameo's own validation suites, in pages."),
    Tool("cameo_run_validation", READ, (("POST", "/api/v1/validation/run"),),
         {"suite_id": _string("From cameo_list_validation_suites"),
          "scope_id": _string("Check this element and everything under it; default the whole model"),
          "minimum_severity": _string("debug, info, warning, error or fatal; default debug, so everything"),
          "limit": _integer("Most findings to list, 1 to 500; default 100")},
         ("suite_id",), "Run one of Cameo's validation suites and return its findings.", slow=True),
    Tool("cameo_check_requirements", CHECK, (TREE, SPECIFICATION), {"root_id": _ROOT_ID}, ("root_id",),
         "Check requirements for missing or duplicate Ids, missing text and vague wording." + _CHECK_RESULT),
    Tool("cameo_check_traceability", CHECK, (TREE, RELATED), {"root_id": _ROOT_ID}, ("root_id",),
         "Check that every requirement is satisfied and verified by something." + _CHECK_RESULT,
         types=("Satisfy", "Verify")),
    Tool("cameo_check_activity", CHECK, (TREE, RELATED), {"activity_id": _string("ID of an Activity")}, ("activity_id",),
         "Check an Activity's flow: start and end, and nodes that are unconnected, unreachable or a dead end."
         + _CHECK_RESULT, types=("ControlFlow", "ObjectFlow")),
    Tool("cameo_check_interfaces", CHECK, (TREE, SPECIFICATION), {"root_id": _ROOT_ID}, ("root_id",),
         "Check that InterfaceBlocks have flow properties with a unique name, a direction and a type." + _CHECK_RESULT),
    Tool("cameo_check_diagram", CHECK, (DIAGRAM, RELATED),
         {"diagram_id": _DIAGRAM_ID,
          "expected_element_ids": _array("string", "Elements and relationships the diagram should show")},
         ("diagram_id",), "Check a diagram for overlapping shapes, relationships that are not drawn and expected elements "
         "that are missing. It looks at positions, not at the picture." + _CHECK_RESULT),
    Tool("cameo_get_trace_graph", CHECK, (ELEMENT, RELATED),
         {"element_id": _string("Where the graph starts"), "direction": _string("out, in or both; default both"),
          "types": _array("string", "Follow only these relationship types; default all"),
          "depth": _integer("How many relationships away from the start, 1 to 5; default 2"),
          "limit": _integer("Most elements to list, 1 to 500; default 100")},
         ("element_id",), "The elements connected to one element, by distance, and the relationships between them."),
)

BY_NAME = {tool.name: tool for tool in TOOLS}
ALL_ROUTES = tuple(dict.fromkeys(PHASE_1_ROUTES + tuple(route for tool in TOOLS for route in tool.routes)))
