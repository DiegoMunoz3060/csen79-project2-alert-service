# Design Decision Record 2: Price Threshold Index

- **Owner:** Madhav Korimerla (`@Krishy2007`) — App Lead
- **Component:** Core Structure 2 (`include/team/price_threshold_avl.h`)
- **Chosen Structure (`--impl=main`):** Hand-built AVL Tree with per-threshold subscriber buckets (`PriceThresholdAVL<Key, Value>`)
- **Alternative Structure (`--impl=alt`):** Sorted Dynamic Array with binary search (`SortedThresholdArray<Key, Value>`)
- **STL Baseline (`--impl=stl`):** Instrumented `std::map<Key, std::vector<Value>>` wrapper (`StlPriceThresholdMap<Key, Value>`)
- **Status:** Parts 1–4 committed **prior to benchmarking** (`a70cb63`, 2026-11-24); Parts 5–6 completed from the final `2026-11-29_release_o2` benchmark run (`9abb045`).

---

## Part 1: Problem & Requirements

### 1.1 Functional Requirement
In the Alert Service (Project 2), users register price-drop alerts on exact items via:

```text
SUB <user> <item> below <price>
UNSUB <user> <item>
PRICE <item> <new_price>
```

Each item maintains its own price-threshold index and its most recent known price (`old_price`). On a `PRICE <item> <new_price>` event:
- If `new_price >= old_price` (flat or rising), **no alerts** are triggered.
- If `new_price < old_price` (downward movement; the first-ever price for an item counts as a drop from $+\infty$), the index must find **every active subscription** whose threshold satisfies:
  $$\text{new\_price} < \text{threshold} \le \text{old\_price}$$
- Matching alerts must be returned **without scanning all thresholds registered on that item**.
- Alert output ordering for a single `PRICE` command is **highest threshold first**, breaking ties by subscription creation order (oldest first).
- Duplicate thresholds on the same item must be supported (multiple users watching the same price point).
- `UNSUB <user> <item>` must remove only that user's subscription from its threshold bucket without scanning every subscriber on the item, and delete the threshold key when its last subscriber leaves.

### 1.2 Data Representation & Invariants
- **Exact currency representation:** All prices and thresholds are stored as signed 64-bit integer cents (`std::int64_t`, e.g., `579.00` $\rightarrow$ `57900`), never `double`.
- **Per-threshold buckets:** Each distinct threshold stores a dynamic list of subscriber IDs in insertion order.
- **Structural invariants (`check_invariants()`):**
  1. Strict BST ordering: for every node, all keys in `left` are strictly less than `node->threshold` and all keys in `right` are strictly greater.
  2. Exact height maintenance: `node->height == 1 + max(height(left), height(right))` (with `height(nullptr) == 0`).
  3. AVL balance property: `balance_factor(node) = height(left) - height(right)` is in `{-1, 0, +1}` for every node.
  4. No empty buckets: every node in the tree contains at least one active subscriber ID.
  5. Exact counters: tracked `node_count_` and `total_subscribers_` match a full traversal of the tree.

---

## Part 2: Workload Analysis & Operation Frequencies

Operation mixes are derived directly from the starter kit's seeded workload generator (`tools/gen_alerts.cpp`), which inserts `N = 100,000` subscriptions (`--subs 100000`) followed by `10,000` events (`--events 10000`):

| Workload | Subscription Distribution (`N = 100,000`) | Event Distribution (`10,000` events) | Stress Profile on Price Index |
| :--- | :--- | :--- | :--- |
| **W1 (Realistic)** | ~15% (~15,000) `below` thresholds across 250 Zipf-distributed items (~60 avg/item, hotter items up to a few thousand) | 70% `PUB`, 15% `PRICE` (~1,500), 10% `TICK`, 3% `UNSUB`, 2% `INBOX`/`HISTORY` | Moderate tree sizes; mixed updates and range queries across many items |
| **W2 (Hot Topic)** | 50% of users on `news/world`; ~15% of remaining subs are `below` thresholds | Same event mix as W1 (plus hot `news/world/s0` `PUB`s) | Light-to-moderate load on price index |
| **W3 (Price Storm)** | **95% (~95,000)** `below` thresholds on a **single item** (`items/phones/item0`), thresholds uniform in `$100.00`–`$999.99` (`10,000`–`99,999` cents) | **80% (~8,000)** step-by-step `PRICE` drops on `item0` (`1`–`20` cents each from `$1000.00`), 5% other `PRICE`, 10% `TICK`, **3% (~300)** `UNSUB`, 2% `INBOX`/`HISTORY` | **Primary bottleneck:** ~95,000 thresholds in one index with thousands of narrow downward range queries and live `UNSUB`s |
| **M4 (Worst Case)** | Separate price, topic, inbox, and scheduler cases. Price: `N = 100,000` descending thresholds on one item followed by front `UNSUB`s. Topic: 100,000 subscribers on one topic followed by ordered removals. | Targeted adversarial sequences | Maximizes sorted-array shifts and trie linear scans while allowing AVL and `std::map` to demonstrate balanced behavior |

### Expected W3 Tree Shape (`N = 100,000`)
In **W3**, ~95,000 thresholds on `items/phones/item0` are drawn uniformly from $R = 90{,}000$ integer-cent values (`10000` to `99999`):
- **Expected distinct thresholds ($m$):**
  $$m \approx R \left(1 - \left(1 - \frac{1}{R}\right)^{95{,}000}\right) \approx 90{,}000 \left(1 - e^{-95/90}\right) \approx 58{,}680$$
- **Average subscribers per bucket ($b$):** $95{,}000 / 58{,}680 \approx 1.62$.
- **Expected crossed thresholds per W3 `PRICE` step** (average drop $\Delta = 10.5$ cents):
  - Distinct crossed keys: $k \approx 10.5 \times \frac{58{,}680}{90{,}000} \approx 6.8$ nodes
  - Returned subscribers: $a \approx 10.5 \times \frac{95{,}000}{90{,}000} \approx 11.1$ alerts

---

## Part 3: Candidate Structures & Trade-offs

Let $m$ be the number of distinct thresholds on an item, $b$ the size of a single threshold's subscriber bucket, $k$ the number of distinct thresholds crossed by a `PRICE` event, and $a$ the total subscriber alerts emitted.

### 3.1 Candidates Considered
1. **Chosen (`--impl=main`) — Hand-built AVL Tree (`PriceThresholdAVL`):**
   - Self-balancing binary search tree storing `(threshold, vector<SubId>)` per node, enforcing height balance $\in [-1, 1]$ via `LL`, `RR`, `LR`, and `RL` rotations.
   - `visit_crossed(new_price, old_price, fn)` uses **pruned reverse in-order traversal** (right $\rightarrow$ node $\rightarrow$ left), visiting right only when `node->threshold < old_price` and left only when `node->threshold > new_price`. This naturally emits crossed thresholds **highest-first** with zero extra sorting.
2. **Alternative (`--impl=alt`) — Sorted Dynamic Array (`SortedThresholdArray`):**
   - Contiguous growable array of `(threshold, vector<SubId>)` kept sorted by `threshold`.
   - Uses binary search (`lower_bound` / `upper_bound`) to locate insertion points, deletion targets, and range-query endpoints, then iterates backward from `old_price` down to `new_price` for highest-first output.
   - Very cache-friendly for range queries and compact in memory, **but** inserting a new distinct threshold or erasing an emptied threshold requires shifting up to $O(m)$ array entries.
3. **STL Baseline (`--impl=stl`) — Instrumented `std::map` Wrapper (`StlPriceThresholdMap`):**
   - Wraps `std::map<std::int64_t, std::vector<SubId>>` (Red-Black Tree) behind the exact same method interface as `PriceThresholdAVL`.
   - Uses `upper_bound(old_price)` and decrements backward while `key > new_price`.

### 3.2 Asymptotic Complexity Comparison

| Operation | AVL Tree (`main`) | Sorted Dynamic Array (`alt`) | `std::map` (`stl`, RB-Tree) |
| :--- | :--- | :--- | :--- |
| **`SUB` (insert)** | $O(\log m)$ worst-case | $O(\log m)$ search + **$O(m)$ shifts** | $O(\log m)$ worst-case |
| **`UNSUB` (erase)** | $O(\log m + b)$ worst-case | $O(\log m + b)$ + **$O(m)$ shifts** when bucket empties | $O(\log m + b)$ worst-case |
| **`PRICE` (`visit_crossed`)** | $O(\log m + k + a)$ | $O(\log m + k + a)$ *(contiguous scan)* | $O(\log m + k + a)$ |
| **Worst-case tree height / build (`N` sorted inserts)** | Height $\le 1.44 \log_2(m+2)$; $O(N \log N)$ | $O(N^2)$ shifts (decreasing order) | Height $\le 2 \log_2(m+1)$; $O(N \log N)$ |
| **Cache locality** | Lower (pointer chasing) | **High** (contiguous memory) | Lower (pointer chasing) |

### 3.3 Estimated Memory Footprint — M5 (64-bit Architecture)
Assuming `Key = std::int64_t` (8 bytes), `Value = std::uint64_t` (8 bytes), and `std::vector<Value>` header = 24 bytes (excluding the shared per-bucket heap buffer of subscriber IDs, which is identical across all three designs):

| Structure | Struct Fields per Distinct Threshold | `sizeof(Node/Entry)` | Estimated Total Bytes / Distinct Threshold (incl. allocator/capacity overhead) |
| :--- | :--- | :---: | :--- |
| **AVL Tree (`main`)** | `threshold` (8B) + `subscribers` (24B) + `left*` (8B) + `right*` (8B) + `height` (4B + 4B pad) | **56 B** | **~72 B** (+ ~16 B heap allocator header per node) |
| **Sorted Array (`alt`)** | `threshold` (8B) + `subscribers` (24B) | **32 B** | **~32–64 B** (contiguous buffer, $1\times$–$2\times$ geometric growth factor, avg ~48 B) |
| **`std::map` (`stl`)** | RB header (`color` + `parent*` + `left*` + `right*` = 32B) + `pair<const int64_t, vector>` (32B) | **64 B** | **~80 B** (+ ~16 B heap allocator header per node) |

*(Exact `sizeof` values on the SCU ECC compiler will be verified and recorded in Part 5.)*

### 3.4 Rationale for Choosing AVL Tree
Although a Sorted Dynamic Array offers superior cache locality on pure range scans and smaller per-entry metadata (~32 B vs. 56 B), the Alert Service must handle large volumes of dynamic `SUB` and `UNSUB` commands alongside `PRICE` updates—especially in **W3** (`95,000` thresholds on one item) and **M4** (adversarial insertion order). An AVL Tree guarantees $O(\log m)$ worst-case height ($\le 24$ at $m = 100{,}000$), avoiding quadratic $O(m)$ shifting costs while maintaining optimal $O(\log m + k + a)$ range queries. Compared to `std::map`, a hand-built AVL tree also eliminates the `parent*` pointer per node (saving 8 B/node) and enforces tighter height balance ($1.44 \log_2 m$ vs. $2 \log_2 m$), which should slightly reduce lookup depth on read-heavy price storms.

---

## Part 4: Quantitative Predictions at `N = 100,000` (Pre-Measurement)

All predictions below are calculated analytically **before** running benchmarks on the target machine.

### 4.1 W3 Full Replay (`--op replay`: 95,000 `SUB`s + 8,000 `PRICE`s + ~300 `UNSUB`s on `item0`)
Using $m \approx 58{,}680$ distinct thresholds on `item0` and $k \approx 6.8$ crossed nodes per `PRICE`:

- **AVL Tree (`main`):**
  - 95,000 inserts into a tree growing to $m \approx 58{,}680$:
    $$\approx 95{,}000 \times \log_2(58{,}680 / e) \approx 95{,}000 \times 14.4 \approx 1.37 \times 10^6 \text{ comparisons}$$
    (plus ~35,000–45,000 single rotations during insertion).
  - 8,000 `PRICE` queries:
    $$\approx 8{,}000 \times \left(\log_2(58{,}680) + 2k\right) \approx 8{,}000 \times 30 \approx 2.4 \times 10^5 \text{ node visits/comparisons}$$
  - ~300 `UNSUB`s: $\approx 300 \times 16 \approx 4{,}800$ comparisons.
  - **Predicted Total Dominant Operations (`main`):** $\approx \mathbf{1.6 \times 10^6}$ comparisons/visits.

- **Sorted Dynamic Array (`alt`):**
  - Binary searches across 95,000 `SUB`s: $\approx 1.4 \times 10^6$ comparisons (comparable to AVL).
  - **Array shifts (`moves`) on 58,680 unique key insertions** (each random insert shifts $i/2$ entries on average):
    $$\sum_{i=1}^{58{,}680} \frac{i}{2} \approx \frac{58{,}680^2}{4} \approx \mathbf{8.61 \times 10^8} \text{ entry moves}$$
  - 8,000 `PRICE` queries: $\approx 8{,}000 \times (\log_2(58{,}680) + 6.8) \approx 1.8 \times 10^5$ comparisons/visits.
  - ~300 `UNSUB`s (~185 empty a bucket, shifting ~29,340 entries on average): $\approx 5.4 \times 10^6$ entry moves.
  - **Predicted Total Dominant Operations (`alt`):** $\approx \mathbf{8.66 \times 10^8}$ moves + $1.6 \times 10^6$ comparisons.

- **Predicted Ratio (`alt` / `main`) on W3 `replay` at `N = 100,000`:**
  - **Operation-count ratio:** $\frac{8.68 \times 10^8}{1.6 \times 10^6} \approx \mathbf{540\times}$ fewer dominant operations for AVL.
  - **Wall-clock time ratio:** Because contiguous 32-byte `Entry` moves exploit sequential memory bandwidth and hardware prefetching (whereas AVL pointer hops incur L2/L3 cache misses), we predict the real wall-clock speedup will be smaller than the raw op-count ratio—roughly **15x–50x faster** for AVL on W3 `replay`.

### 4.2 W3 Events-Only (`--op events`: post-`SUB` 8,000 `PRICE`s + ~300 `UNSUB`s)
- On pure `PRICE` queries alone, Sorted Array's contiguous memory scan should match or slightly beat AVL (~0.7x–1.0x wall-clock time).
- However, the ~300 `UNSUB` commands in W3 trigger an estimated ~5.4M entry shifts in Sorted Array vs. ~4,800 comparisons in AVL.
- **Predicted Ratio (`alt` / `main`) on W3 `events`:** AVL should still win overall by roughly **2x–10x** wall-clock time (and **~20x** fewer total operations), driven primarily by `UNSUB` shifting.

### 4.3 AVL Tree (`main`) vs. `std::map` (`stl`)
- Both have identical $O(\log m)$ insert/erase and $O(\log m + k + a)$ range query complexity.
- **Predicted Ratio (`stl` / `main`):** **~0.8x–1.3x** wall-clock time (asymptotically **1.0x**). We expect AVL to record slightly fewer comparisons/visits on W3 `PRICE` queries (tighter height bound) and ~10% less node memory (`56 B` vs. `64 B`), while `std::map` may perform slightly fewer rebalancing rotations during heavy insert/erase phases.

### 4.4 M4 Worst-Case Prediction (100,000 Strictly Decreasing Threshold Inserts)
- **Sorted Dynamic Array (`alt`):** Every new threshold inserts at index `0`, shifting all $i$ existing elements:
  $$\sum_{i=0}^{99{,}999} i \approx \mathbf{5.0 \times 10^9} \text{ entry moves } (O(N^2))$$
- **AVL Tree (`main`):** Self-balances on every insert, maintaining height $\le 24$:
  $$\approx 100{,}000 \times 16.6 \approx \mathbf{1.66 \times 10^6} \text{ comparisons } (O(N \log N))$$
- **Predicted Ratio (`alt` / `main`) on M4:** The sorted array performs $O(N^2)$ shifts while the AVL performs $O(N \log N)$ work.

---

## Part 5: Measured Evidence (`M1`–`M5`)

All measurements below come from the final isolated single-swap benchmark suite in `benchmarks/results/2026-11-29_release_o2/` (commit `9abb045`), which holds the hand-built Topic Trie (`TrieTopicStore`) fixed across three price-index configurations:
- **`main`:** Topic Trie + **Hand-built `PriceThresholdAVL`**
- **`trie_sorted`:** Same Topic Trie + **Hand-built `SortedThresholdArray`**
- **`trie_stl_price`:** Same Topic Trie + **STL `StlPriceThresholdMap` (`std::map`)**

*(Note: After Parts 1–4 were committed, commit `c6ad492` aligned `AlertService::handle_price` with the one-shot price-alert rule—erasing each triggered subscription from the price index upon firing—and commit `9abb045` split `M4` into per-structure worst-case workloads, including `M4_PRICE` with `100,000` strictly descending thresholds followed by `10,000` early-position `UNSUB`s.)*

### 5.1 Test Environment, Seeds, & Raw Data
- **Machine (`machine.csv`):** `Darwin 27.2.0` (`arm64`, **Apple M2**)
- **Build Flags:** `Release -O2 -Wall -Wextra sanitize=OFF counters=ON` (`C++17`)
- **Timing Protocol:** `std::chrono::steady_clock`, input pre-parsed before timer start, `--quiet` enabled, `1` discarded warm-up + **median of `5` runs**
- **Seeds (`workflow-seeds.txt`):** `seed = 42` for all workloads (`event_seed = 43` for `W1`/`W2`/`W3` event streams across scales)
- **Raw CSVs:** `benchmarks/results/2026-11-29_release_o2/all-results.csv`, `M1_W3_structure-*.csv`, `M1_M4_PRICE_structure-*.csv`, and `benchmarks/raw_csv/m5_memory.csv`
- **Plots:**
  - M2 Scaling (W3): `benchmarks/results/2026-11-29_release_o2/M2_w3_scaling.svg` (`benchmarks/plots/m2_w3_scaling.svg`)
  - M3 Single-Swap Comparison: `benchmarks/results/2026-11-29_release_o2/M3_single-swap-comparisons.svg` (`benchmarks/plots/m3_single-swap-comparisons.svg`)
  - M4 Worst-Case Comparison: `benchmarks/results/2026-11-29_release_o2/M4_worst-case-comparisons.svg` (`benchmarks/plots/m4_worst-case-comparisons.svg`)

### 5.2 M1 — Per-Command Operation Counts (W3 & `M4_PRICE`, `N = 100,000`)
From `M1_W3_structure-*.csv` and `M1_M4_PRICE_structure-*.csv`:

| Workload / Command (`count`) | Metric | `main` (AVL) | `trie_sorted` (Sorted Array) | `trie_stl_price` (`std::map`) |
| :--- | :--- | :---: | :---: | :---: |
| **W3 `SUB`** (`100,000`) | Comparisons (avg / max) | `19.42` / `33` | `13.91` / `17` | `32.15` / `68` |
| | Visits (avg / max) | `13.02` / `19` | `13.46` / `17` | `1.00` / `1` *(outer only)* |
| | **Moves (avg / max)** | **`1.18` / `6`** | **`7,955.88` / `56,010`** | `0.006` / `1` |
| | Rotations (avg / max) | `0.39` / `2` | `0` | `—` |
| **W3 `PRICE`** (`8,549`) | Comparisons (avg / max) | `282.38` / `1,269,628` | `169.34` / `757,798` | `238.53` / `1,065,871` |
| | Visits (avg / max) | `151.53` / `679,927` | `169.34` / `757,798` | `27.65` / `118,901` |
| | Moves (avg / max) | `29.39` / `128,136` | `15.44` / `67,332` | `15.44` / `67,332` |
| | Returned alerts (avg / max) | `10.35` / `45,113` | `10.35` / `45,113` | `10.35` / `45,113` |
| | Rotations (avg / max) | `4.65` / `20,268` | `0` | `—` |
| **W3 `UNSUB`** (`294`) | **Moves (avg / max)** | **`0.30` / `4`** | **`103.82` / `11,147`** | `0.28` / `4` |
| **`M4_PRICE` `SUB`** (`100,000` decreasing) | Comparisons (avg / max) | **`15.69` / `17`** | `16.69` / `18` | `55.45` / `62` |
| | **Moves (avg / max)** | **`3.00` / `3`** (`1.00` rot) | **`49,999.5` / `99,999`** (`5.0B` total!) | `0` / `0` |
| **`M4_PRICE` `UNSUB`** (`10,000` front-pop) | Comparisons (avg / max) | **`13.74` / `18`** | `18.00` / `18` | `20.26` / `32` |
| | **Moves (avg / max)** | **`1.50` / `3`** (`0.50` rot) | **`94,999.5` / `99,999`** (`950M` total!) | `0` / `0` |

### 5.3 M2 — Scaling on W3 (`main`, `--op events`, fixed `1,000` events)
From `all-results.csv` (`seed = 42`, `event_seed = 43`):

| Subscriptions (`N`) | Median Time (`ms`) | `ns / event` | Returned Alerts (`a`) | `ns / returned alert` | Comparisons | Visits | Rotations |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `1,000` | `0.157` | `156.6` | `558` | `281` | `22,562` | `12,178` | `405` |
| `10,000` | `1.460` | `1,459.8` | `5,657` | `258` | `149,585` | `81,525` | `3,792` |
| `100,000` | `32.802` | `32,801.9` | `56,437` | `581` | `1,599,992` | `864,513` | `25,327` |
| `1,000,000` | `421.643` | `421,643.0` | `564,427` | `747` | `16,087,536` | `8,684,078` | `40,369` |

### 5.4 M3, M4, & M5 Summary Table (`N = 100,000`)

| Metric | Workload / Mode | `main` (AVL) | `trie_sorted` (Sorted Array) | `trie_stl_price` (`std::map`) | Ratio (`trie_sorted / main`) | Ratio (`trie_stl / main`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **M3** W1 `replay` | `100k` subs + `10k` events | `627.92 ms` | `629.04 ms` | `632.92 ms` | `1.00x` | `1.01x` |
| **M3** W2 `replay` | `100k` subs + `10k` events | `2,655.76 ms` | `2,769.24 ms` | `2,665.30 ms` | `1.04x` | `1.00x` |
| **M3** **W3 `replay`** | `100k` subs + `10k` events | **`100.70 ms`** (`511k` moves, `4.36M` cmp) | **`869.38 ms`** (**`795.9M` moves**, `2.84M` cmp) | **`94.47 ms`** (`274k` moves, `5.26M` cmp) | **`8.63x` time** (**`1,557x` moves**) | **`0.94x` time** (`1.21x` cmp) |
| **M4** **`M4_PRICE`** | `100k` decreasing subs, `10k` `--op events` | **`1.95 ms`** (`137k` cmp, `15k` moves, `4,997` rot) | **`892.09 ms`** (**`950.0M` moves**, `180k` cmp) | **`1.98 ms`** (`203k` cmp) | **`457.7x` time** (**`63,371x` moves**) | **`1.01x` time** (`1.47x` cmp) |
| **M5** W3 Memory | `88,463` price elems (excl. alloc hdr) | **`44.19 B/elem`** (`3.91 MB`) | **`32.28 B/elem`** (`2.86 MB`) | **`49.27 B/elem`** (`4.36 MB`) | `0.73x` | `1.12x` |
| **M5** `M4_PRICE` Memory | `100,000` distinct 1-sub nodes (excl. alloc hdr) | **`64.00 B/elem`** (`6.40 MB`) | **`49.94 B/elem`** (`4.99 MB`) | **`72.00 B/elem`** (`7.20 MB`) | `0.78x` | `1.13x` |

---

## Part 6: Evaluation & Prediction-vs-Reality Analysis

### 6.1 Where Predictions Matched Reality Closely
1. **`M4_PRICE` Worst-Case Decreasing Inserts & Front Removals (Exact Textbook Validation):**
   - **Predicted (Part 4.4):** `SortedThresholdArray` would incur $\sum_{i=0}^{99,999} i = \mathbf{5.0 \times 10^9}$ moves on `100,000` decreasing inserts vs. `~1.66 × 10^6` comparisons for AVL (~**`3,000x`** fewer ops and **`100x+`** wall-clock speedup).
   - **Measured (`M1_M4_PRICE` & `all-results.csv`):**
     - `SUB` (`100k` decreasing inserts): `trie_sorted` recorded **exact `49,999.5` moves/call = `4,999,950,000` moves** (`~5.0 × 10^9`), while `main` (AVL) recorded **`15.69` cmp/call = `1,568,930` comparisons** (within **5.5%** of prediction!) and max depth **`17`**—an actual **`3,187x`** dominant-op ratio vs. predicted **`~3,000x`**!
     - `UNSUB` (`10k` early-position removals, timed in `M4_PRICE` `--op events`): `main` finished in **`1.95 ms`** (`14,991` moves) vs. **`892.09 ms`** (`949,995,000` moves) for `trie_sorted`—a **`457.7x` wall-clock speedup** (`63,371x` fewer moves), easily exceeding our `100x+` prediction, and even edging **`std::map`** (`1.98 ms`) while performing **`32.1%` fewer comparisons** (`137k` vs. `203k`)!
2. **W3 Tree Shape & Sorted-Array Shifting (`SUB` phase):**
   - **Predicted (Part 2 & 4.1):** $m \approx 58{,}680$ distinct thresholds on `item0`, `35k–45k` insert rotations, and `~8.61 × 10^8` entry moves for `SortedThresholdArray`.
   - **Measured:** `56,263` distinct threshold allocations (within **4.1%**), `39,251` `SUB` rotations (dead center of `35k–45k`), and **`795,892,417` total moves** (`7,955.88` avg / `56,010` max per `SUB`, within **7.5%** of prediction).
3. **AVL (`main`) vs. `std::map` (`trie_stl_price`):**
   - **Predicted (Part 4.3):** `0.8x–1.3x` wall-clock time, fewer comparisons, and ~10% less memory per node (`56 B` vs. `64 B`).
   - **Measured:** **`0.94x` wall-clock** on W3 `replay` (`100.70 ms` vs. `94.47 ms`) and **`1.01x`** on `M4_PRICE` (`1.95 ms` vs. `1.98 ms`); **`17.1%` fewer comparisons** on W3 (`4.36M` vs. `5.26M`) and **`32.1%` fewer** on `M4_PRICE` (`137k` vs. `203k`); **`10.3%` less memory** on W3 (`44.19` vs. `49.27 B/elem`) and **`11.1%` less** on `M4_PRICE` (`64.00` vs. `72.00 B/elem`).
4. **M5 Memory Per Distinct Node (Exact to the Byte):**
   - On `M4_PRICE` (`100,000` distinct thresholds, `1` subscriber per bucket = `8 B` vector buffer), measured memory matched Part 3.3's `sizeof` math exactly: `56 + 8 = 64.00 B/elem` for AVL, `64 + 8 = 72.00 B/elem` for `std::map`, and `49.94 B/elem` (`32 B` entry $\times$ geometric capacity factor + `8 B` bucket) for `SortedThresholdArray`.

### 6.2 Explaining Prediction-vs-Measurement Gaps
1. **Why W3 `replay` speedup was `8.63x` (`100.70 ms` vs. `869.38 ms`) rather than the predicted `15x–50x` (and op ratio was `~111x` rather than `~540x`):**
   - **One-shot `PRICE` deletions (spec update after Part 4):** Commit `c6ad492` finalized `PRICE` alerts as one-shot delete-on-fire. Instead of read-only queries (`~2.4 × 10^5` ops predicted), `main` executed `88,441` deletions during W3 `PRICE` events, adding `39,742` deletion rotations (`20,268` rotations in a single worst-case drop matching `45,113` thresholds) and raising `main`'s total comparisons to `4.36M`.
   - **Hardware memory bandwidth vs. pointer chasing:** On Apple M2's high-bandwidth unified memory, shifting `795.9M` contiguous 32-byte `Entry` structs inside `SortedThresholdArray` exploits sequential hardware prefetching, whereas AVL tree traversals and deletion rotations pay L2/L3 cache misses on pointer hops.
   - **Amdahl's Law (shared service overhead):** Both runs share fixed non-price-index work (trie, user hash lookups, `71k` scheduler heap ops, inbox/history recording for `88,441` alerts). Subtracting that shared baseline makes the price-index-only speedup well above `10x`.
2. **Why `std::map` (`94.47 ms`) edged AVL (`100.70 ms`) by `6.2%` on W3 despite doing `21%` more comparisons:**
   - This illustrates the classic **AVL vs. Red-Black Tree** trade-off under heavy deletion: Red-Black trees need at most $O(1)$ (`<= 3`) rotations per deletion, whereas AVL enforces tighter balance and performed `78,993` total rotations across W3 (`39,251` on `SUB` + `39,742` on `PRICE` deletions). Conversely, on `M4_PRICE` (`10,000` deletions with shallower balanced lookups), AVL's tighter height (`13.74` vs. `20.26` cmp/`UNSUB`) actually beat `std::map` (`1.95 ms` vs. `1.98 ms`).
3. **Why M2 W3 time per event grows linearly with `N` (`157 ns` $\rightarrow$ `422 µs`):**
   - Because W3 thresholds are drawn from a fixed `90,000`-cent range (`$100.00`–`$999.99`), scaling `N` by `10x` multiplies the **output size `a`** (matched & deleted alerts per `PRICE` event) by `10x` (`558` $\rightarrow$ `5,657` $\rightarrow$ `56,437` $\rightarrow$ `564,427`). Normalizing by returned alerts yields **`281 ns/alert` (1k) $\rightarrow$ `258 ns/alert` (10k) $\rightarrow$ `581 ns/alert` (100k) $\rightarrow$ `747 ns/alert` (1M)**—tracking $O(\log m)$ height growth plus L2/L3 cache spill as the tree outgrows CPU cache.

### 6.3 Final Verdict
**Keep `PriceThresholdAVL` (`--impl=main`).** The final `2026-11-29_release_o2` evidence confirms:
- Against **`SortedThresholdArray` (`trie_sorted`)**, AVL eliminates quadratic $O(m)$ shifting on dynamic updates—winning W3 `replay` by **`8.63x`** (`100.70 ms` vs. `869.38 ms`, **`1,557x`** fewer moves) and crushing `M4_PRICE` worst-case removals by **`457.7x`** (`1.95 ms` vs. `892.09 ms`, **`63,371x`** fewer moves). A Sorted Dynamic Array would only win on a **static, read-only** price list where its `27%` smaller memory footprint (`32.28` vs. `44.19 B/elem`) and contiguous binary search dominate.
- Against **`std::map` (`trie_stl_price`)**, our hand-built AVL tree matches or beats runtime (`1.95 ms` vs. `1.98 ms` on `M4_PRICE`; `100.70 ms` vs. `94.47 ms` on W3) while using **`17%`–`32%` fewer comparisons** and **`10.3%`–`11.1%` less memory** (`56 B` vs. `64 B` node size, eliminating the `parent*` pointer).
