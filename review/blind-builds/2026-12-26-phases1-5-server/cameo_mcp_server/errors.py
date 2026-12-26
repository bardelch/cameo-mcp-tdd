"""The one exception that becomes a failed tool result."""


class ToolError(Exception):
    def __init__(self, code, message, details=None):
        super().__init__(message)
        self.error = {"code": code, "message": message, "details": {} if details is None else details}

    @property
    def code(self):
        return self.error["code"]

    @classmethod
    def from_plugin(cls, error):
        """Carry the plugin's own error object, unchanged."""
        result = cls(error["code"], error["message"], error["details"])
        result.error = error
        return result


def invalid(field, reason):
    return ToolError("INVALID_REQUEST", "Argument %s: %s" % (field, reason), {"field": field, "reason": reason})


def protocol_error(http_status, message):
    return ToolError("PLUGIN_PROTOCOL_ERROR", message, {"http_status": http_status})
