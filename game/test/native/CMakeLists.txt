add_executable(rules_core_tests rules_core_test.cpp)
target_link_libraries(rules_core_tests PRIVATE rules_core rp_warnings)
target_compile_definitions(rules_core_tests PRIVATE
	RP_TEST_FIXTURES="${CMAKE_CURRENT_SOURCE_DIR}/fixtures"
	RP_SAMPLE_ENCOUNTER="${CMAKE_SOURCE_DIR}/data/encounters/sample_encounter.json"
)
add_test(NAME rules_core_tests COMMAND rules_core_tests)

add_executable(catalog_parts_tests catalog_parts_test.cpp)
target_link_libraries(catalog_parts_tests PRIVATE rules_core rp_warnings)
add_test(NAME catalog_parts_tests COMMAND catalog_parts_tests)

add_executable(rp_validate_cards_tests
	validator_test.cpp
	"${CMAKE_SOURCE_DIR}/tools/validate_cards.cpp"
)
target_link_libraries(rp_validate_cards_tests PRIVATE rules_core rp_warnings)
target_include_directories(rp_validate_cards_tests PRIVATE "${CMAKE_SOURCE_DIR}/tools")
target_compile_definitions(rp_validate_cards_tests PRIVATE
	RP_TEST_FIXTURES="${CMAKE_CURRENT_SOURCE_DIR}/fixtures"
	RP_DATA_CARDS_DIR="${CMAKE_SOURCE_DIR}/data/cards"
	RP_VALIDATE_CARDS_BIN="$<TARGET_FILE:rp_validate_cards>"
)
add_dependencies(rp_validate_cards_tests rp_validate_cards)
add_test(NAME rp_validate_cards_tests COMMAND rp_validate_cards_tests)

add_executable(rp_validate_assets_tests
	assets_test.cpp
	"${CMAKE_SOURCE_DIR}/tools/validate_assets.cpp"
)
target_link_libraries(rp_validate_assets_tests PRIVATE rules_core rp_warnings)
target_include_directories(rp_validate_assets_tests PRIVATE "${CMAKE_SOURCE_DIR}/tools")
target_compile_definitions(rp_validate_assets_tests PRIVATE
	RP_GAME_DIR="${CMAKE_SOURCE_DIR}"
	RP_ASSET_MANIFEST="${CMAKE_SOURCE_DIR}/data/assets/manifest.json"
	RP_VALIDATE_ASSETS_BIN="$<TARGET_FILE:rp_validate_assets>"
)
add_dependencies(rp_validate_assets_tests rp_validate_assets)
add_test(NAME rp_validate_assets_tests COMMAND rp_validate_assets_tests)

add_executable(hub_tests
	hub_test.cpp
	"${CMAKE_SOURCE_DIR}/tools/validate_hub.cpp"
)
target_link_libraries(hub_tests PRIVATE rules_core rp_warnings)
target_include_directories(hub_tests PRIVATE "${CMAKE_SOURCE_DIR}/tools")
target_compile_definitions(hub_tests PRIVATE
	RP_GAME_DIR="${CMAKE_SOURCE_DIR}"
	RP_VALIDATE_HUB_BIN="$<TARGET_FILE:rp_validate_hub>"
)
add_dependencies(hub_tests rp_validate_hub)
add_test(NAME hub_tests COMMAND hub_tests)

add_executable(profile_tests profile_test.cpp)
target_link_libraries(profile_tests PRIVATE rules_core rp_warnings)
add_test(NAME profile_tests COMMAND profile_tests)

add_executable(run_tests run_test.cpp)
target_link_libraries(run_tests PRIVATE rules_core rp_warnings)
target_compile_definitions(run_tests PRIVATE
	RP_GAME_DIR="${CMAKE_SOURCE_DIR}"
)
add_test(NAME run_tests COMMAND run_tests)

add_executable(rp_sim_tests
	rp_sim_test.cpp
	"${CMAKE_SOURCE_DIR}/src/cpp/rp_sim/sim.cpp"
	"${CMAKE_SOURCE_DIR}/src/cpp/rp_sim/hook.cpp"
	"${CMAKE_SOURCE_DIR}/src/cpp/rp_sim/exam.cpp"
	"${CMAKE_SOURCE_DIR}/src/cpp/rp_sim/balance.cpp"
)
target_link_libraries(rp_sim_tests PRIVATE rules_io rp_warnings)
target_compile_definitions(rp_sim_tests PRIVATE
	RP_SAMPLE_ENCOUNTER="${CMAKE_SOURCE_DIR}/data/encounters/sample_encounter.json"
	RP_SAMPLE_CARDS="${CMAKE_SOURCE_DIR}/data/cards/sample_valid.json"
	RP_SIM_BIN="$<TARGET_FILE:rp_sim>"
	RP_GAME_DIR="${CMAKE_SOURCE_DIR}"
)
add_dependencies(rp_sim_tests rp_sim)
add_test(NAME rp_sim_tests COMMAND rp_sim_tests)
