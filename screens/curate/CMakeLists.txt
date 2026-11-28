cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_dashboard_curate LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 targets when Qt6 is installed" ON)

# Qt-free C++17 core: all Curate decision logic (sets + catalog modes).
add_library(curate_core STATIC
    curate_model.cpp
)
target_include_directories(curate_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
)
target_compile_options(curate_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
    add_executable(curate_core_tests
        test/curate_core_test.cpp
    )
    target_link_libraries(curate_core_tests PRIVATE curate_core)
    target_compile_options(curate_core_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME curate_core_tests COMMAND curate_core_tests)

    add_executable(curate_live_test
        test/curate_live_test.cpp
    )
    target_link_libraries(curate_live_test PRIVATE curate_core)
    target_compile_options(curate_live_test PRIVATE -Wall -Wextra -Wpedantic)
    if(DEFINED ENV{RP_CURATE_LIVE_PORT})
        add_test(NAME curate_live_test
                 COMMAND curate_live_test --host 127.0.0.1 --port $ENV{RP_CURATE_LIVE_PORT})
    endif()
endif()

if(RP_DASHBOARD_ENABLE_QT)
    find_package(Qt6 COMPONENTS Widgets Network QUIET)
else()
    set(Qt6_FOUND FALSE)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
    add_library(curate_qt STATIC
        curate_screen.cpp
        curate_screen.hpp
        register.cpp
        register.hpp
    )
    set_target_properties(curate_qt PROPERTIES AUTOMOC ON)
    target_link_libraries(curate_qt PUBLIC
    screen_common_qt
        curate_core
        Qt6::Widgets
        Qt6::Network
    )
    if(TARGET dashboard_api)
        target_link_libraries(curate_qt PUBLIC dashboard_api)
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../../core/screen.h")
        target_include_directories(curate_qt PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../..")
    endif()
    target_compile_options(curate_qt PRIVATE -Wall -Wextra -Wpedantic)

    if(BUILD_TESTING)
        add_executable(curate_gui_smoke_test test/curate_gui_smoke_test.cpp)
        target_link_libraries(curate_gui_smoke_test PRIVATE curate_qt)
        target_compile_options(curate_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
        add_test(NAME curate_gui_smoke_test COMMAND curate_gui_smoke_test)
        set_tests_properties(curate_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
    endif()
endif()
