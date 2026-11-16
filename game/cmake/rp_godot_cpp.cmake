# godot-cpp 10.0.0-stable (2026-09-15), commit 507ed9d840c01a3c5b2a39af8bb4000bfac30bf5.
# That tag ships extension_api-4-7.json. GIT_TAG is the commit, not the tag
# name, so moving the tag cannot move the pin. GIT_SHALLOW is left off: a
# shallow clone cannot fetch an arbitrary commit.
#
# Offline configure (no clone):
#   -DFETCHCONTENT_SOURCE_DIR_GODOT_CPP=/path/to/godot-cpp
# CMake uppercases the FetchContent name and replaces the hyphen with an
# underscore. FETCHCONTENT_SOURCE_DIR_GODOT-CPP is not a valid CMake variable.

set(RP_GODOTCPP_GIT_TAG "507ed9d840c01a3c5b2a39af8bb4000bfac30bf5")

set(RP_GODOT_TARGET "" CACHE STRING
	"godot-cpp target (template_debug or template_release). Empty follows CMAKE_BUILD_TYPE: Release and MinSizeRel select template_release; every other build type, including Debug and RelWithDebInfo, selects template_debug.")
set_property(CACHE RP_GODOT_TARGET PROPERTY STRINGS "" template_debug template_release)

set(_rp_godot_target "${RP_GODOT_TARGET}")
if(_rp_godot_target STREQUAL "")
	if(CMAKE_BUILD_TYPE STREQUAL "Release" OR CMAKE_BUILD_TYPE STREQUAL "MinSizeRel")
		set(_rp_godot_target "template_release")
	else()
		set(_rp_godot_target "template_debug")
	endif()
endif()
if(NOT _rp_godot_target MATCHES "^(template_debug|template_release)$")
	message(FATAL_ERROR
		"RP_GODOT_TARGET must be template_debug or template_release (got '${_rp_godot_target}').")
endif()

# godot-cpp reads these as cache variables inside its own project() call.
set(GODOTCPP_TARGET "${_rp_godot_target}" CACHE STRING "godot-cpp build target" FORCE)
set(GODOTCPP_API_VERSION "4.7" CACHE STRING "Godot API JSON shipped with godot-cpp" FORCE)
set(GODOTCPP_ENABLE_TESTING OFF CACHE BOOL "Disable godot-cpp integration tests" FORCE)
if(NOT DEFINED CACHE{GODOTCPP_SYSTEM_HEADERS})
	set(GODOTCPP_SYSTEM_HEADERS ON CACHE BOOL
		"Expose godot-cpp headers as SYSTEM so project -Werror does not apply to them")
endif()
# reloadable=true in rogue_play_core.gdextension requires HOT_RELOAD_ENABLED on
# the editor library. Release exports leave it off (and can static-link libstdc++).
if(_rp_godot_target STREQUAL "template_debug")
	set(GODOTCPP_USE_HOT_RELOAD ON CACHE BOOL "godot-cpp hot-reload accounting" FORCE)
else()
	set(GODOTCPP_USE_HOT_RELOAD OFF CACHE BOOL "godot-cpp hot-reload accounting" FORCE)
endif()

message(STATUS "godot-cpp ${RP_GODOTCPP_GIT_TAG} API ${GODOTCPP_API_VERSION} target ${_rp_godot_target}")

include(FetchContent)
FetchContent_Declare(
	godot-cpp
	GIT_REPOSITORY https://github.com/godotengine/godot-cpp.git
	GIT_TAG        ${RP_GODOTCPP_GIT_TAG}
)
FetchContent_MakeAvailable(godot-cpp)

if(NOT TARGET godot-cpp)
	message(FATAL_ERROR "godot-cpp did not produce a godot-cpp target")
endif()
get_target_property(RP_GODOTCPP_SUFFIX godot-cpp GODOTCPP_SUFFIX)
if(RP_GODOTCPP_SUFFIX STREQUAL "" OR RP_GODOTCPP_SUFFIX STREQUAL "RP_GODOTCPP_SUFFIX-NOTFOUND")
	message(FATAL_ERROR "godot-cpp did not publish the GODOTCPP_SUFFIX target property")
endif()
set(RP_RESOLVED_GODOT_TARGET "${_rp_godot_target}")
