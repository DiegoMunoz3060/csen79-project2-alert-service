# Benchmark Run: 2026-11-27 Release -O2

> **Archived preliminary run:** These CSVs and plots are not suitable as final
> M2/M3/M5 evidence. M3 changed both major structures together, M2 scaled only
> W1, M5 reported type-size approximations instead of per-structure storage,
> and no 100k-pending-delivery workload was included. The revised harness and
> reproducible run procedure are in `benchmarks/harness.cpp`,
> `benchmarks/seeds.txt`, and `make bench`. A revised result folder is created
> only after that complete run finishes.

## Run summary

- **Date:** 2026-11-27
- **Build:** Release with `-O2 -Wall -Wextra`
- **Sanitizer:** off
- **Counters:** on
- **Timing API:** C++ `std::chrono::steady_clock`
- **Median:** 5 timed runs after 1 discarded warm-up run
- **Input handling:** Entire workload is parsed before the timed replay
- **Quiet mode:** `--quiet` is used so output formatting is excluded
- **Machine:** Apple M2, arm64, macOS Darwin 27.2.0

## Reproducibility

All generators use fixed seed `42`.

| Workflow | Subscriptions | Events | Seed | Purpose |
|---|---:|---:|---:|---|
| W1 | 1,000, 10,000, 100,000, 1,000,000 | 10,000 | 42 | Realistic scaling distribution |
| W2 | 100,000 | 10,000 | 42 | Hot-topic workload |
| W3 | 100,000 | 10,000 | 42 | Price-threshold storm |
| M4 | 100,000 | 10,000 | 42 | Adversarial worst-case workload |

## Implementation names

| Implementation | Structure selection |
|---|---|
| `main` | Hand-built topic trie and hand-built AVL price-threshold tree |
| `alt` | STL topic store and hand-built sorted dynamic threshold array |
| `stl` | STL topic store and STL `std::map` price-threshold baseline |

Scheduled delivery uses `StlDeliveryScheduler`; bounded inboxes use `StlBoundedInbox` in all three implementations.

## Other substitutable structures in the repository

The service is parameterized by its topic-store and price-index types, so these
implementations can substitute for the two hand-built structures:

| Structure role | Hand-built main implementation | Other implemented alternatives |
|---|---|---|
| Hierarchical topic store | `TrieTopicStore` wrapping `customTrie::trie` | `StlTopicStore`, an STL map-based topic-prefix store |
| Price-threshold index | `PriceThresholdAVL` | `SortedThresholdArray` (hand-built sorted vector); `StlPriceThresholdMap` (STL `std::map`) |

The project also contains lower-level custom `hashtable`, `vector`, and `list`
components used by the trie, but they are not independent replacements for the
service's TopicStore interface. Candidate headers under `vibecode_structures_*`
are scaffolding and are not the alternatives measured in this run.

## Which structures were benchmarked?

Yes. The timing CSVs contain the hand-built trie and AVL together as `main`,
and compare that complete service against `alt` and `stl` for W1, W2, W3, and
M4. W1 additionally has the four scaling sizes. This is an end-to-end comparison
of these configured pairs, not a factorial test of every possible trie/index
combination or an isolated microbenchmark of each structure.

- `main`: trie + AVL
- `alt`: STL topic store + sorted threshold array
- `stl`: STL topic store + STL map threshold index

The alternate and STL rows therefore benchmark alternatives to the AVL, while
also replacing the trie with the STL topic store. This run does **not** contain
an STL topic-store-only comparison against the trie with the same AVL, nor a
trie + STL-map combination.

## Contents

- `all-results.csv` - complete combined timing and counter data.
- `W*_structure-*.csv` - timing/counter CSV for one workflow and implementation.
- `M1_*` - command-type operation counts.
- `M1_all-command-operation-counts.csv` - combined M1 data.
- `M5_*` - memory footprint for one workflow and implementation.
- `M5_memory-by-implementation.csv` - combined M5 data.
- `M2_w1-log-log-scaling.svg` - W1 scaling plot.
- `M3_implementation-comparison.svg` - implementation comparison plot.
- `machine.csv` - exact machine information captured for this run.
- `workflow-seeds.txt` - exact W1, W2, W3, and M4 seed matrix.

## CSV notes

- `median_ns` is the median replay time in nanoseconds.
- `ns_per_op` is `median_ns / n`.
- `n` is the number of parsed commands replayed, not only the subscription count.
- Counter fields are one-run values: comparisons, visits, allocations, moves, and named extras.
- M1 average and maximum command counts are deterministic for these fixed workloads.
- M5 byte values are structure element/type estimates and exclude allocator metadata.

## M4 workload

M4 uses 100,000 leading subscriptions: approximately half are ascending price thresholds and half are subscribers to `news/crowd`, followed by 10,000 adversarial PRICE, PUB, UNSUB, and INBOX events, generated with seed 42.
