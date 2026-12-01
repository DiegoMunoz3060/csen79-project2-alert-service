# Predictions for the unified-counter benchmark

Written before launching the run recorded in this directory, but after earlier benchmark results were seen. These are **post-informed estimates**, not independent pre-measurement predictions, and must not be presented as the original project predictions.

- DDR 1, custom trie / STL trie, whole-service W1–W3 replay at 100,000 subscriptions: 0.8–1.2. Both share a segment trie and output work. M4_TOPIC has constant-time subscriber-slot removal in both; predict a ratio of 0.7–1.4, with sensitivity to timing noise.
- DDR 2, sorted array / AVL, W3 whole replay at 100,000 subscriptions: 5–15; STL map / AVL: 0.7–1.3. These are updated estimates informed by earlier results; the original DDR predicted 15–50 and 0.8–1.3 respectively.
- DDR 3, custom hash / STL child hash, W1–W3 replay at 100,000 subscriptions: 0.8–1.2. Both use hashing; fan-out and delivery can dominate service timing. For the wide-fanout whole-service event workload, estimate custom/STL time 0.7?1.5; this is not a guarantee of collisions. Hash collision/probe counts are not comparable and are excluded.

The M5 child-index structural estimates exclude dynamically allocated key bytes and allocator metadata for both implementations, and STL node overhead is an approximation. They are not total heap measurements.
