add_library(rules_core STATIC
	rules_core/json.cpp
	rules_core/catalog.cpp
	rules_core/encounter.cpp
	rules_core/rules_state.cpp
	rules_core/run.cpp
	rules_core/profile.cpp
	rules_core/hub.cpp
	rules_core/payout.cpp
)
target_include_directories(rules_core PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(rules_core PUBLIC rp_warnings)

add_library(rules_io STATIC rules_io/loaders.cpp)
target_link_libraries(rules_io PUBLIC rules_core)

add_library(rogue_play_core SHARED
	bridge/rules_core_bridge.cpp
	register_types.cpp
)
target_link_libraries(rogue_play_core PRIVATE godot::cpp rules_io rp_warnings)
set_target_properties(rogue_play_core PROPERTIES
	PREFIX "lib"
	OUTPUT_NAME "rogue_play_core${RP_GODOTCPP_SUFFIX}"
	# $<1:> keeps multi-config generators from appending a per-config subdirectory.
	LIBRARY_OUTPUT_DIRECTORY "$<1:${CMAKE_SOURCE_DIR}/bin>"
	RUNTIME_OUTPUT_DIRECTORY "$<1:${CMAKE_SOURCE_DIR}/bin>"
)

add_executable(rp_sim
	rp_sim/main.cpp
	rp_sim/sim.cpp
	rp_sim/hook.cpp
	rp_sim/exam.cpp
	rp_sim/balance.cpp
)
target_link_libraries(rp_sim PRIVATE rules_io rp_warnings)
target_compile_definitions(rp_sim PRIVATE
	RP_DEFAULT_ENCOUNTER="${CMAKE_SOURCE_DIR}/data/encounters/sample_encounter.json"
	RP_DEFAULT_CARDS="${CMAKE_SOURCE_DIR}/data/cards/sample_valid.json"
	RP_DEFAULT_PROFILES="${CMAKE_SOURCE_DIR}/data/profiles/presets"
)
