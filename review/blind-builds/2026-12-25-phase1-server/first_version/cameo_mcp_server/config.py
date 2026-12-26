"""Configuration from environment variables (CL-MCP-001 T2 and B5)."""
import os
import re


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, port, read_timeout_s, write_timeout_s):
        self.port = port
        self.read_timeout_s = read_timeout_s
        self.write_timeout_s = write_timeout_s


def _port(name, default):
    text = os.environ.get(name)
    if text is None:
        return default
    if re.fullmatch(r"0*[0-9]{1,5}", text, re.ASCII) and 1 <= int(text) <= 65535:
        return int(text)
    raise ConfigError(f"{name} must be a whole number from 1 to 65535, not {text!r}")


def _seconds(name, default):
    text = os.environ.get(name)
    if text is None:
        return default
    if re.fullmatch(r"[0-9]{1,15}(\.[0-9]+)?", text, re.ASCII):
        value = float(text) if "." in text else int(text)
        if value > 0:
            return value
    raise ConfigError(f"{name} must be a positive decimal number of seconds, not {text!r}")


def load():
    return Config(_port("CAMEO_BRIDGE_PORT", 18740),
                  _seconds("CAMEO_BRIDGE_READ_TIMEOUT_S", 10),
                  _seconds("CAMEO_BRIDGE_WRITE_TIMEOUT_S", 30))
