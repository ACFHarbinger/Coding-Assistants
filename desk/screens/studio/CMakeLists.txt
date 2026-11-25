cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_desk_studio LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

set(STUDIO_CORE_SOURCES
    studio_model.cpp
)
if(NOT TARGET extract_side_core)
    list(APPEND STUDIO_CORE_SOURCES
        ${CMAKE_CURRENT_SOURCE_DIR}/../extract/options/json_util.cpp
    )
endif()

add_library(studio_core STATIC ${STUDIO_CORE_SOURCES})
target_include_directories(studio_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/..
)
if(TARGET extract_side_core)
    target_link_libraries(studio_core PUBLIC extract_side_core)
endif()
target_compile_options(studio_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
    add_executable(studio_core_tests test/studio_core_test.cpp)
    target_link_libraries(studio_core_tests PRIVATE studio_core)
    target_compile_options(studio_core_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME studio_core_tests COMMAND studio_core_tests)

    add_executable(studio_live_test test/studio_live_test.cpp)
    target_link_libraries(studio_live_test PRIVATE studio_core)
    target_compile_options(studio_live_test PRIVATE -Wall -Wextra -Wpedantic)
endif()
