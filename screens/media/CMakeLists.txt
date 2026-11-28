cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_dashboard_media LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 targets when Qt6 is installed" ON)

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

if(RP_DASHBOARD_ENABLE_QT)
    find_package(Qt6 COMPONENTS Widgets Network QUIET)
else()
    set(Qt6_FOUND FALSE)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
    add_library(media_qt STATIC
        media_screen.cpp
        media_screen.hpp
        register.cpp
        register.hpp
    )
    set_target_properties(media_qt PROPERTIES AUTOMOC ON)
    target_link_libraries(media_qt PUBLIC
    screen_common_qt
        media_core
        Qt6::Widgets
        Qt6::Network
    )
    if(TARGET dashboard_api)
        target_link_libraries(media_qt PUBLIC dashboard_api)
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../../core/screen.h")
        target_include_directories(media_qt PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../..")
    endif()
    target_compile_options(media_qt PRIVATE -Wall -Wextra -Wpedantic)

    if(BUILD_TESTING)
        add_executable(media_gui_smoke_test test/media_gui_smoke_test.cpp)
        target_link_libraries(media_gui_smoke_test PRIVATE media_qt)
        target_compile_options(media_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
        add_test(NAME media_gui_smoke_test COMMAND media_gui_smoke_test)
        set_tests_properties(media_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
    endif()
endif()
