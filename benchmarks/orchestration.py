"""Measure compiler lifetime and provider graph reuse; never execute a plan."""
import argparse
import importlib.util
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--heyasa-root", required=True, type=Path)
    parser.add_argument("--reuse-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    sys.path[:0] = [str(args.heyasa_root), str(args.reuse_root)]
    from heyasa.standard.nl_pipeline import NLPipeline
    from wellmanifest_reuse import DependencyResolver, PrioritizedDependency

    texts = ["Hey Asa, skup na oknie B", "uruchom willmux", "uruchom cykl bodźców na sucho"]
    compiler = NLPipeline()
    spec = importlib.util.spec_from_file_location("heyasa_pilot", args.reuse_root / "examples/heyasa_stream_flow.py")
    pilot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pilot)

    def cli(text):
        result = subprocess.check_output(["heyasa", "dsl", text], text=True,
                                         timeout=10, cwd=args.heyasa_root)
        return json.loads(result)

    def semantics(result):
        return {key: value for key, value in result.items()
                if key not in {"latency_ms", "matched_layer"}}

    results = {"excluded_diagnostic_fields": ["latency_ms", "matched_layer"], "semantic_parity": True}
    for name, call, count in [("cli", cli, 9),
                              ("local_recreate", lambda text: NLPipeline().interpret(text), 900),
                              ("local_reuse", pilot.compile_local, 900)]:
        call(texts[0])
        samples = []
        for index in range(count):
            text = texts[index % len(texts)]
            start = time.perf_counter()
            actual = call(text)
            samples.append(time.perf_counter() - start)
            assert semantics(actual) == semantics(compiler.interpret(text)), name
        results[name] = {"median_ms": statistics.median(samples) * 1000, "samples": count}

    resolver = DependencyResolver([
        PrioritizedDependency(str(i), "run", "standard", i, lambda: 1) for i in range(256)
    ])
    # The new cache compiles both ordering and validation. Older consumers only
    # cached validation; retain a runnable comparison for both source revisions.
    cache = getattr(resolver, "_compiled_capabilities", None)
    if cache is None:
        cache = resolver._validated_capabilities
        results["graph_cache_contract"] = "validation-only"
    else:
        results["graph_cache_contract"] = "ordering-and-validation"
    for mode in ("uncached", "cached"):
        samples = []
        for _ in range(5):
            start = time.perf_counter()
            for _ in range(5000):
                if mode == "uncached":
                    cache.clear()
                resolver.resolve("run")
            samples.append(time.perf_counter() - start)
        results["graph_" + mode] = {"median_seconds": statistics.median(samples), "seconds": samples}
    results["graph_speedup"] = (results["graph_uncached"]["median_seconds"] /
                                results["graph_cached"]["median_seconds"])
    args.output.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
