"""Strict JSON in and out. Output is ASCII, so it is valid UTF-8 and one line whatever the strings hold."""
import json


def _refuse_constant(name):
    raise ValueError("%s is not JSON" % name)


def loads(data):
    """Parse UTF-8 bytes. Raises ValueError for anything that is not JSON."""
    try:
        return json.loads(data.decode("utf-8"), parse_constant=_refuse_constant)
    except RecursionError:
        raise ValueError("nested too deeply") from None


def dumps(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
