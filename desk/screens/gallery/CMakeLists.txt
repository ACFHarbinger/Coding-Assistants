cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_desk_gallery LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

set(GALLERY_CORE_SOURCES
    gallery_core_model.cpp
)
if(NOT TARGET extract_side_core)
    list(APPEND GALLERY_CORE_SOURCES
        ${CMAKE_CURRENT_SOURCE_DIR}/../extract/options/json_util.cpp
    )
endif()

add_library(gallery_core STATIC ${GALLERY_CORE_SOURCES})
target_include_directories(gallery_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/..
)
if(TARGET extract_side_core)
    target_link_libraries(gallery_core PUBLIC extract_side_core)
endif()
target_compile_options(gallery_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
    add_executable(gallery_core_tests test/gallery_core_test.cpp)
    target_link_libraries(gallery_core_tests PRIVATE gallery_core)
    target_compile_options(gallery_core_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME gallery_core_tests COMMAND gallery_core_tests)

    add_executable(gallery_live_test test/gallery_live_test.cpp)
    target_link_libraries(gallery_live_test PRIVATE gallery_core)
    target_compile_options(gallery_live_test PRIVATE -Wall -Wextra -Wpedantic)
endif()
