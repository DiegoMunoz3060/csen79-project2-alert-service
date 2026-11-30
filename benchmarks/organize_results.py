#!/usr/bin/env python3
import csv
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw_csv"
PLOTS = ROOT / "plots"
RUN_DIR = ROOT / "results" / "2026-11-29_release_o2"
IMPLEMENTATIONS = ("main", "trie_sorted", "trie_stl_price", "stl_topic_avl", "alt", "stl")
SCALES = ("1000", "10000", "100000", "1000000")

STRUCTURES = {
    "main": "trie-avl",
    "trie_sorted": "trie-sorted-array",
    "trie_stl_price": "trie-stl-map",
    "stl_topic_avl": "stl-topic-avl",
    "alt": "stl-topic-sorted-array",
    "stl": "stl-topic-stl-map",
}


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def validate_run():
    results = read_csv(RAW / "results.csv")
    expected = Counter()
    m1_m5_pairs = set()

    for workload in ("W1", "W2", "W3"):
        for size in SCALES:
            expected[(workload, "main", "events", size)] += 1
        for impl in IMPLEMENTATIONS:
            expected[(workload, impl, "replay", "100000")] += 1
            m1_m5_pairs.add((workload, impl))
    for workload in ("M4_PRICE", "M4_TOPIC", "M4_INBOX", "M4_SCHEDULER", "PENDING"):
        for impl in IMPLEMENTATIONS:
            expected[(workload, impl, "events", "100000")] += 1
            m1_m5_pairs.add((workload, impl))

    actual = Counter(
        (row["workload"], row["impl"], row["operation"], row["subscriptions"])
        for row in results
    )
    if actual != expected:
        missing = list((expected - actual).elements())
        extra = list((actual - expected).elements())
        raise RuntimeError(f"incomplete timing matrix; missing={missing}, extra={extra}")

    for row in results:
        if row["runs"] != "5" or row["seed"] != "42":
            raise RuntimeError(f"unexpected run count or seed in {row}")
        if row["workload"] in ("W1", "W2", "W3"):
            expected_events = "1000" if row["operation"] == "events" else "10000"
            expected_n = expected_events if row["operation"] == "events" else "110000"
        elif row["workload"].startswith("M4"):
            expected_events, expected_n = "10000", "10000"
        else:
            expected_events, expected_n = "2", "2"
        expected_pending = "100000" if row["workload"] == "PENDING" else "0"
        if (row["events"] != expected_events or row["n"] != expected_n
                or row["pending_deliveries"] != expected_pending):
            raise RuntimeError(f"unexpected workload metadata in {row}")
        flags = row["build_flags"]
        if "Release" not in flags or "-O2" not in flags or "counters=ON" not in flags:
            raise RuntimeError(f"benchmark was not built with the required Release flags: {flags}")

    m1_rows = read_csv(RAW / "m1_operations.csv")
    m1_pairs = {(row["workload"], row["impl"]) for row in m1_rows}
    if m1_pairs != m1_m5_pairs:
        raise RuntimeError(f"incomplete M1 coverage; missing={m1_m5_pairs - m1_pairs}")
    for row in m1_rows:
        for field in ("count", "comparisons_avg", "comparisons_max", "visits_avg",
                      "visits_max", "allocations_avg", "allocations_max",
                      "moves_avg", "moves_max"):
            float(row[field])
        if int(row["count"]) < 1:
            raise RuntimeError(f"empty M1 command group: {row}")

    m5_rows = read_csv(RAW / "m5_memory.csv")
    m5_pairs = {(row["workload"], row["impl"]) for row in m5_rows}
    if m5_pairs != m1_m5_pairs:
        raise RuntimeError(f"incomplete M5 coverage; missing={m1_m5_pairs - m5_pairs}")
    for row in m5_rows:
        if row["allocator_metadata_included"] != "no":
            raise RuntimeError("M5 allocator metadata inclusion must be stated")
        for field in ("topic_elements", "topic_estimated_bytes", "topic_bytes_per_element",
                      "price_elements", "price_estimated_bytes", "price_bytes_per_element"):
            float(row[field])

    machine = read_csv(RAW / "machine.csv")
    if len(machine) != 1 or any(not value for value in machine[0].values()):
        raise RuntimeError("machine metadata is missing")
    print(f"validated {len(results)} timing rows, {len(m1_rows)} M1 rows, "
          f"{len(m5_rows)} M5 rows")


def copy_split(source, prefix, output_name):
    rows = read_csv(source)
    shutil.copy2(source, RUN_DIR / output_name)
    split = defaultdict(list)
    for row in rows:
        split[(row["workload"], row["impl"])].append(row)
    for (workload, impl), values in sorted(split.items()):
        structure = STRUCTURES.get(impl, impl)
        write_csv(RUN_DIR / f"{prefix}_{workload}_structure-{impl}_{structure}.csv", values)


def main():
    validate_run()
    if sys.argv[1:] == ["--validate-only"]:
        return
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    results = read_csv(RAW / "results.csv")
    write_csv(RUN_DIR / "all-results.csv", results)
    split = defaultdict(list)
    for row in results:
        split[(row["workload"], row["impl"])].append(row)
    for (workload, impl), values in sorted(split.items()):
        structure = STRUCTURES.get(impl, impl)
        write_csv(RUN_DIR / f"{workload}_structure-{impl}_{structure}.csv", values)

    copy_split(RAW / "m1_operations.csv", "M1", "M1_all-command-operation-counts.csv")
    copy_split(RAW / "m5_memory.csv", "M5", "M5_per-structure-memory.csv")
    shutil.copy2(RAW / "machine.csv", RUN_DIR / "machine.csv")
    shutil.copy2(ROOT / "seeds.txt", RUN_DIR / "workflow-seeds.txt")

    for workflow in ("W1", "W2", "W3"):
        plot = PLOTS / f"m2_{workflow.lower()}_scaling.svg"
        if plot.exists():
            shutil.copy2(plot, RUN_DIR / f"M2_{workflow.lower()}_scaling.svg")
    m3_plot = PLOTS / "m3_single-swap-comparisons.svg"
    if m3_plot.exists():
        shutil.copy2(m3_plot, RUN_DIR / "M3_single-swap-comparisons.svg")
    m4_plot = PLOTS / "m4_worst-case-comparisons.svg"
    if m4_plot.exists():
        shutil.copy2(m4_plot, RUN_DIR / "M4_worst-case-comparisons.svg")

    (RUN_DIR / "README.md").write_text(
        """# Benchmark run: 2026-11-29, optimized Release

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
""",
        encoding="utf-8",
    )
    print(f"organized benchmark data in {RUN_DIR}")


if __name__ == "__main__":
    main()
