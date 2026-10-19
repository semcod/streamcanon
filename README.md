# streamcanon

Specialized Rust process reused by Python packages through PyO3:
`proc://semcod/stream/canonical-json/v1`.

```python
from streamcanon import PROCESS_URI, run

assert run(PROCESS_URI, {"z": 2, "a": [True, None]}) == b'{"a":[true,null],"z":2}'
```

The process validates and serializes exact Python JSON builtins in one native
traversal. It preserves Python float formatting, arbitrary-size integers,
Unicode, sorted keys and compact separators. It rejects non-string object keys,
nonfinite numbers and cycles. It is **not** RFC 8785/JCS.

Build with a prepared Cargo cache:

```sh
python -m maturin build --release --locked --offline --out dist
python -m pip install --no-deps --no-index dist/*.whl
python -m pytest tests/ -q
```

Tests exercise the installed wheel, not a source-tree extension. The wheel uses
abi3-py310; this candidate was verified on Linux x86_64, CPython 3.13.
For a consumer checkout containing the optional adapter:

```sh
python benchmarks/compare.py --reuse-root /path/to/reuse --output results.json
```

[Contract and usage](docs/information/canonical-process.md) ·
[Measurements and Rust boundaries](docs/analysis/native-performance.md).

This is a local candidate. No PyPI release, remote repository, URI registry
enrollment or production binding is implied. The Rust profile in
`python/streamcanon/process.json`
is explicit and proposed; it is not covered by the existing URIprocess
Python/Node extraction profiles.
