# Results after the quiet-INBOX fix

Release, C++17, GCC 15.2.0, Windows x86-64, Intel Core Ultra 9 185H; seed 42; fair-price counters on. Input parsing excluded; one warmup then median of five; one sequential set. See machine.csv and manifest.json.

## M3 whole-service replay (ms)

| Workload | Custom trie + AVL | STL trie + AVL | STL child + AVL | Sorted array | STL price map |
|---|---:|---:|---:|---:|---:|
| W1 | 2374.690 | 2723.180 | 2489.240 | 2152.680 | 1957.820 |
| W2 | 9959.140 | 10010.500 | 10413.400 | 10266.500 | 10109.000 |
| W3 | 348.919 | 354.982 | 387.349 | 1046.440 | 343.279 |

## Targeted whole-service work

| Workload | Comparison | Times (ms) | Ratio |
|---|---|---:|---:|
| M4_TOPIC | main / stl_topic_avl | 5.221 / 5.426 | 0.962 |
| M4_HASH | main / trie_unordered_child | 17.071 / 18.405 | 0.928 |
| M4_PRICE | trie_sorted / main | 1353.640 / 4.927 | 274.745 |
| M4_PRICE_BUILD | trie_sorted / main | 7194.500 / 224.570 | 32.037 |
| W3_EVENTS | trie_sorted / main | 98.022 / 125.275 | 0.782 |

Quiet INBOX now executes reads without printing. Comparable semantic outputs and M4 deletion counts were validated. Price-index internals and hash probes are not comparable and are omitted for both sides; missing counts are not zero. M2 scaling covers main only. M4_HASH is wide fanout, not a verified collision case. Structural bytes are estimates, not RSS or complete allocator memory. Small timing differences from a single sequential set may be noise. Predictions were recorded after earlier measurements and are post-informed.

See results.csv, m1_operations.csv, m5_memory.csv, m5_child_index.csv, plots/, manifest.json and input-sha256.json.
