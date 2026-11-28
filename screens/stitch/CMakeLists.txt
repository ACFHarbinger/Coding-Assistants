cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_dashboard_stitch LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)

# Qt-free C++17 core library (reuses json_util from dashboard/screens/extract/options).
set(STITCH_CORE_SOURCES
    stitch_model.cpp
    workspace_model.cpp
)
if(NOT TARGET extract_side_core)
    list(APPEND STITCH_CORE_SOURCES
        ${CMAKE_CURRENT_SOURCE_DIR}/../extract/options/json_util.cpp
    )
endif()

add_library(stitch_core STATIC ${STITCH_CORE_SOURCES})
target_include_directories(stitch_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/..
)
if(TARGET extract_side_core)
    target_link_libraries(stitch_core PUBLIC extract_side_core)
endif()
target_compile_options(stitch_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
    add_executable(stitch_core_tests
        test/stitch_core_test.cpp
    )
    target_link_libraries(stitch_core_tests PRIVATE stitch_core)
    target_compile_options(stitch_core_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME stitch_core_tests COMMAND stitch_core_tests)
endif()

# Live POSIX loopback HTTP integration test binary (driven against a real local control server).
add_executable(stitch_live_test
    test/stitch_live_test.cpp
)
target_link_libraries(stitch_live_test PRIVATE stitch_core)
target_compile_options(stitch_live_test PRIVATE -Wall -Wextra -Wpedantic)

# Qt 6 Widgets layer: enabled automatically when Qt6::Widgets is installed.
if(RP_DASHBOARD_ENABLE_QT)
    find_package(Qt6 COMPONENTS Widgets Network QUIET)
else()
    set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
    add_library(stitch_qt STATIC
        stitch_screen.cpp
        stitch_screen.hpp
        workspace_screen.cpp
        workspace_screen.hpp
    )
    set_target_properties(stitch_qt PROPERTIES AUTOMOC ON)
    target_link_libraries(stitch_qt PUBLIC
    screen_common_qt
        stitch_core
        Qt6::Widgets
        Qt6::Network
    )
    if(TARGET dashboard_api)
        target_link_libraries(stitch_qt PUBLIC dashboard_api)
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../../core/screen.h")
        target_include_directories(stitch_qt PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../..")
    endif()
    target_compile_options(stitch_qt PRIVATE -Wall -Wextra -Wpedantic)

    if(BUILD_TESTING)
        add_executable(stitch_gui_smoke_test
            test/stitch_gui_smoke_test.cpp
        )
        target_link_libraries(stitch_gui_smoke_test PRIVATE stitch_qt)
        target_compile_options(stitch_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
        add_test(NAME stitch_gui_smoke_test COMMAND stitch_gui_smoke_test)
        set_tests_properties(stitch_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
    endif()
else()
    message(STATUS "Qt6::Widgets not found or disabled — built stitch_core + stitch_core_tests + stitch_live_test.")
endif()
