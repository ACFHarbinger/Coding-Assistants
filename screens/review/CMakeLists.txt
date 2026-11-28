cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_dashboard_review LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)

# Qt-free C++17 core: all Review decision logic + minimal JSON.
add_library(review_core STATIC
    review_model.cpp
    meta/meta_model.cpp
)
target_include_directories(review_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
)
target_compile_options(review_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
    add_executable(review_core_tests
        test/review_core_test.cpp
    )
    target_link_libraries(review_core_tests PRIVATE review_core)
    target_compile_options(review_core_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME review_core_tests COMMAND review_core_tests)
endif()

add_executable(meta_core_tests
    test/meta_core_test.cpp
)
target_link_libraries(meta_core_tests PRIVATE review_core)
target_compile_options(meta_core_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME meta_core_tests COMMAND meta_core_tests)

add_executable(compare_core_tests
    test/compare_core_test.cpp
)
target_link_libraries(compare_core_tests PRIVATE review_core)
target_compile_options(compare_core_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME compare_core_tests COMMAND compare_core_tests)

# Live POSIX loopback HTTP integration test (driven against a real local
# control server; see README.md). Registered with ctest only when the runner
# exports RP_REVIEW_LIVE_PORT so a plain `ctest` stays hermetic.
add_executable(review_live_test
    test/review_live_test.cpp
)
target_link_libraries(review_live_test PRIVATE review_core)
target_compile_options(review_live_test PRIVATE -Wall -Wextra -Wpedantic)
if(BUILD_TESTING AND DEFINED ENV{RP_REVIEW_LIVE_PORT})
    add_test(NAME review_live_test
             COMMAND review_live_test --host 127.0.0.1 --port $ENV{RP_REVIEW_LIVE_PORT})
endif()

# Qt 6 Widgets layer: enabled automatically when Qt6 is installed (Widgets +
# Network for the loopback JSON and thumbnail bytes).
if(RP_DASHBOARD_ENABLE_QT)
    find_package(Qt6 COMPONENTS Widgets Network QUIET)
else()
    set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
    set(CMAKE_AUTOMOC ON)

    # Embedded clip playback (#224) reuses the #217 libmpv player. In the
    # integrated dashboard build extract_player_qt already exists; standalone we
    # pull the subproject in ourselves (same "if not already a target" guard
    # pattern the other lanes use).
    set(RP_REVIEW_WITH_PLAYER 0)
    if(NOT TARGET extract_player_qt AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../extract/player/CMakeLists.txt")
        add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/../extract/player" "${CMAKE_BINARY_DIR}/extract_player")
    endif()
    if(TARGET extract_player_qt)
        set(RP_REVIEW_WITH_PLAYER 1)
    endif()

    set(RP_REVIEW_QT_SOURCES
        review_screen.cpp
        meta_panel_widget.cpp
        review_thumb_provider.cpp
    )
    if(RP_REVIEW_WITH_PLAYER)
        list(APPEND RP_REVIEW_QT_SOURCES clip_player_widget.cpp)
    endif()

    add_library(review_qt STATIC
        ${RP_REVIEW_QT_SOURCES}
    )
    set_target_properties(review_qt PROPERTIES AUTOMOC ON)
    target_link_libraries(review_qt PUBLIC
    screen_common_qt
        review_core
        Qt6::Widgets
        Qt6::Network
    )
    if(RP_REVIEW_WITH_PLAYER)
        target_link_libraries(review_qt PUBLIC extract_player_qt)
        target_compile_definitions(review_qt PRIVATE RP_REVIEW_WITH_PLAYER=1)
    endif()
    # Dashboard icon resources (#219): compiled into the widget layer via AUTORCC.
    set(RP_DASHBOARD_ICONS_QRC ${CMAKE_CURRENT_SOURCE_DIR}/../../resources/icons/dashboard_icons.qrc)
    if(EXISTS ${RP_DASHBOARD_ICONS_QRC})
        set_target_properties(review_qt PROPERTIES AUTORCC ON)
        target_sources(review_qt PRIVATE ${RP_DASHBOARD_ICONS_QRC})
    endif()
    if(TARGET dashboard_api)
        target_link_libraries(review_qt PUBLIC dashboard_api)
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../../core/screen.h")
        target_include_directories(review_qt PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../..")
    endif()
    target_compile_options(review_qt PRIVATE -Wall -Wextra -Wpedantic)

    if(BUILD_TESTING)
        add_executable(review_gui_smoke_test
            test/review_gui_smoke_test.cpp
        )
        target_link_libraries(review_gui_smoke_test PRIVATE review_qt)
        if(RP_REVIEW_WITH_PLAYER)
            target_compile_definitions(review_gui_smoke_test PRIVATE RP_REVIEW_WITH_PLAYER=1)
        endif()
        target_compile_options(review_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
        add_test(NAME review_gui_smoke_test COMMAND review_gui_smoke_test)
        set_tests_properties(review_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
    endif()
endif()
