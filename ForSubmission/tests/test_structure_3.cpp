#include <cstddef>
#include <random>
#include <string>
#include <unordered_map>

#include "doctest/doctest.h"
#include "team/hashtable.h"

TEST_CASE("Structure 3 handles empty tables, insertion, and duplicate keys") {
    customTrie::hashtable<int> table;
    int value = -1;
    CHECK(table.size() == 0);
    CHECK_FALSE(table.find("news", 4, value));
    CHECK(value == -1);
    CHECK_FALSE(table.find(nullptr, 0, value));
    table.insert(nullptr, 0, 99);
    CHECK(table.size() == 0);

    table.insert("news", 4, 10);
    REQUIRE(table.find("news", 4, value));
    CHECK(value == 10);
    CHECK(table.size() == 1);
    CHECK(table.memory_bytes_estimate() > 0);
    CHECK(table.memory_bytes_estimate() >= table.structural_bytes_estimate());

    table.insert("news", 4, 20);
    CHECK(table.size() == 1);
    REQUIRE(table.find("news", 4, value));
    CHECK(value == 20);
    CHECK_FALSE(table.find("new", 3, value));
}

TEST_CASE("Structure 3 stores independent copies of length-delimited keys") {
    customTrie::hashtable<int> table;
    std::string key = "news/sports";
    table.insert(key.data(), key.size(), 1);
    key[0] = 'N';

    const std::string embedded_null("a\0b", 3);
    table.insert(embedded_null.data(), embedded_null.size(), 2);
    table.insert("a", 1, 3);
    table.insert("", 0, 4);

    int value = 0;
    REQUIRE(table.find("news/sports", 11, value));
    CHECK(value == 1);
    CHECK_FALSE(table.find(key.data(), key.size(), value));
    REQUIRE(table.find(embedded_null.data(), embedded_null.size(), value));
    CHECK(value == 2);
    REQUIRE(table.find("a", 1, value));
    CHECK(value == 3);
    REQUIRE(table.find("", 0, value));
    CHECK(value == 4);
    CHECK(table.size() == 4);
}

TEST_CASE("Structure 3 preserves colliding keys through updates and growth") {
    customTrie::hashtable<int> table;
    // DJB2 maps these single-byte keys to the same initial bucket (capacity 8).
    table.insert("a", 1, 1);
    table.insert("i", 1, 2);
    table.insert("q", 1, 3);
    table.insert("i", 1, 20);
    CHECK(table.size() == 3);

    for (int i = 0; i < 500; ++i) {
        const std::string key = "segment-" + std::to_string(i);
        table.insert(key.data(), key.size(), i);
    }
    CHECK(table.size() == 503);
    int value = 0;
    REQUIRE(table.find("a", 1, value));
    CHECK(value == 1);
    REQUIRE(table.find("i", 1, value));
    CHECK(value == 20);
    REQUIRE(table.find("q", 1, value));
    CHECK(value == 3);
    for (int i = 0; i < 500; ++i) {
        const std::string key = "segment-" + std::to_string(i);
        REQUIRE(table.find(key.data(), key.size(), value));
        CHECK(value == i);
    }
}

TEST_CASE("Randomized differential test: Structure 3 and STL unordered_map agree") {
    customTrie::hashtable<int> table;
    std::unordered_map<std::string, int> stl;
    std::mt19937 rng(42);

    for (int step = 0; step < 2000; ++step) {
        const std::string key = "topic-" + std::to_string(rng() % 300);
        if (rng() % 3 != 0) {
            const int value = static_cast<int>(rng() % 10000);
            table.insert(key.data(), key.size(), value);
            stl[key] = value;
        } else {
            int value = -1;
            const auto found = stl.find(key);
            const bool actual = table.find(key.data(), key.size(), value);
            CHECK(actual == (found != stl.end()));
            if (found != stl.end()) {
                REQUIRE(actual);
                CHECK(value == found->second);
            }
        }
        CHECK(table.size() == stl.size());
    }

    for (const auto& entry : stl) {
        int value = -1;
        REQUIRE(table.find(entry.first.data(), entry.first.size(), value));
        CHECK(value == entry.second);
    }
}
