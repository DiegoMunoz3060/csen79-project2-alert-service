#!/usr/bin/env python3
import argparse
import csv
import math
from pathlib import Path
import subprocess


WORKLOADS = ("W1", "W2", "W3")
CONFIGS = ("main", "trie_unordered_child")
COLORS = {"main": "#1f77b4", "trie_unordered_child": "#ff7f0e"}


def load_rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    expected = {(workload, impl) for workload in WORKLOADS for impl in CONFIGS}
    actual = {(row["workload"], row["impl"]) for row in rows}
    if len(rows) != len(expected) or actual != expected:
        raise ValueError(f"expected exactly six M3 rows, got {len(rows)} rows: {actual}")
    for row in rows:
        if (row["operation"] != "replay" or row["runs"] != "5" or
                row["subscriptions"] != "100000" or row["events"] != "10000" or
                row["seed"] != "42"):
            raise ValueError(f"unexpected benchmark metadata in row: {row}")
    for workload in WORKLOADS:
        pair = {row["impl"]: row for row in rows if row["workload"] == workload}
        for field in ("n", "comparisons", "visits", "allocations", "moves", "extra"):
            if pair[CONFIGS[0]][field] != pair[CONFIGS[1]][field]:
                raise ValueError(f"{field} differs between configs for {workload}")
    return rows


def nice_step(maximum):
    raw = maximum / 5
    magnitude = 10 ** math.floor(math.log10(raw))
    normalized = raw / magnitude
    factor = min((1, 2, 2.5, 5, 10), key=lambda option: abs(option - normalized))
    return factor * magnitude


def create_plot(rows, output):
    width, height = 1500, 760
    panel_width, panel_gap = 450, 35
    plot_top, plot_height, plot_width = 205, 400, 330
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{width / 2}" y="38" text-anchor="middle" font-family="sans-serif" font-size="24">M3 trie child-index comparison</text>',
        f'<text x="{width / 2}" y="69" text-anchor="middle" font-family="sans-serif" font-size="14">N = 100k subscriptions, 10k events; five-run median replay time; separate Y-axis per workload</text>',
        f'<text x="{width / 2}" y="98" text-anchor="middle" font-family="sans-serif" font-size="13">main: Trie + custom separate-chaining hashtable  |  trie_unordered_child: same Trie + std::unordered_map</text>',
        f'<text x="{width / 2}" y="122" text-anchor="middle" font-family="sans-serif" font-size="12">Only the per-node segment-to-child index changes; std::unordered_map max_load_factor = 0.75</text>',
    ]

    for panel_index, workload in enumerate(WORKLOADS):
        panel_x = 20 + panel_index * (panel_width + panel_gap)
        plot_x = panel_x + 82
        plot_bottom = plot_top + plot_height
        values = {
            impl: float(next(row["ns_per_op"] for row in rows
                             if row["workload"] == workload and row["impl"] == impl))
            for impl in CONFIGS
        }
        maximum = max(values.values())
        step = nice_step(maximum)
        top_tick = math.ceil(maximum / step) * step

        parts.append(f'<text x="{panel_x + panel_width / 2}" y="165" text-anchor="middle" font-family="sans-serif" font-size="19" font-weight="bold">{workload}</text>')
        parts.append(f'<rect x="{plot_x}" y="{plot_top}" width="{plot_width}" height="{plot_height}" fill="white"/>')
        tick_count = int(round(top_tick / step))
        for tick_index in range(tick_count + 1):
            tick = tick_index * step
            y = plot_bottom - tick / top_tick * plot_height
            parts.append(f'<line x1="{plot_x}" y1="{y:.1f}" x2="{plot_x + plot_width}" y2="{y:.1f}" stroke="#d9d9d9"/>')
            parts.append(f'<text x="{plot_x - 9}" y="{y + 4:.1f}" text-anchor="end" font-family="sans-serif" font-size="11">{tick:,.0f}</text>')
        parts.append(f'<rect x="{plot_x}" y="{plot_top}" width="{plot_width}" height="{plot_height}" fill="none" stroke="#444"/>')
        parts.append(f'<text x="{panel_x + 18}" y="{plot_top + plot_height / 2}" text-anchor="middle" transform="rotate(-90 {panel_x + 18} {plot_top + plot_height / 2})" font-family="sans-serif" font-size="12">Median ns/command</text>')

        for index, impl in enumerate(CONFIGS):
            center = plot_x + plot_width * (0.32 if index == 0 else 0.72)
            y = plot_bottom - values[impl] / top_tick * plot_height
            parts.append(f'<rect x="{center - 46:.1f}" y="{y:.1f}" width="92" height="{plot_bottom - y:.1f}" fill="{COLORS[impl]}"/>')
            parts.append(f'<text x="{center:.1f}" y="{y - 8:.1f}" text-anchor="middle" font-family="sans-serif" font-size="11">{values[impl]:,.1f}</text>')
            label = "main\ncustom hashtable" if impl == "main" else "trie_unordered_child\nstd::unordered_map"
            first, second = label.split("\n")
            parts.append(f'<text x="{center:.1f}" y="{plot_bottom + 20}" text-anchor="middle" font-family="sans-serif" font-size="10">{first}</text>')
            parts.append(f'<text x="{center:.1f}" y="{plot_bottom + 36}" text-anchor="middle" font-family="sans-serif" font-size="10">{second}</text>')
        parts.append(f'<text x="{plot_x + plot_width / 2}" y="{plot_bottom + 67}" text-anchor="middle" font-family="sans-serif" font-size="11">Configuration</text>')

    parts.append("</svg>")
    output.write_text("\n".join(parts), encoding="utf-8")


def write_run_metadata(rows, output_dir, trie_change):
    machine_path = output_dir / "machine.csv"
    if not machine_path.exists():
        raise FileNotFoundError(f"machine metadata missing: {machine_path}")
    build_flags = sorted({row["build_flags"] for row in rows})
    if len(build_flags) != 1:
        raise ValueError(f"benchmark rows have inconsistent build flags: {build_flags}")

    seeds = [
        "# M3 workflow input generation",
        "M3_W1 subs=100000 events=10000 seed=42 event_seed=43",
        "M3_W2 subs=100000 events=10000 seed=42 event_seed=43",
        "M3_W3 subs=100000 events=10000 seed=42 event_seed=43",
        "",
        "# Inputs: workloads/m3_w1_100k.txt, workloads/m3_w2_100k.txt, workloads/m3_w3_100k.txt",
        "# Both implementations replay the same input file for each workload.",
    ]
    (output_dir / "workflow-seeds.txt").write_text("\n".join(seeds) + "\n", encoding="utf-8")

    with machine_path.open(newline="", encoding="utf-8") as handle:
        machine = next(csv.DictReader(handle))
    source_revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parent.parent,
        text=True,
    ).strip()
    readme = f"""# M3 Trie Child-Index Comparison

This is a standalone M3 run comparing two implementations on identical W1, W2,
and W3 inputs. Each workload contains 100,000 subscriptions and 10,000 events.

## Trie revision

- Source commit: `{source_revision}`.
- Change since the previous run: {trie_change}
- This removes the per-insertion linear duplicate-pointer check; the trie caller
  must ensure it does not add the same subscriber object twice to one node.

## What changed

- `main`: the hand-built trie uses `customTrie::hashtable<size_t>` for each
  node's child-segment-to-node-ID index. It uses DJB2 and separate chaining.
- `trie_unordered_child`: the same trie and service use
  `std::unordered_map<std::string, size_t>` for that child index, with
  `max_load_factor(0.75)`. Since this project builds as C++17, the adapter
  constructs a temporary `std::string` for each segment lookup; that cost is
  included. The STL implementation retains its native bucket-growth policy.

The topic traversal, subscriber storage, AVL price index, delivery scheduler,
and bounded inbox are otherwise unchanged. This is not a comparison against
`StlTopicStore`, which indexes complete topic paths and changes the topic-store
algorithm as well.

## Protocol and reproducibility

- C++ build flags: `{build_flags[0]}`.
- Workloads use generator seed 42 and event seed 43; exact input names and seeds
  are in `workflow-seeds.txt`.
- Each implementation runs against the same pre-generated input for each
  workload. Input parsing occurs before timed execution.
- The C++ harness uses `std::chrono::steady_clock`, `--quiet`, and five timed
  repetitions; the reported result is the median. The run command also
  redirects harness summary output away from the screen.
- `--timing-only` omits M1/M5 sidecar collection; the output CSV retains each
  run's timing and built-in aggregate counters.

## Machine

- OS: {machine["os"]} {machine["release"]}
- Architecture: {machine["machine"]}
- CPU: {machine["cpu"]}

## Files

- `all-results.csv`: six raw timing rows (three workloads x two configs).
- `M3_trie-child-index-comparison.svg`: per-workload comparison with separate
  numeric Y-axes and labels above each bar.
- `machine.csv`, `workflow-seeds.txt`: machine and workflow metadata.
"""
    (output_dir / "README.md").write_text(readme, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--trie-change", required=True)
    args = parser.parse_args()

    rows = load_rows(args.input)
    create_plot(rows, args.output_dir / "M3_trie-child-index-comparison.svg")
    write_run_metadata(rows, args.output_dir, args.trie_change)
    print(f"wrote M3 plot and metadata to {args.output_dir}")


if __name__ == "__main__":
    main()
