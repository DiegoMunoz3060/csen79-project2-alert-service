# CSEN 79 Project 2: Subscription Alert Service

This directory contains the submission snapshot with the quiet-INBOX fix and the benchmark rerun. See [submission status](SUBMISSION_STATUS.md) for the remaining leak-check and team-material requirements.

## Build and test

Requires CMake 3.16 or later and a C++17 compiler. The default Release configuration uses `-O2 -Wall -Wextra`.

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
ctest --test-dir build --output-on-failure
```

## Run and swap implementations

```sh
./build/app --impl=main demo/demo_script.in
./build/app --impl=alt demo/demo_script.in
./build/app --impl=stl demo/demo_script.in
```

The input can instead be supplied on standard input. `--quiet` suppresses normal output while retaining STATS; `--inbox K` sets inbox capacity. `main` uses the custom topic and price structures, `alt` selects the alternative implementation, and `stl` uses the STL baseline. The example script contains price drops, scheduled deliveries, and STATS. See `demo/demo_expected.txt` for the expected non-STATS output.

## Measurements and records

- `ForSubmission/results/`: consolidated M1–M5 CSV and one six-page M2/M3 chart PDF. The corresponding benchmark workload files are in `ForSubmission/workloads/`.
- `docs/ddr_structure_{1,2,3}_short.pdf`: three design decision records; matching TeX files are included.
- `benchmarks/results/2026-11-30_quiet-inbox/`: current CSV data, plots, analysis, input fingerprints, run manifest, and prediction record. The earlier `2026-11-30_unified-fair/` run predates the quiet-INBOX fix and is retained for history.
- `benchmarks/README_DDR.md`: fair counter scope, build commands, and reproduction instructions. `benchmarks/seeds.txt` records workload seeds. The exact generated M2/M3 input files are in `workloads/`.
- `tests/`: unit and application tests, with input/expected-output fixtures in `tests/scripts/`.
- `logs/`: current Windows sanitizer output and historical GitHub logs; Windows leak-detection limitations are explained in `logs/README.md`.
- `docs/contributions.md`: contribution statement template; team members still need to fill it in.

The fair benchmark excludes price-index and hash-table internals that cannot be counted comparably on the STL side. Missing counts do not mean zero. Independently verified collision behavior and full allocator memory have not been measured. Estimates added before this run after earlier measurements are labeled post-informed.
