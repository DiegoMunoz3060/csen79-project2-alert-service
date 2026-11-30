# Trie counter benchmark rerun — 2026-11-30

## Purpose and scope

This run refreshes the trie-related M1–M5 evidence after adding counters for
trie path traversal, child-index comparisons, subscriber-slot scans, and
buffer/table growth. It intentionally excludes price-index, inbox, scheduler,
and pending-delivery comparisons that are unrelated to the counter change.

The source revision was `0841d83f8d456eb53a879dc54ceee5d76a33f18e`, with the
trie-counter changes present in the working tree. Input checksums and seeds
are recorded alongside the results.

## Configurations

| Config | Topic structure | Price structure | Use in this run |
|---|---|---|---|
| `main` | Custom trie with chained hash child index | AVL | Primary implementation; M1–M5 |
| `trie_unordered_child` | Custom trie with `std::unordered_map` child index | AVL | Child-index counter and memory reference; M1, M4, M5 |
| `stl_topic_avl` | STL topic store | Same AVL | Isolates topic-store comparison; M1, M3, M4, M5 |

M3 compares only `main` and `stl_topic_avl`, keeping the price index fixed.
`trie_unordered_child` is included in M1/M4/M5 to show the alternate trie child
index, not as an additional M3 timing comparison.

## Run protocol and reproducibility

- Release build, C++17, `-O2 -Wall -Wextra`, counters enabled, sanitizers off.
- Compiler: Apple clang 21.0.0 (`clang-2100.4.1.1`). Host: Apple M2, arm64,
  Darwin 27.2.0; see `machine.csv`.
- Harness timing uses `std::chrono::steady_clock`, one warm-up, then the median
  of five runs. Commands are parsed before timing; quiet mode is enabled.
- M2 uses `--op events`: setup is outside the timed interval, and each scale
  has 1,000 timed events. Its input files are the existing fixed W1/W2/W3
  workloads generated with seed 42. The generator uses one RNG for setup and
  events; event sequences are not claimed to be identical across sizes.
- M3 uses `--op replay`, 100,000 subscriptions and 10,000 events. The replay
  includes setup and events.
- M4 timing is only the `M4_TOPIC` event phase: 100,000 subscriptions on
  `news/crowd` followed by 10,000 ordered removals.
- M1/M5 collection uses one run per selected workload/configuration. M1 counts
  are deterministic operation totals/averages, not timing medians. M5 uses the
  same inputs and counts all leading subscriptions before estimating memory.
- Run seeds, input SHA-256 fingerprints, and the relevant inputs are listed in
  `workflow-seeds.txt` and `input-sha256.txt`.

To reproduce the inputs from the repository root:

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j4
cmake --build build --target generate_workloads \
  workload_m3_w1_100k workload_m3_w2_100k workload_m3_w3_100k \
  workload_m4_topic_100k
```

The benchmark matrix used `build/benchmark_harness` with:

```text
M2: --impl main --op events --runs 5 --timing-only
    W1/W2/W3 × N={1000,10000,100000,1000000}, events=1000, seed=42
M3: --impl main,stl_topic_avl --op replay --runs 5 --timing-only
    W1/W2/W3 × N=100000, events=10000, seed=42
M4: --impl main,trie_unordered_child,stl_topic_avl
    --workload M4_TOPIC --op events --runs 5 --timing-only
    N=100000, events=10000, seed=42
M1/M5: --impl main,trie_unordered_child,stl_topic_avl
    W1/W2/W3 on workloads/m3_w*_100k.txt and M4_TOPIC on
    workloads/m4_topic_100k.txt; --runs 1, --op events, seed=42
```

Each command used `--quiet --team team`, with CSV output directed to this
folder's `all-results.csv`. M1/M5 rows are in `m1_operations.csv` and
`m5_memory.csv`. Run `python3 benchmarks/plot_trie_counter_results.py
benchmarks/results/2026-11-30_trie-counters` to regenerate the two SVG types.

## M1–M5 interpretation

- **M1:** `m1_operations.csv` has command-level counter summaries for every
  command in the selected workloads. `m1-topic-counters.csv` narrows this to
  `SUB`, `PUB`, and `UNSUB`. For `M4_TOPIC`, custom-trie `UNSUB` averages about
  5,001.5 comparisons/visits and 5,000.5 scanned subscriber slots per removal;
  the STL position-map baseline reports one visit/comparison per removal.
  Custom-trie `SUB` also now reports segment lookups and path comparisons
  rather than only fixed wrapper overhead.
- **M2:** The three log-log SVGs show latency and standard counters per timed
  event plus `segment_lookups`, `subscriber_slots`, and `candidates`. Open
  markers represent zero. These counters expose path and fan-out work as N
  scales; they are not a proxy for elapsed time.
- **M3:** The topic-only SVG compares replay timing with refreshed M1
  `SUB`/`PUB`/`UNSUB` comparison and visit averages, plus trie-specific segment,
  slot, and candidate counts. The AVL price index is held constant.
- **M4:** `M4_TOPIC` directly stresses trie removal order. The STL-topic
  configuration is the comparison baseline; the alternate trie child-index
  timing is also retained.
- **M5:** `m5_memory.csv` reports the service's estimated topic and price
  storage by selected workload and implementation. It includes the fixed-size
  `Counters` object through `sizeof`, but not dynamically allocated
  `Counters::extra` map nodes, STL allocator metadata, or unmodeled container
  overhead. Treat estimates as structure estimates, not process RSS.

Counter scope: custom hash-trie `comparisons`/`visits` include each chained
child entry tested; `segment_lookups` counts path-segment lookup calls;
`subscriber_slots` counts direct subscriber references examined; `candidates`
counts references returned to publication matching. The unordered child-index
variant counts entries visited in its bucket during lookup and names insert
calls separately; standard-library internal allocation and hash-function byte
work are not counted. The STL topic store's counters are its instrumented
container-level operations, not internal hash probes.

## Files

- `all-results.csv` is the unfiltered harness output. It includes 21 five-run
  timing rows and 12 one-run M1/M5 collection rows; the latter's timings are
  incidental and should not be used as timing comparisons.
- `timing-matrix.csv` contains only the 21 five-run M2, M3, and M4 timing rows.
  Use this for DDR runtime tables.
- `m1_operations.csv` contains the complete M1 command summaries for the
  selected configurations/workloads. `m1-topic-counters.csv` isolates
  `SUB`/`PUB`/`UNSUB` and is the most direct evidence for the counter fix.
- `m5_memory.csv` contains the 12 selected M5 memory estimates. Refer to it
  with the M5 limitations above when discussing trie memory.
- `M2_W1_scaling_trie-counters.svg`, `M2_W2_scaling_trie-counters.svg`, and
  `M2_W3_scaling_trie-counters.svg` visualize M2 timing, built-in operation
  counts, and the added trie counters.
- `M3_topic-trie-counter-comparison.svg` combines the isolated topic-store
  replay comparison with the updated M1 topic counters.
- `M4_TOPIC` rows in `timing-matrix.csv`, and its command rows in the M1 files,
  support the trie worst-case scan discussion in the DDR.
- `machine.csv`, `workflow-seeds.txt`, and `input-sha256.txt` identify the
  host, workload seeds, and exact benchmark input files needed to reproduce
  this run. `measurement-source-sha256.txt` fingerprints the counter and plot
  implementation used. The build flags and run counts are also recorded in
  `all-results.csv`.

For the DDR, use M1 to explain path lookup and scan costs, M2 to show how those
costs scale, M3 to isolate the topic-store runtime effect, M4_TOPIC to stress
the trie removal worst case, and M5 for the documented estimated storage
comparison. Do not use the incidental one-run timings from M1/M5 collection as
performance claims.
