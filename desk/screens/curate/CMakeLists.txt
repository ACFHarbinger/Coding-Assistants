cmake_minimum_required(VERSION 3.20)
project(rp_desk_curate LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Qt-free C++17 core: all Curate decision logic (sets + catalog modes).
add_library(curate_core STATIC
    curate_model.cpp
)
target_include_directories(curate_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
)
target_compile_options(curate_core PRIVATE -Wall -Wextra -Wpedantic)

enable_testing()

add_executable(curate_core_tests
    test/curate_core_test.cpp
)
target_link_libraries(curate_core_tests PRIVATE curate_core)
target_compile_options(curate_core_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME curate_core_tests COMMAND curate_core_tests)

# Live POSIX loopback HTTP integration test (driven against a real local
# control server; see README.md). Registered with ctest only when the runner
# exports RP_CURATE_LIVE_PORT so a plain `ctest` stays hermetic.
add_executable(curate_live_test
    test/curate_live_test.cpp
)
target_link_libraries(curate_live_test PRIVATE curate_core)
target_compile_options(curate_live_test PRIVATE -Wall -Wextra -Wpedantic)
if(DEFINED ENV{RP_CURATE_LIVE_PORT})
    add_test(NAME curate_live_test
             COMMAND curate_live_test --host 127.0.0.1 --port $ENV{RP_CURATE_LIVE_PORT})
endif()
