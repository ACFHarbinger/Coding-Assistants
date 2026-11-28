cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_dashboard_extract_side LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)

# Qt-free C++17 core library: compiles & tests without Qt6 installed.
add_library(extract_side_core STATIC
    options/json_util.cpp
    options/options_model.cpp
    export/export_model.cpp
    queue/queue_model.cpp
    recents/recents_model.cpp
    gallery/gallery_model.cpp
    folder/folder_thumb_cache.cpp
    image_cutter/image_cutter_model.cpp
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
endif()

# Live POSIX loopback HTTP integration test binary (driven against a real local control server).
add_executable(extract_side_live_test
    test/extract_side_live_test.cpp
)
target_link_libraries(extract_side_live_test PRIVATE extract_side_core)
target_compile_options(extract_side_live_test PRIVATE -Wall -Wextra -Wpedantic)

# Qt 6 Widgets layer: enabled automatically when Qt6::Widgets is installed.
if(RP_DASHBOARD_ENABLE_QT)
    find_package(Qt6 COMPONENTS Widgets QUIET)
else()
    set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
    add_library(extract_side_qt STATIC
        options/options_panel.cpp
        options/options_panel.hpp
        export/export_panel.cpp
        export/export_panel.hpp
        export/frame_picker_dialog.cpp
        export/frame_picker_dialog.hpp
        queue/queue_panel.cpp
        queue/queue_panel.hpp
        recents/recents_panel.cpp
        recents/recents_panel.hpp
        gallery/gallery_panel.cpp
        gallery/gallery_panel.hpp
        gallery/lightbox_dialog.cpp
        gallery/lightbox_dialog.hpp
        folder/folder_media_grid.cpp
        folder/folder_media_grid.hpp
        image_cutter/image_cutter_panel.cpp
        image_cutter/image_cutter_panel.hpp
    )
    set_target_properties(extract_side_qt PROPERTIES AUTOMOC ON)
    target_link_libraries(extract_side_qt PUBLIC
    screen_common_qt
        extract_side_core
        Qt6::Widgets
    )
    target_compile_options(extract_side_qt PRIVATE -Wall -Wextra -Wpedantic)

    if(BUILD_TESTING)
        add_executable(extract_side_gui_smoke_test
            test/extract_side_gui_smoke_test.cpp
        )
        target_link_libraries(extract_side_gui_smoke_test PRIVATE extract_side_qt)
        target_compile_options(extract_side_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
        add_test(NAME extract_side_gui_smoke_test COMMAND extract_side_gui_smoke_test)
        set_tests_properties(extract_side_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
    endif()
else()
    message(STATUS "Qt6::Widgets not found or disabled — built extract_side_core + extract_side_core_tests + extract_side_live_test.")
endif()
