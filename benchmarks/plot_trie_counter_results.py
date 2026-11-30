#!/usr/bin/env python3
import argparse
import csv
import math
from pathlib import Path

COLORS = {
    "main": "#1f77b4",
    "stl_topic_avl": "#2ca02c",
    "comparisons": "#1f77b4",
    "visits": "#ff7f0e",
    "allocations": "#2ca02c",
    "moves": "#9467bd",
    "segment_lookups": "#1f77b4",
    "subscriber_slots": "#ff7f0e",
    "candidates": "#2ca02c",
}
WORKLOADS = ("W1", "W2", "W3")
TOPIC_COMMANDS = ("SUB", "PUB", "UNSUB")


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def parse_extras(value):
    extras = {}
    for pair in value.split(";"):
        if "=" in pair:
            name, number = pair.split("=", 1)
            extras[name] = float(number)
    return extras


def log_bounds(values):
    positive = [value for value in values if value > 0]
    if not positive:
        return 1, 10, [1, 10]
    low = math.floor(math.log10(min(positive))) - 1
    high = math.ceil(math.log10(max(positive))) + 1
    if high <= low:
        high = low + 1
    return 10**low, 10**high, [10**exp for exp in range(low, high + 1)]


def power_label(value):
    exponent = round(math.log10(value))
    return {
        0: "1", 1: "10", 2: "100", 3: "1k", 4: "10k",
        5: "100k", 6: "1M", 7: "10M", 8: "100M",
    }.get(exponent, f"1e{exponent}")


def draw_log_panel(parts, x, y, width, height, x_values, series, y_label):
    y_values = [value for values in series.values() for value in values if value > 0]
    xmin, xmax, xticks = log_bounds(x_values)
    ymin, ymax, yticks = log_bounds(y_values)

    def px(value):
        return x + (math.log10(value) - math.log10(xmin)) / (
            math.log10(xmax) - math.log10(xmin)
        ) * width

    def py(value):
        return y + height - (math.log10(value) - math.log10(ymin)) / (
            math.log10(ymax) - math.log10(ymin)
        ) * height

    parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="white"/>')
    for tick in yticks:
        ty = py(tick)
        parts.append(f'<line x1="{x}" y1="{ty:.1f}" x2="{x+width}" y2="{ty:.1f}" stroke="#d9d9d9"/>')
        parts.append(f'<text x="{x-9}" y="{ty+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="10">{power_label(tick)}</text>')
    for tick in xticks:
        tx = px(tick)
        parts.append(f'<line x1="{tx:.1f}" y1="{y}" x2="{tx:.1f}" y2="{y+height}" stroke="#e6e6e6"/>')
        parts.append(f'<text x="{tx:.1f}" y="{y+height+17}" text-anchor="middle" font-family="sans-serif" font-size="10">{power_label(tick)}</text>')
    parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="none" stroke="#444"/>')
    parts.append(f'<text x="{x+width/2:.1f}" y="{y+height+42}" text-anchor="middle" font-family="sans-serif" font-size="11">Subscriptions (N)</text>')
    parts.append(f'<text x="{x-52}" y="{y+height/2:.1f}" text-anchor="middle" transform="rotate(-90 {x-52} {y+height/2:.1f})" font-family="sans-serif" font-size="11">{y_label}</text>')

    for series_index, (name, values) in enumerate(series.items()):
        color = COLORS[name]
        points = [
            (px(x_values[index]), py(value))
            for index, value in enumerate(values) if value > 0
        ]
        if len(points) > 1:
            coordinates = " ".join(f"{cx:.1f},{cy:.1f}" for cx, cy in points)
            parts.append(f'<polyline points="{coordinates}" fill="none" stroke="{color}" stroke-width="2"/>')
        for index, value in enumerate(values):
            cx = px(x_values[index])
            if value > 0:
                parts.append(f'<circle cx="{cx:.1f}" cy="{py(value):.1f}" r="4" fill="{color}"/>')
            else:
                baseline = y + height - 7 - series_index * 9
                parts.append(f'<circle cx="{cx:.1f}" cy="{baseline:.1f}" r="4" fill="white" stroke="{color}" stroke-width="1.5"/>')
                parts.append(f'<text x="{cx+5:.1f}" y="{baseline-2:.1f}" fill="{color}" font-family="sans-serif" font-size="8">0</text>')


def write_m2(results, output_dir):
    rows = [
        row for row in results
        if row["workload"] in WORKLOADS
        and row["operation"] == "events"
        and row["impl"] == "main"
        and row["events"] == "1000"
        and row["n"] == "1000"
        and row["runs"] == "5"
    ]
    for workload in WORKLOADS:
        points = sorted(
            (row for row in rows if row["workload"] == workload),
            key=lambda row: int(row["subscriptions"]),
        )
        if not points:
            continue
        x_values = [int(row["subscriptions"]) for row in points]
        count = [max(1, int(row["n"])) for row in points]
        standard = {
            metric: [float(row[metric]) / count[index]
                     for index, row in enumerate(points)]
            for metric in ("comparisons", "visits", "allocations", "moves")
        }
        extra_rows = [parse_extras(row["extra"]) for row in points]
        trie_metrics = {
            name: [extra.get(name, 0.0) / count[index]
                   for index, extra in enumerate(extra_rows)]
            for name in ("segment_lookups", "subscriber_slots", "candidates")
        }
        width, height = 1900, 740
        panel_y, panel_h, panel_w = 185, 420, 470
        panel_xs = (120, 720, 1320)
        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
            '<rect width="100%" height="100%" fill="white"/>',
            f'<text x="{width/2}" y="38" text-anchor="middle" font-family="sans-serif" font-size="23">M2 {workload} - main scaling with trie counters (log-log)</text>',
            '<text x="355" y="145" text-anchor="middle" font-family="sans-serif" font-size="14">Median timed-event latency</text>',
            '<text x="955" y="145" text-anchor="middle" font-family="sans-serif" font-size="14">Built-in operations per event</text>',
            '<text x="1555" y="145" text-anchor="middle" font-family="sans-serif" font-size="14">Trie path/fan-out work per event</text>',
        ]
        draw_log_panel(
            parts, panel_xs[0], panel_y, panel_w, panel_h, x_values,
            {"main": [float(row["ns_per_op"]) for row in points]}, "ns/op",
        )
        draw_log_panel(
            parts, panel_xs[1], panel_y, panel_w, panel_h, x_values,
            standard, "operations/event",
        )
        draw_log_panel(
            parts, panel_xs[2], panel_y, panel_w, panel_h, x_values,
            trie_metrics, "operations/event",
        )
        for panel_x, names in (
            (panel_xs[1], tuple(standard)),
            (panel_xs[2], tuple(trie_metrics)),
        ):
            for index, name in enumerate(names):
                lx = panel_x + index * 145
                color = COLORS[name]
                parts.append(f'<line x1="{lx}" y1="110" x2="{lx+18}" y2="110" stroke="{color}" stroke-width="2"/>')
                parts.append(f'<text x="{lx+23}" y="114" font-family="sans-serif" font-size="10">{name}</text>')
        parts.append('<text x="1320" y="660" font-family="sans-serif" font-size="10">Open markers denote zero; trie metrics use named counters.</text>')
        parts.append("</svg>")
        (output_dir / f"M2_{workload}_scaling_trie-counters.svg").write_text(
            "\n".join(parts), encoding="utf-8"
        )


def write_m3(results, m1_rows, output_dir):
    timings = {
        (row["workload"], row["impl"]): float(row["ns_per_op"])
        for row in results
        if row["workload"] in WORKLOADS
        and row["operation"] == "replay"
        and row["impl"] in ("main", "stl_topic_avl")
    }
    counters = {
        (row["workload"], row["impl"], row["command"]): row
        for row in m1_rows
        if row["workload"] in WORKLOADS
        and row["impl"] in ("main", "stl_topic_avl")
        and row["command"] in TOPIC_COMMANDS
    }
    width, height = 1900, 980
    panel_xs = (55, 680, 1305)
    panel_width = 570
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{width/2}" y="38" text-anchor="middle" font-family="sans-serif" font-size="23">M3 topic-store swap: runtime and refreshed M1 counters</text>',
        '<text x="950" y="68" text-anchor="middle" font-family="sans-serif" font-size="13">main = custom trie + AVL; stl_topic_avl = STL topic store + same AVL. 100k subscriptions, 10k events.</text>',
        '<text x="950" y="90" text-anchor="middle" font-family="sans-serif" font-size="12">Counter table entries are averages per command; segments/slots/candidates are trie-specific extras.</text>',
    ]
    for panel_x, workload in zip(panel_xs, WORKLOADS):
        parts.append(f'<text x="{panel_x+panel_width/2}" y="130" text-anchor="middle" font-family="sans-serif" font-size="18" font-weight="bold">{workload}</text>')
        local = [("main", timings.get((workload, "main"), 0.0)),
                 ("stl_topic_avl", timings.get((workload, "stl_topic_avl"), 0.0))]
        top = max((value for _, value in local), default=0.0) or 1.0
        chart_x, chart_y, chart_w, chart_h = panel_x + 75, 165, 420, 190
        parts.append(f'<rect x="{chart_x}" y="{chart_y}" width="{chart_w}" height="{chart_h}" fill="white" stroke="#444"/>')
        for tick_i in range(6):
            value = top * tick_i / 5
            y = chart_y + chart_h - chart_h * tick_i / 5
            parts.append(f'<line x1="{chart_x}" y1="{y:.1f}" x2="{chart_x+chart_w}" y2="{y:.1f}" stroke="#ddd"/>')
            parts.append(f'<text x="{chart_x-7}" y="{y+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="9">{value:,.0f}</text>')
        for index, (impl, value) in enumerate(local):
            bar_x = chart_x + 110 + index * 190
            bar_h = value / top * chart_h
            parts.append(f'<rect x="{bar_x}" y="{chart_y+chart_h-bar_h:.1f}" width="62" height="{bar_h:.1f}" fill="{COLORS[impl]}"/>')
            parts.append(f'<text x="{bar_x+31}" y="{chart_y+chart_h-bar_h-6:.1f}" text-anchor="middle" font-family="sans-serif" font-size="10">{value:,.0f}</text>')
            parts.append(f'<text x="{bar_x+31}" y="{chart_y+chart_h+16}" text-anchor="middle" font-family="sans-serif" font-size="10">{impl}</text>')
        parts.append(f'<text x="{chart_x+chart_w/2}" y="{chart_y-10}" text-anchor="middle" font-family="sans-serif" font-size="11">Median replay ns/command</text>')

        table_y = 420
        columns = (panel_x + 10, panel_x + 65, panel_x + 145, panel_x + 220,
                   panel_x + 300, panel_x + 380, panel_x + 465)
        headers = ("cmd", "impl", "cmp", "visits", "segments", "slots", "cands")
        for cx, label in zip(columns, headers):
            parts.append(f'<text x="{cx}" y="{table_y}" font-family="sans-serif" font-size="10" font-weight="bold">{label}</text>')
        row_index = 0
        for command in TOPIC_COMMANDS:
            for impl in ("main", "stl_topic_avl"):
                row = counters.get((workload, impl, command), {})
                extras = parse_extras(row.get("extra_avg", ""))
                values = (
                    command if impl == "main" else "",
                    impl,
                    row.get("comparisons_avg", "0"),
                    row.get("visits_avg", "0"),
                    f"{extras.get('segment_lookups', 0):.2f}",
                    f"{extras.get('subscriber_slots', 0):.2f}",
                    f"{extras.get('candidates', 0):.2f}",
                )
                y = table_y + 22 + row_index * 21
                for cx, value in zip(columns, values):
                    parts.append(f'<text x="{cx}" y="{y}" font-family="sans-serif" font-size="9">{value}</text>')
                row_index += 1
        parts.append(f'<text x="{panel_x+10}" y="{table_y+22+row_index*21+4}" font-family="sans-serif" font-size="9">cmp/visits: mean per command; custom-trie extras are zero for STL.</text>')
    parts.append("</svg>")
    (output_dir / "M3_topic-trie-counter-comparison.svg").write_text(
        "\n".join(parts), encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("result_dir", type=Path)
    args = parser.parse_args()
    results = read_csv(args.result_dir / "all-results.csv")
    m1_rows = read_csv(args.result_dir / "m1_operations.csv")
    write_m2(results, args.result_dir)
    write_m3(results, m1_rows, args.result_dir)


if __name__ == "__main__":
    main()
