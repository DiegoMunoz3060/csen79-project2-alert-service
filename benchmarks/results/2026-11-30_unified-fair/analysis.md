# Unified three-DDR benchmark analysis

Platform: Windows x86-64, Intel Core Ultra 9 185H, GCC 15.2.0, C++17 Release -O2; counters enabled with FAIR_PRICE_COUNTERS=ON. Input parsed before timing; quiet mode; median of five runs after warm-up. Results are whole-service timing and one sequential set; small differences may be noise.

## M3 replay: 100k subscriptions + 10k events

| Workload | Custom trie + AVL | STL trie + AVL | STL child hash + AVL | Custom trie + sorted array | Custom trie + STL map |
|---|---:|---:|---:|---:|---:|
| W1 | 2438.350 ms | 2579.350 ms | 2572.830 ms | 2565.360 ms | 2700.060 ms |
| W2 | 13407.900 ms | 13417.600 ms | 13103.500 ms | 12559.000 ms | 12752.500 ms |
| W3 | 353.864 ms | 328.258 ms | 334.645 ms | 1259.860 ms | 343.621 ms |

All five configurations produced identical topic-candidate and price-return counts for each input. The counters measure topic-store operations and matched price subscriptions; hash-table internal probes and price-index internal operations are unavailable under the fair scope. Do not interpret absent internal counts as zero.

## Targeted workloads

| Workload | Custom / reference | Time ratio |
|---|---|---:|
| M4_TOPIC | main: 5.363 ms / stl_topic_avl: 4.656 ms | 1.152 |
| M4_HASH | main: 17.153 ms / trie_unordered_child: 18.581 ms | 0.923 |
| M4_PRICE | trie_sorted: 1566.340 ms / main: 4.932 ms | 317.574 |
| M4_PRICE_BUILD | trie_sorted: 7482.610 ms / main: 199.313 ms | 37.542 |
| W3_EVENTS | trie_sorted: 101.046 ms / main: 114.061 ms | 0.886 |

M4_TOPIC checks one subscriber slot per removal. M4_HASH stresses many sibling topic segments; it does not establish adversarial collisions. M4_PRICE_BUILD replays setup commands through the service rather than timing the price component in isolation. W3 event-only uses the same 100k subscription/10k event input as W3 replay, with setup outside timing.

## Estimates and interpretation

Child-index M5 is a structural estimate per stored edge, not process RSS: both sides exclude separately allocated key bytes and allocator metadata; the STL string object includes any inline characters, and STL node/bucket overhead is modeled. Full topic and price M5 are estimated bytes per reported subscription, not distinct key counts.

The prediction record was created after prior measurements and is therefore post-informed. The original DDR 2 predictions are retained in the DDR. M2 plots use only the main configuration, with 1k/10k/100k/1m initial subscriptions and 1000 timed events. M2 event inputs are fingerprinted; variations in their exact generated commands can affect the scaling.

The harness source used for measurement is captured in measured-source.patch against commit 412285b and fingerprints in manifest.json. The current working-tree harness was subsequently changed only to quote Windows CPU text in machine.csv; that fix is outside the timed path. machine.csv was corrected correspondingly.

Run validation: python benchmarks/validate_ddr_suite.py benchmarks/results/2026-11-30_unified-fair. For plot and DDR generation, see scripts/ and benchmarks/README_DDR.md.
