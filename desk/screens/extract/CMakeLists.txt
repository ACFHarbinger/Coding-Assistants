cmake_minimum_required(VERSION 3.20)
project(rp_desk_extract_side LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Qt-free C++17 core library: compiles & tests without Qt6 installed.
add_library(extract_side_core STATIC
    options/json_util.cpp
    options/options_model.cpp
    export/export_model.cpp
    queue/queue_model.cpp
    recents/recents_model.cpp
    gallery/gallery_model.cpp
)
target_include_directories(extract_side_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
)
target_compile_options(extract_side_core PRIVATE
    -Wall -Wextra -Wpedantic
)

enable_testing()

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

# Qt 6 Widgets layer: enabled automatically when Qt6::Widgets is installed.
find_package(Qt6 COMPONENTS Widgets QUIET)
if(Qt6_FOUND)
    set(CMAKE_AUTOMOC ON)
    add_library(extract_side_qt STATIC
        options/options_panel.cpp
        export/export_panel.cpp
        queue/queue_panel.cpp
        recents/recents_panel.cpp
        gallery/gallery_panel.cpp
        gallery/lightbox_dialog.cpp
    )
    target_link_libraries(extract_side_qt PUBLIC
        extract_side_core
        Qt6::Widgets
    )
    target_compile_options(extract_side_qt PRIVATE -Wall -Wextra -Wpedantic)

    add_executable(extract_side_gui_smoke_test
        test/extract_side_gui_smoke_test.cpp
    )
    target_link_libraries(extract_side_gui_smoke_test PRIVATE extract_side_qt)
    target_compile_options(extract_side_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME extract_side_gui_smoke_test COMMAND extract_side_gui_smoke_test)
else()
    message(STATUS "Qt6::Widgets not found — built extract_side_core + extract_side_core_tests + extract_side_live_test; install qt6-base-dev to build extract_side_qt.")
endif()
