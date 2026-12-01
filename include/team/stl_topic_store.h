#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <memory>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include "kit/counters.h"

namespace team {

// Same segment trie, stable node IDs and non-owning subscriber pointers as
// customTrie::trie; STL containers replace its custom vector and hash table.
template <class T>
class StlSegmentTrie {
    struct Node {
        std::unordered_map<std::string, std::size_t> children;
        std::vector<T*> subscribers;
    };
    std::vector<std::unique_ptr<Node>> nodes_;
    mutable kit::Counters stats_;

    static bool valid(const char* path) {
        if (!path || !*path || *path == '/') {
            return false;
        }
        for (const char* p = path; *p; ++p) {
            if (*p == '/' && (p[1] == '/' || p[1] == '\0')) {
                return false;
            }
        }
        return true;
    }

    std::size_t add_node() {
        if (nodes_.size() == nodes_.capacity()) {
            KIT_COUNT(stats_, allocations);
            KIT_COUNT_N(stats_, moves, nodes_.size());
        }
        nodes_.push_back(std::make_unique<Node>());
        KIT_COUNT(stats_, allocations);
        return nodes_.size() - 1;
    }

public:
    StlSegmentTrie() {
        add_node();
        stats_.reset();
    }
    StlSegmentTrie(const StlSegmentTrie&) = delete;
    StlSegmentTrie& operator=(const StlSegmentTrie&) = delete;

    bool findTopic(const char* path, std::size_t& result) const {
        if (!valid(path)) {
            return false;
        }
        std::size_t id = 0;
        const char* part = path;
        for (const char* p = path;; ++p) {
            if (*p == '/' || !*p) {
                KIT_COUNT(stats_, visits);
                KIT_COUNT_EXTRA(stats_, "segment_lookups");
                auto it = nodes_[id]->children.find(std::string(part, p - part));
                if (it == nodes_[id]->children.end()) {
                    return false;
                }
                id = it->second;
                if (!*p) {
                    result = id;
                    return true;
                }
                part = p + 1;
            }
        }
    }

    // As in the custom trie, the caller must supply a valid path.
    std::size_t ensureTopic(const char* path) {
        std::size_t id = 0;
        const char* part = path;
        for (const char* p = path;; ++p) {
            if (*p == '/' || !*p) {
                KIT_COUNT(stats_, visits);
                KIT_COUNT_EXTRA(stats_, "segment_lookups");
                std::string segment(part, p - part);
                auto it = nodes_[id]->children.find(segment);
                std::size_t next;
                if (it == nodes_[id]->children.end()) {
                    next = add_node();
                    nodes_[id]->children.emplace(std::move(segment), next);
                    KIT_COUNT_EXTRA(stats_, "child_entries_created");
                } else {
                    next = it->second;
                }
                id = next;
                if (!*p) {
                    return id;
                }
                part = p + 1;
            }
        }
    }

    std::size_t addSubscription(std::size_t id, T& subscriber) {
        auto& subs = nodes_[id]->subscribers;
        const std::size_t position = subs.size();
        KIT_COUNT(stats_, visits);
        if (subs.size() == subs.capacity()) {
            KIT_COUNT(stats_, allocations);
            KIT_COUNT_N(stats_, moves, subs.size());
            KIT_COUNT_EXTRA(stats_, "subscriber_buffer_resizes");
        }
        subs.push_back(&subscriber);
        return position;
    }

    bool removeSubscription(std::size_t id, std::size_t position,
                            const T& subscriber, T*& moved) {
        moved = nullptr;
        if (id >= nodes_.size()) return false;
        auto& subs = nodes_[id]->subscribers;
        if (position >= subs.size()) return false;
        KIT_COUNT(stats_, visits);
        KIT_COUNT(stats_, comparisons);
        KIT_COUNT_EXTRA(stats_, "subscriber_slots");
        if (subs[position] != &subscriber) return false;
        if (position != subs.size() - 1) {
            moved = subs.back();
            subs[position] = moved;
            KIT_COUNT(stats_, moves);
        }
        subs.pop_back();
        return true;
    }

    kit::Counters stats() const { return stats_; }
    void resetStats() { stats_.reset(); }

    std::size_t childIndexEntries() const {
        std::size_t count = 0;
        for (const auto& node : nodes_) count += node->children.size();
        return count;
    }
    std::size_t childIndexBytesEstimate() const {
        std::size_t bytes = 0;
        for (const auto& node : nodes_) {
            bytes += sizeof(node->children) + node->children.bucket_count() * sizeof(void*);
            bytes += node->children.size() *
                (sizeof(typename decltype(node->children)::value_type) + 2 * sizeof(void*));
            // Heap string storage cannot be estimated portably without double-counting SSO.
        }
        return bytes;
    }

    // Approximate live storage; allocator metadata and deque block overhead are excluded.
    std::size_t memoryBytesEstimate() const {
        std::size_t bytes = nodes_.capacity() * sizeof(std::unique_ptr<Node>);
        for (const auto& node : nodes_) {
            bytes += sizeof(Node);
            bytes += node->children.bucket_count() * sizeof(void*);
            bytes += node->children.size() *
                     (sizeof(typename decltype(node->children)::value_type) + 2 * sizeof(void*));
            for (const auto& child : node->children) {
                bytes += child.first.capacity() + 1;
            }
            bytes += node->subscribers.capacity() * sizeof(T*);
        }
        return bytes;
    }

    void visitMatches(const char* path, std::vector<T*>& matches) const {
        if (!valid(path)) {
            return;
        }
        std::size_t id = 0;
        const char* part = path;
        for (const char* p = path;; ++p) {
            if (*p == '/' || !*p) {
                KIT_COUNT(stats_, visits);
                KIT_COUNT_EXTRA(stats_, "segment_lookups");
                auto it = nodes_[id]->children.find(std::string(part, p - part));
                if (it == nodes_[id]->children.end()) {
                    return;
                }
                id = it->second;
                for (T* sub : nodes_[id]->subscribers) {
                    KIT_COUNT(stats_, visits);
                    KIT_COUNT_EXTRA(stats_, "subscriber_slots");
                    if (matches.size() == matches.capacity()) {
                        KIT_COUNT(stats_, allocations);
                        KIT_COUNT_N(stats_, moves, matches.size());
                        KIT_COUNT_EXTRA(stats_, "match_buffer_resizes");
                    }
                    matches.push_back(sub);
                }
                if (!*p) {
                    return;
                }
                part = p + 1;
            }
        }
    }
};

// STL-backed segment trie with the same topic-store behavior as TrieTopicStore.
// Duplicate active subscription IDs are ignored by both implementations.
template <class SubId = std::uint64_t>
class StlTopicStore {
public:
    void add_subscription(const std::string& topic, const SubId& sub_id) {
        KIT_COUNT(stats_, visits);
        KIT_COUNT(stats_, comparisons);
        KIT_COUNT_EXTRA(stats_, "subscription_id_lookups");
        if (by_sub_id_.find(sub_id) != by_sub_id_.end()) {
            return;
        }
        const std::size_t node_id = trie_.ensureTopic(topic.c_str());
        const std::size_t depth = count_segments(topic);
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
        const bool removed = trie_.removeSubscription(slot->node_id, slot->position, *slot, moved);
        if (moved) moved->position = slot->position;
        if (removed) by_sub_id_.erase(it);
        if (removed) {
            --total_subscribers_;
        }
        return removed;
    }

    template <class Visitor>
    void visit_matches(const std::string& topic, Visitor&& visitor) const {
        match_buf_.clear();
        trie_.visitMatches(topic.c_str(), match_buf_);
        for (const SubHandle* handle : match_buf_) {
            KIT_COUNT_EXTRA(stats_, "candidates");
            visitor(handle->depth, handle->id);
        }
    }

    std::size_t subscriber_count() const {
        return total_subscribers_;
    }
    std::size_t child_index_bytes_estimate() const { return trie_.childIndexBytesEstimate(); }
    std::size_t child_index_entries() const { return trie_.childIndexEntries(); }

    std::size_t memory_bytes_estimate() const {
        return sizeof(*this) + handles_.size() * sizeof(SubHandle) +
               by_sub_id_.bucket_count() * sizeof(void*) +
               by_sub_id_.size() * (sizeof(std::pair<const SubId, SubHandle*>) + 2 * sizeof(void*)) +
               trie_.memoryBytesEstimate() + match_buf_.capacity() * sizeof(SubHandle*);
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

    // Handles outlive the non-owning pointers stored in trie_ and match_buf_.
    std::deque<SubHandle> handles_;
    std::unordered_map<SubId, SubHandle*> by_sub_id_;
    StlSegmentTrie<SubHandle> trie_;
    mutable std::vector<SubHandle*> match_buf_;
    std::size_t total_subscribers_ = 0;
    mutable kit::Counters stats_;
};

}  // namespace team
