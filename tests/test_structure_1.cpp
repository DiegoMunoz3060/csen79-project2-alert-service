#include <cstdint>
#include <cstddef>
#include <utility>
#include <vector>

#include "doctest/doctest.h"
#include "team/stl_topic_store.h"
#include "team/trie_topic_store.h"

namespace {

template <class Store>
void check_topic_store() {
    Store store;
    store.add_subscription("news", 1);
    store.add_subscription("news/sports", 2);

    std::vector<std::pair<std::size_t, std::uint64_t>> matches;
    store.visit_matches("news/sports/soccer", [&](std::size_t depth, std::uint64_t id) {
        matches.emplace_back(depth, id);
    });

    const std::vector<std::pair<std::size_t, std::uint64_t>> expected{
        {1, 1}, {2, 2}
    };
    CHECK(matches == expected);
    CHECK(store.subscriber_count() == 2);
    CHECK(store.memory_bytes_estimate() > 0);
}

}  // namespace

TEST_CASE("Topic store implementations match prefixes and report memory estimates") {
    SUBCASE("hand-built trie") { check_topic_store<team::TrieTopicStore<>>(); }
    SUBCASE("STL topic store") { check_topic_store<team::StlTopicStore<>>(); }
}
