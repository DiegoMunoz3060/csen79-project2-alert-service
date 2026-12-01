#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <string>
#include <unordered_map>

#include "kit/counters.h"
#include "team/trie.h"

namespace team {

// Adapter wrapping Structures Lead's customTrie::trie<T> behind AlertService's
// TopicStore interface. Stores SubHandle slots in a std::deque so pointers held
// inside customTrie::trie never invalidate on growth.
template <class SubId = std::uint64_t,
          template <typename> class ChildIndex = customTrie::hashtable>
class TrieTopicStore {
public:
    TrieTopicStore() = default;
    TrieTopicStore(const TrieTopicStore&) = delete;
    TrieTopicStore& operator=(const TrieTopicStore&) = delete;

    void add_subscription(const std::string& topic, const SubId& sub_id) {
        KIT_COUNT(stats_, visits);
        KIT_COUNT(stats_, comparisons);
        KIT_COUNT_EXTRA(stats_, "subscription_id_lookups");
        if (by_sub_id_.find(sub_id) != by_sub_id_.end()) {
            return;
        }
        std::size_t node_id = trie_.ensureTopic(topic.c_str());
        std::size_t depth = count_segments(topic);
        handles_.push_back(SubHandle{sub_id, depth, node_id, 0});
        SubHandle* slot = &handles_.back();
        by_sub_id_.emplace(sub_id, slot);
        slot->position = trie_.addSubscription(node_id, *slot);
        ++total_subscribers_;
    }

    bool remove_subscription(const std::string& topic, const SubId& sub_id) {
        (void)topic;
        KIT_COUNT(stats_, visits);
        KIT_COUNT(stats_, comparisons);
        KIT_COUNT_EXTRA(stats_, "subscription_id_lookups");
        auto it = by_sub_id_.find(sub_id);
        if (it == by_sub_id_.end()) {
            return false;
        }
        SubHandle* slot = it->second;
        SubHandle* moved = nullptr;
        bool removed = trie_.removeSubscription(slot->node_id, slot->position, *slot, moved);
        if (moved) moved->position = slot->position;
        if (removed) by_sub_id_.erase(it);
        if (removed) {
            --total_subscribers_;
        }
        return removed;
    }

    // Calls visitor(prefix_depth, sub_id) for every direct subscriber at every
    // existing slash-delimited prefix of `topic`, shallowest to deepest.
    template <class Visitor>
    void visit_matches(const std::string& topic, Visitor&& visitor) const {
        match_buf_.clear();
        trie_.visitMatches(topic.c_str(), match_buf_);
        for (std::size_t i = 0; i < match_buf_.size(); ++i) {
            const SubHandle* h = match_buf_[i];
            KIT_COUNT_EXTRA(stats_, "candidates");
            visitor(h->depth, h->id);
        }
    }

    std::size_t subscriber_count() const { return total_subscribers_; }
    std::size_t child_index_bytes_estimate() const { return trie_.childIndexBytesEstimate(); }
    std::size_t child_index_entries() const { return trie_.childIndexEntries(); }
    std::size_t memory_bytes_estimate() const {
        return sizeof(*this) +
               handles_.size() * sizeof(SubHandle) +
               by_sub_id_.bucket_count() * sizeof(void*) +
               by_sub_id_.size() * (sizeof(std::pair<const SubId, SubHandle*>) + 2 * sizeof(void*)) +
               trie_.memoryBytesEstimate() +
               match_buf_.capacity() * sizeof(SubHandle*);
    }

    kit::Counters stats() const {
        kit::Counters total = stats_;
        total += trie_.stats();
        return total;
    }
    void reset_stats() {
        stats_.reset();
        trie_.resetStats();
    }

private:
    struct SubHandle {
        SubId id;
        std::size_t depth;
        std::size_t node_id;
        std::size_t position;
    };

    static std::size_t count_segments(const std::string& topic) {
        if (topic.empty()) {
            return 0;
        }
        std::size_t count = 1;
        for (char ch : topic) {
            if (ch == '/') {
                ++count;
            }
        }
        return count;
    }

    // IMPORTANT: `handles_` must be declared before `trie_` and `match_buf_` so
    // `trie_` is destroyed before the SubHandle objects its raw pointers refer to.
    std::deque<SubHandle> handles_;
    std::unordered_map<SubId, SubHandle*> by_sub_id_;
    customTrie::trie<SubHandle, ChildIndex> trie_;
    mutable customTrie::vector<SubHandle*> match_buf_;
    std::size_t total_subscribers_ = 0;
    mutable kit::Counters stats_;
};

}  // namespace team
