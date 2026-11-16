cmake_minimum_required(VERSION 3.22)
project(RoguePlayCore CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

include("${CMAKE_CURRENT_SOURCE_DIR}/cmake/rp_warnings.cmake")
include("${CMAKE_CURRENT_SOURCE_DIR}/cmake/rp_godot_cpp.cmake")

# Keep test and tool executables at the preset build root. The shared library
# sets its own output directory under game/bin.
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")

enable_testing()
add_subdirectory(src/cpp)
add_subdirectory(tools)
add_subdirectory(tests/native)
