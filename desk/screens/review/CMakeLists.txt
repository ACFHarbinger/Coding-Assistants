cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_desk_review LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

option(RP_DESK_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)

# Qt-free C++17 core: all Review decision logic + minimal JSON.
add_library(review_core STATIC
    review_model.cpp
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
if(RP_DESK_ENABLE_QT)
    find_package(Qt6 COMPONENTS Widgets Network QUIET)
else()
    set(Qt6_FOUND FALSE)
endif()
if(RP_DESK_ENABLE_QT AND Qt6_FOUND)
    add_library(review_qt STATIC
        review_screen.cpp
        review_screen.hpp
    )
    set_target_properties(review_qt PROPERTIES AUTOMOC ON)
    target_link_libraries(review_qt PUBLIC
        review_core
        Qt6::Widgets
        Qt6::Network
    )
    # Desk icon resources (#219): compiled into the widget layer via AUTORCC.
    set(RP_DESK_ICONS_QRC ${CMAKE_CURRENT_SOURCE_DIR}/../../resources/icons/desk_icons.qrc)
    if(EXISTS ${RP_DESK_ICONS_QRC})
        set_target_properties(review_qt PROPERTIES AUTORCC ON)
        target_sources(review_qt PRIVATE ${RP_DESK_ICONS_QRC})
    endif()
    if(TARGET desk_api)
        target_link_libraries(review_qt PUBLIC desk_api)
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../../core/screen.h")
        target_include_directories(review_qt PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../..")
    endif()
    target_compile_options(review_qt PRIVATE -Wall -Wextra -Wpedantic)

    if(BUILD_TESTING)
        add_executable(review_gui_smoke_test
            test/review_gui_smoke_test.cpp
        )
        target_link_libraries(review_gui_smoke_test PRIVATE review_qt)
        target_compile_options(review_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
        add_test(NAME review_gui_smoke_test COMMAND review_gui_smoke_test)
        set_tests_properties(review_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
    endif()
endif()
