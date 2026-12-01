# Three-DDR unified benchmark

Build a separate fair benchmark configuration with C++17, optimization, counters enabled, and incomparable price-internal counters disabled:

```sh
cmake -S . -B build-ddr -DCMAKE_BUILD_TYPE=Release -DCOUNTERS=ON -DFAIR_PRICE_COUNTERS=ON
cmake --build build-ddr --target benchmark_harness benchmark_generator
python benchmarks/run_ddr_suite.py --build-dir build-ddr --output benchmarks/results/UNIQUE_RUN --runs 5
python benchmarks/plot_ddr_suite.py benchmarks/results/UNIQUE_RUN
```

The runner refuses to reuse an output directory. It replays the same committed input per configuration, fingerprints inputs and selected source files, and retains a run manifest even on failure. It measures W1–W3 replay, four-size event-only scaling, M4_TOPIC removals, M4_PRICE removals, W3 event-only comparisons, a wide-fanout M4_HASH workload, and a subscription-only M4_PRICE_BUILD replay. Timing uses a warmup and the median of five runs, quiet mode, and inputs parsed before timing.

The run manifest contains hashes of source-file bytes as checked out on the measured Windows machine; source line-ending conversion on another platform can change those hashes without changing code semantics. The submission `.gitattributes` preserves workload and generated benchmark-input files byte-for-byte for their recorded input hashes.

## Counter scope

The runner uses `--counter-scope topic`, so the recorded operation counters represent the observable topic-store operations under the same definitions for custom and STL trie. Hash bucket internals are not counted for either child index. The `price_returned` extra records the number of subscriptions returned by the price index, which is comparable across the three alternatives. In `FAIR_PRICE_COUNTERS` mode, price-index internals (comparisons, internal visits, rotations, moves, allocations) are not recorded in any alternative and do not add counter overhead; price-returned counts remain enabled. These unavailable internal counts must not be reported as measured zero. Other service components are excluded from these scoped operation counters. Structural workload counters may still differ legitimately because the underlying vector capacities and growth policies differ.

`m1_operations.csv` is a separate per-command collection, not the timed replay. `m5_memory.csv` estimates full topic and price structure bytes per subscription. `m5_child_index.csv` estimates child-index structural bytes per stored edge, including index objects, bucket arrays and modeled entries, but excluding dynamic key heap storage and allocator metadata on both sides. STL inline string storage is included in the STL entry object; exact STL node overhead and other implementation details are approximations. These estimates are not RSS, exact allocation sizes or full memory costs.

Historical M3 predictions and results predate this run. `DDR_PREDICTIONS_2026-11-30.md` explicitly labels the current estimates as post-informed because earlier measurements were already known. Use the M4_PRICE_BUILD result only for subscription-only replay, not a component-only timer. M4_TOPIC exercises crowded-subscriber deletion, not hash collisions.

`M4_HASH` registers 100,000 distinct sibling segments and times publications to 10,000 of them. It stresses wide fan-out in the complete service; it does not assert or verify hash collisions.
