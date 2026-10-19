"""Differential contract tests against Python's canonical JSON encoding."""
import json
from importlib.resources import files
import math
from pathlib import Path
import random
import sys

import pytest
import streamcanon


def reference(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


@pytest.mark.parametrize("value", [
    None, True, False, 0, -1, 2**63, -(2**100), 2**300,
    0.0, -0.0, 1.0, 1e-7, 1e-5, 1e20, 5e-324, sys.float_info.max,
    "", "ąć😀\u2028\u2029", "".join(map(chr, range(128))),
    {"😀": "a", "ą": "b", "Z": "c", "a": [1, {"z": 0, "a": 2}]},
    (1, "x", None), [], {},
])
def test_native_bytes_equal_python(value):
    assert streamcanon.run(streamcanon.PROCESS_URI, value) == reference(value)


def test_seeded_nested_differential_corpus():
    rng = random.Random(4832)

    def value(depth):
        scalar = rng.choice([None, True, "ą😀\n", rng.randrange(-2**80, 2**80),
                             rng.uniform(-1e100, 1e100)])
        if not depth:
            return scalar
        kind = rng.randrange(3)
        if kind == 0:
            return [value(depth - 1) for _ in range(rng.randrange(5))]
        if kind == 1:
            return {str(index): value(depth - 1) for index in range(rng.randrange(5))}
        return scalar

    for _ in range(1000):
        sample = value(4)
        assert streamcanon.encode(sample) == reference(sample)


@pytest.mark.parametrize("value", [math.inf, -math.inf, math.nan])
def test_nonfinite_numbers_fail(value):
    with pytest.raises(ValueError):
        streamcanon.encode({"nested": [value]})


@pytest.mark.parametrize("key", [1, True, None, 1.5])
def test_no_implicit_key_coercion(key):
    with pytest.raises(TypeError, match="string keys"):
        streamcanon.encode({"nested": [{key: "value"}]})


@pytest.mark.parametrize("kind", ["list", "dict", "tuple"])
def test_cycles_fail_without_poisoning_next_call(kind):
    value = [] if kind != "dict" else {}
    if kind == "dict":
        value["self"] = value
    else:
        value.append(value if kind == "list" else (value,))
    with pytest.raises(ValueError, match="Circular reference"):
        streamcanon.encode(value)
    assert streamcanon.encode([1]) == b"[1]"


def test_shared_objects_are_not_cycles():
    child = {"value": [1, 2]}
    assert streamcanon.encode([child, child]) == reference([child, child])


def test_native_depth_limit_is_explicit():
    value = 1
    for _ in range(260):
        value = [value]
    with pytest.raises(streamcanon.UnsupportedType, match="nesting"):
        streamcanon.encode(value)


def test_subclasses_are_not_executed_by_the_native_encoder():
    class CustomInt(int):
        def __str__(self):
            raise AssertionError("custom code must not run")

    with pytest.raises(streamcanon.UnsupportedType):
        streamcanon.encode(CustomInt(5))


def test_unknown_uris_and_extensions_are_explicitly_rejected():
    for uri in ["proc://evil/stream/canonical-json/v1", streamcanon.PROCESS_URI + "?execute=true"]:
        with pytest.raises(ValueError, match="URI"):
            streamcanon.run(uri, {})
    with pytest.raises(streamcanon.UnsupportedType):
        streamcanon.encode(Path("relative"))


def test_manifest_matches_installed_binding():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads(files("streamcanon").joinpath("process.json").read_text())
    assert manifest["uri"] == streamcanon.PROCESS_URI
    assert manifest["binding"] == "streamcanon:run"
    assert manifest["effects"] == []
    assert not Path(streamcanon.__file__).resolve().is_relative_to(root / "python")


def test_long_unicode_keys_preserve_order_and_escaping():
    prefixes = ["😀", "\ue000", "ą", "a\u0301", "a", "\0", '"', "\\", "\n"]
    value = {prefix + "key" * 1024: {"z": index, "a": True}
             for index, prefix in enumerate(prefixes)}
    assert streamcanon.encode(value) == reference(value)


def test_string_key_subclasses_cannot_run_custom_comparison():
    class CustomKey(str):
        def __lt__(self, other):
            raise AssertionError("custom comparison must not run")
    with pytest.raises(streamcanon.UnsupportedType):
        streamcanon.encode({CustomKey("a"): 1, "b": 2})


@pytest.mark.parametrize("value", [1, float("nan"), object()])
def test_key_references_are_released_after_success_and_failure(value):
    key = "unique-non-interned-" + str(id(value))
    document = {key: value}
    before = sys.getrefcount(key)
    for _ in range(100):
        if value == 1:
            streamcanon.encode(document)
        else:
            with pytest.raises((ValueError, streamcanon.UnsupportedType)):
                streamcanon.encode(document)
    assert sys.getrefcount(key) == before
