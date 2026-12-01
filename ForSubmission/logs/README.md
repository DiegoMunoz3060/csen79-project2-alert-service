# Sanitizer output

`asan_tests_current.txt` and `asan_app_current.txt` record a run against the `ForSubmission` source after the quiet-INBOX fix on 2026-11-30 using LLVM-MinGW Clang 23.1.6 with AddressSanitizer and UndefinedBehaviorSanitizer. The tests passed (32 cases, 8,097 assertions) and the demo ran for main, alt and stl, all with exit status 0 and no reported sanitizer errors. The logs record the source fingerprint, commands and settings. A separate deliberately out-of-bounds positive-control program produced an AddressSanitizer heap-buffer-overflow error and exit status 1, confirming the runtime was active.

Windows AddressSanitizer does not support leak detection: `ASAN_OPTIONS=detect_leaks=1` exits with an unsupported-platform error. This run used `detect_leaks=0` and does **not** establish absence of leaks.

## macOS leak check (`leaks --atExit`)

`leaks_macos_tests.txt` and `leaks_macos_app.txt` record a macOS `/usr/bin/leaks --atExit` run against the `ForSubmission` Release build (`-O2 -Wall -Wextra`, AppleClang 21.0.0) at commit `6c6d6bc`. All 32 unit tests (8,097 assertions) and `demo/demo_script.in` across `--impl=main`, `--impl=alt`, and `--impl=stl` exited with status `0` and reported **`0 leaks for 0 total leaked bytes`**. For Linux parity on SCU ECC, also run `valgrind --leak-check=full` or `CXX=clang++ ... -DSANITIZE=ON` before final submission.

## Historical output from GitHub

`asan_tests.txt` and `asan_app.txt` were retrieved from GitHub commit `d1bbec36d5c2be2e22de278571377f657d35ce63` ("Sanitizer logs"); the same files are present at `412285bd7b88702f8051d90f9ea48c57f43fb690`. The test output says 30 tests and 5,060 assertions passed; the app output shows STATS for main, alt, and stl with no sanitizer diagnostics in the captured text.

The files do not record the exact build command, compiler, source revision tested, sanitizer settings, process exit statuses, or explicit leak-detection result. They predate subsequent Trie changes and this snapshot's local changes. They therefore do not establish a clean sanitizer run for the submitted source. Run AddressSanitizer/UBSan or Valgrind on the final source and replace or supplement these files with the complete command, revision, output, and exit status before release.
