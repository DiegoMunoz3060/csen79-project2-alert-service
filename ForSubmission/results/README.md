# Benchmark submission results

- `benchmark_results.csv`: one consolidated table of M1-M5 records. `record_kind` identifies M2, TIMING (M3/M4 and supplemental timing), M1, M5_STORE, or M5_CHILD; `source_run` distinguishes the new M2 run from the earlier quiet-INBOX-fixed M3/M4 run. Fields not applicable to a record are blank. Measured counter zeros must not be confused with intentionally unavailable price/hash internals.
- `benchmark_charts.pdf`: six pages, one M2 and one M3 page per DDR. M2 plots use log scales for both axes, report microseconds per event, and time 1,000 events after untimed setup. M3 plots report milliseconds for a complete replay of 100,000 subscriptions and 10,000 events. M3 facets have independent y axes.

The new M2 run measures all five implementations at 1k, 10k, 100k, and 1m subscriptions, on W1/W2/W3. Each measurement uses the same input per scale, one warmup, and the median of five runs. Comparable topic-level counters and price-return counts agree across implementations. M2 and M3 were measured in separate sequential sets; differences are not paired estimates. All timings use complete service operations, not isolated component timings.

The counter scope deliberately excludes price-index internals and hash internals unavailable on the STL side; they are not measured zeros. M5 is a modeled structural estimate, not RSS or full allocator usage. M4_HASH stresses wide fanout, without establishing collisions. Earlier informed predictions are not independent pre-measurement predictions.

Reproduction data and hashes: `../benchmarks/results/2026-11-30_m2-alternatives/manifest.json`; detailed previous M1 and M3-M5 source run: `../benchmarks/results/2026-11-30_quiet-inbox/`.

M4 input files are in `../workloads/`; the original hash manifest records their paths at measurement time.
