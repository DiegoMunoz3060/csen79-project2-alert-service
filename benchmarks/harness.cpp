#include <algorithm>
#include <cctype>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <filesystem>
#include <cstdio>
#include <iostream>
#include <memory>
#include <map>
#include <sstream>
#include <string>
#ifndef _WIN32
#include <sys/utsname.h>
#endif
#include <vector>

#include "kit/bench.h"
#include "kit/counters.h"
#include "team/alert_service.h"

namespace kit {

// ============================================================================
// Section 1: CLI Parsing and Pre-Parsing
// ============================================================================

struct HarnessConfig {
    std::string team = "team";
    std::string workload = "W1";
    std::string impl = "main";
    std::string operation = "replay";  // "replay" (all cmds) or "events" (post-SUB)
    std::string input_path;
    std::string csv_path = "benchmarks/raw_csv/results.csv";
    std::uint64_t seed = 42;
    std::uint64_t subscriptions = 0;
    std::uint64_t events = 0;
    std::uint64_t pending_deliveries = 0;
    int runs = 5;
    bool quiet = false;
    bool timing_only = false;
    std::string counter_scope = "service";
};

struct PreparsedInput {
    std::vector<team::ParsedCommand> commands;
    std::size_t initial_subs = 0;
};

struct CommandCounts {
    std::uint64_t count = 0;
    std::uint64_t comparisons_sum = 0;
    std::uint64_t comparisons_max = 0;
    std::uint64_t visits_sum = 0;
    std::uint64_t visits_max = 0;
    std::uint64_t allocations_sum = 0;
    std::uint64_t allocations_max = 0;
    std::uint64_t moves_sum = 0;
    std::uint64_t moves_max = 0;
    std::map<std::string, std::uint64_t> extra_sum;
    std::map<std::string, std::uint64_t> extra_max;
};

struct MemoryEstimate {
    std::size_t topic_elements = 0;
    std::size_t topic_bytes = 0;
    std::size_t price_elements = 0;
    std::size_t price_bytes = 0;
    std::size_t child_entries = 0;
    std::size_t child_bytes = 0;
};

HarnessConfig parse_args(int argc, char** argv) {
    HarnessConfig cfg;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        auto next = [&]() -> std::string {
            if (i + 1 >= argc) {
                std::cerr << "missing value for " << a << '\n';
                std::exit(2);
            }
            return argv[++i];
        };
        if (a == "--team") cfg.team = next();
        else if (a == "--workload") cfg.workload = next();
        else if (a == "--impl") cfg.impl = next();
        else if (a == "--op") cfg.operation = next();
        else if (a == "--input") cfg.input_path = next();
        else if (a == "--csv") cfg.csv_path = next();
        else if (a == "--seed") cfg.seed = std::stoull(next());
        else if (a == "--subscriptions") cfg.subscriptions = std::stoull(next());
        else if (a == "--events") cfg.events = std::stoull(next());
        else if (a == "--pending-deliveries") cfg.pending_deliveries = std::stoull(next());
        else if (a == "--quiet") cfg.quiet = true;
        else if (a == "--timing-only") cfg.timing_only = true;
        else if (a == "--counter-scope") cfg.counter_scope = next();
        else if (a == "--runs") cfg.runs = std::stoi(next());
        else {
            std::cerr << "unknown option: " << a << '\n';
            std::exit(2);
        }
    }
    if (cfg.input_path.empty()) {
        std::cerr << "required: --input <path>\n";
        std::exit(2);
    }
    if (cfg.operation != "replay" && cfg.operation != "events") {
        std::cerr << "--op must be replay or events\n";
        std::exit(2);
    }
    if (cfg.impl != "main" && cfg.impl != "alt" && cfg.impl != "stl" &&
        cfg.impl != "trie_sorted" && cfg.impl != "trie_stl_price" &&
        cfg.impl != "stl_topic_avl" && cfg.impl != "trie_unordered_child") {
        std::cerr << "invalid --impl configuration\n";
        std::exit(2);
    }
    if (cfg.counter_scope != "service" && cfg.counter_scope != "topic") {
        std::cerr << "--counter-scope must be service or topic\n";
        std::exit(2);
    }
    if (cfg.runs < 1) {
        std::cerr << "--runs must be >= 1\n";
        std::exit(2);
    }
    return cfg;
}

PreparsedInput load_and_preparse(const std::string& path) {
    std::vector<std::string> lines = kit::read_lines(path);
    PreparsedInput out;
    out.commands.reserve(lines.size());

    bool in_leading_subs = true;
    for (const std::string& line : lines) {
        std::size_t pos = 0;
        while (pos < line.size() && std::isspace(static_cast<unsigned char>(line[pos]))) {
            ++pos;
        }
        if (pos == line.size() || line[pos] == '#') {
            continue;
        }

        // TODO: Call your App Lead's parser function here instead of storing raw text.
        team::ParsedCommand cmd = team::parse_command(line.substr(pos));
        bool is_sub = cmd.type == team::CommandType::Sub;

        if (in_leading_subs && is_sub) {
            ++out.initial_subs;
        } else {
            in_leading_subs = false;
        }
        out.commands.push_back(std::move(cmd));
    }
    return out;
}

template <class Service>
double run_service(const HarnessConfig& cfg, const PreparsedInput& input,
                   std::size_t timed_begin, kit::Counters& one_run) {
    std::unique_ptr<Service> engine;
    auto setup = [&]() {
        engine = std::make_unique<Service>(10, cfg.quiet);
        if (cfg.operation == "events") {
            std::ostringstream sink;
            for (std::size_t i = 0; i < timed_begin; ++i) {
                engine->execute(input.commands[i], sink);
            }
            engine->reset_stats();
        }
    };
    auto body = [&]() {
        std::ostringstream sink;
        for (std::size_t i = timed_begin; i < input.commands.size(); ++i) {
            engine->execute(input.commands[i], sink);
        }
    };
    auto after = [&]() {
        one_run = cfg.counter_scope == "topic" ? engine->topic_stats() : engine->total_stats();
        if (cfg.counter_scope == "topic") {
            const auto price = engine->price_stats();
            auto it = price.extra.find("returned");
            if (it != price.extra.end()) one_run.extra["price_returned"] = it->second;
        }
    };
    double median = kit::median_ns(cfg.runs, setup, body, after);

    return median;
}

std::string command_name(team::CommandType type) {
    switch (type) {
        case team::CommandType::Sub: return "SUB";
        case team::CommandType::Unsub: return "UNSUB";
        case team::CommandType::Pub: return "PUB";
        case team::CommandType::Price: return "PRICE";
        case team::CommandType::Tick: return "TICK";
        case team::CommandType::Inbox: return "INBOX";
        case team::CommandType::History: return "HISTORY";
        case team::CommandType::Stats: return "STATS";
        case team::CommandType::Ignore: return "IGNORE";
        case team::CommandType::Error: return "ERROR";
    }
    return "UNKNOWN";
}

template <class Service>
std::map<std::string, CommandCounts> collect_m1(const HarnessConfig& cfg,
                                                const PreparsedInput& input,
                                                std::size_t timed_begin) {
    Service engine(10, true);
    std::ostringstream sink;
    for (std::size_t i = 0; i < timed_begin; ++i) {
        engine.execute(input.commands[i], sink);
    }
    engine.reset_stats();

    std::map<std::string, CommandCounts> counts;
    for (std::size_t i = timed_begin; i < input.commands.size(); ++i) {
        kit::Counters before = cfg.counter_scope == "topic" ? engine.topic_stats() : engine.total_stats();
        const bool price_command = cfg.counter_scope == "topic" &&
            input.commands[i].type == team::CommandType::Price;
        const auto price_before = price_command ? engine.price_stats() : kit::Counters{};
        engine.execute(input.commands[i], sink);
        kit::Counters delta = cfg.counter_scope == "topic" ? engine.topic_stats() : engine.total_stats();
        const auto price_after = price_command ? engine.price_stats() : kit::Counters{};
        auto returned = [](const kit::Counters& counters) {
            auto it = counters.extra.find("returned");
            return it == counters.extra.end() ? std::uint64_t{0} : it->second;
        };
        delta.comparisons -= before.comparisons;
        delta.visits -= before.visits;
        delta.allocations -= before.allocations;
        delta.moves -= before.moves;
        for (const auto& [key, total] : delta.extra) {
            std::uint64_t previous = 0;
            auto old = before.extra.find(key);
            if (old != before.extra.end()) {
                previous = old->second;
            }
            delta.extra[key] = total - previous;
        }

        if (price_command)
            delta.extra["price_returned"] = returned(price_after) - returned(price_before);
        const std::string name = command_name(input.commands[i].type);
        CommandCounts& row = counts[name];
        ++row.count;
        row.comparisons_sum += delta.comparisons;
        row.comparisons_max = std::max(row.comparisons_max, delta.comparisons);
        row.visits_sum += delta.visits;
        row.visits_max = std::max(row.visits_max, delta.visits);
        row.allocations_sum += delta.allocations;
        row.allocations_max = std::max(row.allocations_max, delta.allocations);
        row.moves_sum += delta.moves;
        row.moves_max = std::max(row.moves_max, delta.moves);
        for (const auto& [key, value] : delta.extra) {
            row.extra_sum[key] += value;
            row.extra_max[key] = std::max(row.extra_max[key], value);
        }
    }
    (void)cfg;
    return counts;
}

template <class Service>
MemoryEstimate collect_memory(const PreparsedInput& input) {
    Service engine(10, true);
    std::ostringstream sink;
    for (std::size_t i = 0; i < input.initial_subs; ++i) {
        engine.execute(input.commands[i], sink);
    }
    return MemoryEstimate{
        engine.topic_stored_elements(),
        engine.topic_memory_bytes_estimate(),
        engine.price_stored_elements(),
        engine.price_memory_bytes_estimate(),
        engine.child_index_entries(),
        engine.child_index_bytes_estimate()
    };
}

void write_m1(const HarnessConfig& cfg,
              const std::map<std::string, CommandCounts>& counts) {
    std::string path =
        (std::filesystem::path(cfg.csv_path).parent_path() / "m1_operations.csv").string();
    const bool empty = !std::filesystem::exists(path) || std::filesystem::file_size(path) == 0;
    std::ofstream out(path, std::ios::app);
    if (empty) {
        out << "team,workload,impl,command,count,comparisons_avg,comparisons_max,"
               "visits_avg,visits_max,allocations_avg,allocations_max,moves_avg,moves_max,"
               "extra_avg,extra_max,seed,subscriptions,events,pending_deliveries\n";
    }
    for (const auto& [name, values] : counts) {
        const CommandCounts& command_values = values;
        auto average = [&](std::uint64_t sum) {
            return command_values.count
                ? static_cast<double>(sum) / command_values.count : 0.0;
        };
        out << cfg.team << ',' << cfg.workload << ',' << cfg.impl << ',' << name << ','
            << command_values.count << ',' << average(command_values.comparisons_sum) << ','
            << command_values.comparisons_max << ',' << average(command_values.visits_sum) << ','
            << command_values.visits_max << ',' << average(command_values.allocations_sum) << ','
            << command_values.allocations_max << ',' << average(command_values.moves_sum) << ','
            << command_values.moves_max << ',';
        auto write_extras = [&](const std::map<std::string, std::uint64_t>& values,
                                bool average_values) {
            bool first = true;
            for (const auto& [key, value] : values) {
                if (!first) {
                    out << ';';
                }
                first = false;
                out << key << '=';
                if (average_values) {
                    out << static_cast<double>(value) / command_values.count;
                } else {
                    out << value;
                }
            }
        };
        write_extras(command_values.extra_sum, true);
        out << ',';
        write_extras(command_values.extra_max, false);
        out << ',' << cfg.seed << ',' << cfg.subscriptions << ','
            << cfg.events << ',' << cfg.pending_deliveries << '\n';
    }
}

void write_m5(const HarnessConfig& cfg, const MemoryEstimate& memory) {
    std::string path =
        (std::filesystem::path(cfg.csv_path).parent_path() / "m5_memory.csv").string();
    const bool empty = !std::filesystem::exists(path) || std::filesystem::file_size(path) == 0;
    std::ofstream out(path, std::ios::app);
    if (empty) {
        out << "team,workload,impl,topic_elements,topic_estimated_bytes,topic_bytes_per_element,"
               "price_elements,price_estimated_bytes,price_bytes_per_element,"
               "allocator_metadata_included,seed,subscriptions,events,pending_deliveries\n";
    }
    const double topic_per_element = memory.topic_elements
        ? static_cast<double>(memory.topic_bytes) / memory.topic_elements : 0.0;
    const double price_per_element = memory.price_elements
        ? static_cast<double>(memory.price_bytes) / memory.price_elements : 0.0;
    out << cfg.team << ',' << cfg.workload << ',' << cfg.impl << ','
        << memory.topic_elements << ',' << memory.topic_bytes << ',' << topic_per_element << ','
        << memory.price_elements << ',' << memory.price_bytes << ',' << price_per_element
        << ",no," << cfg.seed << ',' << cfg.subscriptions << ',' << cfg.events << ','
        << cfg.pending_deliveries << '\n';
}

void write_child_index_memory(const HarnessConfig& cfg, const MemoryEstimate& memory) {
    const auto path = std::filesystem::path(cfg.csv_path).parent_path() / "m5_child_index.csv";
    const bool empty = !std::filesystem::exists(path) || std::filesystem::file_size(path) == 0;
    std::ofstream out(path, std::ios::app);
    if (empty) out << "workload,impl,entries,structural_bytes,bytes_per_entry,key_heap_included,allocator_metadata_included\n";
    out << cfg.workload << ',' << cfg.impl << ',' << memory.child_entries << ',' << memory.child_bytes << ','
        << (memory.child_entries ? static_cast<double>(memory.child_bytes) / memory.child_entries : 0.0)
        << ",no,no\n";
}

void write_machine_info(const std::string& path) {
    std::ifstream probe(path);
    if (probe.good() && probe.peek() != std::ifstream::traits_type::eof()) {
        return;
    }
#ifdef _WIN32
    std::ofstream out(path);
    const char* cpu = std::getenv("PROCESSOR_IDENTIFIER");
    std::string cpu_value = cpu ? cpu : "unknown";
    std::string escaped = "\"";
    for (char ch : cpu_value) escaped += ch == '"' ? "\"\"" : std::string(1, ch);
    escaped += '"';
    out << "os,release,machine,cpu\nWindows,unknown,x86_64," << escaped << '\n';
#else
    utsname u{};
    uname(&u);
    std::string cpu = "unknown";
    std::FILE* pipe = popen(
        "if [ \"$(uname)\" = \"Darwin\" ]; then sysctl -n machdep.cpu.brand_string; "
        "else grep -m1 'model name' /proc/cpuinfo | cut -d: -f2-; fi",
        "r");
    if (pipe) {
        char buffer[256];
        if (std::fgets(buffer, sizeof(buffer), pipe)) {
            cpu = buffer;
            while (!cpu.empty() && (cpu.back() == '\n' || cpu.back() == '\r')) cpu.pop_back();
        }
        pclose(pipe);
    }
    std::ofstream out(path);
    out << "os,release,machine,cpu\n";
    auto csv_field = [](std::string value) {
        if (value.find_first_of(",\"\n") == std::string::npos) return value;
        std::string escaped = "\"";
        for (char ch : value) escaped += ch == '"' ? "\"\"" : std::string(1, ch);
        escaped += '"';
        return escaped;
    };
    out << csv_field(u.sysname) << ',' << csv_field(u.release) << ','
        << csv_field(u.machine) << ',' << csv_field(cpu) << '\n';
#endif
}

}  // namespace
using namespace kit; 

int main(int argc, char** argv) {
    HarnessConfig cfg = parse_args(argc, argv);
    const std::filesystem::path output_dir =
        std::filesystem::path(cfg.csv_path).parent_path();
    std::filesystem::create_directories(output_dir.empty() ? "." : output_dir);
    write_machine_info((output_dir / "machine.csv").string());

    // Parse the entire input before any timed setup or replay.
    PreparsedInput input = load_and_preparse(cfg.input_path);

    std::size_t timed_begin = 0;
    if (cfg.operation == "events") {
        timed_begin = input.initial_subs;
    }
    const std::size_t timed_end = input.commands.size();
    const std::uint64_t op_count =
        (timed_end > timed_begin) ? static_cast<std::uint64_t>(timed_end - timed_begin) : 0;

    kit::Counters one_run_counters;
    double median = 0.0;
    std::map<std::string, CommandCounts> m1_counts;
    MemoryEstimate memory;

    if (cfg.impl == "main") {
        median = run_service<team::MainAlertService>(
            cfg, input, timed_begin, one_run_counters);
        if (!cfg.timing_only) {
            m1_counts = collect_m1<team::MainAlertService::M1CounterService>(cfg, input, 0);
            memory = collect_memory<team::MainAlertService>(input);
        }
    } else if (cfg.impl == "alt") {
        median = run_service<team::AltAlertService>(
            cfg, input, timed_begin, one_run_counters);
        if (!cfg.timing_only) {
            m1_counts = collect_m1<team::AltAlertService::M1CounterService>(cfg, input, 0);
            memory = collect_memory<team::AltAlertService>(input);
        }
    } else if (cfg.impl == "stl") {
        median = run_service<team::StlAlertService>(
            cfg, input, timed_begin, one_run_counters);
        if (!cfg.timing_only) {
            m1_counts = collect_m1<team::StlAlertService::M1CounterService>(cfg, input, 0);
            memory = collect_memory<team::StlAlertService>(input);
        }
    } else if (cfg.impl == "trie_sorted") {
        median = run_service<team::TrieSortedPriceAlertService>(
            cfg, input, timed_begin, one_run_counters);
        if (!cfg.timing_only) {
            m1_counts = collect_m1<team::TrieSortedPriceAlertService::M1CounterService>(
                cfg, input, 0);
            memory = collect_memory<team::TrieSortedPriceAlertService>(input);
        }
    } else if (cfg.impl == "trie_stl_price") {
        median = run_service<team::TrieStlPriceAlertService>(
            cfg, input, timed_begin, one_run_counters);
        if (!cfg.timing_only) {
            m1_counts = collect_m1<team::TrieStlPriceAlertService::M1CounterService>(
                cfg, input, 0);
            memory = collect_memory<team::TrieStlPriceAlertService>(input);
        }
    } else if (cfg.impl == "trie_unordered_child") {
        median = run_service<team::TrieUnorderedChildAVLAlertService>(
            cfg, input, timed_begin, one_run_counters);
        if (!cfg.timing_only) {
            m1_counts = collect_m1<team::TrieUnorderedChildAVLAlertService::M1CounterService>(
                cfg, input, 0);
            memory = collect_memory<team::TrieUnorderedChildAVLAlertService>(input);
        }
    } else {
        median = run_service<team::StlTopicAVLAlertService>(
            cfg, input, timed_begin, one_run_counters);
        if (!cfg.timing_only) {
            m1_counts = collect_m1<team::StlTopicAVLAlertService::M1CounterService>(
                cfg, input, 0);
            memory = collect_memory<team::StlTopicAVLAlertService>(input);
        }
    }

    // Section 4: Write one standardized CSV row.
    kit::CsvWriter csv(cfg.csv_path);
    csv.row({
        cfg.team,
        "alerts",
        cfg.workload,
        cfg.impl,
        op_count,
        cfg.operation,
        cfg.runs,
        median,
        one_run_counters,
        cfg.seed,
        cfg.subscriptions,
        cfg.events,
        cfg.pending_deliveries
    });
    if (!cfg.timing_only) {
        write_m1(cfg, m1_counts);
        write_m5(cfg, memory);
        write_child_index_memory(cfg, memory);
    }

    double ns_per_op = op_count ? median / static_cast<double>(op_count) : 0.0;
    std::cout << cfg.workload << " [" << cfg.impl << "] " << cfg.operation
              << " n=" << op_count << " median_ns=" << median
              << " ns_per_op=" << ns_per_op << '\n';
    return 0;
}