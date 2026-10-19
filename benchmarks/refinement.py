"""Interleaved A/B measurements of two isolated native + consumer installations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time


def worker(target):
    sys.path.insert(0, str(target.resolve()))
    import streamcanon
    import wellmanifest_reuse
    from wellmanifest_reuse import DependencyResolver, PrioritizedDependency, StreamPipeline, StreamStage
    from wellmanifest_reuse.core import _python_canonical_bytes
    from wellmanifest_reuse.encoding import encoder_selection

    assert Path(streamcanon.__file__).is_relative_to(target)
    assert Path(wellmanifest_reuse.__file__).is_relative_to(target)
    assert encoder_selection().selected_id == "streamcanon"
    payload = {"text": "ą" * 200, "values": list(range(20))}
    documents = {
        "small": {"value": 1, "flag": True},
        "trace": {"payload": payload, "trace": [
            {"stage": str(i), "kind": "module", "tier": "standard", "weight": 1, "status": "applied"}
            for i in range(50)
        ]},
        "long_keys": {str(i) + "ą😀" * 256: i for i in range(50)},
    }
    timings, cpu_timings, digests = {}, {}, {}

    def measure(name, call):
        call()
        start = time.perf_counter()
        cpu_start = time.process_time()
        call()
        cpu_timings[name] = time.process_time() - cpu_start
        timings[name] = time.perf_counter() - start

    for name, document in documents.items():
        encoded = streamcanon.run(streamcanon.PROCESS_URI, document)
        assert encoded == _python_canonical_bytes(document)
        digests[name] = hashlib.sha256(encoded).hexdigest()
        def encode_batch(document=document):
            for _ in range(5000):
                streamcanon.run(streamcanon.PROCESS_URI, document)
        measure("encode_" + name, encode_batch)

    for count in (256, 1024, 4096):
        deps = [PrioritizedDependency(str(i), "run", "standard", i, lambda: 1) for i in range(count)]
        def construct():
            resolver = DependencyResolver(deps)
            assert resolver.resolve("run").selected_id == str(count - 1)
        measure(f"registry_{count}", construct)
        resolver = DependencyResolver(deps)
        def resolve_batch():
            for _ in range(10000):
                assert resolver.resolve("run").selected_id == str(count - 1)
        measure(f"resolve_{count}", resolve_batch)

    for count in (3, 10, 50):
        flow = StreamPipeline("refinement", [
            StreamStage(str(i), "module", "standard", 1, lambda e: e.payload,
                        depends_on=(str(i - 1),) if i else ())
            for i in range(count)
        ])
        def consume():
            for _ in flow.stream(payload for _ in range(500)):
                pass
        measure(f"pipeline_{count}", consume)
        digests[f"pipeline_{count}"] = flow.last_receipt.to_dict()

    return {"seconds": timings, "cpu_seconds": cpu_timings, "digests": digests,
            "native_sha256": hashlib.sha256(Path(streamcanon._native.__file__).read_bytes()).hexdigest(),
            "consumer_sha256": {
                path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                for path in sorted((target / "wellmanifest_reuse").glob("*.py"))},
            "load": os.getloadavg()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--baseline-target", type=Path)
    parser.add_argument("--candidate-target", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.worker.resolve())))
        return
    if not args.baseline_target or not args.candidate_target or not args.output or args.repeats < 1:
        parser.error("baseline-target, candidate-target, output and positive repeats required")
    results = {"baseline": [], "candidate": []}
    env = dict(os.environ, WELLMANIFEST_REUSE_ENCODER="auto")
    for index in range(args.repeats):
        order = ("baseline", "candidate") if index % 2 == 0 else ("candidate", "baseline")
        for name in order:
            target = getattr(args, name + "_target").resolve()
            output = subprocess.check_output([
                sys.executable, "-I", str(Path(__file__).resolve()), "--worker", str(target),
            ], text=True, env=env, cwd="/tmp", timeout=120)
            result = json.loads(output)
            if results["baseline"]:
                assert result["digests"] == results["baseline"][0]["digests"]
            results[name].append(result)
            print(f"sample {index + 1}/{args.repeats}: {name}", flush=True)
    summary = {}
    for metric in results["baseline"][0]["seconds"]:
        medians = {name: statistics.median(sample["seconds"][metric] for sample in samples)
                   for name, samples in results.items()}
        summary[metric] = {**medians, "speedup": medians["baseline"] / medians["candidate"]}
        cpu = {name: statistics.median(sample["cpu_seconds"][metric] for sample in samples)
               for name, samples in results.items()}
        summary[metric]["cpu"] = {**cpu, "speedup": cpu["baseline"] / cpu["candidate"]}
    args.output.write_text(json.dumps({
        "schema": "streamcanon.refinement-benchmark/v1", "python": sys.version,
        "platform": platform.platform(), "cpu_count": os.cpu_count(),
        "repeats": args.repeats, "warmups_per_workload": 1, "interleaved": True,
        "benchmark_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "summary": summary, "samples": results, "all_digests_equal": True,
        "limitations": ["single contended host", "synthetic payloads and identity stages"],
    }, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
