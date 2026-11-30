# Design Decision Record 3: Hash Table

- **Component:** `include/team/hashtable.h`, `include/team/hashtable.cpp`
- **Decision:** Use a separate-chaining hash table for mappings from topic segments to child node IDs.
- **Status:** Implemented; quantitative benchmarking remains to be completed.

## Problem and requirements

A topic trie node needs to locate a child by a complete slash-delimited segment and insert new children as topics are registered. Keys can be supplied as a pointer and length without constructing a temporary string. Distinct segments must remain distinguishable even when their hashes collide, and stored keys must remain valid after the caller's input buffer changes.

## Design and invariants

`customTrie::hashtable<T>` stores entries in an array of linked-list buckets. It hashes the supplied bytes with DJB2 and selects a bucket using modulo capacity. Entries own copies of their key bytes and retain the key length; lookup checks both length and all bytes. Inserting an existing key updates its value without increasing `size()`.

The first insertion creates eight buckets. Before a new entry would take the load factor above 0.75, the table doubles its capacity and redistributes entries. Collision chains are traversed linearly. The destructor frees the key copies and bucket lists. The table has no public erase or clear operation, and copying is disabled. Null keys are rejected; callers must supply a length within readable key memory.

## Alternatives and trade-offs

- **Linear child array:** low overhead and potentially good locality for very small fan-out, but lookup scans child segments.
- **Open addressing:** can improve locality and avoid a list node per entry, but requires a probing and resize policy; deletion would require additional handling if introduced.
- **Separate chaining:** straightforward collision handling and resizing without tombstones, at the cost of linked-node allocation, pointer chasing, and bucket-array space.

## Complexity

Let `n` be the number of entries, `L` the query key length, and `c` the length of its collision chain. Hashing costs O(L); chain lookup examines up to `c` entries and may compare key bytes, for worst-case O(L + cL). With bounded load and well-distributed hashes, lookup and insertion are expected O(L), excluding an occasional resize. A resize costs O(capacity + n + total stored key bytes) and makes insertion amortized expected O(L) under geometric growth. Adversarial collisions can make a lookup O(nL). Space is O(capacity + n + total key bytes), excluding the values' own external storage.

## Evaluation

The table supports trie child lookup while copying segment keys and resolving collisions correctly. Its separate-chaining implementation differs from the open-addressing suggestion in `STRUCTURES_TO_IMPLEMENT.md`; the implemented behavior above is authoritative. Trie operation counters record chain entries examined during lookup and insertion, child-table resize counts, entry relinks, and allocations associated with table growth. They do not measure hash-function byte operations or count every internal STL allocation in the unordered-map child-index alternative.
