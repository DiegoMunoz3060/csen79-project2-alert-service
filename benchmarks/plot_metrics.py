#!/usr/bin/env python3
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSV = ROOT / "raw_csv" / "results.csv"
OUT = ROOT / "plots"
COLORS = {
    "main": "#1f77b4",
    "trie_sorted": "#9467bd",
    "trie_stl_price": "#ff7f0e",
    "stl_topic_avl": "#2ca02c",
    "alt": "#8c564b",
    "stl": "#d62728",
    "comparisons": "#1f77b4",
    "visits": "#ff7f0e",
    "allocations": "#2ca02c",
    "moves": "#9467bd",
}


def read_rows():
    if not CSV.exists():
        return []
    with CSV.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def log_bounds(values):
    low, high = min(values), max(values)
    if low <= 0:
        low = min(value for value in values if value > 0) if any(value > 0 for value in values) else 1
    if low == high:
        low /= 1.5
        high *= 1.5
    return math.log10(low), math.log10(high)


def draw_log_panel(parts, rows, key, label, x, y, width, height):
    values = [float(row[key]) for row in rows if float(row[key]) > 0]
    if not values:
        return
    ly0, ly1 = log_bounds(values)
    xs = [int(row["subscriptions"]) for row in rows]
    lx0, lx1 = log_bounds(xs)
    if lx0 == lx1:
        lx1 = lx0 + 1

    def px(value):
        return x + (math.log10(value) - lx0) / (lx1 - lx0) * width

    def py(value):
        return y + height - (math.log10(value) - ly0) / (ly1 - ly0) * height

    parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="white" stroke="#333"/>')
    parts.append(f'<text x="{x+6}" y="{y-10}" font-family="sans-serif" font-size="15">{label}</text>')
    for row in rows:
        value = float(row[key])
        if value <= 0:
            continue
        cx, cy = px(int(row["subscriptions"])), py(value)
        color = COLORS.get(row["impl"], "#333")
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{color}"/>')
    for n in sorted(set(xs)):
        parts.append(f'<text x="{px(n)-18:.1f}" y="{y+height+18}" font-family="sans-serif" font-size="10">{n}</text>')
    parts.append(f'<text x="{x+width/2-35}" y="{y+height+36}" font-family="sans-serif" font-size="11">Subscriptions</text>')
    parts.append(f'<text x="{x-38}" y="{y+height/2}" transform="rotate(-90 {x-38} {y+height/2})" font-family="sans-serif" font-size="11">{key}</text>')


def write_m2(rows):
    selected = [
        row for row in rows
        if row["workload"] in ("W1", "W2", "W3")
        and row["operation"] == "events"
        and row["impl"] == "main"
        and row.get("subscriptions", "").isdigit()
    ]
    for workload in ("W1", "W2", "W3"):
        points = sorted(
            [row for row in selected if row["workload"] == workload],
            key=lambda row: int(row["subscriptions"]),
        )
        if not points:
            continue
        width, height = 1200, 620
        left, gap, panel_w = 85, 100, 430
        panel_h, top = 470, 100
        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
            '<rect width="100%" height="100%" fill="white"/>',
            f'<text x="85" y="34" font-family="sans-serif" font-size="20">M2 {workload}: time/op and operation counts per operation (log-log)</text>',
        ]
        draw_log_panel(parts, points, "ns_per_op", "Median nanoseconds per timed event", left, top, panel_w, panel_h)

        # Plot the four built-in operation counters per timed event.
        counter_rows = []
        for row in points:
            copied = dict(row)
            n = max(1, int(row["n"]))
            copied["subscriptions"] = row["subscriptions"]
            for name in ("comparisons", "visits", "allocations", "moves"):
                copied[name] = str(float(row[name]) / n)
            counter_rows.append(copied)
        panel_x = left + panel_w + gap
        counter_values = [float(row[name]) for row in counter_rows
                          for name in ("comparisons", "visits", "allocations", "moves")
                          if float(row[name]) > 0]
        ly0, ly1 = log_bounds(counter_values) if counter_values else (0, 1)
        xs = [int(row["subscriptions"]) for row in counter_rows]
        lx0, lx1 = log_bounds(xs)
        x0, y0, pw, ph = panel_x, top, panel_w, panel_h

        def px(n):
            return x0 + (math.log10(n) - lx0) / (lx1 - lx0) * pw

        def py(v):
            return y0 + ph - (math.log10(v) - ly0) / (ly1 - ly0) * ph

        parts.append(f'<rect x="{x0}" y="{y0}" width="{pw}" height="{ph}" fill="white" stroke="#333"/>')
        parts.append(f'<text x="{x0+6}" y="{y0-10}" font-family="sans-serif" font-size="15">Built-in operations per timed event</text>')
        for metric in ("comparisons", "visits", "allocations", "moves"):
            nonzero = [row for row in counter_rows if float(row[metric]) > 0]
            coords = " ".join(
                f'{px(int(row["subscriptions"])):.1f},{py(float(row[metric])):.1f}'
                for row in nonzero
            )
            if len(nonzero) > 1:
                parts.append(f'<polyline points="{coords}" fill="none" stroke="{COLORS[metric]}" stroke-width="2"/>')
            for row in counter_rows:
                cx = px(int(row["subscriptions"]))
                value = float(row[metric])
                if value > 0:
                    parts.append(f'<circle cx="{cx:.1f}" cy="{py(value):.1f}" r="4" fill="{COLORS[metric]}"/>')
                else:
                    baseline = y0 + ph
                    parts.append(f'<circle cx="{cx:.1f}" cy="{baseline:.1f}" r="4" fill="white" stroke="{COLORS[metric]}"/>')
                    parts.append(f'<text x="{cx-4:.1f}" y="{baseline-7:.1f}" fill="{COLORS[metric]}" font-family="sans-serif" font-size="9">0</text>')
        for n in sorted(set(xs)):
            parts.append(f'<text x="{px(n)-18:.1f}" y="{y0+ph+18}" font-family="sans-serif" font-size="10">{n}</text>')
        parts.append(f'<text x="{x0+pw/2-35}" y="{y0+ph+36}" font-family="sans-serif" font-size="11">Subscriptions</text>')
        parts.append(f'<text x="{x0-38}" y="{y0+ph/2}" transform="rotate(-90 {x0-38} {y0+ph/2})" font-family="sans-serif" font-size="11">Operations per event</text>')
        for i, metric in enumerate(("comparisons", "visits", "allocations", "moves")):
            parts.append(f'<text x="{x0+8+i*105}" y="{height-18}" fill="{COLORS[metric]}" font-family="sans-serif" font-size="12">{metric}</text>')
        parts.append(f'<text x="{x0+420}" y="{height-18}" font-family="sans-serif" font-size="10">zero values marked at baseline</text>')
        parts.append("</svg>")
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"m2_{workload.lower()}_scaling.svg").write_text("\n".join(parts), encoding="utf-8")


def write_m3(rows):
    selected = [
        row for row in rows
        if row["workload"] in ("W1", "W2", "W3")
        and row["operation"] == "replay"
        and row.get("subscriptions") == "100000"
    ]
    if not selected:
        return
    configurations = ("main", "trie_sorted", "trie_stl_price", "stl_topic_avl", "alt", "stl")
    labels = {
        "main": "Trie + AVL",
        "trie_sorted": "Trie + Sorted array",
        "trie_stl_price": "Trie + STL map",
        "stl_topic_avl": "STL topic + AVL",
        "alt": "STL topic + Sorted array",
        "stl": "STL topic + STL map",
    }
    width, height = 1150, 660
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="65" y="32" font-family="sans-serif" font-size="20">M3 single-structure swaps: full replay time per command</text>',
        '<text x="65" y="56" font-family="sans-serif" font-size="12">Isolated price comparison: Trie + AVL vs Trie + STL map. Isolated topic comparison: Trie + AVL vs STL topic store + AVL.</text>',
    ]
    workloads = ("W1", "W2", "W3")
    plot_x, plot_y, plot_w, plot_h = 110, 100, 970, 440
    max_value = max(float(row["ns_per_op"]) for row in selected)
    bar_w = 26
    group_w = plot_w / len(workloads)
    for wi, workload in enumerate(workloads):
        group_x = plot_x + wi * group_w
        parts.append(f'<text x="{group_x+group_w/2-14:.1f}" y="{plot_y-12}" font-family="sans-serif" font-size="15">{workload}</text>')
        local = [row for row in selected if row["workload"] == workload]
        for ci, impl in enumerate(configurations):
            match = next((row for row in local if row["impl"] == impl), None)
            if not match:
                continue
            value = float(match["ns_per_op"])
            bh = value / max_value * plot_h
            x = group_x + 12 + ci * 50
            y = plot_y + plot_h - bh
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w}" height="{bh:.1f}" fill="{COLORS[impl]}"/>')
            parts.append(f'<text x="{x-4:.1f}" y="{plot_y+plot_h+16}" transform="rotate(35 {x-4:.1f} {plot_y+plot_h+16})" font-family="sans-serif" font-size="9">{impl}</text>')
    parts.append(f'<line x1="{plot_x}" y1="{plot_y+plot_h}" x2="{plot_x+plot_w}" y2="{plot_y+plot_h}" stroke="#333"/>')
    parts.append(f'<text x="18" y="{plot_y+plot_h/2}" transform="rotate(-90 18 {plot_y+plot_h/2})" font-family="sans-serif" font-size="12">Median nanoseconds per command</text>')
    parts.append("</svg>")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "m3_single-swap-comparisons.svg").write_text("\n".join(parts), encoding="utf-8")


def main():
    rows = read_rows()
    write_m2(rows)
    write_m3(rows)
    print(f"read {len(rows)} benchmark rows")
    print(f"plots written to {OUT}")


if __name__ == "__main__":
    main()
