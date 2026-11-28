cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_dashboard_gallery LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 targets when Qt6 is installed" ON)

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

if(RP_DASHBOARD_ENABLE_QT)
    find_package(Qt6 COMPONENTS Widgets Network QUIET)
else()
    set(Qt6_FOUND FALSE)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
    add_library(gallery_qt STATIC
        gallery_screen.cpp
        gallery_screen.hpp
        register.cpp
        register.hpp
    )
    set_target_properties(gallery_qt PROPERTIES AUTOMOC ON)
    target_link_libraries(gallery_qt PUBLIC
    screen_common_qt
        gallery_core
        Qt6::Widgets
        Qt6::Network
    )
    if(TARGET dashboard_api)
        target_link_libraries(gallery_qt PUBLIC dashboard_api)
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../../core/screen.h")
        target_include_directories(gallery_qt PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../..")
    endif()
    target_compile_options(gallery_qt PRIVATE -Wall -Wextra -Wpedantic)

    if(BUILD_TESTING)
        add_executable(gallery_gui_smoke_test test/gallery_gui_smoke_test.cpp)
        target_link_libraries(gallery_gui_smoke_test PRIVATE gallery_qt)
        target_compile_options(gallery_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
        add_test(NAME gallery_gui_smoke_test COMMAND gallery_gui_smoke_test)
        set_tests_properties(gallery_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
    endif()
endif()
