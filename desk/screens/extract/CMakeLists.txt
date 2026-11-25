cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_desk_extract_side LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

# Qt-free C++17 core library: compiles & tests without Qt6 installed.
add_library(extract_side_core STATIC
    options/json_util.cpp
    options/options_model.cpp
    export/export_model.cpp
    queue/queue_model.cpp
    recents/recents_model.cpp
    gallery/gallery_model.cpp
    extract_screen_session.cpp
)
target_include_directories(extract_side_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
)
target_compile_options(extract_side_core PRIVATE
    -Wall -Wextra -Wpedantic
)

if(BUILD_TESTING)
    add_executable(extract_side_core_tests
        test/extract_side_core_test.cpp
    )
    target_link_libraries(extract_side_core_tests PRIVATE extract_side_core)
    target_compile_options(extract_side_core_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME extract_side_core_tests COMMAND extract_side_core_tests)

    # Live POSIX loopback HTTP integration test binary (driven against a real local control server).
    add_executable(extract_side_live_test
        test/extract_side_live_test.cpp
    )
    target_link_libraries(extract_side_live_test PRIVATE extract_side_core)
    target_compile_options(extract_side_live_test PRIVATE -Wall -Wextra -Wpedantic)
endif()

# Qt 6 Widgets layer: enabled automatically when Qt6::Widgets is installed.
find_package(Qt6 COMPONENTS Widgets OpenGLWidgets Network QUIET)
if(Qt6_FOUND)
    add_library(extract_side_qt STATIC
        options/options_panel.cpp
        options/options_panel.hpp
        export/export_panel.cpp
        export/export_panel.hpp
        queue/queue_panel.cpp
        queue/queue_panel.hpp
        recents/recents_panel.cpp
        recents/recents_panel.hpp
        gallery/gallery_panel.cpp
        gallery/gallery_panel.hpp
        gallery/lightbox_dialog.cpp
        gallery/lightbox_dialog.hpp
    )
    set_target_properties(extract_side_qt PROPERTIES AUTOMOC ON)
    target_link_libraries(extract_side_qt PUBLIC
        extract_side_core
        Qt6::Widgets
    )
    target_compile_options(extract_side_qt PRIVATE -Wall -Wextra -Wpedantic)

    # Pull in #217 Extract player if not already added by top-level desk/CMakeLists.txt.
    if(NOT TARGET extract_player_qt AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/player/CMakeLists.txt")
        add_subdirectory(player)
    endif()

    if(TARGET extract_player_qt)
        add_library(extract_screen_qt STATIC
            extract_screen.cpp
            extract_screen.hpp
            register.cpp
        )
        set_target_properties(extract_screen_qt PROPERTIES AUTOMOC ON)
        target_link_libraries(extract_screen_qt PUBLIC
            extract_side_qt
            extract_player_qt
            Qt6::Widgets
        )
        if(TARGET desk_api)
            target_link_libraries(extract_screen_qt PUBLIC desk_api)
        elseif(TARGET desk_core)
            target_link_libraries(extract_screen_qt PUBLIC desk_core)
        elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../../core/screen.h")
            # Standalone build alongside desk/core: compile settings_store.cpp for Screen::attach persistence
            target_include_directories(extract_screen_qt PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../..")
            target_sources(extract_screen_qt PRIVATE
                "${CMAKE_CURRENT_SOURCE_DIR}/../../core/settings_store.cpp"
                "${CMAKE_CURRENT_SOURCE_DIR}/../../core/api/api_client.cpp"
                "${CMAKE_CURRENT_SOURCE_DIR}/../../core/api/api_client.hpp"
                "${CMAKE_CURRENT_SOURCE_DIR}/../../core/auth.cpp"
                "${CMAKE_CURRENT_SOURCE_DIR}/../../core/url_policy.cpp"
            )
            target_link_libraries(extract_screen_qt PUBLIC Qt6::Network)
        endif()
        target_compile_options(extract_screen_qt PRIVATE -Wall -Wextra -Wpedantic)
    endif()

    if(BUILD_TESTING)
        add_executable(extract_side_gui_smoke_test
            test/extract_side_gui_smoke_test.cpp
        )
        target_link_libraries(extract_side_gui_smoke_test PRIVATE extract_side_qt)
        target_compile_options(extract_side_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
        add_test(NAME extract_side_gui_smoke_test COMMAND extract_side_gui_smoke_test)
        set_tests_properties(extract_side_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")

        if(TARGET extract_screen_qt)
            add_executable(extract_screen_gui_smoke_test
                test/extract_screen_gui_smoke_test.cpp
            )
            target_link_libraries(extract_screen_gui_smoke_test PRIVATE extract_screen_qt)
            target_compile_options(extract_screen_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
            add_test(NAME extract_screen_gui_smoke_test COMMAND extract_screen_gui_smoke_test)
            set_tests_properties(extract_screen_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
        endif()
    endif()
else()
    message(STATUS "Qt6::Widgets not found — built extract_side_core + extract_side_core_tests + extract_side_live_test; install qt6-base-dev to build extract_side_qt / extract_screen_qt.")
endif()
