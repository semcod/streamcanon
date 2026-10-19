---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "canonical-process",
  "kind": "information",
  "version": 2,
  "title": "Canonical JSON process for Python streams",
  "status": "proposed",
  "owner": "semcod/streamcanon",
  "scope": "repository",
  "created": "2026-10-19",
  "updated": "2026-10-19",
  "review_after": "2026-11-19",
  "source_revision": "6ab2a1036d3fb0f4ca50e3c33b6c669ddd49af30",
  "affected_repositories": ["semcod/streamcanon"],
  "evidence": ["repo://semcod/streamcanon/python/streamcanon/process.json", "repo://semcod/streamcanon/tests/test_process.py"]
}
---

# Canonical JSON process for Python streams

<!-- docs:section purpose -->
## Purpose

Encode evidence without a separate Python walk over every scalar and container.
This is one bounded computational process, not an orchestration framework.
Its identity is `proc://semcod/stream/canonical-json/v1` in a separate source
repository. Python consumers reuse the installed wheel instead of copying Rust.

<!-- docs:section scope -->
## Scope

`streamcanon.run(uri, value)` accepts only the exact URI and returns bytes.
`streamcanon.encode(value)` is the direct binding to the same process.
The operation has no filesystem, network, command execution or authorization
effects. A URI identifies the contract; it does not grant execution authority.

<!-- docs:section evidence -->
## Evidence

[Differential tests](../../tests/test_process.py) compare installed Rust with
Python JSON across 1000 seeded nested values, numeric boundaries, Unicode,
repeated references, cycles and invalid inputs. The consumer additionally
compares complete stream receipts between the native and portable paths.
[Performance evidence](../analysis/native-performance.md) measures the process
and its consumer, separately from command startup.

<!-- docs:section content -->
## Contract and structure

The Python facade only dispatches the declared URI. Rust owns scalar encoding,
sorted object traversal and active-container cycle detection. PyO3 provides
the Python object boundary; serde_json only escapes strings. Dictionary keys
use PyBackedStr, retaining the immutable Python string while sorting without
allocating a separate Rust String for every key. References are released on
both success and failure; no key or container cache survives an encoding call. Numeric formatting
uses exact integer values and CPython float repr, avoiding JSON hash drift from
substituting another floating-point formatter. This is not JCS.

Native inputs are exact builtins: None, bool, int, finite float, str, list, tuple
and dict with string keys. Strings use UTF-8, keys sort lexicographically,
separators have no whitespace. Shared objects are valid; cycles raise ValueError.
Nonfinite numbers raise ValueError. Unsupported types and nesting beyond 256
raise UnsupportedType, a TypeError subclass, before any result is returned.

The reuse consumer selects the installed native process through REUSE-017 once
at first use. Only UnsupportedType delegates that input to its portable encoder;
invalid numeric values are not retried as a different operation. Path values,
subclasses and deeper supported Python inputs retain the consumer's previous
semantics. `WELLMANIFEST_REUSE_ENCODER=python` selects the portable implementation
at process startup. Provider readiness and attempt records remain inspectable.

Packaging follows the [PyO3 0.23.5 distribution contract](https://pyo3.rs/v0.23.5/building-and-distribution.html)
and [Maturin mixed project layout](https://www.maturin.rs/project_layout.html).
Cargo.lock and exact direct dependency versions bind the native build.

<!-- docs:section limitations -->
## Limits

The GIL remains held while reading Python objects. This candidate does not offer
parallel callbacks or a standalone Rust JSON CLI. Allocation grows with one
encoded record; it does not retain stream history. Large payload admission
belongs to the caller. abi3 packaging is not evidence of tests on every supported
Python, OS and architecture. The current verification covers CPython 3.13/Linux.

The explicit `python-rust-extension/v1` profile is a local candidate. Existing
wellmanifest/uriprocess extraction profiles cover Python and Node; no profile
conformance, registry enrollment, remote repository or deployment is claimed.

<!-- docs:section next_actions -->
## Adoption and rollback

Build the wheel, install it into an isolated consumer environment, compare
complete receipts and measure the target workload before rollout. Pin the
wheel digest and source revision. Retain the portable path. Roll back by setting
the documented Python mode before startup or removing the optional native
dependency. Publication and enrollment require their independent delivery route.
