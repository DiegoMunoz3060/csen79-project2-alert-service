# Sanitizer and leak-check output

`asan_tests.txt` reports 32 tests and 7,996 assertions passed; `asan_app.txt` contains app output for main, alt, and stl. These files do not identify the compiler, exact command, source revision, or exit statuses, so they cannot by themselves establish a clean run for the final submission.

`leaks_macos_tests.txt` and `leaks_macos_app.txt` record macOS `/usr/bin/leaks --atExit` on the Release build at base commit `6c6d6bc`. The test log reports 32 tests and 8,097 assertions passed; the tests and all three app implementations exited with status 0 and reported `0 leaks for 0 total leaked bytes`.

The final snapshot should also be built and tested on SCU ECC Linux under AddressSanitizer/LeakSanitizer or Valgrind, with commands and exit statuses saved. Prior logs do not establish behavior on that machine or on a later source revision.
