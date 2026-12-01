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
    CHECK(store.child_index_entries() == 2);
    CHECK(store.child_index_bytes_estimate() > 0);
}

}  // namespace

TEST_CASE("Topic store implementations match prefixes and report memory estimates") {
    SUBCASE("hand-built trie") { check_topic_store<team::TrieTopicStore<>>(); }
    SUBCASE("trie with std::unordered_map child index") {
        check_topic_store<team::TrieTopicStore<
            std::uint64_t, customTrie::unordered_segment_index>>();
    }
    SUBCASE("STL topic store") { check_topic_store<team::StlTopicStore<>>(); }
}

TEST_CASE("Trie topic store rejects duplicate IDs and supports replacement") {
    team::TrieTopicStore<> store;
    store.add_subscription("news", 1);
    store.add_subscription("news/sports", 1);
    CHECK(store.subscriber_count() == 1);
    CHECK(store.remove_subscription("news", 1));
    CHECK_FALSE(store.remove_subscription("news", 1));
    store.add_subscription("news/sports", 1);
    std::vector<std::uint64_t> found;
    store.visit_matches("news/sports/tennis", [&](std::size_t, std::uint64_t id) { found.push_back(id); });
    CHECK(found == std::vector<std::uint64_t>{1});
}

TEST_CASE("Public trie insertion appends each supplied subscriber") {
    customTrie::trie<int> trie;
    int subscriber = 7;
    auto node = trie.ensureTopic("news");
    trie.addSubscription(node, subscriber);
    trie.addSubscription(node, subscriber);
    customTrie::vector<int*> found;
    trie.visitMatches("news", found);
    REQUIRE(found.size() == 2);
    CHECK(found[0] == &subscriber);
    CHECK(found[1] == &subscriber);
}

TEST_CASE("STL and custom topic stores agree through updates") {
    team::TrieTopicStore<> custom;
    team::StlTopicStore<> stl;
    for (std::uint64_t id = 1; id <= 100; ++id) {
        const std::string topic = id % 2 ? "news" : "news/sports";
        custom.add_subscription(topic, id);
        stl.add_subscription(topic, id);
    }
    for (std::uint64_t id = 1; id <= 100; id += 3) {
        CHECK(custom.remove_subscription("ignored", id) == stl.remove_subscription("ignored", id));
    }
    for (const std::string topic : {"news", "news/sports/tennis", "news/missing", "other", "news//bad"}) {
        std::vector<std::pair<std::size_t, std::uint64_t>> a, b;
        custom.visit_matches(topic, [&](std::size_t depth, std::uint64_t id) { a.emplace_back(depth, id); });
        stl.visit_matches(topic, [&](std::size_t depth, std::uint64_t id) { b.emplace_back(depth, id); });
        CHECK(a == b);
    }
    CHECK(custom.subscriber_count() == stl.subscriber_count());
}

TEST_CASE("Trie removal inspects one subscriber slot") {
    team::TrieTopicStore<> custom;
    for (std::uint64_t id = 1; id <= 1000; ++id) {
        custom.add_subscription("news/crowd", id);
    }
    custom.reset_stats();
    CHECK(custom.remove_subscription("news/crowd", 1000));
    CHECK(custom.stats().visits == 2);
    CHECK(custom.stats().extra.at("subscriber_slots") == 1);
    CHECK(custom.stats().moves == 0);

    custom.reset_stats();
    CHECK(custom.remove_subscription("news/crowd", 1));
    CHECK(custom.stats().visits == 2);
    CHECK(custom.stats().moves == 1);
}

TEST_CASE("Trie SUB and PUB counters include path and subscriber traversal") {
    team::TrieTopicStore<> custom;
    custom.add_subscription("news", 1);
    custom.add_subscription("news/crowd", 2);
    custom.add_subscription("news/crowd", 3);

    custom.reset_stats();
    custom.add_subscription("news/crowd", 4);
    const kit::Counters sub_stats = custom.stats();
    CHECK(sub_stats.comparisons > 0);
    CHECK(sub_stats.visits > 1);
    CHECK(sub_stats.extra.at("segment_lookups") == 2);

    custom.reset_stats();
    std::size_t matched = 0;
    custom.visit_matches("news/crowd/world", [&](std::size_t, std::uint64_t) {
        ++matched;
    });
    const kit::Counters pub_stats = custom.stats();
    CHECK(matched == 4);
    CHECK(pub_stats.visits >= 7);
    CHECK(pub_stats.extra.at("segment_lookups") == 3);
    CHECK(pub_stats.extra.at("subscriber_slots") == 4);
    CHECK(pub_stats.extra.at("candidates") == 4);
}

namespace {
template <class Store>
void check_removal_positions() {
    Store store;
    for (std::uint64_t id = 1; id <= 1000; ++id) store.add_subscription("news/crowd", id);
    CHECK(store.remove_subscription("news/crowd", 1));
    CHECK(store.remove_subscription("news/crowd", 1000)); // moved into the first slot
    CHECK(store.remove_subscription("news/crowd", 500));
    CHECK(store.remove_subscription("news/crowd", 999)); // moved twice
    CHECK_FALSE(store.remove_subscription("news/crowd", 1));
    store.add_subscription("news/crowd", 1);
    for (std::uint64_t id = 1; id <= 998; ++id) {
        if (id != 500) CHECK(store.remove_subscription("news/crowd", id));
    }
    CHECK(store.subscriber_count() == 0);
    std::size_t count = 0;
    store.visit_matches("news/crowd", [&](std::size_t, std::uint64_t) { ++count; });
    CHECK(count == 0);
}
}

TEST_CASE("Topic stores maintain positions through swap, removal, and resubscription") {
    SUBCASE("custom") { check_removal_positions<team::TrieTopicStore<>>(); }
    SUBCASE("unordered child") {
        check_removal_positions<team::TrieTopicStore<std::uint64_t, customTrie::unordered_segment_index>>();
    }
    SUBCASE("STL") { check_removal_positions<team::StlTopicStore<>>(); }
}

#if KIT_COUNTERS_ENABLED
TEST_CASE("Both topic stores count path traversal and subscriber slots") {
    team::TrieTopicStore<> custom;
    team::StlTopicStore<> stl;
    for (std::uint64_t id = 1; id <= 3; ++id) {
        custom.add_subscription("news/crowd", id);
        stl.add_subscription("news/crowd", id);
    }
    custom.reset_stats();
    stl.reset_stats();
    custom.visit_matches("news/crowd/world", [](std::size_t, std::uint64_t) {});
    stl.visit_matches("news/crowd/world", [](std::size_t, std::uint64_t) {});
    auto a = custom.stats();
    auto b = stl.stats();
    CHECK(a.extra.at("segment_lookups") == b.extra.at("segment_lookups"));
    CHECK(a.visits == b.visits);
    CHECK(a.comparisons == b.comparisons);
    CHECK(a.extra.at("subscriber_slots") == 3);
    CHECK(a.extra.at("subscriber_slots") == b.extra.at("subscriber_slots"));
    custom.reset_stats();
    stl.reset_stats();
    CHECK(custom.remove_subscription("news/crowd", 1));
    CHECK(stl.remove_subscription("news/crowd", 1));
    CHECK(custom.stats().extra.at("subscriber_slots") == 1);
    CHECK(stl.stats().extra.at("subscriber_slots") == 1);
    CHECK(custom.stats().visits == stl.stats().visits);
    CHECK(custom.stats().comparisons == stl.stats().comparisons);
}
#endif
