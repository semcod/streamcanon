"""Pure canonicalization process; no I/O, execution authority or URI discovery."""
from ._native import UnsupportedType, encode

PROCESS_URI = "proc://semcod/stream/canonical-json/v1"
CONTRACT = "semcod.streamcanon/v1"


def run(uri, value):
    """Execute only the exact declared URI, returning canonical UTF-8 bytes."""
    if uri != PROCESS_URI:
        raise ValueError(f"Unsupported process URI: {uri!r}")
    return encode(value)


__all__ = ["CONTRACT", "PROCESS_URI", "UnsupportedType", "encode", "run"]
