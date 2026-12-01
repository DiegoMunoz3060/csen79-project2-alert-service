# Unified-counter benchmark results

Read [analysis.md](analysis.md) for the data, interpretation and limitations. `results.csv` records timing and comparable topic-scope counters; `m1_operations.csv` contains command means and maxima; `m5_memory.csv` and `m5_child_index.csv` are structural estimates. `plots/` contains the standalone SVG charts. `manifest.json`, `input-sha256.json`, `predictions.md`, `measured-source.patch` and `scripts/` preserve the measurement inputs and source context. The measurements are a single sequential set, each timing the median of five runs after warm-up, not a multi-round paired comparison.

Fair mode deliberately omits any hash-bucket internals and price-index internals that cannot be measured equivalently across implementations; absence is not a measurement of zero. The separately recorded `price_returned` is a comparable output count. For detailed build and reproduction instructions see [benchmark README](../../README_DDR.md).
