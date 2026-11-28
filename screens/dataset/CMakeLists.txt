cmake_minimum_required(VERSION 3.20)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(rp_dashboard_dataset LANGUAGES CXX)
    set(CMAKE_CXX_STANDARD 17)
    set(CMAKE_CXX_STANDARD_REQUIRED ON)
    set(CMAKE_CXX_EXTENSIONS OFF)
    include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 targets when Qt6 is installed" ON)

# Qt-free C++17 core: Dataset stats parsing + alarm derivations.
add_library(dataset_core STATIC
    dataset_model.cpp
)
target_include_directories(dataset_core PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/../review  # shared minimal JSON header
)
target_compile_options(dataset_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
    add_executable(dataset_core_tests
        test/dataset_core_test.cpp
    )
    target_link_libraries(dataset_core_tests PRIVATE dataset_core)
    target_compile_options(dataset_core_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME dataset_core_tests COMMAND dataset_core_tests)
endif()

if(RP_DASHBOARD_ENABLE_QT)
    find_package(Qt6 COMPONENTS Widgets Network QUIET)
else()
    set(Qt6_FOUND FALSE)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
    add_library(dataset_qt STATIC
        dataset_screen.cpp
        dataset_screen.hpp
        register.cpp
        register.hpp
    )
    set_target_properties(dataset_qt PROPERTIES AUTOMOC ON)
    target_link_libraries(dataset_qt PUBLIC
    screen_common_qt
        dataset_core
        Qt6::Widgets
        Qt6::Network
    )
    if(TARGET dashboard_api)
        target_link_libraries(dataset_qt PUBLIC dashboard_api)
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../../core/screen.h")
        target_include_directories(dataset_qt PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../..")
    endif()
    target_compile_options(dataset_qt PRIVATE -Wall -Wextra -Wpedantic)

    if(BUILD_TESTING)
        add_executable(dataset_gui_smoke_test test/dataset_gui_smoke_test.cpp)
        target_link_libraries(dataset_gui_smoke_test PRIVATE dataset_qt)
        target_compile_options(dataset_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
        add_test(NAME dataset_gui_smoke_test COMMAND dataset_gui_smoke_test)
        set_tests_properties(dataset_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
    endif()
endif()
