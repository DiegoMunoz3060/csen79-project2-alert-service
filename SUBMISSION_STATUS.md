# Submission preparation status

This snapshot includes the quiet-INBOX fix and benchmark rerun. It is not a tagged release.

## Present

- Application source, CMake build, unit and application tests, and delivery-rule fixtures.
- Demo input with expected output, including price-drop and scheduled-delivery examples.
- Three short DDRs in PDF and TeX, current benchmark CSV and M2/M3 plots, workload generators, exact M2/M3 inputs, seeds, and result provenance.
- A current Windows AddressSanitizer/UBSan test and demo run, and historical sanitizer output from GitHub, with provenance in `logs/README.md`.
- Quiet-INBOX regression test and the new `2026-11-30_quiet-inbox` benchmark matrix, validated and reflected in the DDRs.

## Still to finish or confirm

- Run leak detection on the final source with Linux AddressSanitizer/LeakSanitizer or Valgrind: Windows ASan here cannot detect leaks. Rerun sanitizers after final source changes.
- Each team member must write their own contribution paragraph in `docs/contributions.md`; assign roles for the presentation.
- Verify each required delivery rule has an input/expected-output diff test; the existing fixtures and tests have not been audited for complete rule coverage here.
- Review the three DDRs for required pre-measurement predictions, M1-M5 coverage and honest limitations. In the fair suite, price/hash internal counters are unavailable, M2 alternative scaling is absent, and no verified hash-collision worst case was measured.
- Rehearse the demo, including a live implementation swap and STATS. Verify the final build is warning-free on the intended compiler.
- Review the final repository and create a tagged release when the outstanding requirements are complete.
