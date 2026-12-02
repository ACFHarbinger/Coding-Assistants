cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_workbench LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# Qt-free L0 spec, graph validation, auto-layout, persistence, and L2 config exporter.
add_library(workbench_core STATIC
  workbench_json.cpp
  workbench_json.hpp
  workbench_spec.cpp
  workbench_spec.hpp
  workbench_graph.cpp
  workbench_graph.hpp
)
target_include_directories(workbench_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(workbench_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(workbench_core_tests test/workbench_core_test.cpp)
  target_link_libraries(workbench_core_tests PRIVATE workbench_core)
  target_compile_options(workbench_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME workbench_core_tests COMMAND workbench_core_tests)
endif()

# Qt 6 Widgets node-editor screen (`workbench_qt`).
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(workbench_qt STATIC
    workbench_canvas.cpp
    workbench_canvas.hpp
    workbench_widget.cpp
    workbench_widget.hpp
    register.cpp
    register.hpp
  )
  set_target_properties(workbench_qt PROPERTIES AUTOMOC ON)
  target_include_directories(workbench_qt PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/../../..
  )
  target_link_libraries(workbench_qt PUBLIC
    workbench_core
    Qt6::Widgets
  )
  if(TARGET dashboard_api)
    target_link_libraries(workbench_qt PUBLIC dashboard_api)
    target_compile_definitions(workbench_qt PRIVATE RP_WORKBENCH_HAS_API_CLIENT=1)
  endif()
  target_compile_options(workbench_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(workbench_gui_smoke_test test/workbench_gui_smoke_test.cpp)
    target_link_libraries(workbench_gui_smoke_test PRIVATE
      workbench_qt
      screen_common_qt
      Qt6::Widgets
    )
    target_compile_options(workbench_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME workbench_gui_smoke_test COMMAND workbench_gui_smoke_test)
    set_tests_properties(workbench_gui_smoke_test PROPERTIES
      ENVIRONMENT "QT_QPA_PLATFORM=offscreen"
    )
  endif()
endif()
