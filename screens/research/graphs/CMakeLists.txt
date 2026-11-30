cmake_minimum_required(VERSION 3.22)

# Research / Graphs: ComfyUI API-format workflow viewer/editor.
# Qt-free core (`research_graphs_core`: JSON, parse, validate, layout, edit,
# diff) plus the Qt 6 widget (`research_graphs_qt`: ResearchGraphEditor and
# the create_research_graph_editor() factory).

add_library(research_graphs_core STATIC
  research_graphs_core.cpp
  research_graphs_core.hpp
  research_graphs_json.cpp
  research_graphs_json.hpp
)
target_include_directories(research_graphs_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/../../../..)
target_compile_options(research_graphs_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(research_graphs_core_tests test/research_graphs_core_test.cpp)
  target_link_libraries(research_graphs_core_tests PRIVATE research_graphs_core)
  target_compile_options(research_graphs_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME research_graphs_core_tests COMMAND research_graphs_core_tests)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(research_graphs_qt STATIC
    research_graph_editor.cpp
    research_graph_editor.hpp
  )
  set_target_properties(research_graphs_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(research_graphs_qt PUBLIC
    research_graphs_core
    dashboard_core
    Qt6::Widgets
    Qt6::Network
  )
  target_compile_options(research_graphs_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(research_graphs_gui_smoke test/research_graph_editor_gui_smoke_test.cpp)
    target_link_libraries(research_graphs_gui_smoke PRIVATE research_graphs_qt screen_common_qt)
    target_compile_options(research_graphs_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME research_graphs_gui_smoke COMMAND research_graphs_gui_smoke)
    # Port 9 (discard) on loopback: the object_info fetch fails fast and the
    # test never talks to a real ComfyUI.
    set_tests_properties(research_graphs_gui_smoke PROPERTIES ENVIRONMENT
      "QT_QPA_PLATFORM=offscreen;COMFYUI_URL=http://127.0.0.1:9")
  endif()
endif()
