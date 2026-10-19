"""Reproducible installed-wheel and consumer measurements; no timing assertions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import time

import streamcanon


def median_samples(call, repeats):
    call()  # Warm up imports, allocator and backend selection.
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        call()
        samples.append(time.perf_counter() - start)
    return {"seconds": samples, "median_seconds": statistics.median(samples)}


def main():
    load_before = os.getloadavg()
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--items", default=2000, type=int)
    parser.add_argument("--repeats", default=5, type=int)
    args = parser.parse_args()
    if args.items < 1 or args.repeats < 1:
        parser.error("items and repeats must be positive")
    sys.path.insert(0, str(args.reuse_root.resolve()))
    from wellmanifest_reuse import StreamPipeline, StreamStage
    from wellmanifest_reuse.core import _python_canonical_bytes
    from wellmanifest_reuse.encoding import encoder_selection

    payload = {"text": "ą" * 200, "values": list(range(20))}
    document = {"payload": payload, "trace": [
        {"stage": str(i), "kind": "module", "weight": 1, "status": "applied"}
        for i in range(10)
    ]}
    assert streamcanon.encode(document) == _python_canonical_bytes(document)
    records = {}
    for name, encode in [("python", _python_canonical_bytes), ("native", streamcanon.encode)]:
        def batch(encode=encode):
            for _ in range(args.items * 5):
                encode(document)
        records["encode_" + name] = median_samples(batch, args.repeats)

    for stages in (3, 10, 50):
        flow = StreamPipeline("benchmark", [
            StreamStage(str(i), "module", "standard", 1, lambda e: e.payload,
                        depends_on=(str(i - 1),) if i else ())
            for i in range(stages)
        ])
        receipts = {}
        for mode in ("python", "auto"):
            os.environ["WELLMANIFEST_REUSE_ENCODER"] = mode
            encoder_selection.cache_clear()
            backend = encoder_selection().selected_id
            assert backend == ("python" if mode == "python" else "streamcanon")

            def consume():
                for _ in flow.stream(payload for _ in range(args.items)):
                    pass

            records[f"pipeline_{stages}_{mode}"] = median_samples(consume, args.repeats)
            receipts[mode] = flow.last_receipt.to_dict()
        assert receipts["python"] == receipts["auto"]
        records[f"pipeline_{stages}_speedup"] = (
            records[f"pipeline_{stages}_python"]["median_seconds"] /
            records[f"pipeline_{stages}_auto"]["median_seconds"]
        )
    records["encode_speedup"] = (records["encode_python"]["median_seconds"] /
                                  records["encode_native"]["median_seconds"])
    source = Path(__file__).resolve().parents[1]
    report = {
        "schema": "streamcanon.benchmark/v1", "python": sys.version,
        "platform": platform.platform(), "processor": platform.processor(),
        "load_before": load_before, "load_after": os.getloadavg(), "cpu_count": os.cpu_count(),
        "items": args.items, "repeats": args.repeats, "warmups": 1,
        "installed_module": streamcanon.__file__, "uri": streamcanon.PROCESS_URI,
        "native_extension_sha256": hashlib.sha256(Path(streamcanon._native.__file__).read_bytes()).hexdigest(),
        "source_sha256": {str(path.relative_to(source)): hashlib.sha256(path.read_bytes()).hexdigest()
                          for path in [source / "src/lib.rs", source / "Cargo.lock", Path(__file__)]},
        "consumer_sha256": {str(path.relative_to(args.reuse_root)): hashlib.sha256(path.read_bytes()).hexdigest()
                            for path in sorted((args.reuse_root / "wellmanifest_reuse").glob("*.py"))},
        "records": records, "all_receipts_equal": True,
        "limits": ["one Linux host, CPython 3.13", "synthetic identity stages",
                   "encoding-first workloads", "no network or production throughput claim"],
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in records.items() if k.endswith("speedup")}, indent=2))


if __name__ == "__main__":
    main()
