cmake_minimum_required(VERSION 3.22)

# Lore Atlas §7 relationship graph (#265, lane D): Qt-free layout/filter core
# (`atlas_graph_core`) plus the Qt 6 QPainter widget (`atlas_graph_qt`).
# Consumes /lore/index JSON via atlas_shell_core — zero markdown parsing in C++.

add_library(atlas_graph_core STATIC
  atlas_graph_model.cpp
  atlas_graph_model.hpp
  atlas_graph_path.cpp
  atlas_graph_path.hpp
)
target_include_directories(atlas_graph_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/../../../..)
target_link_libraries(atlas_graph_core PUBLIC atlas_shell_core)
target_compile_options(atlas_graph_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(atlas_graph_core_tests test/atlas_graph_core_test.cpp)
  target_link_libraries(atlas_graph_core_tests PRIVATE atlas_graph_core)
  target_compile_options(atlas_graph_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_graph_core_tests COMMAND atlas_graph_core_tests)

  add_executable(atlas_graph_path_core_tests test/atlas_graph_path_core_test.cpp)
  target_link_libraries(atlas_graph_path_core_tests PRIVATE atlas_graph_core)
  target_compile_options(atlas_graph_path_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_graph_path_core_tests COMMAND atlas_graph_path_core_tests)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(atlas_graph_qt STATIC
    atlas_graph_widget.cpp
    atlas_graph_widget.hpp
  )
  set_target_properties(atlas_graph_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(atlas_graph_qt PUBLIC
    atlas_graph_core
    Qt6::Widgets
  )
  target_compile_options(atlas_graph_qt PRIVATE -Wall -Wextra -Wpedantic)

  add_executable(atlas_graph_demo demo_main.cpp)
  target_link_libraries(atlas_graph_demo PRIVATE atlas_graph_qt)
  target_compile_options(atlas_graph_demo PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(atlas_graph_gui_smoke test/atlas_graph_gui_smoke_test.cpp)
    target_link_libraries(atlas_graph_gui_smoke PRIVATE atlas_graph_qt)
    target_compile_options(atlas_graph_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME atlas_graph_gui_smoke COMMAND atlas_graph_gui_smoke)
    set_tests_properties(atlas_graph_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()

# #304: tests/demos isolate LayoutStore via dashboard/testutil/isolated_settings.hpp
if(TARGET screen_common_qt)
  if(TARGET atlas_graph_demo)
    target_link_libraries(atlas_graph_demo PRIVATE screen_common_qt)
  endif()
  if(TARGET atlas_graph_gui_smoke)
    target_link_libraries(atlas_graph_gui_smoke PRIVATE screen_common_qt)
  endif()
endif()
