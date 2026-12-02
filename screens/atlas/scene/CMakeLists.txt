cmake_minimum_required(VERSION 3.22)

# Maps-style continuous zoom into a street scene with placed Atlas buildings (Lanes 21 + 30).
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rogue_play_atlas_scene LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 targets when Qt6 is installed" ON)

add_library(atlas_scene_core STATIC
  scene_nav_model.cpp
  scene_nav_model.hpp
  scene_placement.cpp
  scene_placement.hpp
  scene_models.cpp
  scene_models.hpp
)
target_include_directories(atlas_scene_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../../..
)
target_compile_options(atlas_scene_core PRIVATE -Wall -Wextra -Wpedantic)
# GLB discovery, mesh reader and LOD choice live in the buildings core (lane: claude-atlas-scene).
# The buildings subdirectory is added after this one; CMake resolves the name at generate time.
target_link_libraries(atlas_scene_core PUBLIC atlas_buildings_core)

if(BUILD_TESTING)
  add_executable(atlas_scene_core_tests
    test/atlas_scene_core_test.cpp
  )
  target_link_libraries(atlas_scene_core_tests PRIVATE atlas_scene_core)
  target_compile_options(atlas_scene_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_scene_core_tests COMMAND atlas_scene_core_tests)

  # The world_map sites with the models on disk now (staged override, repo, data dir), through
  # the same resolver the viewport uses. Exits 77 (skipped) when no model folder exists.
  add_executable(atlas_scene_live_models_tests
    test/atlas_scene_live_models_test.cpp
  )
  target_link_libraries(atlas_scene_live_models_tests PRIVATE atlas_scene_core)
  target_compile_options(atlas_scene_live_models_tests PRIVATE -Wall -Wextra -Wpedantic)
  target_compile_definitions(atlas_scene_live_models_tests PRIVATE
    RP_SCENE_TEST_SOURCE_DIR="${CMAKE_CURRENT_SOURCE_DIR}")
  add_test(NAME atlas_scene_live_models_tests COMMAND atlas_scene_live_models_tests)
  set_tests_properties(atlas_scene_live_models_tests PROPERTIES SKIP_RETURN_CODE 77)
endif()

if(RP_DASHBOARD_ENABLE_QT)
  find_package(Qt6 QUIET COMPONENTS Widgets)
else()
  set(Qt6_FOUND FALSE)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(atlas_scene_qt STATIC
    scene_viewport.cpp
    scene_viewport.hpp
  )
  set_target_properties(atlas_scene_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(atlas_scene_qt PUBLIC
    atlas_scene_core
    Qt6::Widgets
  )
  target_compile_options(atlas_scene_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(atlas_scene_gui_smoke_test
      test/atlas_scene_gui_smoke_test.cpp
    )
    target_link_libraries(atlas_scene_gui_smoke_test PRIVATE atlas_scene_qt)
    if(TARGET atlas_map_qt)
      target_link_libraries(atlas_scene_gui_smoke_test PRIVATE atlas_map_qt)
      target_compile_definitions(atlas_scene_gui_smoke_test PRIVATE RP_SCENE_TEST_HAS_MAP=1)
    endif()
    if(TARGET screen_common_qt)
      target_link_libraries(atlas_scene_gui_smoke_test PRIVATE screen_common_qt)
    endif()
    target_compile_options(atlas_scene_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME atlas_scene_gui_smoke_test COMMAND atlas_scene_gui_smoke_test)
    set_tests_properties(atlas_scene_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
