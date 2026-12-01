# Contributions

## Madhav Korimerla (`@Krishy2007`) — App Lead & Core Structure 2
Designed and implemented the Alert Service application layer, including the strict command parser (`include/team/commands.h`, parsing prices in exact integer cents without `double`), the templated `AlertService` engine (`include/team/alert_service.h`) enforcing hierarchical topic deduplication, scheduled deliveries, price crossings, bounded inbox/history tracking, and `--quiet`/`STATS` handling, and the CLI entry point (`src/main.cpp`) supporting `--impl=main|alt|stl` and `--inbox K`. Authored Design Decision Record 2 (`docs/ddr_structure_2.md`) and implemented Core Structure 2 from scratch: the hand-built `PriceThresholdAVL` tree (`include/team/price_threshold_avl.h`), its `SortedThresholdArray` alternative (`include/team/sorted_threshold_array.h`), and the instrumented `StlPriceThresholdMap` baseline (`include/team/stl_price_threshold.h`), along with the `TrieTopicStore` integration adapter (`include/team/trie_topic_store.h`) and comprehensive `doctest` unit, invariant, and multi-implementation parity suites (`tests/test_structure_2.cpp`, `tests/test_app.cpp`).

## Yuanxi "Erich" Li (`@XXDNYUDWUW`) — Structures Lead & Core Structure 1
Designed and implemented the hand-built segment trie (`include/team/trie.h` and `trie.cpp`) for hierarchical topics, including topic creation, subscription insertion, prefix matching, and removal. Built its supporting custom vector, linked list, and separate-chaining hash table (`include/team/vector.*`, `list.*`, and `hashtable.*`), and documented their interfaces in `include/team/STRUCTURES_GUIDE.md`. Optimized subscription insertion and implemented position-based swap-and-pop removal so unsubscribing does not scan all subscribers at a topic; updated the custom and STL topic stores consistently and added tests for removal and resubscription. Developed the STL-backed segment-trie comparison (`include/team/stl_topic_store.h`) to compare equivalent topic-store designs, and contributed to matching the alert delivery rules, demo output, and application tests to the project specification. Drafted the trie and child-hash-table design decision records and helped develop the whole-service benchmark comparisons, interpret the results and measurement limitations, add hash-table edge-case tests, and prepare the submission package.

## Diego Munoz Arroyo (`@DiegoMunoz3060`) — Benchmark Lead & Core Structure 3
TODO: Add one paragraph describing contributions.

## Quality Lead
TODO: Add one paragraph describing contributions.
