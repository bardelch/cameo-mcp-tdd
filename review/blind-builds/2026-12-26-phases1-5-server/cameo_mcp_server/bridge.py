"""From a tool call to its result: validation, the compatibility guard, the request (CL-MCP-002, CL-MCP-003)."""
from . import catalogue as cat
from .checks import CHECKS, validate_optional
from .errors import ToolError, invalid, protocol_error
from .jsontext import dumps
from .plugin import Plugin


def _is_integer(value):
    return type(value) is int  # neither 1.0 nor true


def _as_objects(routes):
    return [{"method": method, "path": path} for path, method in sorted((path, method) for method, path in routes)]


class Compatibility:
    """What one capabilities reply means (CL-MCP-003 B2, B9 to B11)."""

    def __init__(self, data):
        version, lowest = data.get("api_version"), data.get("min_client_api_version")
        self.plugin_version = version if _is_integer(version) else None
        offered = set()
        routes = data.get("routes")
        for route in routes if isinstance(routes, list) else ():
            if isinstance(route, dict) and isinstance(route.get("method"), str) and isinstance(route.get("path"), str):
                offered.add((route["method"], route["path"]))
        self.missing = [route for route in cat.ALL_ROUTES if route not in offered]
        self._missing_basics = [route for route in self.missing if route in cat.PHASE_1_ROUTES]
        types = data.get("relationship_types")
        self._types = types if isinstance(types, list) else []
        self.compatible = (_is_integer(version) and _is_integer(lowest) and lowest <= cat.API_VERSION
                           and not self._missing_basics)

    def _lacking(self, tool):
        routes = [route for route in tool.routes if route in self.missing]
        return routes, [name for name in tool.relationship_types if name not in self._types]

    def available(self, tool):
        return tool.name == "cameo_status" or (self.compatible and self._lacking(tool) == ([], []))

    def refusal(self, tool):
        routes, types = self._lacking(tool)
        details = {"plugin_api_version": self.plugin_version,
                   "missing_routes": _as_objects(set(routes) | set(self._missing_basics))}
        if types:
            details["missing_relationship_types"] = types
        return ToolError("PLUGIN_INCOMPATIBLE", "The plugin (api_version %s) does not offer what %s needs; cameo_status "
                         "lists what is missing" % (self.plugin_version, tool.name), details)


# A failed check looks like a plugin that offers nothing (CL-MCP-003 B5).
_NOTHING = Compatibility({})


class Bridge:
    def __init__(self, config):
        self._config = config
        self._plugin = Plugin(config.port)
        self._held = None  # the last Compatibility, or None

    def call(self, tool, arguments):
        """The result object of tools/call. Never raises for a failed tool."""
        try:
            data = self._run(tool, arguments)
            content = []
            if tool.name == "cameo_get_diagram_image":
                data, picture = self._split_picture(data)
                content.append(picture)
            text = dumps(data)
        except ToolError as error:
            return self._failure(error)
        except Exception as error:
            return self._failure(ToolError("INTERNAL_ERROR", "Unexpected fault in the server: %r" % error))
        return {"content": [{"type": "text", "text": text}] + content, "structuredContent": data, "isError": False}

    @staticmethod
    def _failure(error):
        return {"content": [{"type": "text", "text": dumps(error.error)}], "structuredContent": error.error,
                "isError": True}

    @staticmethod
    def _split_picture(data):
        if data.get("format") != "png" or not isinstance(data.get("data"), str):
            raise protocol_error(200, "The plugin's reply holds no PNG image")
        return ({key: value for key, value in data.items() if key != "data"},
                {"type": "image", "data": data["data"], "mimeType": "image/png"})

    def _run(self, tool, arguments):
        self._validate(tool, arguments)
        if tool.name == "cameo_status":
            return self._status()
        if self._held is None:
            self._held = Compatibility(self._request(cat.CAPABILITIES))
        if not self._held.available(tool):
            raise self._held.refusal(tool)
        if tool.kind == cat.CHECK:
            return CHECKS[tool.name](self._request, arguments)
        method = tool.routes[0][0]
        element_id = arguments[tool.path_id] if tool.path_id else None
        body = {key: value for key, value in arguments.items() if key != tool.path_id} if method == "POST" else None
        return self._request(tool.routes[0], element_id, body, tool.write_limit)

    @staticmethod
    def _validate(tool, arguments):
        """Only what never reaches the plugin in a body (CL-MCP-002 B4, B9, B12)."""
        id_field = tool.required[0] if tool.kind == cat.CHECK else tool.path_id
        if tool.properties and id_field is None:
            return  # the arguments are the body, and the plugin judges them (B2)
        unknown = [name for name in arguments if name not in tool.properties]
        if unknown:
            raise invalid(min(unknown), "unknown")
        if id_field is not None:
            if id_field not in arguments:
                raise invalid(id_field, "missing")
            value = arguments[id_field]
            if not isinstance(value, str):
                raise invalid(id_field, "wrong_type")
            if not value.strip():
                raise invalid(id_field, "blank")
            try:
                value.encode("utf-8")
            except UnicodeEncodeError:
                raise invalid(id_field, "wrong_type") from None  # a lone surrogate: not text
        if tool.kind == cat.CHECK:
            validate_optional(tool, arguments)

    def _request(self, route, element_id=None, body=None, write_limit=False):
        ids, code = cat.RESERVED_IDS.get(route, ((), None))
        if element_id in ids:
            raise ToolError(code, "No such ID: %s" % element_id, {"id": element_id})
        timeout = self._config.write_timeout if write_limit else self._config.read_timeout
        try:
            return self._plugin.call(route[0], route[1], timeout, element_id, body)
        except ToolError as error:
            if error.code == "PLUGIN_UNREACHABLE":
                self._held = None
            raise

    def _status(self):
        self._held = None
        data = self._request(cat.STATUS)
        try:
            self._held = Compatibility(self._request(cat.CAPABILITIES))
        except ToolError:
            pass  # reported as incompatible below, and checked again on the next call
        found = self._held or _NOTHING
        return dict(data, compatibility={
            "clientCompatible": found.compatible,
            "client_api_version": cat.API_VERSION,
            "plugin_api_version": found.plugin_version,
            "missing_routes": _as_objects(found.missing),
            "unavailable_tools": sorted(tool.name for tool in cat.TOOLS if not found.available(tool)),
        })
