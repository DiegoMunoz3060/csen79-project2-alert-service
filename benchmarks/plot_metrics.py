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


def log_bounds(values, padding_decades=1):
    positive = [value for value in values if value > 0]
    if not positive:
        return 1, 10, [1, 10]
    low_exp = math.floor(math.log10(min(positive))) - padding_decades
    high_exp = math.ceil(math.log10(max(positive))) + padding_decades
    if high_exp <= low_exp:
        high_exp = low_exp + 1
    return 10**low_exp, 10**high_exp, [10**exp for exp in range(low_exp, high_exp + 1)]


def format_power(value):
    exponent = round(math.log10(value))
    labels = {
        0: "1",
        1: "10",
        2: "100",
        3: "1k",
        4: "10k",
        5: "100k",
        6: "1M",
        7: "10M",
        8: "100M",
        9: "1B",
    }
    return labels.get(exponent, f"1e{exponent}")


def draw_log_axes(parts, x, y, width, height, x_values, y_values, y_label):
    xmin, xmax, x_ticks = log_bounds(x_values)
    ymin, ymax, y_ticks = log_bounds(y_values)

    def px(value):
        return x + (math.log10(value) - math.log10(xmin)) / (
            math.log10(xmax) - math.log10(xmin)
        ) * width

    def py(value):
        return y + height - (math.log10(value) - math.log10(ymin)) / (
            math.log10(ymax) - math.log10(ymin)
        ) * height

    parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="white"/>')
    for tick in y_ticks:
        ty = py(tick)
        parts.append(f'<line x1="{x}" y1="{ty:.1f}" x2="{x+width}" y2="{ty:.1f}" stroke="#d9d9d9" stroke-width="1"/>')
        parts.append(f'<text x="{x-12}" y="{ty+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="11">{format_power(tick)}</text>')
    for tick in x_ticks:
        tx = px(tick)
        parts.append(f'<line x1="{tx:.1f}" y1="{y}" x2="{tx:.1f}" y2="{y+height}" stroke="#e6e6e6" stroke-width="1"/>')
        parts.append(f'<text x="{tx:.1f}" y="{y+height+19}" text-anchor="middle" font-family="sans-serif" font-size="11">{format_power(tick)}</text>')
    parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="none" stroke="#444"/>')
    parts.append(f'<text x="{x+width/2:.1f}" y="{y+height+47}" text-anchor="middle" font-family="sans-serif" font-size="12">Subscriptions (N)</text>')
    parts.append(f'<text x="{x-67}" y="{y+height/2:.1f}" text-anchor="middle" transform="rotate(-90 {x-67} {y+height/2:.1f})" font-family="sans-serif" font-size="12">{y_label}</text>')
    return px, py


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
        width, height = 1300, 730
        left, panel_w = 125, 470
        right, panel_h, top = 750, 410, 180
        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
            '<rect width="100%" height="100%" fill="white"/>',
            f'<text x="{width/2}" y="42" text-anchor="middle" font-family="sans-serif" font-size="23">M2 {workload} - main: scaling time and operation counts (log-log)</text>',
            f'<text x="{left}" y="158" font-family="sans-serif" font-size="15">Median time per timed operation</text>',
            f'<text x="{right}" y="158" font-family="sans-serif" font-size="15">Built-in operations per timed event</text>',
        ]
        x_values = [int(row["subscriptions"]) for row in points]
        time_values = [float(row["ns_per_op"]) for row in points]
        x_time, y_time = draw_log_axes(
            parts, left, top, panel_w, panel_h, x_values, time_values, "ns/op"
        )
        time_coords = " ".join(
            f"{x_time(int(row['subscriptions'])):.1f},{y_time(float(row['ns_per_op'])):.1f}"
            for row in points
        )
        parts.append(f'<polyline points="{time_coords}" fill="none" stroke="{COLORS["main"]}" stroke-width="2.5"/>')
        for row in points:
            cx = x_time(int(row["subscriptions"]))
            cy = y_time(float(row["ns_per_op"]))
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{COLORS["main"]}"/>')

        # Plot the four built-in operation counters per timed event.
        counter_rows = []
        for row in points:
            copied = dict(row)
            n = max(1, int(row["n"]))
            copied["subscriptions"] = row["subscriptions"]
            for name in ("comparisons", "visits", "allocations", "moves"):
                copied[name] = str(float(row[name]) / n)
            counter_rows.append(copied)
        panel_x = right
        counter_values = [float(row[name]) for row in counter_rows
                          for name in ("comparisons", "visits", "allocations", "moves")
                          if float(row[name]) > 0]
        x_count, y_count = draw_log_axes(
            parts, panel_x, top, panel_w, panel_h, x_values, counter_values,
            "operations/event",
        )
        metrics = ("comparisons", "visits", "allocations", "moves")
        legend_y = 112
        for i, metric in enumerate(metrics):
            lx = panel_x + i * 116
            parts.append(f'<line x1="{lx}" y1="{legend_y}" x2="{lx+20}" y2="{legend_y}" stroke="{COLORS[metric]}" stroke-width="2.5"/>')
            parts.append(f'<circle cx="{lx+10}" cy="{legend_y}" r="3.5" fill="{COLORS[metric]}"/>')
            parts.append(f'<text x="{lx+25}" y="{legend_y+4}" font-family="sans-serif" font-size="11">{metric}</text>')

        for metric_index, metric in enumerate(metrics):
            for index in range(len(counter_rows) - 1):
                first, second = counter_rows[index:index + 2]
                first_value, second_value = float(first[metric]), float(second[metric])
                if first_value > 0 and second_value > 0:
                    parts.append(
                        f'<line x1="{x_count(int(first["subscriptions"])):.1f}" '
                        f'y1="{y_count(first_value):.1f}" '
                        f'x2="{x_count(int(second["subscriptions"])):.1f}" '
                        f'y2="{y_count(second_value):.1f}" '
                        f'stroke="{COLORS[metric]}" stroke-width="2"/>'
                    )
            for row in counter_rows:
                cx = x_count(int(row["subscriptions"]))
                value = float(row[metric])
                if value > 0:
                    parts.append(f'<circle cx="{cx:.1f}" cy="{y_count(value):.1f}" r="4" fill="{COLORS[metric]}"/>')
                else:
                    baseline = top + panel_h - 6 - metric_index * 10
                    parts.append(f'<circle cx="{cx:.1f}" cy="{baseline:.1f}" r="4" fill="white" stroke="{COLORS[metric]}" stroke-width="1.5"/>')
                    parts.append(f'<text x="{cx+5:.1f}" y="{baseline-3:.1f}" fill="{COLORS[metric]}" font-family="sans-serif" font-size="9">0</text>')
        parts.append(f'<text x="{panel_x}" y="{height-18}" font-family="sans-serif" font-size="11">Open markers in the baseline band indicate zero.</text>')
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
    expected = {"main", "trie_sorted", "trie_stl_price", "stl_topic_avl", "alt", "stl"}
    for workload in ("W1", "W2", "W3"):
        configs = {row["impl"] for row in selected if row["workload"] == workload}
        if configs != expected:
            raise ValueError(f"incomplete M3 configurations for {workload}: {configs}")

    configurations = (
        ("main", "Price-index decision"),
        ("trie_sorted", "Price-index decision"),
        ("trie_stl_price", "Price-index decision"),
        ("main", "Topic-store decision"),
        ("stl_topic_avl", "Topic-store decision"),
        ("alt", "Combined full-stack baselines"),
        ("stl", "Combined full-stack baselines"),
    )
    group_ranges = (
        (0, 3, "Price index (Trie held fixed)"),
        (3, 5, "Topic store (AVL held fixed)"),
        (5, 7, "Combined swaps"),
    )
    width, height = 1800, 900
    panel_xs = (55, 650, 1245)
    panel_width = 550
    plot_top, plot_height = 245, 410
    plot_width = 450
    bar_width = 34
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{width/2}" y="35" text-anchor="middle" font-family="sans-serif" font-size="23">M3 structure comparisons - median replay time per command</text>',
        f'<text x="{width/2}" y="63" text-anchor="middle" font-family="sans-serif" font-size="14">N = 100k subscriptions, 10k events; each workload panel uses its own linear Y-axis.</text>',
        f'<text x="{width/2}" y="91" text-anchor="middle" font-family="sans-serif" font-size="13">Price: main (Trie + AVL), trie_sorted (Trie + Sorted Array), trie_stl_price (Trie + std::map).</text>',
        f'<text x="{width/2}" y="113" text-anchor="middle" font-family="sans-serif" font-size="13">Topic: main (Trie + AVL), stl_topic_avl (STL Topic Store + AVL). Combined: alt (STL Topic + Sorted Array), stl (STL Topic + std::map).</text>',
    ]

    for panel_x, workload in zip(panel_xs, ("W1", "W2", "W3")):
        local = {row["impl"]: float(row["ns_per_op"])
                 for row in selected if row["workload"] == workload}
        maximum = max(local.values())
        raw_step = maximum / 5
        magnitude = 10 ** math.floor(math.log10(raw_step))
        normalized = raw_step / magnitude
        step_factor = min(
            (1, 2, 2.5, 5, 10),
            key=lambda factor: abs(math.log(factor / normalized)),
        )
        step = step_factor * magnitude
        top_tick = (math.ceil(maximum / step) + 1) * step
        tick_count = round(top_tick / step)

        plot_x = panel_x + 75
        slot_width = plot_width / len(configurations)
        plot_bottom = plot_top + plot_height

        def y_position(value):
            return plot_bottom - value / top_tick * plot_height

        parts.append(f'<text x="{panel_x+panel_width/2}" y="166" text-anchor="middle" font-family="sans-serif" font-size="19" font-weight="bold">{workload}</text>')
        for start, end, label in group_ranges:
            center = plot_x + (start + end) * slot_width / 2
            parts.append(f'<text x="{center:.1f}" y="211" text-anchor="middle" font-family="sans-serif" font-size="12">{label}</text>')

        parts.append(f'<rect x="{plot_x}" y="{plot_top}" width="{plot_width}" height="{plot_height}" fill="white"/>')
        for tick_index in range(tick_count + 1):
            tick = tick_index * step
            y = y_position(tick)
            parts.append(f'<line x1="{plot_x}" y1="{y:.1f}" x2="{plot_x+plot_width}" y2="{y:.1f}" stroke="#d9d9d9" stroke-width="1"/>')
            parts.append(f'<text x="{plot_x-10}" y="{y+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="11">{tick:,.0f}</text>')
        parts.append(f'<rect x="{plot_x}" y="{plot_top}" width="{plot_width}" height="{plot_height}" fill="none" stroke="#444"/>')
        parts.append(f'<text x="{panel_x+13}" y="{plot_top+plot_height/2}" text-anchor="middle" transform="rotate(-90 {panel_x+13} {plot_top+plot_height/2})" font-family="sans-serif" font-size="12">Median ns/command</text>')

        for boundary in (3, 5):
            x = plot_x + boundary * slot_width
            parts.append(f'<line x1="{x:.1f}" y1="222" x2="{x:.1f}" y2="{plot_bottom+8}" stroke="#999" stroke-dasharray="4,4"/>')

        for index, (impl, _) in enumerate(configurations):
            value = local[impl]
            center = plot_x + (index + 0.5) * slot_width
            y = y_position(value)
            bar_height = plot_bottom - y
            parts.append(f'<rect x="{center-bar_width/2:.1f}" y="{y:.1f}" width="{bar_width}" height="{bar_height:.1f}" fill="{COLORS[impl]}"/>')
            parts.append(f'<text x="{center:.1f}" y="{y-7:.1f}" text-anchor="middle" font-family="sans-serif" font-size="10">{value:,.0f}</text>')
            label_y = plot_bottom + 20
            parts.append(f'<text x="{center:.1f}" y="{label_y:.1f}" transform="rotate(45 {center:.1f} {label_y:.1f})" text-anchor="start" font-family="sans-serif" font-size="10">{impl}</text>')

        parts.append(f'<text x="{plot_x+plot_width/2:.1f}" y="790" text-anchor="middle" font-family="sans-serif" font-size="11">Configuration</text>')

    parts.append("</svg>")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "m3_single-swap-comparisons.svg").write_text("\n".join(parts), encoding="utf-8")


def write_m4(rows):
    workloads = ("M4_PRICE", "M4_TOPIC", "M4_INBOX", "M4_SCHEDULER")
    implementations = ("main", "trie_sorted", "trie_stl_price",
                       "stl_topic_avl", "alt", "stl")
    selected = {
        (row["workload"], row["impl"]): float(row["ns_per_op"])
        for row in rows
        if row["workload"] in workloads
        and row["operation"] == "events"
    }
    if not selected:
        return

    width, height = 1700, 920
    panel_width = 390
    panel_height = 620
    panel_top = 220
    panel_xs = (55, 470, 885, 1300)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{width/2}" y="38" text-anchor="middle" font-family="sans-serif" font-size="24">M4 split worst-case workloads - median ns per timed event</text>',
        f'<text x="{width/2}" y="68" text-anchor="middle" font-family="sans-serif" font-size="14">N = 100k where applicable; 10k timed events; Release -O2; median of 5 runs</text>',
    ]

    for panel_x, workload in zip(panel_xs, workloads):
        local = [(impl, selected[(workload, impl)])
                 for impl in implementations
                 if (workload, impl) in selected]
        if not local:
            continue
        maximum = max(value for _, value in local)
        plot_x = panel_x + 55
        plot_width = 300
        plot_bottom = panel_top + panel_height
        tick_count = 5
        step = (math.ceil(maximum / tick_count) // 10**(max(0, len(str(maximum // tick_count)) - 2))) * 10**(max(0, len(str(maximum // tick_count)) - 2))
        step = step if step > 0 else maximum / tick_count
        top = step * tick_count

        def py(value):
            return plot_bottom - value / top * panel_height

        parts.append(f'<text x="{panel_x+panel_width/2}" y="135" text-anchor="middle" font-family="sans-serif" font-size="18" font-weight="bold">{workload}</text>')
        parts.append(f'<rect x="{plot_x}" y="{panel_top}" width="{plot_width}" height="{panel_height}" fill="white" stroke="#444"/>')
        for i in range(tick_count + 1):
            tick = i * step
            y = py(tick)
            parts.append(f'<line x1="{plot_x}" y1="{y:.1f}" x2="{plot_x+plot_width}" y2="{y:.1f}" stroke="#d9d9d9"/>')
            parts.append(f'<text x="{plot_x-8}" y="{y+4:.1f}" text-anchor="end" font-family="sans-serif" font-size="10">{tick:,.0f}</text>')

        slot = plot_width / len(local)
        bar_width = min(38, slot * 0.58)
        for i, (impl, value) in enumerate(local):
            cx = plot_x + (i + 0.5) * slot
            y = py(value)
            bar_height = plot_bottom - y
            parts.append(f'<rect x="{cx-bar_width/2:.1f}" y="{y:.1f}" width="{bar_width}" height="{bar_height:.1f}" fill="{COLORS[impl]}"/>')
            parts.append(f'<text x="{cx:.1f}" y="{y-7:.1f}" text-anchor="middle" font-family="sans-serif" font-size="9">{value:,.0f}</text>')
            label_y = plot_bottom + 18
            parts.append(f'<text x="{cx:.1f}" y="{label_y:.1f}" transform="rotate(45 {cx:.1f} {label_y:.1f})" text-anchor="start" font-family="sans-serif" font-size="9">{impl}</text>')
        parts.append(f'<text x="{panel_x+panel_width/2:.1f}" y="875" text-anchor="middle" font-family="sans-serif" font-size="11">Configuration</text>')

    parts.append("</svg>")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "m4_worst-case-comparisons.svg").write_text("\n".join(parts), encoding="utf-8")


def main():
    rows = read_rows()
    write_m2(rows)
    write_m3(rows)
    write_m4(rows)
    print(f"read {len(rows)} benchmark rows")
    print(f"plots written to {OUT}")


if __name__ == "__main__":
    main()
