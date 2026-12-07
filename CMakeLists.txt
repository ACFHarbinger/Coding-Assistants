cmake_minimum_required(VERSION 3.22)
project(rogue_play_dashboard LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(RP_DASHBOARD_REQUIRE_QT "Fail CMake configure if Qt6 Widgets/Network/OpenGLWidgets are missing" OFF)
option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 targets when Qt6 is installed" ON)

# Opt-in sanitizers (verification-suite roadmap L6), off by default. Example:
#   -DRP_SANITIZE="address;undefined"   (or the `asan` preset)
# Applied with add_*_options before any target so every target and screen
# subdirectory picks it up. See dashboard/tools/static-analysis/README.md.
set(RP_SANITIZE "" CACHE STRING "Sanitizers to enable, e.g. address;undefined (empty = off)")
if(RP_SANITIZE)
  list(JOIN RP_SANITIZE "," _rp_sanitize)
  message(STATUS "Dashboard sanitizers: -fsanitize=${_rp_sanitize}")
  add_compile_options(-fsanitize=${_rp_sanitize} -fno-omit-frame-pointer)
  add_link_options(-fsanitize=${_rp_sanitize})
endif()

include(CTest)

# ---------------------------------------------------------------------------
# 1. Qt-free core library (`dashboard_core`) — always builds & runs under ctest.
# ---------------------------------------------------------------------------
add_library(dashboard_core STATIC
  core/auth.cpp
  core/command_palette.cpp
  core/layout_keys.cpp
  core/nav_registry.cpp
  core/server_config.cpp
  core/settings_store.cpp
  core/status_bar_model.cpp
  core/theme.cpp
  core/url_policy.cpp
)
target_include_directories(dashboard_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
target_compile_options(dashboard_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(dashboard_core_tests test/core_test.cpp)
  target_link_libraries(dashboard_core_tests PRIVATE dashboard_core)
  target_compile_options(dashboard_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME dashboard_core_tests COMMAND dashboard_core_tests)

  add_executable(status_bar_model_tests test/status_bar_model_test.cpp)
  target_link_libraries(status_bar_model_tests PRIVATE dashboard_core)
  target_compile_options(status_bar_model_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME status_bar_model_tests COMMAND status_bar_model_tests)
endif()

# ---------------------------------------------------------------------------
# 2. Qt 6 discovery + loopback HTTP client (`dashboard_api`).
#    Requires: sudo apt install qt6-base-dev qt6-multimedia-dev libmpv-dev ninja-build pkg-config
# ---------------------------------------------------------------------------
if(RP_DASHBOARD_ENABLE_QT)
  if(RP_DASHBOARD_REQUIRE_QT)
    find_package(Qt6 REQUIRED COMPONENTS Widgets Network OpenGLWidgets)
  else()
    find_package(Qt6 QUIET COMPONENTS Widgets Network OpenGLWidgets)
  endif()
else()
  set(Qt6_FOUND FALSE)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  find_package(Qt6 QUIET OPTIONAL_COMPONENTS Quick QuickWidgets Quick3D Quick3DAssetUtils)
  if(TARGET Qt6::Quick AND TARGET Qt6::QuickWidgets AND TARGET Qt6::Quick3D)
    set(RP_DASHBOARD_HAS_QT_QUICK3D TRUE)
  else()
    set(RP_DASHBOARD_HAS_QT_QUICK3D FALSE)
  endif()

  add_library(dashboard_api STATIC
    core/api/api_client.cpp
    core/api/api_client.hpp
  )
  set_target_properties(dashboard_api PROPERTIES AUTOMOC ON)
  target_link_libraries(dashboard_api PUBLIC dashboard_core Qt6::Core Qt6::Network)
  target_compile_options(dashboard_api PRIVATE -Wall -Wextra -Wpedantic)
endif()

# ---------------------------------------------------------------------------
# 3. Screen lanes (each provides a Qt-free *_core lib + ctest and, when Qt6
#    is enabled/found, a *_qt widget lib + offscreen GUI smoke test).
#    Order matters: `screens/extract` precedes `screens/stitch` so `stitch_core`
#    links `extract_side_core` without duplicate `json_util.cpp` compilation.
# ---------------------------------------------------------------------------
add_subdirectory(screens/common)
add_subdirectory(screens/extract/player)
add_subdirectory(screens/extract)
add_subdirectory(screens/stitch)
add_subdirectory(screens/review)
add_subdirectory(screens/tasks)
add_subdirectory(screens/overview)
add_subdirectory(screens/jobs)
add_subdirectory(screens/hpo)
add_subdirectory(screens/research)
add_subdirectory(screens/workbench)
add_subdirectory(screens/bench_review)
add_subdirectory(screens/library)
add_subdirectory(screens/curate)
add_subdirectory(screens/dataset)
add_subdirectory(screens/inspect)
add_subdirectory(screens/gallery)
add_subdirectory(screens/media)
add_subdirectory(screens/studio)
# #229: Training, Drafts, Presets, Provenance, Search lanes (Qt-free cores +
# Qt widgets; each is self-contained and Qt-optional).
add_subdirectory(screens/training)
add_subdirectory(screens/drafts)
add_subdirectory(screens/presets)
add_subdirectory(screens/provenance)
add_subdirectory(screens/search)
add_subdirectory(screens/stats)
add_subdirectory(screens/economy)
add_subdirectory(screens/playtests)
add_subdirectory(screens/bus)
add_subdirectory(screens/telemetry)
add_subdirectory(screens/server)
add_subdirectory(screens/report)
add_subdirectory(screens/crawl)
add_subdirectory(screens/blind)
add_subdirectory(screens/editor)
add_subdirectory(screens/atlas/scene)
add_subdirectory(screens/atlas/map)
add_subdirectory(screens/atlas/tiles)
add_subdirectory(screens/atlas/shell)
add_subdirectory(screens/atlas/graph)
add_subdirectory(screens/atlas/graph3d)
add_subdirectory(screens/atlas/buildings)
add_subdirectory(screens/research/graphs)
# Round 11l: the graph editor fills the Research screen's Graphs tab.
if(TARGET research_qt AND TARGET research_graphs_qt)
  target_link_libraries(research_qt PUBLIC research_graphs_qt)
  target_compile_definitions(research_qt PRIVATE RP_RESEARCH_HAS_GRAPHS=1)
endif()
# Lane D (#265), Lane U2 (#274), and Lane U6 (#278) are added after the shell so their cores can
# link atlas_shell_core. The Qt links are made here once those targets exist.
if(TARGET atlas_shell_qt)
  target_link_libraries(atlas_shell_qt PUBLIC atlas_graph_qt)
  if(TARGET atlas_graph_3d_qt)
    target_link_libraries(atlas_shell_qt PUBLIC atlas_graph_3d_qt)
    target_compile_definitions(atlas_shell_qt PUBLIC RP_ATLAS_HAS_GRAPH_3D=1)
  endif()
  if(TARGET atlas_buildings_qt)
    target_link_libraries(atlas_shell_qt PUBLIC atlas_buildings_qt)
    target_compile_definitions(atlas_shell_qt PUBLIC RP_ATLAS_HAS_BUILDING_VIEWER=1)
  endif()
  if(TARGET atlas_scene_qt)
    target_link_libraries(atlas_shell_qt PUBLIC atlas_scene_qt)
    target_compile_definitions(atlas_shell_qt PUBLIC RP_ATLAS_HAS_SCENE_VIEW=1)
  endif()
endif()
if(TARGET atlas_scene_gui_smoke_test AND TARGET atlas_map_qt)
  target_link_libraries(atlas_scene_gui_smoke_test PRIVATE atlas_map_qt)
  target_compile_definitions(atlas_scene_gui_smoke_test PRIVATE RP_SCENE_TEST_HAS_MAP=1)
endif()

# ---------------------------------------------------------------------------
# 4. Qt 6 Widgets dashboard shell & executable (`dashboard_shell`, `rogue_play_dashboard`).
# ---------------------------------------------------------------------------
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(dashboard_shell STATIC
    app/command_palette_dialog.cpp
    app/command_palette_dialog.hpp
    app/extract_screen.cpp
    app/extract_screen.hpp
    app/launcher_server_control.cpp
    app/launcher_server_control.hpp
    app/main_window.cpp
    app/main_window.hpp
    app/placeholder_screen.cpp
    app/placeholder_screen.hpp
    app/server_launcher.cpp
    app/server_launcher.hpp
    app/shortcut_help_dialog.cpp
    app/shortcut_help_dialog.hpp
    app/single_instance.cpp
    app/single_instance.hpp
    app/task_tray_widget.cpp
    app/task_tray_widget.hpp
  )
  set_target_properties(dashboard_shell PROPERTIES AUTOMOC ON)
  target_link_libraries(dashboard_shell PUBLIC
    dashboard_api
    screen_common_qt
    extract_player_qt
    extract_side_qt
    stitch_qt
    review_qt
    tasks_qt
    overview_qt
    jobs_qt
    hpo_qt
    research_qt
    workbench_qt
    telemetry_qt
    server_qt
    bench_review_qt
    library_qt
    curate_qt
    dataset_qt
    inspect_qt
    gallery_qt
    media_qt
    studio_qt
    training_qt
    drafts_qt
    presets_qt
    provenance_qt
    search_qt
    stats_qt
    economy_qt
    playtests_qt
    bus_qt
    report_qt
    crawl_qt
    blind_qt
    editor_qt
    atlas_shell_qt
    Qt6::Widgets
  )
  target_compile_options(dashboard_shell PRIVATE -Wall -Wextra -Wpedantic)

  add_executable(rogue_play_dashboard app/main.cpp)
  target_link_libraries(rogue_play_dashboard PRIVATE dashboard_shell)
  target_compile_options(rogue_play_dashboard PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(dashboard_gui_smoke test/gui_smoke_test.cpp)
    target_link_libraries(dashboard_gui_smoke PRIVATE dashboard_shell)
    target_compile_options(dashboard_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME dashboard_gui_smoke COMMAND dashboard_gui_smoke)
    set_tests_properties(dashboard_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")

    # Lane 29: start/attach/stop/crash-restart of the control server child
    # process against a fake `src.main` (skips when python3 is absent).
    add_executable(dashboard_server_launcher_test test/server_launcher_test.cpp)
    target_link_libraries(dashboard_server_launcher_test PRIVATE dashboard_shell)
    target_compile_options(dashboard_server_launcher_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME dashboard_server_launcher_test COMMAND dashboard_server_launcher_test)
    set_tests_properties(dashboard_server_launcher_test PROPERTIES
                         ENVIRONMENT "QT_QPA_PLATFORM=offscreen" TIMEOUT 120)

    # #257: Offscreen end-to-end test over seeded throwaway sandbox flows on a spare port.
    add_executable(dashboard_sandbox_e2e test/sandbox_e2e_test.cpp)
    target_link_libraries(dashboard_sandbox_e2e PRIVATE dashboard_shell)
    target_compile_options(dashboard_sandbox_e2e PRIVATE -Wall -Wextra -Wpedantic)
    add_test(
      NAME dashboard_sandbox_e2e
      COMMAND python3 ${CMAKE_CURRENT_SOURCE_DIR}/test/run_sandbox_e2e.py
              --bin $<TARGET_FILE:dashboard_sandbox_e2e>
    )
    set_tests_properties(dashboard_sandbox_e2e PROPERTIES TIMEOUT 120)

    # One test per screen: open it against a throwaway control server on a spare port,
    # without and with an accounts store; no request may be answered 401.
    add_executable(screen_token_test test/screen_token_test.cpp)
    target_link_libraries(screen_token_test PRIVATE dashboard_shell)
    target_compile_options(screen_token_test PRIVATE -Wall -Wextra -Wpedantic)
    set(_screen_token_player "")
    if(TARGET extract_player_qt)
      target_link_libraries(screen_token_test PRIVATE extract_player_qt)
      target_compile_definitions(screen_token_test PRIVATE RP_SCREEN_TOKEN_HAS_PLAYER=1)
      set(_screen_token_player --player)
    endif()
    foreach(_screen review drafts presets provenance search training tasks overview jobs
                    library curate dataset gallery inspect media studio stitch
                    stitch-workspace research)
      add_test(
        NAME screen_token_${_screen}
        COMMAND python3 ${CMAKE_CURRENT_SOURCE_DIR}/test/run_screen_token_test.py
                --bin $<TARGET_FILE:screen_token_test> --screen ${_screen} ${_screen_token_player}
      )
      set_tests_properties(screen_token_${_screen} PROPERTIES TIMEOUT 240)
    endforeach()
  endif()
else()
  message(WARNING
    "Qt6 Widgets/Network/OpenGLWidgets not found or disabled — built Qt-free dashboard_core, screen cores, and ctest targets only. "
    "Install prerequisites for the GUI app: "
    "sudo apt install qt6-base-dev qt6-multimedia-dev libmpv-dev ninja-build pkg-config"
  )
endif()

# ---------------------------------------------------------------------------
# Sanitizer exception for the Qt WebEngine tests (overseer's call, 2026-12-01).
# Creating a QWebEngineProfile makes ASan report a sized new/delete mismatch
# inside libQt6WebEngineCore (Chromium), which is third-party code we cannot
# fix and LSan suppressions cannot cover. Only these tests turn that one check
# off; every other test, and every other check in these tests, stays on.
# Third-party leaks they hit are in tools/static-analysis/lsan.supp.
# ---------------------------------------------------------------------------
if(BUILD_TESTING AND RP_SANITIZE MATCHES "address")
  # Chromium also probes and then dlcloses every Vulkan driver (Mesa, gfxstream, ...);
  # a driver's one-time init leaks a block whose module is gone by exit, so LSan
  # cannot name it or suppress it. Pointing the loader at no driver avoids the probe.
  set(_rp_no_nd_mismatch "ASAN_OPTIONS=string_append::new_delete_type_mismatch=0"
                         "VK_DRIVER_FILES=set:/nonexistent/rp-asan-no-vulkan.json")
  if(TARGET dashboard_gui_smoke)
    set_property(TEST dashboard_gui_smoke APPEND PROPERTY ENVIRONMENT_MODIFICATION "${_rp_no_nd_mismatch}")
  endif()
  set(_rp_research_webengine_tests)
  foreach(_t research_gui_smoke_test bench_gui_smoke_test)
    if(TARGET ${_t})
      list(APPEND _rp_research_webengine_tests ${_t})
    endif()
  endforeach()
  if(TARGET bench_web_smoke_test)
    list(APPEND _rp_research_webengine_tests bench_web_smoke_test bench_web_lab_smoke_test
      bench_web_insights_smoke_test)
  endif()
  if(_rp_research_webengine_tests)
    set_property(TEST ${_rp_research_webengine_tests} DIRECTORY screens/research APPEND PROPERTY
      ENVIRONMENT_MODIFICATION "${_rp_no_nd_mismatch}")
  endif()
endif()
