BUILD_DIR ?= build
M3_HASH_RUN_DIR ?= benchmarks/results/$(shell date +%F)_m3_trie-child-index_after-dup-optimization
ifeq ($(shell command -v cmake 2>/dev/null),)
CMAKE ?= /Applications/CMake.app/Contents/bin/cmake
else
CMAKE ?= cmake
endif

.PHONY: build test bench bench-m3-hashtable clean

build:
	$(CMAKE) -S . -B $(BUILD_DIR) -DCMAKE_BUILD_TYPE=Release
	$(CMAKE) --build $(BUILD_DIR)

test: build
	./$(BUILD_DIR)/tests

bench: build
	$(CMAKE) --build $(BUILD_DIR) --target generate_workloads workload_m3_w1_100k workload_m3_w2_100k workload_m3_w3_100k workload_m4_100k workload_m4_topic_100k workload_m4_inbox_100k workload_m4_scheduler_100k workload_pending_100k
	@mkdir -p benchmarks/raw_csv
	@rm -f benchmarks/raw_csv/results.csv benchmarks/raw_csv/m1_operations.csv benchmarks/raw_csv/m5_memory.csv benchmarks/raw_csv/machine.csv
	@for workload in W1 W2 W3; do \
		for size in 1k 10k 100k 1m; do \
			case "$$size" in 1k) subs=1000 ;; 10k) subs=10000 ;; 100k) subs=100000 ;; 1m) subs=1000000 ;; esac; \
			events=1000; \
			./$(BUILD_DIR)/benchmark_harness --quiet --team team --workload $$workload --impl main --input workloads/m2_fixed_$$(echo $$workload | tr A-Z a-z)_$$size.txt --csv benchmarks/raw_csv/results.csv --runs 5 --op events --timing-only --seed 42 --subscriptions $$subs --events $$events >/dev/null || exit 1; \
		done; \
	done
	@for workload in W1 W2 W3; do \
		for impl in main trie_sorted trie_stl_price stl_topic_avl alt stl; do \
			./$(BUILD_DIR)/benchmark_harness --quiet --team team --workload $$workload --impl $$impl --input workloads/m3_$$(echo $$workload | tr A-Z a-z)_100k.txt --csv benchmarks/raw_csv/results.csv --runs 5 --op replay --seed 42 --subscriptions 100000 --events 10000 >/dev/null || exit 1; \
		done; \
	done
	@for workload in M4_PRICE M4_TOPIC M4_INBOX M4_SCHEDULER PENDING; do \
		for impl in main trie_sorted trie_stl_price stl_topic_avl alt stl; do \
			if [ "$$workload" = PENDING ]; then input=workloads/pending_100k.txt; events=2; pending=100000; else case "$$workload" in M4_PRICE) input=workloads/m4_price_100k.txt ;; M4_TOPIC) input=workloads/m4_topic_100k.txt ;; M4_INBOX) input=workloads/m4_inbox_100k.txt ;; M4_SCHEDULER) input=workloads/m4_scheduler_100k.txt ;; esac; events=10000; pending=0; fi; \
			./$(BUILD_DIR)/benchmark_harness --quiet --team team --workload $$workload --impl $$impl --input $$input --csv benchmarks/raw_csv/results.csv --runs 5 --op events --seed 42 --subscriptions 100000 --events $$events --pending-deliveries $$pending >/dev/null || exit 1; \
		done; \
	done
	python3 benchmarks/plot_metrics.py
	python3 benchmarks/organize_results.py --validate-only
	python3 benchmarks/organize_results.py

bench-m3-hashtable: build
	@for workload in W1 W2 W3; do \
		input=workloads/m3_$$(echo $$workload | tr A-Z a-z)_100k.txt; \
		test -f "$$input" || { echo "missing M3 input: $$input" >&2; exit 1; }; \
	done
	@test ! -e "$(M3_HASH_RUN_DIR)" || { echo "results directory already exists: $(M3_HASH_RUN_DIR)" >&2; exit 1; }
	@mkdir -p "$(M3_HASH_RUN_DIR)"
	@for workload in W1 W2 W3; do \
		input=workloads/m3_$$(echo $$workload | tr A-Z a-z)_100k.txt; \
		for impl in main trie_unordered_child; do \
			./$(BUILD_DIR)/benchmark_harness --quiet --team team --workload $$workload --impl $$impl --input $$input --csv "$(M3_HASH_RUN_DIR)/all-results.csv" --runs 5 --op replay --timing-only --seed 42 --subscriptions 100000 --events 10000 >/dev/null || exit 1; \
		done; \
	done
	python3 benchmarks/plot_m3_hash_table.py --input "$(M3_HASH_RUN_DIR)/all-results.csv" --output-dir "$(M3_HASH_RUN_DIR)" --trie-change "addSubscription now appends directly instead of scanning the node subscriber vector for a duplicate pointer."

clean:
	rm -rf $(BUILD_DIR)
