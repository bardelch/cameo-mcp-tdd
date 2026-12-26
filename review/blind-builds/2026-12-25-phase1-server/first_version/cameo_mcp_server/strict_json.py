"""JSON without Python's extensions (NaN, Infinity), so nothing invalid is ever passed on."""
import json
import math


def _constant(text):
    raise ValueError(f"{text} is not JSON")


def _float(text):
    value = float(text)
    if math.isinf(value):
        raise ValueError(f"number out of range: {text}")
    return value


def loads(raw):
    """Parse UTF-8 bytes. Raises ValueError for anything that is not JSON."""
    try:
        return json.loads(raw.decode("utf-8"), parse_constant=_constant, parse_float=_float)
    except RecursionError:
        raise ValueError("nested too deeply") from None


def dumps(value):
    # ASCII output is also UTF-8, never holds a raw newline and survives lone surrogates.
    return json.dumps(value, ensure_ascii=True, allow_nan=False)
