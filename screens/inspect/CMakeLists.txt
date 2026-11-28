cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_dashboard_inspect LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 targets when Qt6 is installed" ON)

# Qt-free C++17 core: Inspect hashes, view math, pixel probes and image metrics.
add_library(inspect_core STATIC
    inspect_model.cpp
)
target_include_directories(inspect_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
)
target_compile_options(inspect_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
    add_executable(inspect_core_tests
        test/inspect_core_test.cpp
    )
    target_link_libraries(inspect_core_tests PRIVATE inspect_core)
    target_compile_options(inspect_core_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME inspect_core_tests COMMAND inspect_core_tests)
endif()

if(RP_DASHBOARD_ENABLE_QT)
    find_package(Qt6 COMPONENTS Widgets Network QUIET)
else()
    set(Qt6_FOUND FALSE)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
    add_library(inspect_qt STATIC
        inspect_screen.cpp
        inspect_screen.hpp
        register.cpp
        register.hpp
    )
    set_target_properties(inspect_qt PROPERTIES AUTOMOC ON)
    target_link_libraries(inspect_qt PUBLIC
    screen_common_qt
        inspect_core
        Qt6::Widgets
        Qt6::Network
    )
    if(TARGET dashboard_api)
        target_link_libraries(inspect_qt PUBLIC dashboard_api)
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../../core/screen.h")
        target_include_directories(inspect_qt PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../..")
    endif()
    target_compile_options(inspect_qt PRIVATE -Wall -Wextra -Wpedantic)

    if(BUILD_TESTING)
        add_executable(inspect_gui_smoke_test test/inspect_gui_smoke_test.cpp)
        target_link_libraries(inspect_gui_smoke_test PRIVATE inspect_qt)
        target_compile_options(inspect_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
        add_test(NAME inspect_gui_smoke_test COMMAND inspect_gui_smoke_test)
        set_tests_properties(inspect_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
    endif()
endif()
