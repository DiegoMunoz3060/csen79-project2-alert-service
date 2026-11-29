# Benchmark run: 2026-11-28, optimized Release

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
- Fixed generator seed: 42 for every workload; W1/W2/W3 event streams use
  seed 43 (generator seed + 1), independent of subscription-scale RNG draws;
  the event-type sequence is constant across M2 scales.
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

## M1 Details
In file M1_all-command-operation....

Trie counters are missing on SUB and fixed on PUB: In W1, W2, W3, and M4, main and stl_topic_avl have identical SUB counts in every column. On PUB, main reports comparisons = 0 and visits = 1 for every call, while stl_topic_avl reports 2.98 comparisons and visits in W1 and W2. This shows TrieTopicStore either skips counter updates on SUB and PUB or does not forward its inner hash table counts; check whether your trie should record path visits and probes on those commands.

HISTORY and INBOX report all zeros: Every HISTORY and INBOX row shows 0 for comparisons, visits, allocations, and moves across all six configs. State in your report that those commands use uninstrumented STL containers rather than your hand-built core structures. 

Strong M1 evidence for your price-index DDR: In W3, trie_sorted averages 7,955.88 moves per SUB (56,010 max) to keep the array sorted, while main (AVL) averages 1.18 moves (0.39 rotations). On PRICE, a single drop matching 45,113 thresholds causes 20,268 AVL rotations and 1,269,628 comparisons in main, versus 757,798 comparisons in trie_sorted.

Each M1_M4_structure-*.csv file isolates one implementation on that M4 run.
Configuration: trie_stl_price pairs your hand-built topic trie with an STL std::map price index.
Rows: Each line groups one command type (INBOX, PRICE, PUB, SUB, or UNSUB) across the 100,000 subscriptions and 10,000 events in the test.
Columns: count shows how many times the command ran, _avg shows the mean work per call, and _max shows the worst single-call spike.
The project rubric requires your operation counts to explain your Big-O predictions and runtime behavior. Comparing this file against M1_M4_structure-main_trie-avl.csv and M1_M4_structure-trie_sorted_trie-sorted-array.csv lets you prove how your AVL tree handles worst-case stress compared to std::map and a sorted array

### TLDR 
DDR update. 
check all-results.csv (M2 raw numbers, M3 timings, M4 timings), M5_per-structure-memory.csv, and machine.csv before writing Part 5.

Part 5 (Measurement): Report your M1 numbers here. Show the average and maximum comparisons or visits per command for your chosen structure and its alternative.

Part 6 (Verdict): Use M1 counters to explain why your Part 4 prediction matched or missed the timing results. For example, high element moves in the sorted array explain why it is slower than your AVL tree.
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

- `all-results.csv`: complete timing and built-in counter results.
- `W*_structure-*.csv`, `M4_structure-*.csv`, `PENDING_structure-*.csv`:
  timing rows partitioned by workload and implementation.
- `M1_all-command-operation-counts.csv` and `M1_*`: per-command average and
  maximum comparisons, visits, allocations, and moves.
- `M5_per-structure-memory.csv` and `M5_*`: per-structure memory estimates.
- `M2_w1_scaling.svg`, `M2_w2_scaling.svg`, `M2_w3_scaling.svg`: scaling plots.
- `M3_single-swap-comparisons.svg`: isolated configuration comparisons.
- `machine.csv`, `workflow-seeds.txt`: machine and generator metadata.
