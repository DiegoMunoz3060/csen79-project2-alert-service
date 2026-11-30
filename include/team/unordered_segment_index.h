#pragma once

#include <cstddef>
#include <string>
#include <unordered_map>

namespace customTrie {

using std::size_t;

template <typename T>
class unordered_segment_index {
public:
    unordered_segment_index() {
        values_.max_load_factor(0.75f);
    }

    bool find(const char* key, size_t len, T& value) const {
        if (!key) {
            return false;
        }
        auto it = values_.find(std::string(key, len));
        if (it == values_.end()) {
            return false;
        }
        value = it->second;
        return true;
    }

    void insert(const char* key, size_t len, const T& value) {
        if (!key) {
            return;
        }
        values_.insert_or_assign(std::string(key, len), value);
    }

    size_t size() const {
        return values_.size();
    }

    size_t memory_bytes_estimate() const {
        size_t bytes = values_.bucket_count() * sizeof(void*);
        for (const auto& entry : values_) {
            bytes += sizeof(typename Map::value_type) + entry.first.capacity() + 1 +
                     2 * sizeof(void*);
        }
        return bytes;
    }

private:
    using Map = std::unordered_map<std::string, T>;
    Map values_;
};

}  // namespace customTrie
