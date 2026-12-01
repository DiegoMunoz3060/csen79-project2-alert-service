# Submission preparation status

This snapshot includes the quiet-INBOX fix and benchmark rerun. It is not a tagged release.

## Present

- Application source, CMake build, unit and application tests (36 cases, 13,256 assertions passed in the local Windows build), and verified delivery-rule diff fixtures (`tests/scripts/rule_dedup`, `rule_price_drop`, `rule_tick_ties` matching across `main`, `alt`, and `stl`).
- Standalone hash-table tests cover empty and length-delimited keys, updates, collisions, growth, key ownership, and randomized comparison with `std::unordered_map`.
- Demo input with expected output, including price-drop and scheduled-delivery examples.
- Three short DDRs in PDF and TeX, current benchmark CSV and M2/M3 plots, workload generators, seeds, canonical M2 input fingerprints, and result provenance.
- Sanitizer logs and macOS `/usr/bin/leaks --atExit` zero-leak logs (`leaks_macos_tests.txt`, `leaks_macos_app.txt`), with provenance in `logs/README.md`.
- Quiet-INBOX regression test and the new `2026-11-30_quiet-inbox` benchmark matrix, validated and reflected in the DDRs.
- Four-scale M2 timings for all five configurations, a combined M1–M5 CSV, and a six-page M2/M3 chart PDF in `results/`. M4 workloads are retained; M2/M3 workloads are generated when needed.
