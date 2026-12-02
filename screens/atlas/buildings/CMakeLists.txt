cmake_minimum_required(VERSION 3.22)

# Lore Atlas 3D Building Model Viewer (#278, lane U6):
#   - `atlas_buildings_core`: Qt-free local glTF/GLB discovery, validation, GLB header
#     probe, turntable camera math, and architectural test GLB writer (runs in `core-only`).
#   - `atlas_buildings_qt`: Qt Quick 3D glTF viewer window (`AtlasBuildingViewerWindow`),
#     built when Qt6 Quick + QuickWidgets + Quick3D are available. Strictly lazy on demand
#     (Roadmap Rule 9): opening the Atlas screen never initializes Qt Quick 3D.

add_library(atlas_buildings_core STATIC
  atlas_building_model.cpp
  atlas_building_model.hpp
  atlas_building_mesh.cpp
  atlas_building_mesh.hpp
)
target_include_directories(atlas_buildings_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/../../../..)
target_compile_options(atlas_buildings_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(atlas_building_core_tests test/atlas_building_core_test.cpp)
  target_link_libraries(atlas_building_core_tests PRIVATE atlas_buildings_core)
  if(TARGET atlas_scene_core)
    target_link_libraries(atlas_building_core_tests PRIVATE atlas_scene_core)
    target_compile_definitions(atlas_building_core_tests PRIVATE RP_BUILDING_TEST_HAS_SCENE=1)
  endif()
  target_compile_options(atlas_building_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_building_core_tests COMMAND atlas_building_core_tests)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND AND RP_DASHBOARD_HAS_QT_QUICK3D)
  add_library(atlas_buildings_qt STATIC
    atlas_building_viewer.cpp
    atlas_building_viewer.hpp
    atlas_buildings.qrc
  )
  set_target_properties(atlas_buildings_qt PROPERTIES AUTOMOC ON AUTORCC ON)
  target_link_libraries(atlas_buildings_qt PUBLIC
    atlas_buildings_core
    Qt6::Widgets
    Qt6::Quick
    Qt6::QuickWidgets
    Qt6::Quick3D
  )
  if(TARGET Qt6::Quick3DAssetUtils)
    target_link_libraries(atlas_buildings_qt PUBLIC Qt6::Quick3DAssetUtils)
  endif()
  target_compile_options(atlas_buildings_qt PRIVATE -Wall -Wextra -Wpedantic)

  # Standalone real-window Wayland verification & screenshot harness.
  add_executable(atlas_building_demo demo_main.cpp)
  target_link_libraries(atlas_building_demo PRIVATE atlas_buildings_qt)
  target_compile_options(atlas_building_demo PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(atlas_building_gui_smoke test/atlas_building_gui_smoke_test.cpp)
    target_link_libraries(atlas_building_gui_smoke PRIVATE atlas_shell_qt atlas_buildings_qt)
    target_compile_options(atlas_building_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME atlas_building_gui_smoke COMMAND atlas_building_gui_smoke)
    set_tests_properties(atlas_building_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()

# #304: tests/demos isolate LayoutStore via dashboard/util/isolated_settings.hpp
if(TARGET screen_common_qt)
  if(TARGET atlas_building_demo)
    target_link_libraries(atlas_building_demo PRIVATE screen_common_qt)
  endif()
  if(TARGET atlas_building_gui_smoke)
    target_link_libraries(atlas_building_gui_smoke PRIVATE screen_common_qt)
  endif()
endif()
