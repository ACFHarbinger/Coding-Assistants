cmake_minimum_required(VERSION 3.22)

# Lore Atlas lane B, second half (#263): multi-scale plate pyramid and the pin-nudge
# workbench. `atlas_tiles_core` is Qt-free (pyramid math, world_map.json patcher + diff);
# `atlas_tiles_qt` holds the pyramid painter and the workbench panel the shell hosts.

get_filename_component(RP_ATLAS_TILES_REPO_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../../../.." ABSOLUTE)

add_library(atlas_tiles_core STATIC
  atlas_poster_model.cpp
  atlas_poster_model.hpp
  atlas_tiles_model.cpp
  atlas_tiles_model.hpp
)
target_include_directories(atlas_tiles_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
target_link_libraries(atlas_tiles_core PUBLIC atlas_core)
target_compile_options(atlas_tiles_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(atlas_tiles_core_tests test/atlas_tiles_core_test.cpp)
  target_link_libraries(atlas_tiles_core_tests PRIVATE atlas_tiles_core)
  target_compile_definitions(atlas_tiles_core_tests PRIVATE
    RP_ATLAS_REPO_ROOT="${RP_ATLAS_TILES_REPO_ROOT}"
  )
  target_compile_options(atlas_tiles_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_tiles_core_tests COMMAND atlas_tiles_core_tests)

  add_executable(atlas_poster_core_tests test/atlas_poster_core_test.cpp)
  target_link_libraries(atlas_poster_core_tests PRIVATE atlas_tiles_core)
  target_compile_definitions(atlas_poster_core_tests PRIVATE
    RP_ATLAS_REPO_ROOT="${RP_ATLAS_TILES_REPO_ROOT}"
  )
  target_compile_options(atlas_poster_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_poster_core_tests COMMAND atlas_poster_core_tests)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND AND TARGET atlas_map_qt)
  add_library(atlas_tiles_qt STATIC
    atlas_poster_export.cpp
    atlas_poster_export.hpp
    atlas_tiles_widget.cpp
    atlas_tiles_widget.hpp
  )
  set_target_properties(atlas_tiles_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(atlas_tiles_qt PUBLIC
    atlas_tiles_core
    atlas_map_qt
    Qt6::Widgets
  )
  target_compile_options(atlas_tiles_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(atlas_tiles_gui_smoke test/atlas_tiles_gui_smoke_test.cpp)
    target_link_libraries(atlas_tiles_gui_smoke PRIVATE atlas_tiles_qt)
    target_compile_definitions(atlas_tiles_gui_smoke PRIVATE
      RP_ATLAS_REPO_ROOT="${RP_ATLAS_TILES_REPO_ROOT}"
    )
    target_compile_options(atlas_tiles_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME atlas_tiles_gui_smoke COMMAND atlas_tiles_gui_smoke)
    set_tests_properties(atlas_tiles_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")

    add_executable(atlas_poster_gui_smoke test/atlas_poster_gui_smoke_test.cpp)
    target_link_libraries(atlas_poster_gui_smoke PRIVATE atlas_tiles_qt)
    target_compile_definitions(atlas_poster_gui_smoke PRIVATE
      RP_ATLAS_REPO_ROOT="${RP_ATLAS_TILES_REPO_ROOT}"
    )
    target_compile_options(atlas_poster_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME atlas_poster_gui_smoke COMMAND atlas_poster_gui_smoke)
    set_tests_properties(atlas_poster_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()

# #304: tests/demos isolate LayoutStore via dashboard/testutil/isolated_settings.hpp
if(TARGET screen_common_qt)
  if(TARGET atlas_tiles_gui_smoke)
    target_link_libraries(atlas_tiles_gui_smoke PRIVATE screen_common_qt)
  endif()
  if(TARGET atlas_poster_gui_smoke)
    target_link_libraries(atlas_poster_gui_smoke PRIVATE screen_common_qt)
  endif()
endif()
