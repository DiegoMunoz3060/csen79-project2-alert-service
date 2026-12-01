#pragma once

#include <cstddef>
#include <string>
#include <unordered_map>

#include "kit/counters.h"

namespace customTrie {

using std::size_t;

template <typename T>
class unordered_segment_index {
public:
    unordered_segment_index() {
        values_.max_load_factor(0.75f);
    }

    bool find(const char* key, size_t len, T& value,
              kit::Counters* stats = nullptr) const {
        if (!key || values_.empty()) {
            return false;
        }
        const std::string segment(key, len);
        if (!stats) {
            auto it = values_.find(segment);
            if (it == values_.end()) return false;
            value = it->second;
            return true;
        }
        const size_t bucket = values_.bucket(segment);
        for (auto it = values_.begin(bucket); it != values_.end(bucket); ++it) {
            if (stats) {
                KIT_COUNT(*stats, visits);
                KIT_COUNT(*stats, comparisons);
            }
            if (it->first == segment) {
                value = it->second;
                return true;
            }
        }
        return false;
    }

    void insert(const char* key, size_t len, const T& value,
                kit::Counters* stats = nullptr) {
        if (!key) {
            return;
        }
        if (stats) {
            KIT_COUNT_EXTRA(*stats, "child_index_inserts");
        }
        values_.insert_or_assign(std::string(key, len), value);
    }

    size_t size() const {
        return values_.size();
    }

    size_t structural_bytes_estimate() const {
        size_t bytes = values_.bucket_count() * sizeof(void*);
        for (const auto& entry : values_) {
            (void)entry; // portable estimate excludes dynamic string storage
            bytes += sizeof(typename Map::value_type) +
                     2 * sizeof(void*);
        }
        return bytes;
    }

    size_t memory_bytes_estimate() const {
        size_t bytes = values_.bucket_count() * sizeof(void*);
        for (const auto& entry : values_)
            bytes += sizeof(typename Map::value_type) + entry.first.capacity() + 1 + 2 * sizeof(void*);
        return bytes;
    }

private:
    using Map = std::unordered_map<std::string, T>;
    Map values_;
};

}  // namespace customTrie
