# Design Decision Record 1: Topic Trie

- **Component:** `include/team/trie.h`, `include/team/trie.cpp`; service adapter: `include/team/trie_topic_store.h`
- **Decision:** Use a slash-segment trie with a hash table of children at each node.
- **Status:** Implemented; quantitative benchmarking remains to be completed.

## Problem and requirements

The alert service must register subscriptions on hierarchical topics and find subscribers to every existing prefix of a published topic. For example, publishing `news/sports/soccer` matches subscriptions on `news`, `news/sports`, and the full path, but not `news/sport`. If a later segment is absent, subscribers already found on earlier prefixes must still be returned. The service handles user-level deduplication and delivery after collecting candidates.

## Design and invariants

The root has node ID 0. Each node owns a `hashtable<size_t>` mapping an entire path segment to a child node ID, and a vector of non-owning subscriber pointers. Nodes are individually allocated and referenced by a growable array of pointers, so their IDs remain stable when that array grows. Nodes and edges are retained after subscriptions are removed.

`findTopic` walks an exact path; `ensureTopic` creates missing nodes; `visitMatches` appends subscribers at each existing prefix in shallow-to-deep order. `addSubscription` prevents duplicate object addresses at one node. Removal scans that node's subscribers and replaces a removed pointer with the last entry, so subscriber order at that node is not preserved. The caller owns subscribers and must keep their addresses valid. The service adapter uses a `std::deque` for stable handles and maps subscription IDs to handles.

`findTopic` and `visitMatches` reject null, empty, leading-slash, trailing-slash, and consecutive-slash paths. `ensureTopic` assumes a valid path; validation must happen before calling it. Matching does not itself deduplicate users.

## Alternatives and trade-offs

- **Flat subscription list:** simple and compact for small inputs, but each publication scans subscriptions and checks topic prefixes.
- **Map from full topic strings to subscriber lists:** exact lookup is straightforward, but prefix matching requires constructing and looking up each prefix; shared path structure is not explicit.
- **Trie with child hash tables:** shares common prefixes and traverses only the published path, at the cost of per-node allocation and hash-table overhead. A hot prefix can still have many subscriber candidates.

## Complexity

Let `L` be the path length in bytes, `d` its segment count, `a` the number of subscriber pointers returned, and `b` the number of subscribers at the target node. With well-distributed hashes, exact lookup and path creation take expected O(L + d), with amortized resizing costs; visiting matches takes expected O(L + d + a). Adding or removing a subscription takes O(b), because the node's subscriber vector is scanned. Hash collisions can increase traversal cost; the bound is not guaranteed in the worst case. Storage is proportional to trie nodes, stored segment bytes, bucket capacity, and subscriber pointers, including retained empty nodes.

## Evaluation

The structure suits prefix queries and shared topic paths, but its allocation overhead and hot-prefix candidate scans require measurement. Benchmark fixed-seed workloads with varied depth, fan-out, and subscriber counts; compare lookup and publication time, candidate counts, and memory with a full-topic map or flat scan.

The topic counters record each trie node/path transition and each subscriber slot
examined. `segment_lookups` counts child-index lookup calls, while `comparisons`
and `visits` count entries examined in a child-index bucket; the unordered-map
child-index variant counts entries exposed by its bucket iteration during
lookup, while `child_index_inserts` records insert calls without claiming
visibility into the standard library's internal insert probes. `candidates` counts
subscriber references returned by prefix matching. Trie removal also counts
subscriber slots scanned and reports a move only when the last pointer replaces
the removed pointer. The adapter's `subscription_id_lookups` records its
constant number of active-ID map lookups; it is not an STL hash-probe count.
These counters expose the work that scales with path depth, hash collisions,
and topic fan-out; standard-library allocator internals and hash-function byte
operations are not included.
