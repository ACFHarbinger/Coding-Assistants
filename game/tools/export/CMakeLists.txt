cmake_minimum_required(VERSION 3.22)
# Isolated release build of rogue_play_core. This file does not fetch or
# build godot-cpp. The export script passes a prebuilt template_release archive.
project(RoguePlayExportRelease CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

set(GAME_DIR "${CMAKE_CURRENT_LIST_DIR}/../..")
set(RP_GODOT_CPP_LIB "" CACHE FILEPATH "Prebuilt libgodot-cpp template_release archive")
set(RP_GODOT_CPP_SRC "" CACHE PATH "godot-cpp source tree (include and gdextension)")
set(RP_GODOT_CPP_GEN "" CACHE PATH "godot-cpp generated headers")

if(NOT EXISTS "${RP_GODOT_CPP_LIB}")
	message(FATAL_ERROR "Release godot-cpp archive does not exist: ${RP_GODOT_CPP_LIB}")
endif()
if(NOT IS_DIRECTORY "${RP_GODOT_CPP_SRC}/include" OR NOT IS_DIRECTORY "${RP_GODOT_CPP_GEN}"
		OR NOT IS_DIRECTORY "${RP_GODOT_CPP_SRC}/gdextension")
	message(FATAL_ERROR "godot-cpp headers are missing under ${RP_GODOT_CPP_SRC} or ${RP_GODOT_CPP_GEN}")
endif()

add_library(godot::cpp STATIC IMPORTED GLOBAL)
set_target_properties(godot::cpp PROPERTIES IMPORTED_LOCATION "${RP_GODOT_CPP_LIB}")
target_include_directories(
	godot::cpp SYSTEM INTERFACE
	"${RP_GODOT_CPP_SRC}/include"
	"${RP_GODOT_CPP_GEN}"
	"${RP_GODOT_CPP_SRC}/gdextension"
)
# template_release: no DEBUG_ENABLED and no HOT_RELOAD_ENABLED.
target_compile_definitions(
	godot::cpp INTERFACE
	GDEXTENSION
	LINUX_ENABLED
	UNIX_ENABLED
	THREADS_ENABLED
)

add_library(rules_core STATIC
	"${GAME_DIR}/src/cpp/rules_core/json.cpp"
	"${GAME_DIR}/src/cpp/rules_core/catalog.cpp"
	"${GAME_DIR}/src/cpp/rules_core/encounter.cpp"
	"${GAME_DIR}/src/cpp/rules_core/rules_state.cpp"
	"${GAME_DIR}/src/cpp/rules_core/run.cpp"
)
target_include_directories(rules_core PUBLIC "${GAME_DIR}/src/cpp")

add_library(rules_io STATIC "${GAME_DIR}/src/cpp/rules_io/loaders.cpp")
target_link_libraries(rules_io PUBLIC rules_core)

add_library(rogue_play_core SHARED
	"${GAME_DIR}/src/cpp/bridge/rules_core_bridge.cpp"
	"${GAME_DIR}/src/cpp/register_types.cpp"
)
target_link_libraries(rogue_play_core PRIVATE godot::cpp rules_io)
