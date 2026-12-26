"""The tool catalogue (5.3.1), argument handling (CL-MCP-002) and the plugin guard (CL-MCP-003)."""
from urllib.parse import quote

from .plugin import ToolError

SERVER_API_VERSION = 1

STATUS = ("GET", "/api/v1/status")
CAPABILITIES = ("GET", "/api/v1/capabilities")
PROJECT = ("GET", "/api/v1/project")
CREATE = ("POST", "/api/v1/elements")
GET_ELEMENT = ("GET", "/api/v1/elements/{id}")
QUERY = ("POST", "/api/v1/elements/query")
DELETE = ("POST", "/api/v1/elements/{id}/delete")
NEEDED_ROUTES = sorted((STATUS, CAPABILITIES, PROJECT, CREATE, GET_ELEMENT, QUERY, DELETE),
                       key=lambda route: (route[1], route[0]))


class Tool:
    def __init__(self, name, route, kind, description, properties=None, required=()):
        self.name = name
        self.route = route
        self.kind = kind
        self.description = description
        self.properties = properties or {}
        self.required = required
        self.takes_id = "{id}" in route[1]
        self.passes_body = route[0] == "POST" and not self.takes_id  # B2: arguments are the body, unchecked

    def listing(self):
        return {"name": self.name, "description": self.description,
                "inputSchema": {"type": "object", "properties": self.properties, "required": list(self.required),
                                "additionalProperties": False}}


def _string(description):
    return {"type": "string", "description": description}


CATALOGUE = {tool.name: tool for tool in (
    Tool("cameo_status", STATUS, "read",
         "Report whether the Cameo plugin is running, whether a project is open and whether the plugin matches this "
         "server. Call it again after redeploying the plugin."),
    Tool("cameo_get_capabilities", CAPABILITIES, "read",
         "List the plugin's API version, routes and supported element types."),
    Tool("cameo_get_project", PROJECT, "read",
         "Get the open project's name, file path and root model ID (the parent for top-level elements)."),
    Tool("cameo_create_element", CREATE, "write",
         "Create one model element under a parent. Not idempotent: repeating it creates another element.",
         {"type": _string("Element type, case-sensitive, for example Package, Class or Block. "
                          "cameo_get_capabilities lists them all."),
          "name": _string("Name of the element, not blank; stored exactly as given."),
          "parent_id": _string("ID of the element that will own the new one."),
          "metaclasses": {"type": "array", "items": {"type": "string"},
                          "description": "Only for type Stereotype: the UML metaclasses it extends."}},
         ("type", "name", "parent_id")),
    Tool("cameo_get_element", GET_ELEMENT, "read", "Get one element by its ID.",
         {"id": _string("The element's ID.")}, ("id",)),
    Tool("cameo_query_elements", QUERY, "read",
         "List the direct children of an element, in pages. Filters are exact and combine with AND.",
         {"parent_id": _string("ID of the element whose direct children to list."),
          "type": _string("Only elements of exactly this type."),
          "name": _string("Only elements with exactly this name."),
          "stereotype": _string("Only elements with this stereotype applied."),
          "limit": {"type": "integer", "description": "Most items per page, 1 to 500; default 100."},
          "cursor": {"type": ["string", "null"],
                     "description": "next_cursor of the previous page; leave out for the first page."}},
         ("parent_id",)),
    Tool("cameo_delete_element", DELETE, "write",
         "Delete an element and everything it owns. Without allow_write true it only previews what would go.",
         {"id": _string("ID of the element to delete."),
          "allow_write": {"type": "boolean", "description": "true deletes; false or absent previews."}},
         ("id",)),
)}


def _invalid(field, reason):
    return ToolError("INVALID_REQUEST", f"Argument {field!r}: {reason}.", {"field": field, "reason": reason})


def _is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def compatibility_of(capabilities):
    """CL-MCP-003 B2. `capabilities` is the reply's data, or None when there is no usable reply."""
    capabilities = capabilities or {}
    offered = set()
    routes = capabilities.get("routes")
    for route in routes if isinstance(routes, list) else ():
        if isinstance(route, dict) and isinstance(route.get("method"), str) and isinstance(route.get("path"), str):
            offered.add((route["method"], route["path"]))
    missing = [{"method": method, "path": path} for method, path in NEEDED_ROUTES if (method, path) not in offered]
    api_version = capabilities.get("api_version")
    minimum = capabilities.get("min_client_api_version")
    return {
        "clientCompatible": (_is_integer(api_version) and _is_integer(minimum) and minimum <= SERVER_API_VERSION
                             and not missing),
        "client_api_version": SERVER_API_VERSION,
        "plugin_api_version": api_version if _is_integer(api_version) else None,
        "missing_routes": missing,
    }


class Bridge:
    """Runs tool calls, one at a time, and holds the compatibility result between them."""

    CHECK_FAILURES = ("PLUGIN_UNREACHABLE", "PLUGIN_OUT_OF_SYNC", "PLUGIN_PROTOCOL_ERROR", "TIMEOUT")

    def __init__(self, plugin, config):
        self._plugin = plugin
        self._limits = {"read": config.read_timeout_s, "write": config.write_timeout_s}
        self._held = None

    def call(self, tool, arguments):
        """Return the structuredContent of a success; raise ToolError for a failure."""
        path, body = self._prepare(tool, arguments)
        if tool.route == STATUS:
            return self._status()
        if self._held is None:
            self._held = self._check()
        if not self._held["clientCompatible"]:
            raise ToolError("PLUGIN_INCOMPATIBLE",
                            "This server and the Cameo plugin do not match. Redeploy the plugin, then call cameo_status.",
                            {"plugin_api_version": self._held["plugin_api_version"],
                             "missing_routes": self._held["missing_routes"]})
        return self._request(tool.route, tool.kind, path, body)

    @staticmethod
    def _prepare(tool, arguments):
        """CL-MCP-002 B2 to B4: the request's path (None for a fixed one) and body, without any I/O."""
        if tool.passes_body:
            return None, arguments
        unknown = [name for name in arguments if name not in tool.properties]
        if unknown:
            raise _invalid(min(unknown), "unknown")
        if not tool.takes_id:
            return None, None
        if "id" not in arguments:
            raise _invalid("id", "missing")
        element_id = arguments["id"]
        if not isinstance(element_id, str):
            raise _invalid("id", "wrong_type")
        if not element_id.strip():
            raise _invalid("id", "blank")
        # quote() leaves exactly RFC 3986's unreserved characters alone when nothing else is safe.
        path = tool.route[1].replace("{id}", quote(element_id, safe="", encoding="utf-8", errors="surrogatepass"))
        body = {name: value for name, value in arguments.items() if name != "id"}
        return path, body if tool.route[0] == "POST" else None

    def _request(self, route, kind, path=None, body=None):
        try:
            return self._plugin.request(route, self._limits[kind], path, body)
        except ToolError as error:
            if error.code == "PLUGIN_UNREACHABLE":
                self._held = None
            raise

    def _check(self):
        """Read the capabilities and judge them. Raises ToolError when the check itself failed (B3)."""
        try:
            data = self._request(CAPABILITIES, "read")
        except ToolError as error:
            if error.code in self.CHECK_FAILURES:
                raise
            data = None  # a failure envelope is a reply, but not a success envelope: incompatible (B2)
        return compatibility_of(data)

    def _status(self):
        self._held = None
        data = self._request(STATUS, "read")
        try:
            self._held = compatibility = self._check()
        except ToolError:
            compatibility = compatibility_of(None)
        return {**data, "compatibility": compatibility}
