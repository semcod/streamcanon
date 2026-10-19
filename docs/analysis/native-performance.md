---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "native-performance",
  "kind": "analysis",
  "version": 1,
  "title": "Measured native boundary for stream canonicalization",
  "status": "proposed",
  "owner": "semcod/streamcanon",
  "scope": "repository",
  "created": "2026-10-19",
  "updated": "2026-10-19",
  "review_after": "2026-11-19",
  "source_revision": "92d2b642af8aa4d85bd6da37ad89b71187206356",
  "affected_repositories": ["semcod/streamcanon"],
  "evidence": ["repo://semcod/streamcanon/benchmarks/results.json", "repo://semcod/streamcanon/benchmarks/performance-plan.json", "repo://semcod/streamcanon/tests/test_process.py"]
}
---

# Measured native boundary for stream canonicalization

<!-- docs:section question -->
## Purpose

Choose a narrow Rust process from measured costs, retain Python orchestration,
and verify reuse through the installed package. This report qualifies this
component and its consumer pilot; it is not a fleet deployment report.

<!-- docs:section scope -->
## Scope and discovery

REUSE-015–018 already cover decision tables, priority dependencies and streams.
Existing semcod/planfile-journal provides file journal operations; planfile-graph
provides DAG operations. Neither is a drop-in encoder for this receipt contract.
Hashlib already runs hashing natively. The new repository therefore owns one
URI process for validation plus canonical encoding, without another scheduler
or generic collection of unrelated native utilities.

<!-- docs:section method -->
## Measurements

A diagnostic cProfile run of 3000 records and ten identity stages attributed
4.69 of 5.16 seconds to canonical encoding, including 3.82 seconds in Python
key validation. Profiling overhead makes these figures diagnostic, not a speed
comparison. The separate unprofiled benchmark uses five samples after one
warmup for each backend, 2000 records and the same interpreter and payload.

<!-- docs:section evidence -->
## Results

| Workload | Portable Python median | Rust median | Speedup |
| --- | ---: | ---: | ---: |
| 10,000 canonical encodings | 346.3 ms | 54.0 ms | 6.41× |
| Complete pipeline, 3 stages | 184.3 ms | 54.0 ms | 3.41× |
| Complete pipeline, 10 stages | 716.3 ms | 183.2 ms | 3.91× |
| Complete pipeline, 50 stages | 9668.9 ms | 2015.3 ms | 4.80× |

Every compared complete receipt is identical. The installed extension passes
39 tests, including 1000 seeded nested differential examples. Cargo fmt and
Clippy with warnings denied pass. Full consumer verification is recorded in
the consumer's stream-flow-runtime document.

[Results](../../benchmarks/results.json) retain all samples, workload sizes,
source and binary digests. The [performance plan](../../benchmarks/performance-plan.json)
passes the schema from wellmanifest/performance at
`db5801c85f8a02a836ae7248aec2b3fcb1ae6345`; its 20% improvement budget is met.
Schema validity is not protected CI adoption or execution authority.

<!-- docs:section facts -->
## Findings and process boundaries

| Observed cost | Selected change | Role for Rust |
| --- | --- | --- |
| Repeated Python traversal and encoding | Separate streamcanon wheel, selected by REUSE-017 | Implemented: pure canonical JSON URI process |
| One CLI process per command | Reuse the local compiler; retain CLI fallback | No rewrite needed |
| Unchanged fallback graph validated per resolution | Cache validation; invalidate on registration; keep readiness live | No rewrite needed |
| Repeated trace prefixes with many stages | Future versioned delta-evidence contract | Language change alone does not remove quadratic trace serialization |
| External engine/network latency | Measure real engine transport separately | Not qualified by this experiment |

The compilation pilot measured 180.9 ms per CLI invocation (9 samples),
0.078 ms for a new in-process parser and 0.014 ms for the reused adapter
(900 samples each). The latter includes bounded cache handling and a defensive
copy. Repeated commands exercise Heyasa's semantic cache. Comparisons preserve
all action fields; latency_ms and matched_layer differ because timing and cache
path are diagnostic. They remain in real results, not normalized away at runtime.
The adapter caps the cache at 256 entries and prevents returned results from
mutating cached interpretations.

For 256 providers and 5000 resolutions, graph validation reuse reduced the
median from 286.6 ms to 12.1 ms (23.8×) across five samples. The baseline forces
revalidation of the unchanged graph; no provider readiness or result is cached.
These are separate workloads, not multiplicative speedups for the whole app.

<!-- docs:section hypotheses -->
## Hypotheses

Workloads dominated by evidence serialization should benefit most. A future
delta-evidence format may reduce repeated trace prefixes further. Neither
prediction establishes throughput for real engine calls; both need separate
workload evidence before a wider change.

<!-- docs:section limitations -->
## Limits

Measurements cover one Linux x86_64 machine and CPython 3.13. Host load was
22.6–29.6 on 16 logical CPUs; other active work was preserved. Results show local
comparative improvement, not a latency SLA or production throughput guarantee.
The native workload uses identity stages and emphasizes evidence encoding.
Callbacks doing network I/O may see much less improvement. Rust keeps the GIL
while reading Python objects; no parallel-execution benefit is claimed.

Heyasa source remains outside this implementation: its existing work-start gate
requires reconciliation of concurrent primary changes and editing admission.
The compiler pilot calls its public Python/CLI interfaces only. This package
is a local Git candidate, not a published registry entry or production rollout.

<!-- docs:section recommendations -->
## Adoption

Use the wheel as an optional, pinned dependency; verify complete receipt parity
and target-workload performance before promotion. The consumer retains
`WELLMANIFEST_REUSE_ENCODER=python` for rollback. New native repositories should
follow measured process boundaries and reuse existing journal/DAG packages when
their contracts fit. Extend the URIprocess Rust profile only with an independently
reviewed real package and its installation evidence.

<!-- docs:section next_actions -->
## Next actions

Preserve both local candidates for independent review and publication. Before
production, verify the interpreter/platform matrix, dependency artifact pin,
URI registration and actual consumer binding. A future receipt format should
address repeated trace serialization independently of this byte-compatible
optimization. Current V2 readers need no format migration.
