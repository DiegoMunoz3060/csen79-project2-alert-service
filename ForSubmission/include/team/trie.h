#ifndef CUSTOM_TRIE_TRIE_H
#define CUSTOM_TRIE_TRIE_H

#include "hashtable.h"
#include "unordered_segment_index.h"
#include "vector.h"
#include "kit/counters.h"

namespace customTrie {

using std::size_t;

    template <typename T, template <typename> class ChildIndex = hashtable>
    class trie {

        public:
            trie();
            ~trie();
            trie(const trie&) = delete;
            trie& operator=(const trie&) = delete;

            bool findTopic(const char* path, size_t& node) const;
            size_t ensureTopic(const char* path);

            size_t addSubscription(size_t node, T& subscriber);
            bool removeSubscription(size_t node, size_t position, const T& subscriber, T*& moved);

            void visitMatches(const char* path, vector<T*>& subscribers) const;
            size_t nodeCount() const;
            size_t memoryBytesEstimate() const;
            size_t childIndexBytesEstimate() const;
            size_t childIndexEntries() const;
            kit::Counters stats() const { return stats_; }
            void resetStats() { stats_.reset(); }

        private:
            struct node {
                ChildIndex<size_t> children;
                vector<T*> subscribers; // non-owning references to subscribers
            };
            node** nodes_;
            size_t size_;
            size_t cap_;
            mutable kit::Counters stats_;
            size_t addNode();
            static bool valid(const char* path);

    };

}
#include "trie.cpp"

#endif
