cmake_minimum_required(VERSION 3.22)

# Lore Atlas shell lane (#264): Qt-free /lore/index model + deep-link/source logic
# (`atlas_shell_core`), plus the Qt 6 AtlasScreen widget (`atlas_shell_qt`) that hosts
# lane B's map canvas (`atlas_map_qt`) and lane D's relationship graph (`atlas_graph_qt`).

add_library(atlas_shell_core STATIC
  atlas_cast_export_model.cpp
  atlas_cast_export_model.hpp
  atlas_changes_model.cpp
  atlas_changes_model.hpp
  atlas_char_sheet_model.cpp
  atlas_char_sheet_model.hpp
  atlas_commit_diff_model.cpp
  atlas_commit_diff_model.hpp
  atlas_completeness_model.cpp
  atlas_completeness_model.hpp
  atlas_concordance_model.cpp
  atlas_concordance_model.hpp
  atlas_decisions_model.cpp
  atlas_decisions_model.hpp
  atlas_docs_health_model.cpp
  atlas_docs_health_model.hpp
  atlas_index_model.cpp
  atlas_index_model.hpp
  atlas_open_questions_model.cpp
  atlas_open_questions_model.hpp
  atlas_retired_names_model.cpp
  atlas_retired_names_model.hpp
  atlas_saved_views.cpp
  atlas_saved_views.hpp
)
target_include_directories(atlas_shell_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/../../../..)
if(TARGET dashboard_core)
  target_link_libraries(atlas_shell_core PUBLIC dashboard_core)
else()
  target_sources(atlas_shell_core PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/../../../core/url_policy.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../../../core/layout_keys.cpp
  )
endif()
target_compile_options(atlas_shell_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(atlas_shell_core_tests test/atlas_shell_core_test.cpp)
  target_link_libraries(atlas_shell_core_tests PRIVATE atlas_shell_core)
  target_compile_options(atlas_shell_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_shell_core_tests COMMAND atlas_shell_core_tests)

  add_executable(atlas_saved_views_core_tests test/atlas_saved_views_core_test.cpp)
  target_link_libraries(atlas_saved_views_core_tests PRIVATE atlas_shell_core)
  target_compile_options(atlas_saved_views_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_saved_views_core_tests COMMAND atlas_saved_views_core_tests)
  add_executable(atlas_changes_core_tests test/atlas_changes_core_test.cpp)
  target_link_libraries(atlas_changes_core_tests PRIVATE atlas_shell_core)
  target_compile_options(atlas_changes_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_changes_core_tests COMMAND atlas_changes_core_tests)

  add_executable(atlas_commit_diff_core_tests test/atlas_commit_diff_core_test.cpp)
  target_link_libraries(atlas_commit_diff_core_tests PRIVATE atlas_shell_core)
  target_compile_definitions(atlas_commit_diff_core_tests PRIVATE
    RP_ATLAS_COMMIT_DIFF_FIXTURE="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures/lore_commit_diff_sample.json"
  )
  target_compile_options(atlas_commit_diff_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_commit_diff_core_tests COMMAND atlas_commit_diff_core_tests)

  add_executable(atlas_decisions_core_tests test/atlas_decisions_core_test.cpp)
  target_link_libraries(atlas_decisions_core_tests PRIVATE atlas_shell_core)
  target_compile_definitions(atlas_decisions_core_tests PRIVATE
    RP_ATLAS_DECISIONS_FIXTURE="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures/lore_decisions_sample.json"
  )
  target_compile_options(atlas_decisions_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_decisions_core_tests COMMAND atlas_decisions_core_tests)

  add_executable(atlas_concordance_core_tests test/atlas_concordance_core_test.cpp)
  target_link_libraries(atlas_concordance_core_tests PRIVATE atlas_shell_core)
  target_compile_definitions(atlas_concordance_core_tests PRIVATE
    RP_ATLAS_CONCORDANCE_FIXTURE="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures/lore_concordance_sample.json"
  )
  target_compile_options(atlas_concordance_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_concordance_core_tests COMMAND atlas_concordance_core_tests)
  add_executable(atlas_open_questions_core_tests test/atlas_open_questions_core_test.cpp)
  target_link_libraries(atlas_open_questions_core_tests PRIVATE atlas_shell_core)
  target_compile_options(atlas_open_questions_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_open_questions_core_tests COMMAND atlas_open_questions_core_tests)

  add_executable(atlas_docs_health_core_tests test/atlas_docs_health_core_test.cpp)
  target_link_libraries(atlas_docs_health_core_tests PRIVATE atlas_shell_core)
  target_compile_definitions(atlas_docs_health_core_tests PRIVATE
    RP_ATLAS_DOCS_LINKS_FIXTURE="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures/lore_docs_links_sample.json"
    RP_ATLAS_CONCORDANCE_FIXTURE="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures/lore_concordance_sample.json"
  )
  target_compile_options(atlas_docs_health_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_docs_health_core_tests COMMAND atlas_docs_health_core_tests)
  add_executable(atlas_char_sheet_core_tests test/atlas_char_sheet_core_test.cpp)
  target_link_libraries(atlas_char_sheet_core_tests PRIVATE atlas_shell_core)
  target_compile_options(atlas_char_sheet_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_char_sheet_core_tests COMMAND atlas_char_sheet_core_tests)

  add_executable(atlas_cast_export_core_tests test/atlas_cast_export_core_test.cpp)
  target_link_libraries(atlas_cast_export_core_tests PRIVATE atlas_shell_core)
  target_compile_options(atlas_cast_export_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_cast_export_core_tests COMMAND atlas_cast_export_core_tests)

  add_executable(atlas_completeness_core_tests test/atlas_completeness_core_test.cpp)
  target_link_libraries(atlas_completeness_core_tests PRIVATE atlas_shell_core)
  target_compile_options(atlas_completeness_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_completeness_core_tests COMMAND atlas_completeness_core_tests)

  add_executable(atlas_retired_names_core_tests test/atlas_retired_names_core_test.cpp)
  target_link_libraries(atlas_retired_names_core_tests PRIVATE atlas_shell_core)
  target_compile_definitions(atlas_retired_names_core_tests PRIVATE
    RP_ATLAS_LORE_INDEX_FIXTURE="${CMAKE_CURRENT_SOURCE_DIR}/../../../../control/test/fixtures/lore_index_v0.json"
    RP_ATLAS_CONCORDANCE_RETIRED_FIXTURE="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures/lore_concordance_retired_sample.json"
  )
  target_compile_options(atlas_retired_names_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME atlas_retired_names_core_tests COMMAND atlas_retired_names_core_tests)
endif()

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(atlas_shell_qt STATIC
    atlas_cast_export.cpp
    atlas_cast_export.hpp
    atlas_char_sheet_export.cpp
    atlas_char_sheet_export.hpp
    atlas_completeness_card.cpp
    atlas_completeness_card.hpp
    atlas_connection_panel.cpp
    atlas_connection_panel.hpp
    atlas_saved_views_panel.cpp
    atlas_saved_views_panel.hpp
    atlas_changes_panel.cpp
    atlas_changes_panel.hpp
    atlas_commit_diff_dialog.cpp
    atlas_commit_diff_dialog.hpp
    atlas_decisions_panel.cpp
    atlas_decisions_panel.hpp
    atlas_docs_health_panel.cpp
    atlas_docs_health_panel.hpp
    atlas_mentions_section.cpp
    atlas_mentions_section.hpp
    atlas_open_questions_panel.cpp
    atlas_open_questions_panel.hpp
    atlas_retired_names_panel.cpp
    atlas_retired_names_panel.hpp
    atlas_screen.cpp
    atlas_screen.hpp
    register.cpp
    register.hpp
  )
  set_target_properties(atlas_shell_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(atlas_shell_qt PUBLIC
    atlas_shell_core
    dashboard_api
    screen_common_qt
    Qt6::Widgets
  )
  # Lane B (#263) map and tiles are added before this directory. Lane D (#265)
  # `atlas_graph_qt` is linked from dashboard/CMakeLists.txt once it exists.
  target_link_libraries(atlas_shell_qt PUBLIC atlas_map_qt atlas_tiles_qt)
  target_compile_options(atlas_shell_qt PRIVATE -Wall -Wextra -Wpedantic)

  # Standalone real-window verification & screenshot harness (Wayland / X11).
  add_executable(atlas_shell_demo demo_main.cpp)
  target_link_libraries(atlas_shell_demo PRIVATE atlas_shell_qt)
  target_compile_options(atlas_shell_demo PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(atlas_shell_gui_smoke test/atlas_shell_gui_smoke_test.cpp)
    target_link_libraries(atlas_shell_gui_smoke PRIVATE atlas_shell_qt)
    target_compile_options(atlas_shell_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME atlas_shell_gui_smoke COMMAND atlas_shell_gui_smoke)
    set_tests_properties(atlas_shell_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")

    add_executable(atlas_char_sheet_gui_smoke test/atlas_char_sheet_gui_smoke_test.cpp)
    target_link_libraries(atlas_char_sheet_gui_smoke PRIVATE atlas_shell_qt)
    target_compile_options(atlas_char_sheet_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME atlas_char_sheet_gui_smoke COMMAND atlas_char_sheet_gui_smoke)
    set_tests_properties(atlas_char_sheet_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")

    add_executable(atlas_cast_export_gui_smoke test/atlas_cast_export_gui_smoke_test.cpp)
    target_link_libraries(atlas_cast_export_gui_smoke PRIVATE atlas_shell_qt)
    target_compile_options(atlas_cast_export_gui_smoke PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME atlas_cast_export_gui_smoke COMMAND atlas_cast_export_gui_smoke)
    set_tests_properties(atlas_cast_export_gui_smoke PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
