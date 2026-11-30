# Benchmark run: 2026-11-29, optimized Release

## Run setup

- This run supersedes the preliminary `2026-11-27_release_o2` results, which
  contained confounded M3 configurations and W1-only scaling.
- C++17, Release `-O2 -Wall -Wextra`, counters enabled, sanitizers disabled.
- Machine, OS, CPU, and architecture were captured from this run; see `machine.csv`.
- C++ `std::chrono::steady_clock`; 1 discarded warm-up, then median of 5 runs.
- Input is parsed before the timer starts. Replay mode times all commands.
- `events` mode builds the leading subscriptions before timing, then measures
  the workload events only.
- `--quiet` is enabled and routine harness output is redirected to `/dev/null`.
- Fixed generator seed: 42 for every workload. The same deterministic generator
  RNG produces setup and event commands, and the M2 event sequence is constant
  across subscription scales.
  Exact generated scale matrix is recorded in `workflow-seeds.txt`.

## Implementations and isolated comparisons

| Config | Topic structure | Price-threshold structure | Comparison use |
|---|---|---|---|
| `main` | hand-built trie | hand-built AVL | reference |
| `trie_sorted` | same hand-built trie | hand-built sorted array | isolates price-index change vs `main` |
| `trie_stl_price` | same hand-built trie | STL `std::map` | hand-built AVL vs STL container, trie held fixed |
| `stl_topic_avl` | STL topic store | same hand-built AVL | isolates topic-store change vs `main` |
| `alt` | STL topic store | hand-built sorted array | combined alternative |
| `stl` | STL topic store | STL `std::map` | STL baseline |

These are complete service replays through the same `AlertService` template
interface. The two principal single-swap M3 comparisons are:

1. Price index: `main` (trie + AVL) vs `trie_stl_price` (same trie + STL map).
2. Topic store: `main` (trie + AVL) vs `stl_topic_avl` (STL topic store + same AVL).

`trie_sorted` adds the hand-built sorted-array candidate while keeping the trie
unchanged. `alt` and `stl` are still measured but are combined swaps, so they
are not used to attribute a speed change to one structure alone.

The hand-built trie is benchmarked against `StlTopicStore` in the
`stl_topic_avl` single-swap configuration. The hand-built AVL is benchmarked
against `StlPriceThresholdMap` in `trie_stl_price`. `StlDeliveryScheduler` and
`StlBoundedInbox` remain STL in all service configs; lower-level custom
`vector`, `list`, and `hashtable` components inside the trie are not independent
swaps in this run.

## M2 scaling protocol

W1, W2, and W3 each run at 1k, 10k, 100k, and 1m subscriptions. Each scale uses
the same 1,000-event input phase and event-type sequence.
Subscription setup is outside the timer
(`--op events`), so timed command mix and operation count do not shift with N;
`ns_per_op` is per timed event. Each M2 SVG includes time per event and the four
built-in operation counters per event (comparisons, visits, allocations, moves),
all on log-log axes with labeled powers-of-ten ticks and gridlines. Each axis
includes a decade of padding beyond the data range. Zero counters are shown as
open markers in the baseline band rather than replaced with artificial
positive values. The `main` time series is connected and named in each title.
M2 uses `main` for these three scaled workload families.
M3 uses separate 100k-subscription, 10k-event inputs for each of W1, W2, and W3.

## M4 worst-case cases

M4_PRICE inserts 100,000 descending thresholds on `items/phones/item0`, then
removes from the array's early positions. M4_TOPIC crowds `news/crowd` and
removes subscribers in scan order. M4_INBOX overflows a bounded inbox while
M4_SCHEDULER exercises repeated scheduled wakeups.

## 100k pending-delivery case

`PENDING` creates 100,000 scheduled subscribers to `news/pending`, publishes one
message to that topic, then ticks to the common due time. This produces exactly
100,000 queued pending deliveries before the tick and exercises flushing all
100,000 deliveries. CSV rows mark `pending_deliveries=100000`; the exact setup
is reproducible with seed 42.

## Memory (M5)

`M5_per-structure-memory.csv` breaks estimates out by topic structure and price
index: element count, estimated bytes, and bytes per stored element. The
estimate includes structure objects, backing arrays/buckets, nodes, keys, and
element-vector capacity where applicable. System allocator metadata is not
portable and is excluded; see the `allocator_metadata_included` field.

## Files

- `all-results.csv`: complete timing and built-in-counter matrix used for DDR
  Part 5 measurements and for reconstructing every workload/implementation pair.
- `W*_structure-*.csv`, `M4*_structure-*.csv`, `PENDING_structure-*.csv`:
  workload-and-implementation slices for quick DDR tables and plots.
- `M1_all-command-operation-counts.csv` and `M1_*`: average and maximum
  comparisons, visits, allocations, moves, and structure-specific extras
  grouped by command. The M1 price `SUB`/`UNSUB` and topic removal rows explain
  asymptotic predictions; M1 `INBOX`/`HISTORY` rows reflect instrumented work
  rather than output formatting.
- `M5_per-structure-memory.csv` and `M5_*`: DDR memory estimates for topic
  elements and price-threshold elements, including estimated bytes and bytes per
  element. System allocator metadata is intentionally excluded and identified
  by `allocator_metadata_included=no`.
- `M2_w1_scaling.svg`, `M2_w2_scaling.svg`, `M2_w3_scaling.svg`: required
  log-log scaling evidence for 1k--1m subscriptions. They combine median ns/op
  with comparisons, visits, allocations, and moves per timed event.
- `M3_single-swap-comparisons.svg`: isolated W1/W2/W3 replay comparisons for
  the main, trie-sorted, trie-STL-map, STL-topic, and combined configurations.
- `M4_worst-case-comparisons.svg`: split M4 timing comparison by price, topic,
  inbox, and scheduler worst-case workload.
- `M4*_structure-*` and `M1_M4*` CSV slices: preserve the split M4 evidence.
  M4_PRICE is the DDR relevance case for sorted-array shifting versus AVL and
  std::map behavior. M4_TOPIC exposes trie bucket scan/removal cost against the
  position-map STL topic store. M4_INBOX verifies bounded-read behavior.
  M4_SCHEDULER is supplemental scheduler evidence; PENDING is the 100k
  pending-delivery scheduler workload.
- `machine.csv`, `workflow-seeds.txt`: exact host metadata and generator
  reproducibility records. Combined with the CMake/Make targets and this README,
  they identify the software and workload matrix for rerunning the benchmark.

For a Part 5 reproducibility rerun:
1. Build with the repository's Release configuration.
2. Generate the targets in `Makefile`/CMake for W1-W3 scales, M3, split M4, and PENDING.
3. Run `make bench` or replay the harness commands in `Makefile`; retain the
   machine, seeds, raw CSV, M1/M5 CSV, and SVG artifacts.
4. Run `python3 benchmarks/organize_results.py` to validate the matrix and copy
   the organized run into the dated results directory.
