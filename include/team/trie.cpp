#ifndef CUSTOM_TRIE_TRIE_CPP
#define CUSTOM_TRIE_TRIE_CPP

#include "trie.h"

namespace customTrie {

    using std::size_t;

    // Adds a node and returns its stable ID.
    template <typename T, template <typename> class ChildIndex>
    size_t trie<T, ChildIndex>::addNode() {
        if (size_ == cap_) {
            size_t cap = cap_ ? cap_ * 2 : 8; // double the pointer array, or start with 8 slots
            node** tempNodes = new node*[cap];
            for (size_t i = 0; i < size_; ++i) {
                tempNodes[i] = nodes_[i];
            }
            KIT_COUNT(stats_, allocations);
            KIT_COUNT_N(stats_, moves, size_);
            delete[] nodes_;
            nodes_ = tempNodes;
            cap_ = cap;
        }
        nodes_[size_] = new node; // nodes stay in place even when the pointer array grows
        KIT_COUNT(stats_, allocations);
        return size_++;
    }

    // Checks that a path has no empty segments.
    template <typename T, template <typename> class ChildIndex>
    bool trie<T, ChildIndex>::valid(const char* path) {
        if (!path || !*path || *path == '/') { // reject null, empty, or leading-empty paths
            return false;
        }
        for (const char* p = path; *p; ++p) {
            if (*p == '/' && (p[1] == '/' || p[1] == '\0')) { // no empty segments or trailing slash
                return false;
            }
        }
        return true;
    }

    template <typename T, template <typename> class ChildIndex>
    trie<T, ChildIndex>::trie() {
        nodes_ = nullptr;
        size_ = 0;
        cap_ = 0;
        addNode(); // node 0 is the root
        stats_.reset();
    }

    template <typename T, template <typename> class ChildIndex>
    trie<T, ChildIndex>::~trie() {
        for (size_t i = 0; i < size_; ++i) {
            delete nodes_[i];
        }
        delete[] nodes_;
    }

    // Finds an existing topic and writes its node ID if found.
    template <typename T, template <typename> class ChildIndex>
    bool trie<T, ChildIndex>::findTopic(const char* path, size_t& result) const {
        if (!valid(path)) {
            return false;
        }
        size_t id = 0;
        const char* part = path;
        for (const char* p = path; true; ++p) {
            if (*p == '/' || !*p) {
                KIT_COUNT(stats_, visits);
                KIT_COUNT_EXTRA(stats_, "segment_lookups");
                if (!nodes_[id]->children.find(
                        part, static_cast<size_t>(p - part), id, &stats_)) { // follow each path segment
                    return false;
                }
                if (!*p) {
                    result = id;
                    return true;
                }
                part = p + 1;
            }
        }
    }

    // Finds or creates each segment of a valid path and returns the final node ID.
    template <typename T, template <typename> class ChildIndex>
    size_t trie<T, ChildIndex>::ensureTopic(const char* path) {
        size_t id = 0;
        const char* part = path;
        for (const char* p = path;; ++p) {
            if (*p == '/' || !*p) {
                size_t next;
                size_t len = static_cast<size_t>(p - part);
                KIT_COUNT(stats_, visits);
                KIT_COUNT_EXTRA(stats_, "segment_lookups");
                if (!nodes_[id]->children.find(part, len, next, &stats_)) { // create missing segments as we go
                    next = addNode();
                    nodes_[id]->children.insert(part, len, next, &stats_);
                    KIT_COUNT_EXTRA(stats_, "child_entries_created");
                }
                id = next;
                if (!*p) {
                    return id;
                }
                part = p + 1;
            }
        }
    }

    // The caller must ensure this subscriber is not already registered here.
    // template <typename T>
    // void trie<T>::addSubscription(size_t id, T& subscriber) {
    //     nodes_[id]->subscribers.push_back(&subscriber);
    // // Adds a subscriber to a node unless the same object is already present.
    template <typename T, template <typename> class ChildIndex>
    void trie<T, ChildIndex>::addSubscription(size_t id, T& subscriber) {
        // vector<T*>& subscribers = nodes_[id]->subscribers;
        // for (size_t i = 0; i < subscribers.size(); ++i) {
        //     if (subscribers[i] == &subscriber) {
        //         return;
        //     }
        // }
        // subscribers.push_back(&subscriber);
        vector<T*>& subscribers = nodes_[id]->subscribers;
        KIT_COUNT(stats_, visits);
        if (subscribers.size() == subscribers.capacity()) {
            KIT_COUNT(stats_, allocations);
            KIT_COUNT_N(stats_, moves, subscribers.size());
            KIT_COUNT_EXTRA(stats_, "subscriber_buffer_resizes");
        }
        subscribers.push_back(&subscriber); // from commit 7578ed0592ca6dfcdc1808cf5aa27b4d5634bf51
    }

    // Removes a subscriber from a node and returns whether it was found.
    template <typename T, template <typename> class ChildIndex>
    bool trie<T, ChildIndex>::removeSubscription(size_t id, const T& subscriber) {
        if (id >= size_) {
            return false;
        }
        vector<T*>& subscribers = nodes_[id]->subscribers;
        for (size_t i = 0; i < subscribers.size(); ++i) {
            KIT_COUNT(stats_, visits);
            KIT_COUNT(stats_, comparisons);
            KIT_COUNT_EXTRA(stats_, "subscriber_slots");
            if (subscribers[i] == &subscriber) {
                if (i + 1 < subscribers.size()) {
                    subscribers[i] = subscribers[subscribers.size() - 1]; // fill the gap with the last subscriber
                    KIT_COUNT(stats_, moves);
                }
                subscribers.pop_back();
                return true;
            }
        }
        return false;
    }

    // Appends subscriber references from each existing prefix of a path.
    template <typename T, template <typename> class ChildIndex>
    void trie<T, ChildIndex>::visitMatches(const char* path, vector<T*>& subscribers) const {
        if (!valid(path)) {
            return;
        }
        size_t id = 0;
        const char* part = path;
        for (const char* p = path;; ++p) {
            if (*p == '/' || !*p) {
                KIT_COUNT(stats_, visits);
                KIT_COUNT_EXTRA(stats_, "segment_lookups");
                if (!nodes_[id]->children.find(
                        part, static_cast<size_t>(p - part), id, &stats_)) {
                    return;
                }
                const vector<T*>& subs = nodes_[id]->subscribers; // collect subscribers at each existing prefix
                for (size_t i = 0; i < subs.size(); ++i) {
                    KIT_COUNT(stats_, visits);
                    KIT_COUNT_EXTRA(stats_, "subscriber_slots");
                    if (subscribers.size() == subscribers.capacity()) {
                        KIT_COUNT(stats_, allocations);
                        KIT_COUNT_N(stats_, moves, subscribers.size());
                        KIT_COUNT_EXTRA(stats_, "match_buffer_resizes");
                    }
                    subscribers.push_back(subs[i]);
                }
                if (!*p) {
                    return;
                }
                part = p + 1;
            }
        }
    }

    template <typename T, template <typename> class ChildIndex>
    size_t trie<T, ChildIndex>::nodeCount() const {
        return size_;
    }

    template <typename T, template <typename> class ChildIndex>
    size_t trie<T, ChildIndex>::memoryBytesEstimate() const {
        size_t bytes = cap_ * sizeof(node*);
        for (size_t i = 0; i < size_; ++i) {
            bytes += sizeof(node);
            bytes += nodes_[i]->children.memory_bytes_estimate();
            bytes += nodes_[i]->subscribers.capacity() * sizeof(T*);
        }
        return bytes;
    }

}

#endif
