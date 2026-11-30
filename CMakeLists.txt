cmake_minimum_required(VERSION 3.16)
project(ds_team_project CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Benchmarks must use an optimized build. Release is the default.
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()
set(CMAKE_CXX_FLAGS_RELEASE "-O2 -Wall -Wextra")

add_compile_options(-Wall -Wextra)

# -DSANITIZE=ON builds everything with AddressSanitizer and UBSan.
option(SANITIZE "Build with AddressSanitizer and UndefinedBehaviorSanitizer" OFF)
if(SANITIZE)
  add_compile_options(-fsanitize=address,undefined -fno-omit-frame-pointer -g)
  add_link_options(-fsanitize=address,undefined)
endif()

# -DCOUNTERS=OFF compiles every KIT_COUNT(...) away, for timing without counter overhead.
option(COUNTERS "Enable operation counters" ON)
if(COUNTERS)
  add_compile_definitions(KIT_COUNTERS_ENABLED=1)
else()
  add_compile_definitions(KIT_COUNTERS_ENABLED=0)
endif()

# Record the build flags so every benchmark CSV row says how it was built.
string(TOUPPER "${CMAKE_BUILD_TYPE}" _bt)
add_compile_definitions(KIT_BUILD_FLAGS="${CMAKE_BUILD_TYPE} ${CMAKE_CXX_FLAGS_${_bt}} sanitize=${SANITIZE} counters=${COUNTERS}")

include_directories(include third_party)

# Your application: every .cpp in src/ except test files. main.cpp must exist.
file(GLOB APP_SOURCES CONFIGURE_DEPENDS src/*.cpp)
if(APP_SOURCES)
  add_executable(app ${APP_SOURCES})
endif()

# Unit tests: every .cpp in tests/. Your headers live in include/ so tests can use them.
file(GLOB TEST_SOURCES CONFIGURE_DEPENDS tests/*.cpp)
add_executable(tests ${TEST_SOURCES})

# Workload generators.
add_executable(gen_orderbook tools/gen_orderbook.cpp)
add_executable(gen_alerts tools/gen_alerts.cpp)
add_executable(benchmark_harness benchmarks/harness.cpp)
add_executable(benchmark_generator benchmarks/generator.cpp)

# Generate alert workload files on demand. The sizes and seeds match
# benchmarks/seeds.txt; no workload data is generated during a normal build.
set(ALERT_WORKLOAD_DIR "${CMAKE_CURRENT_SOURCE_DIR}/workloads")

function(add_alert_workload_target target_name workload subs events seed filename)
  set(output "${ALERT_WORKLOAD_DIR}/${filename}")
  add_custom_command(
    OUTPUT "${output}"
    COMMAND $<TARGET_FILE:gen_alerts>
            --workload "${workload}"
            --subs "${subs}"
            --events "${events}"
            --seed "${seed}"
            --output "${output}"
    DEPENDS gen_alerts
    COMMENT "Generating ${workload} workload: ${filename}"
    VERBATIM
  )
  add_custom_target(${target_name} DEPENDS "${output}")
endfunction()

add_alert_workload_target(workload_w1_1k W1 1000 1000 42 m2_fixed_w1_1k.txt)
add_alert_workload_target(workload_w1_10k W1 10000 1000 42 m2_fixed_w1_10k.txt)
add_alert_workload_target(workload_w1_100k W1 100000 1000 42 m2_fixed_w1_100k.txt)
add_alert_workload_target(workload_w1_1m W1 1000000 1000 42 m2_fixed_w1_1m.txt)
add_alert_workload_target(workload_w2_1k W2 1000 1000 42 m2_fixed_w2_1k.txt)
add_alert_workload_target(workload_w2_10k W2 10000 1000 42 m2_fixed_w2_10k.txt)
add_alert_workload_target(workload_w2_100k W2 100000 1000 42 m2_fixed_w2_100k.txt)
add_alert_workload_target(workload_w2_1m W2 1000000 1000 42 m2_fixed_w2_1m.txt)
add_alert_workload_target(workload_w3_1k W3 1000 1000 42 m2_fixed_w3_1k.txt)
add_alert_workload_target(workload_w3_10k W3 10000 1000 42 m2_fixed_w3_10k.txt)
add_alert_workload_target(workload_w3_100k W3 100000 1000 42 m2_fixed_w3_100k.txt)
add_alert_workload_target(workload_w3_1m W3 1000000 1000 42 m2_fixed_w3_1m.txt)
add_alert_workload_target(workload_m3_w1_100k W1 100000 10000 42 m3_w1_100k.txt)
add_alert_workload_target(workload_m3_w2_100k W2 100000 10000 42 m3_w2_100k.txt)
add_alert_workload_target(workload_m3_w3_100k W3 100000 10000 42 m3_w3_100k.txt)

add_custom_target(generate_workloads)
add_dependencies(generate_workloads
  workload_w1_1k
  workload_w1_10k
  workload_w1_100k
  workload_w1_1m
  workload_w2_1k
  workload_w2_10k
  workload_w2_100k
  workload_w2_1m
  workload_w3_1k
  workload_w3_10k
  workload_w3_100k
  workload_w3_1m
)

add_custom_target(workload_m4_100k
  COMMAND $<TARGET_FILE:benchmark_generator>
          --workload M4_PRICE --subs 100000 --events 10000 --seed 42
          --output "${ALERT_WORKLOAD_DIR}/m4_price_100k.txt"
  DEPENDS benchmark_generator
  COMMENT "Generating M4 descending-price worst-case workload"
  VERBATIM
)

add_custom_target(workload_m4_topic_100k
  COMMAND $<TARGET_FILE:benchmark_generator>
          --workload M4_TOPIC --subs 100000 --events 10000 --seed 42
          --output "${ALERT_WORKLOAD_DIR}/m4_topic_100k.txt"
  DEPENDS benchmark_generator
  COMMENT "Generating M4 crowded-topic worst-case workload"
  VERBATIM
)

add_custom_target(workload_m4_inbox_100k
  COMMAND $<TARGET_FILE:benchmark_generator>
          --workload M4_INBOX --subs 100000 --events 10000 --seed 42
          --output "${ALERT_WORKLOAD_DIR}/m4_inbox_100k.txt"
  DEPENDS benchmark_generator
  COMMENT "Generating M4 inbox worst-case workload"
  VERBATIM
)

add_custom_target(workload_m4_scheduler_100k
  COMMAND $<TARGET_FILE:benchmark_generator>
          --workload M4_SCHEDULER --subs 100000 --events 10000 --seed 42
          --output "${ALERT_WORKLOAD_DIR}/m4_scheduler_100k.txt"
  DEPENDS benchmark_generator
  COMMENT "Generating M4 scheduler worst-case workload"
  VERBATIM
)

add_custom_target(workload_pending_100k
  COMMAND $<TARGET_FILE:benchmark_generator>
          --workload PENDING --subs 100000 --events 2 --seed 42
          --output "${ALERT_WORKLOAD_DIR}/pending_100k.txt"
  DEPENDS benchmark_generator
  COMMENT "Generating 100k pending-delivery workload"
  VERBATIM
)

enable_testing()
add_test(NAME unit_tests COMMAND tests)
set_tests_properties(unit_tests PROPERTIES WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}")
