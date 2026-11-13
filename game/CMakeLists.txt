cmake_minimum_required(VERSION 3.22)
project(RoguePlayCore CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

# godot-cpp has no 4.6/4.7 tag. godot-4.2.2-stable does not load in Godot 4.7.
# An extension built against 4.5 loads in later 4.x minors (godot-cpp compatibility note).
include(FetchContent)
FetchContent_Declare(
    godot-cpp
    GIT_REPOSITORY https://github.com/godotengine/godot-cpp.git
    GIT_TAG        godot-4.5-stable
    GIT_SHALLOW    TRUE
)
set(GODOTCPP_ENABLE_TESTING OFF CACHE BOOL "Disable godot-cpp integration tests" FORCE)
FetchContent_MakeAvailable(godot-cpp)

add_library(rules_core STATIC
    src/cpp/rules_core/json.cpp
    src/cpp/rules_core/catalog.cpp
    src/cpp/rules_core/encounter.cpp
    src/cpp/rules_core/rules_state.cpp
    src/cpp/rules_core/run.cpp
)
target_include_directories(rules_core PUBLIC src/cpp)

add_library(rules_io STATIC src/cpp/rules_io/loaders.cpp)
target_link_libraries(rules_io PUBLIC rules_core)

add_library(rogue_play_core SHARED
    src/cpp/bridge/rules_core_bridge.cpp
    src/cpp/register_types.cpp
)
target_link_libraries(rogue_play_core PRIVATE godot::cpp rules_io)

enable_testing()
add_executable(rules_core_tests
    tests/native/rules_core_test.cpp
)
target_link_libraries(rules_core_tests PRIVATE rules_core)
target_compile_definitions(rules_core_tests PRIVATE
    RP_TEST_FIXTURES="${CMAKE_CURRENT_SOURCE_DIR}/tests/native/fixtures"
    RP_SAMPLE_ENCOUNTER="${CMAKE_CURRENT_SOURCE_DIR}/data/encounters/sample_encounter.json"
)
add_test(NAME rules_core_tests COMMAND rules_core_tests)

add_executable(catalog_parts_tests
    tests/native/catalog_parts_test.cpp
)
target_link_libraries(catalog_parts_tests PRIVATE rules_core)
add_test(NAME catalog_parts_tests COMMAND catalog_parts_tests)

add_executable(rp_validate_cards
    tools/validate_cards.cpp
    tools/main.cpp
)
target_link_libraries(rp_validate_cards PRIVATE rules_core)
target_include_directories(rp_validate_cards PRIVATE tools)
target_compile_definitions(rp_validate_cards PRIVATE
    RP_DATA_CARDS_DIR="${CMAKE_CURRENT_SOURCE_DIR}/data/cards"
)

add_executable(rp_validate_cards_tests
    tests/native/validator_test.cpp
    tools/validate_cards.cpp
)
target_link_libraries(rp_validate_cards_tests PRIVATE rules_core)
target_include_directories(rp_validate_cards_tests PRIVATE tools)
target_compile_definitions(rp_validate_cards_tests PRIVATE
    RP_TEST_FIXTURES="${CMAKE_CURRENT_SOURCE_DIR}/tests/native/fixtures"
    RP_DATA_CARDS_DIR="${CMAKE_CURRENT_SOURCE_DIR}/data/cards"
    RP_VALIDATE_CARDS_BIN="$<TARGET_FILE:rp_validate_cards>"
)
add_dependencies(rp_validate_cards_tests rp_validate_cards)
add_test(NAME rp_validate_cards_tests COMMAND rp_validate_cards_tests)

add_executable(rp_validate_assets
    tools/validate_assets.cpp
    tools/validate_assets_main.cpp
)
target_link_libraries(rp_validate_assets PRIVATE rules_core)
target_include_directories(rp_validate_assets PRIVATE tools)
target_compile_definitions(rp_validate_assets PRIVATE
    RP_GAME_DIR="${CMAKE_CURRENT_SOURCE_DIR}"
)

add_executable(rp_validate_assets_tests
    tests/native/assets_test.cpp
    tools/validate_assets.cpp
)
target_link_libraries(rp_validate_assets_tests PRIVATE rules_core)
target_include_directories(rp_validate_assets_tests PRIVATE tools)
target_compile_definitions(rp_validate_assets_tests PRIVATE
    RP_GAME_DIR="${CMAKE_CURRENT_SOURCE_DIR}"
    RP_ASSET_MANIFEST="${CMAKE_CURRENT_SOURCE_DIR}/data/assets/manifest.json"
    RP_VALIDATE_ASSETS_BIN="$<TARGET_FILE:rp_validate_assets>"
)
add_dependencies(rp_validate_assets_tests rp_validate_assets)
add_test(NAME rp_validate_assets_tests COMMAND rp_validate_assets_tests)

add_executable(run_tests
    tests/native/run_test.cpp
)
target_link_libraries(run_tests PRIVATE rules_core)
target_compile_definitions(run_tests PRIVATE
    RP_GAME_DIR="${CMAKE_CURRENT_SOURCE_DIR}"
)
add_test(NAME run_tests COMMAND run_tests)

add_executable(rp_sim
    src/cpp/rp_sim/main.cpp
    src/cpp/rp_sim/sim.cpp
    src/cpp/rp_sim/hook.cpp
    src/cpp/rp_sim/exam.cpp
)
target_link_libraries(rp_sim PRIVATE rules_io)
target_compile_definitions(rp_sim PRIVATE
    RP_DEFAULT_ENCOUNTER="${CMAKE_CURRENT_SOURCE_DIR}/data/encounters/sample_encounter.json"
    RP_DEFAULT_CARDS="${CMAKE_CURRENT_SOURCE_DIR}/data/cards/sample_valid.json"
)

add_executable(rp_sim_tests
    tests/native/rp_sim_test.cpp
    src/cpp/rp_sim/sim.cpp
    src/cpp/rp_sim/hook.cpp
    src/cpp/rp_sim/exam.cpp
)
target_link_libraries(rp_sim_tests PRIVATE rules_io)
target_compile_definitions(rp_sim_tests PRIVATE
    RP_SAMPLE_ENCOUNTER="${CMAKE_CURRENT_SOURCE_DIR}/data/encounters/sample_encounter.json"
    RP_SAMPLE_CARDS="${CMAKE_CURRENT_SOURCE_DIR}/data/cards/sample_valid.json"
    RP_SIM_BIN="$<TARGET_FILE:rp_sim>"
    RP_GAME_DIR="${CMAKE_CURRENT_SOURCE_DIR}"
)
add_dependencies(rp_sim_tests rp_sim)
add_test(NAME rp_sim_tests COMMAND rp_sim_tests)
