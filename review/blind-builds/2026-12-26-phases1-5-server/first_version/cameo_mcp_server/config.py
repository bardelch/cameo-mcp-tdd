"""Configuration from the environment (CL-MCP-001 T2, B5)."""
import re


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, port, read_timeout, write_timeout):
        self.port = port
        self.read_timeout = read_timeout
        self.write_timeout = write_timeout


def _port(environ):
    text = environ.get("CAMEO_BRIDGE_PORT")
    if text is None:
        return 18740
    if re.fullmatch(r"[0-9]+", text):
        digits = text.lstrip("0")
        if 1 <= len(digits) <= 5 and int(digits) <= 65535:
            return int(digits)
    raise ConfigError("CAMEO_BRIDGE_PORT must be digits, 1 to 65535, not %r" % text)


def _seconds(environ, name, default):
    text = environ.get(name)
    if text is None:
        return default
    if len(text) <= 300 and re.fullmatch(r"[0-9]+(\.[0-9]+)?", text):
        value = float(text) if "." in text else int(text)
        if value > 0:
            return value
    raise ConfigError("%s must be a positive number of seconds such as 10 or 0.5, not %r" % (name, text))


def load(environ):
    return Config(_port(environ), _seconds(environ, "CAMEO_BRIDGE_READ_TIMEOUT_S", 10),
                  _seconds(environ, "CAMEO_BRIDGE_WRITE_TIMEOUT_S", 30))
