# Dependency provider for local CI replays that already have a godot-cpp archive.
# Registers nothing unless CMake is given this file via CMAKE_PROJECT_TOP_LEVEL_INCLUDES.
# Reads:
#   RP_GODOT_CPP_SRC    godot-cpp source tree
#   RP_GODOT_CPP_GEN    generated headers (gen/include)
#   RP_GODOT_CPP_LIB    libgodot-cpp*.a
#   RP_GODOTCPP_SUFFIX  output suffix, including the leading dot
function(rp_reuse_godot_cpp method dep_name)
	if(NOT dep_name STREQUAL "godot-cpp")
		return()
	endif()
	set(src "$ENV{RP_GODOT_CPP_SRC}")
	set(gen "$ENV{RP_GODOT_CPP_GEN}")
	set(lib "$ENV{RP_GODOT_CPP_LIB}")
	set(suffix "$ENV{RP_GODOTCPP_SUFFIX}")
	if(NOT EXISTS "${lib}")
		message(FATAL_ERROR "godot-cpp library does not exist: ${lib}")
	endif()
	if(suffix STREQUAL "")
		message(FATAL_ERROR "RP_GODOTCPP_SUFFIX is empty; refusing an unsuffixed godot-cpp archive")
	endif()
	add_library(godot-cpp STATIC IMPORTED GLOBAL)
	add_library(godot::cpp ALIAS godot-cpp)
	set_target_properties(godot-cpp PROPERTIES
		IMPORTED_LOCATION "${lib}"
		GODOTCPP_SUFFIX "${suffix}"
	)
	target_include_directories(
		godot-cpp SYSTEM BEFORE INTERFACE
		"${src}/include"
		"${gen}"
		"${src}/gdextension"
	)
	set(rp_defs GDEXTENSION LINUX_ENABLED UNIX_ENABLED THREADS_ENABLED)
	if(suffix MATCHES "template_debug")
		list(APPEND rp_defs DEBUG_ENABLED HOT_RELOAD_ENABLED)
	endif()
	target_compile_definitions(godot-cpp INTERFACE ${rp_defs})
	FetchContent_SetPopulated(godot-cpp SOURCE_DIR "${src}" BINARY_DIR "${src}")
endfunction()

cmake_language(
	SET_DEPENDENCY_PROVIDER rp_reuse_godot_cpp
	SUPPORTED_METHODS FETCHCONTENT_MAKEAVAILABLE_SERIAL
)
