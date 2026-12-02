cmake_minimum_required(VERSION 3.22)

# Supports both standalone builds (`cmake -S dashboard/screens/atlas/map -B ...`)
# and `add_subdirectory(screens/atlas/map)` from `dashboard/CMakeLists.txt`.
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rogue_play_atlas_map LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 targets when Qt6 is installed" ON)

get_filename_component(RP_ATLAS_REPO_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../../../.." ABSOLUTE)

# ---------------------------------------------------------------------------
# 1. Qt-free C++17 core (`atlas_core`) — always builds & runs under ctest
#    (including `cmake --preset core-only`).
#    SHA-256 + PNG IHDR plate guard, /lore/index & world_map.json parser
#    (zero markdown parsing), U1 portrait metadata & Safe Share state math,
#    region art opacity/desat/zoom-fade rules, UV/plate/screen view math,
#    confidence styling, zoom-band + pip-aware priority AABB declutter +
#    causeway clustering, pure OutCubic/InOutSine animation interpolation.
# ---------------------------------------------------------------------------
add_library(atlas_core STATIC
  atlas_change_highlight.cpp
  atlas_change_highlight.hpp
  atlas_model.cpp
  atlas_model.hpp
)
target_include_directories(atlas_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../../..
)
target_compile_options(atlas_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(atlas_core_tests
    test/atlas_core_test.cpp
  )
  target_link_libraries(atlas_core_tests PRIVATE atlas_core)
  target_compile_definitions(atlas_core_tests PRIVATE
    RP_ATLAS_REPO_ROOT="${RP_ATLAS_REPO_ROOT}"
  )
  target_compile_options(atlas_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_core_tests COMMAND atlas_core_tests)

  add_executable(atlas_change_highlight_core_tests
    test/atlas_change_highlight_core_test.cpp
  )
  target_link_libraries(atlas_change_highlight_core_tests PRIVATE atlas_core)
  target_compile_options(atlas_change_highlight_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_change_highlight_core_tests COMMAND atlas_change_highlight_core_tests)

  # #298: Qt-free perf benchmark (100/1k/10k synthetic pins + buildings +
  # hit testing + parser, optional live index via --index-file, optional
  # 1k-pin worst-zoom layout budget via --budget-1k-layout-ms). Built but NOT a ctest
  # test — `just ci dashboard` runs it with the budget from
  # docs/planning/atlas/perf-baseline.md.
  add_executable(atlas_perf_bench
    test/atlas_perf_bench.cpp
  )
  target_link_libraries(atlas_perf_bench PRIVATE atlas_core)
  target_compile_definitions(atlas_perf_bench PRIVATE
    RP_ATLAS_REPO_ROOT="${RP_ATLAS_REPO_ROOT}"
  )
  target_compile_options(atlas_perf_bench PRIVATE -Wall -Wextra -Wpedantic)
endif()

# ---------------------------------------------------------------------------
# 2. CPU QPainter Qt 6 widget (`atlas_map_qt`) + offscreen GUI smoke + demo.
# ---------------------------------------------------------------------------
if(RP_DASHBOARD_ENABLE_QT)
  find_package(Qt6 QUIET COMPONENTS Widgets)
else()
  set(Qt6_FOUND FALSE)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(atlas_map_qt STATIC
    atlas_map_widget.cpp
    atlas_map_widget.hpp
  )
  set_target_properties(atlas_map_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(atlas_map_qt PUBLIC
    atlas_core
    Qt6::Widgets
  )
  if(TARGET atlas_scene_core)
    target_link_libraries(atlas_map_qt PUBLIC atlas_scene_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(atlas_map_qt PUBLIC dashboard_api)
    target_compile_definitions(atlas_map_qt PUBLIC RP_ATLAS_MAP_HAS_API_CLIENT=1)
  else()
    target_compile_definitions(atlas_map_qt PUBLIC RP_ATLAS_MAP_HAS_API_CLIENT=0)
  endif()
  target_compile_definitions(atlas_map_qt PRIVATE
    RP_ATLAS_REPO_ROOT="${RP_ATLAS_REPO_ROOT}"
  )
  target_compile_options(atlas_map_qt PRIVATE -Wall -Wextra -Wpedantic)

  add_executable(atlas_map_demo demo_main.cpp)
  target_link_libraries(atlas_map_demo PRIVATE atlas_map_qt)
  target_compile_definitions(atlas_map_demo PRIVATE
    RP_ATLAS_REPO_ROOT="${RP_ATLAS_REPO_ROOT}"
  )
  target_compile_options(atlas_map_demo PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(atlas_map_gui_smoke
      test/atlas_map_gui_smoke_test.cpp
    )
    target_link_libraries(atlas_map_gui_smoke PRIVATE atlas_map_qt)
    target_compile_definitions(atlas_map_gui_smoke PRIVATE
      RP_ATLAS_REPO_ROOT="${RP_ATLAS_REPO_ROOT}"
    )
    target_compile_options(atlas_map_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME atlas_map_gui_smoke COMMAND atlas_map_gui_smoke)
    set_tests_properties(atlas_map_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()

# #304: tests/demos isolate LayoutStore via dashboard/util/isolated_settings.hpp
if(TARGET screen_common_qt)
  if(TARGET atlas_map_demo)
    target_link_libraries(atlas_map_demo PRIVATE screen_common_qt)
  endif()
  if(TARGET atlas_map_gui_smoke)
    target_link_libraries(atlas_map_gui_smoke PRIVATE screen_common_qt)
  endif()
endif()
