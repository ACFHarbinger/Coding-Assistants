cmake_minimum_required(VERSION 3.20)
project(rp_desk_inspect LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Qt-free C++17 core: Inspect hashes, view math, pixel probes and image metrics.
add_library(inspect_core STATIC
    inspect_model.cpp
)
target_include_directories(inspect_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
)
target_compile_options(inspect_core PRIVATE -Wall -Wextra -Wpedantic)

enable_testing()

add_executable(inspect_core_tests
    test/inspect_core_test.cpp
)
target_link_libraries(inspect_core_tests PRIVATE inspect_core)
target_compile_options(inspect_core_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME inspect_core_tests COMMAND inspect_core_tests)
