# M3 Trie Child-Index Comparison

This is a standalone M3 run comparing two implementations on identical W1, W2,
and W3 inputs. Each workload contains 100,000 subscriptions and 10,000 events.

## Trie revision

- Source commit: `8c689e2d5c2b412dff9f886dffc20b0947bc4688`.
- Change since the previous run: addSubscription now appends directly instead of scanning the node subscriber vector for a duplicate pointer.
- This removes the per-insertion linear duplicate-pointer check; the trie caller
  must ensure it does not add the same subscriber object twice to one node.

## What changed

- `main`: the hand-built trie uses `customTrie::hashtable<size_t>` for each
  node's child-segment-to-node-ID index. It uses DJB2 and separate chaining.
- `trie_unordered_child`: the same trie and service use
  `std::unordered_map<std::string, size_t>` for that child index, with
  `max_load_factor(0.75)`. Since this project builds as C++17, the adapter
  constructs a temporary `std::string` for each segment lookup; that cost is
  included. The STL implementation retains its native bucket-growth policy.

The topic traversal, subscriber storage, AVL price index, delivery scheduler,
and bounded inbox are otherwise unchanged. This is not a comparison against
`StlTopicStore`, which indexes complete topic paths and changes the topic-store
algorithm as well.

## Protocol and reproducibility

- C++ build flags: `Release -O2 -Wall -Wextra sanitize=OFF counters=ON`.
- Workloads use generator seed 42 and event seed 43; exact input names and seeds
  are in `workflow-seeds.txt`.
- Each implementation runs against the same pre-generated input for each
  workload. Input parsing occurs before timed execution.
- The C++ harness uses `std::chrono::steady_clock`, `--quiet`, and five timed
  repetitions; the reported result is the median. The run command also
  redirects harness summary output away from the screen.
- `--timing-only` omits M1/M5 sidecar collection; the output CSV retains each
  run's timing and built-in aggregate counters.

## Machine

- OS: Darwin 27.2.0
- Architecture: arm64
- CPU: Apple M2

## Files

- `all-results.csv`: six raw timing rows (three workloads x two configs).
- `M3_trie-child-index-comparison.svg`: per-workload comparison with separate
  numeric Y-axes and labels above each bar.
- `machine.csv`, `workflow-seeds.txt`: machine and workflow metadata.
