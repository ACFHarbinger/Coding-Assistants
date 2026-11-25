cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_desk_media LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

set(MEDIA_CORE_SOURCES
    media_core_model.cpp
)
if(NOT TARGET extract_side_core)
    list(APPEND MEDIA_CORE_SOURCES
        ${CMAKE_CURRENT_SOURCE_DIR}/../extract/options/json_util.cpp
    )
endif()

add_library(media_core STATIC ${MEDIA_CORE_SOURCES})
target_include_directories(media_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/..
)
if(TARGET extract_side_core)
    target_link_libraries(media_core PUBLIC extract_side_core)
endif()
target_compile_options(media_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
    add_executable(media_core_tests test/media_core_test.cpp)
    target_link_libraries(media_core_tests PRIVATE media_core)
    target_compile_options(media_core_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME media_core_tests COMMAND media_core_tests)

    add_executable(media_live_test test/media_live_test.cpp)
    target_link_libraries(media_live_test PRIVATE media_core)
    target_compile_options(media_live_test PRIVATE -Wall -Wextra -Wpedantic)
endif()
