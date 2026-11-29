cmake_minimum_required(VERSION 3.22)

# Lore Atlas 3D relationship graph pop-out window (#274, lane U2):
#   - `atlas_graph_3d_core`: Qt-free radial 3D layout, Bezier arc math, 1-hop dimming,
#     orbit camera math, and U1 portrait URL builder (always builds in `core-only` too).
#   - `atlas_graph_3d_qt`: Qt Quick 3D pop-out window (`AtlasGraph3DWindow`), built
#     when Qt6 Quick + QuickWidgets + Quick3D are available. Strictly lazy on demand
#     (Roadmap Rule 9): opening the Atlas screen never initializes Qt Quick 3D.

add_library(atlas_graph_3d_core STATIC
  atlas_graph_3d_model.cpp
  atlas_graph_3d_model.hpp
)
target_include_directories(atlas_graph_3d_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/../../../..)
target_link_libraries(atlas_graph_3d_core PUBLIC atlas_graph_core atlas_shell_core)
target_compile_options(atlas_graph_3d_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(atlas_graph_3d_core_tests test/atlas_graph_3d_core_test.cpp)
  target_link_libraries(atlas_graph_3d_core_tests PRIVATE atlas_graph_3d_core)
  target_compile_options(atlas_graph_3d_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_graph_3d_core_tests COMMAND atlas_graph_3d_core_tests)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND AND RP_DASHBOARD_HAS_QT_QUICK3D)
  add_library(atlas_graph_3d_qt STATIC
    atlas_graph_3d_geometry.cpp
    atlas_graph_3d_geometry.hpp
    atlas_graph_3d_window.cpp
    atlas_graph_3d_window.hpp
    atlas_graph_3d.qrc
  )
  set_target_properties(atlas_graph_3d_qt PROPERTIES AUTOMOC ON AUTORCC ON)
  target_link_libraries(atlas_graph_3d_qt PUBLIC
    atlas_graph_3d_core
    dashboard_api
    Qt6::Widgets
    Qt6::Quick
    Qt6::QuickWidgets
    Qt6::Quick3D
  )
  target_compile_options(atlas_graph_3d_qt PRIVATE -Wall -Wextra -Wpedantic)

  # Standalone real-window Wayland verification & screenshot harness.
  add_executable(atlas_graph_3d_demo demo_main.cpp)
  target_link_libraries(atlas_graph_3d_demo PRIVATE atlas_graph_3d_qt)
  target_compile_options(atlas_graph_3d_demo PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(atlas_graph_3d_gui_smoke test/atlas_graph_3d_gui_smoke_test.cpp)
    target_link_libraries(atlas_graph_3d_gui_smoke PRIVATE atlas_shell_qt atlas_graph_3d_qt)
    target_compile_options(atlas_graph_3d_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME atlas_graph_3d_gui_smoke COMMAND atlas_graph_3d_gui_smoke)
    set_tests_properties(atlas_graph_3d_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()

# #304: tests/demos isolate LayoutStore via dashboard/testutil/isolated_settings.hpp
if(TARGET screen_common_qt)
  if(TARGET atlas_graph_3d_demo)
    target_link_libraries(atlas_graph_3d_demo PRIVATE screen_common_qt)
  endif()
  if(TARGET atlas_graph_3d_gui_smoke)
    target_link_libraries(atlas_graph_3d_gui_smoke PRIVATE screen_common_qt)
  endif()
endif()
