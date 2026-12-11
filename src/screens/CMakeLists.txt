# Every dashboard screen. Each has a Qt-free <name>_core library with its tests and, with
# Qt, a <name>_qt widget library with an offscreen GUI smoke test. The helpers are in
# cmake/DashboardScreen.cmake. The extract, research and atlas families have their own
# CMakeLists.txt.

# ANY_QT screens build their widgets whenever Qt is installed, even with
# RP_DASHBOARD_ENABLE_QT=OFF. The result is kept apart from Qt6_FOUND, which a later
# optional find_package can overwrite.
find_package(Qt6 QUIET COMPONENTS Widgets Network)
set(DASHBOARD_ANY_QT_FOUND ${Qt6_FOUND})
if(TARGET dashboard_api AND BUILD_TESTING)
  find_package(Qt6 REQUIRED COMPONENTS Test)
endif()

# Shared screen widgets and the QSettings layout helper.
add_screen(screen_common DIR ../ui/frame ANY_QT
  QT layout_store.cpp layout_store.hpp screen_status_strip.cpp screen_status_strip.hpp
  QT_LINK Qt6::Widgets dashboard_core)

add_subdirectory(extract)

# ---- stitch ------------------------------------------------------------------
add_screen(stitch
  CORE stitch_model.cpp workspace_model.cpp
  CORE_LINK dashboard_core
  QT stitch_screen.cpp stitch_screen.hpp workspace_screen.cpp workspace_screen.hpp)
add_screen_test(NAME stitch_core_tests DIR stitch SOURCES stitch_core_test.cpp LINK stitch_core)
# Driven by hand against a running control server.
add_screen_program(stitch_live_test DIR stitch SOURCES stitch_live_test.cpp LINK stitch_core)
add_screen_test(NAME stitch_gui_smoke_test DIR stitch SOURCES stitch_gui_smoke_test.cpp LINK stitch_qt GUI)

# ---- review ------------------------------------------------------------------
# Embedded clip playback reuses the Extract player when it is built.
set(review_player_sources)
set(review_player_lib)
set(review_player_define)
if(TARGET extract_player_qt)
  set(review_player_sources clip_player_widget.cpp)
  set(review_player_lib extract_player_qt)
  set(review_player_define RP_REVIEW_WITH_PLAYER=1)
endif()
add_screen(review
  CORE review_model.cpp meta/meta_model.cpp
  CORE_LINK dashboard_core
  QT review_screen.cpp meta_panel_widget.cpp review_thumb_provider.cpp ${review_player_sources}
    ${PROJECT_SOURCE_DIR}/resources/icons/dashboard_icons.qrc
  QT_LINK screen_common_qt review_core Qt6::Widgets Qt6::Network ${review_player_lib}
  API)
if(TARGET review_qt AND review_player_define)
  target_compile_definitions(review_qt PRIVATE ${review_player_define})
endif()
add_screen_test(NAME review_core_tests DIR review SOURCES review_core_test.cpp LINK review_core)
add_screen_program(meta_core_tests DIR review SOURCES meta_core_test.cpp LINK review_core)
add_screen_ctest(NAME meta_core_tests DIR review COMMAND meta_core_tests)
add_screen_program(compare_core_tests DIR review SOURCES compare_core_test.cpp LINK review_core)
add_screen_ctest(NAME compare_core_tests DIR review COMMAND compare_core_tests)
# Registered only when RP_REVIEW_LIVE_PORT is exported, so a plain ctest stays hermetic.
add_screen_program(review_live_test DIR review SOURCES review_live_test.cpp LINK review_core)
if(DEFINED ENV{RP_REVIEW_LIVE_PORT})
  add_screen_ctest(NAME review_live_test DIR review
    COMMAND review_live_test --host 127.0.0.1 --port $ENV{RP_REVIEW_LIVE_PORT})
endif()
add_screen_test(NAME review_gui_smoke_test DIR review SOURCES review_gui_smoke_test.cpp
  LINK review_qt DEFINES ${review_player_define} AUTOMOC GUI)

# ---- tasks -------------------------------------------------------------------
add_screen(tasks
  CORE tasks_model.cpp tasks_model.hpp
  QT register.cpp register.hpp tasks_screen.cpp tasks_screen.hpp)
add_screen_test(NAME tasks_core_tests DIR tasks SOURCES tasks_core_test.cpp LINK tasks_core)
add_screen_test(NAME tasks_live_test DIR tasks SOURCES tasks_live_test.cpp LINK tasks_core
  LIVE_PORT_ENV RP_TASKS_LIVE_PORT)
add_screen_test(NAME tasks_gui_smoke_test DIR tasks SOURCES tasks_gui_smoke_test.cpp LINK tasks_qt GUI)

# ---- overview ----------------------------------------------------------------
add_screen(overview
  CORE overview_model.cpp overview_model.hpp
  QT overview_screen.cpp overview_screen.hpp register.cpp register.hpp)
add_screen_test(NAME overview_core_tests DIR overview SOURCES overview_core_test.cpp LINK overview_core)
add_screen_test(NAME overview_live_test DIR overview SOURCES overview_live_test.cpp LINK overview_core
  LIVE_PORT_ENV RP_OVERVIEW_LIVE_PORT)
add_screen_test(NAME overview_gui_smoke_test DIR overview SOURCES overview_gui_smoke_test.cpp
  LINK overview_qt GUI)

# ---- jobs --------------------------------------------------------------------
add_screen(jobs
  CORE jobs_model.cpp jobs_model.hpp
  QT jobs_screen.cpp jobs_screen.hpp register.cpp register.hpp)
add_screen_test(NAME jobs_core_tests DIR jobs SOURCES jobs_core_test.cpp LINK jobs_core)
add_screen_test(NAME jobs_live_test DIR jobs SOURCES jobs_live_test.cpp LINK jobs_core
  LIVE_PORT_ENV RP_JOBS_LIVE_PORT)
add_screen_test(NAME jobs_gui_smoke_test DIR jobs SOURCES jobs_gui_smoke_test.cpp
  LINK jobs_qt Qt6::Test GUI)

# ---- hpo ---------------------------------------------------------------------
add_screen(hpo
  CORE hpo_model.cpp hpo_model.hpp
  QT hpo_screen.cpp hpo_screen.hpp register.cpp register.hpp
  QT_LINK hpo_core Qt6::Widgets Qt6::Network
  API API_CLIENT)
add_screen_test(NAME hpo_core_tests DIR hpo SOURCES hpo_core_test.cpp LINK hpo_core)
add_screen_test(NAME hpo_gui_smoke_test DIR hpo SOURCES hpo_gui_smoke_test.cpp
  LINK hpo_qt screen_common_qt NO_WARNINGS GUI)

add_subdirectory(research)

# ---- workbench ---------------------------------------------------------------
# Node editor: spec, graph validation, auto-layout, persistence and config export.
add_screen(workbench
  CORE workbench_json.cpp workbench_json.hpp workbench_spec.cpp workbench_spec.hpp
    workbench_graph.cpp workbench_graph.hpp
  QT workbench_canvas.cpp workbench_canvas.hpp workbench_widget.cpp workbench_widget.hpp
    register.cpp register.hpp
  QT_LINK workbench_core Qt6::Widgets
  API)
add_screen_test(NAME workbench_core_tests DIR workbench SOURCES workbench_core_test.cpp LINK workbench_core)
add_screen_test(NAME workbench_gui_smoke_test DIR workbench SOURCES workbench_gui_smoke_test.cpp
  LINK workbench_qt screen_common_qt Qt6::Widgets GUI)

# ---- bench_review ------------------------------------------------------------
add_screen(bench_review ANY_QT API_CLIENT
  CORE bench_review_model.cpp bench_review_model.hpp
  QT register.cpp register.hpp bench_review_screen.cpp bench_review_screen.hpp)
add_screen_test(NAME bench_review_core_tests DIR bench_review SOURCES bench_review_core_test.cpp
  LINK bench_review_core)
add_screen_test(NAME bench_review_gui_smoke_test DIR bench_review SOURCES bench_review_gui_smoke_test.cpp
  LINK bench_review_qt GUI ANY_QT)

# ---- library -----------------------------------------------------------------
add_screen(library
  CORE library_model.cpp library_model.hpp
  QT library_screen.cpp library_screen.hpp register.cpp register.hpp)
add_screen_test(NAME library_core_tests DIR library SOURCES library_core_test.cpp LINK library_core)
add_screen_test(NAME library_live_test DIR library SOURCES library_live_test.cpp LINK library_core
  LIVE_PORT_ENV RP_LIBRARY_LIVE_PORT)
add_screen_test(NAME library_gui_smoke_test DIR library SOURCES library_gui_smoke_test.cpp
  LINK library_qt GUI)

# ---- curate ------------------------------------------------------------------
add_screen(curate
  CORE curate_model.cpp
  CORE_LINK dashboard_core
  QT curate_screen.cpp curate_screen.hpp register.cpp register.hpp)
add_screen_test(NAME curate_core_tests DIR curate SOURCES curate_core_test.cpp LINK curate_core)
add_screen_test(NAME curate_live_test DIR curate SOURCES curate_live_test.cpp LINK curate_core
  LIVE_PORT_ENV RP_CURATE_LIVE_PORT)
add_screen_test(NAME curate_gui_smoke_test DIR curate SOURCES curate_gui_smoke_test.cpp LINK curate_qt GUI)

# ---- dataset -----------------------------------------------------------------
add_screen(dataset
  CORE dataset_model.cpp
  CORE_LINK dashboard_core
  QT dataset_screen.cpp dataset_screen.hpp register.cpp register.hpp)
add_screen_test(NAME dataset_core_tests DIR dataset SOURCES dataset_core_test.cpp LINK dataset_core)
add_screen_test(NAME dataset_gui_smoke_test DIR dataset SOURCES dataset_gui_smoke_test.cpp
  LINK dataset_qt GUI)

# ---- inspect -----------------------------------------------------------------
add_screen(inspect
  CORE inspect_model.cpp
  QT inspect_screen.cpp inspect_screen.hpp register.cpp register.hpp)
add_screen_test(NAME inspect_core_tests DIR inspect SOURCES inspect_core_test.cpp LINK inspect_core)
add_screen_test(NAME inspect_gui_smoke_test DIR inspect SOURCES inspect_gui_smoke_test.cpp
  LINK inspect_qt GUI)

# ---- gallery, media, studio --------------------------------------------------
add_screen(gallery
  CORE gallery_core_model.cpp
  CORE_LINK dashboard_core
  QT gallery_screen.cpp gallery_screen.hpp register.cpp register.hpp)
add_screen_test(NAME gallery_core_tests DIR gallery SOURCES gallery_core_test.cpp LINK gallery_core)
add_screen_test(NAME gallery_gui_smoke_test DIR gallery SOURCES gallery_gui_smoke_test.cpp
  LINK gallery_qt GUI)

add_screen(media
  CORE media_core_model.cpp
  CORE_LINK dashboard_core
  QT media_screen.cpp media_screen.hpp register.cpp register.hpp)
add_screen_test(NAME media_core_tests DIR media SOURCES media_core_test.cpp LINK media_core)
add_screen_test(NAME media_gui_smoke_test DIR media SOURCES media_gui_smoke_test.cpp LINK media_qt GUI)

add_screen(studio
  CORE studio_model.cpp
  CORE_LINK dashboard_core
  QT studio_screen.cpp studio_screen.hpp register.cpp register.hpp)
add_screen_test(NAME studio_core_tests DIR studio SOURCES studio_core_test.cpp LINK studio_core)
add_screen_test(NAME studio_gui_smoke_test DIR studio SOURCES studio_gui_smoke_test.cpp
  LINK studio_qt GUI)

# Built with the tests but driven by hand against a running control server.
if(BUILD_TESTING)
  foreach(screen gallery media studio)
    add_screen_program(${screen}_live_test DIR ${screen} SOURCES ${screen}_live_test.cpp
      LINK ${screen}_core)
  endforeach()
endif()

# ---- training, drafts, presets, provenance, search ---------------------------
add_screen(training
  CORE training_model.cpp
  CORE_LINK dashboard_core
  QT training_screen.cpp training_screen.hpp)
add_screen_test(NAME training_core_tests DIR training SOURCES training_core_test.cpp LINK training_core)
add_screen_test(NAME training_live_test DIR training SOURCES training_live_test.cpp LINK training_core
  LIVE_PORT_ENV RP_TRAINING_LIVE_PORT)
add_screen_test(NAME training_gui_smoke_test DIR training SOURCES training_gui_smoke_test.cpp
  LINK training_qt Qt6::Test GUI)

add_screen(drafts
  CORE drafts_model.cpp
  CORE_LINK dashboard_core
  QT drafts_screen.cpp drafts_screen.hpp)
add_screen_test(NAME drafts_core_tests DIR drafts SOURCES drafts_core_test.cpp LINK drafts_core)
add_screen_test(NAME drafts_live_test DIR drafts SOURCES drafts_live_test.cpp LINK drafts_core
  LIVE_PORT_ENV RP_DRAFTS_LIVE_PORT)
add_screen_test(NAME drafts_gui_smoke_test DIR drafts SOURCES drafts_gui_smoke_test.cpp
  LINK drafts_qt Qt6::Test GUI)

add_screen(presets
  CORE presets_model.cpp
  CORE_LINK dashboard_core
  QT presets_screen.cpp presets_screen.hpp)
add_screen_test(NAME presets_core_tests DIR presets SOURCES presets_core_test.cpp LINK presets_core)
add_screen_test(NAME presets_live_test DIR presets SOURCES presets_live_test.cpp LINK presets_core
  LIVE_PORT_ENV RP_PRESETS_LIVE_PORT)
add_screen_test(NAME presets_gui_smoke_test DIR presets SOURCES presets_gui_smoke_test.cpp
  LINK presets_qt Qt6::Test GUI)

add_screen(provenance
  CORE provenance_model.cpp
  CORE_LINK dashboard_core
  QT provenance_screen.cpp provenance_screen.hpp)
add_screen_test(NAME provenance_core_tests DIR provenance SOURCES provenance_core_test.cpp
  LINK provenance_core)
add_screen_test(NAME provenance_live_test DIR provenance SOURCES provenance_live_test.cpp
  LINK provenance_core LIVE_PORT_ENV RP_PROVENANCE_LIVE_PORT)
add_screen_test(NAME provenance_gui_smoke_test DIR provenance SOURCES provenance_gui_smoke_test.cpp
  LINK provenance_qt Qt6::Test GUI)

add_screen(search
  CORE search_model.cpp
  CORE_LINK dashboard_core
  QT search_screen.cpp search_screen.hpp)
add_screen_test(NAME search_core_tests DIR search SOURCES search_core_test.cpp LINK search_core)
add_screen_test(NAME search_live_test DIR search SOURCES search_live_test.cpp LINK search_core
  LIVE_PORT_ENV RP_SEARCH_LIVE_PORT)
add_screen_test(NAME search_gui_smoke_test DIR search SOURCES search_gui_smoke_test.cpp
  LINK search_qt Qt6::Test GUI)

# ---- stats, economy ----------------------------------------------------------
add_screen(stats ANY_QT API_CLIENT
  CORE stats_model.cpp stats_model.hpp
  QT register.cpp register.hpp stats_screen.cpp stats_screen.hpp)
add_screen_test(NAME stats_core_tests DIR stats SOURCES stats_core_test.cpp LINK stats_core)
add_screen_test(NAME stats_gui_smoke_test DIR stats SOURCES stats_gui_smoke_test.cpp
  LINK stats_qt GUI ANY_QT)

add_screen(economy ANY_QT API_CLIENT
  CORE economy_model.cpp economy_model.hpp
  QT register.cpp register.hpp economy_screen.cpp economy_screen.hpp)
add_screen_test(NAME economy_core_tests DIR economy SOURCES economy_core_test.cpp LINK economy_core)
add_screen_test(NAME economy_gui_smoke_test DIR economy SOURCES economy_gui_smoke_test.cpp
  LINK economy_qt GUI ANY_QT)

# ---- cast --------------------------------------------------------------------
# Character statistics over the control server's /cast routes. cast_core parses the
# replies with Qt's JSON types, so the whole screen needs Qt.
if(TARGET dashboard_api)
  add_screen(cast
    CORE cast_detail_parse.cpp cast_model.cpp cast_model.hpp cast_parse_common.hpp
      cast_reply.cpp cast_reply.hpp cast_types.hpp
    CORE_LINK Qt6::Core
    QT cast_bar_chart.cpp cast_chart.cpp cast_chart.hpp cast_characters_view.cpp
      cast_characters_view.hpp cast_charts.hpp cast_designer_view.cpp cast_designer_view.hpp
      cast_fetch.cpp cast_health_view.cpp cast_health_view.hpp cast_lookalikes_view.cpp
      cast_lookalikes_view.hpp cast_matrix_chart.cpp cast_overview_view.cpp
      cast_overview_view.hpp cast_profile_panel.cpp cast_profile_panel.hpp
      cast_relations_view.cpp cast_relations_view.hpp cast_scatter_chart.cpp cast_screen.cpp
      cast_screen.hpp cast_squads_view.cpp cast_squads_view.hpp cast_theme.cpp cast_theme.hpp
      cast_view_base.hpp cast_widgets.cpp cast_widgets.hpp register.cpp register.hpp)
  set(cast_fixtures_define CAST_FIXTURE_DIR="${DASHBOARD_TEST_ROOT}/screens/cast/fixtures")
  add_screen_test(NAME cast_core_tests DIR cast SOURCES cast_core_test.cpp LINK cast_core
    DEFINES ${cast_fixtures_define})
  add_screen_test(NAME cast_gui_smoke_test DIR cast SOURCES cast_gui_smoke_test.cpp
    LINK cast_qt DEFINES ${cast_fixtures_define} GUI)
  add_screen_test(NAME cast_gui_states_test DIR cast SOURCES cast_gui_states_test.cpp
    LINK cast_qt DEFINES ${cast_fixtures_define} GUI)
  # QTest::wheelEvent, the only public way to send a window-system wheel, is Qt 6.8+.
  if(TARGET Qt6::Test AND Qt6Test_VERSION VERSION_GREATER_EQUAL 6.8)
    add_screen_test(NAME cast_gui_wheel_test DIR cast SOURCES cast_gui_wheel_test.cpp
      LINK cast_qt Qt6::Test DEFINES ${cast_fixtures_define} GUI)
  endif()
endif()

# ---- playtests ---------------------------------------------------------------
set(playtests_media_libs)
if(TARGET dashboard_api)
  find_package(Qt6 QUIET COMPONENTS Multimedia MultimediaWidgets)
  if(Qt6Multimedia_FOUND AND Qt6MultimediaWidgets_FOUND)
    set(playtests_media_libs Qt6::Multimedia Qt6::MultimediaWidgets)
  endif()
endif()
# Core: parsing, payloads and upload pre-checks.
add_screen(playtests
  CORE playtests_model.cpp playtests_model.hpp
  QT register.cpp register.hpp playtests_screen.cpp playtests_screen.hpp media_panel.cpp media_panel.hpp
    telemetry_panel.cpp telemetry_panel.hpp compare_view.cpp compare_view.hpp qt_json.hpp
  QT_LINK screen_common_qt playtests_core Qt6::Widgets Qt6::Network ${playtests_media_libs}
  API)
if(TARGET playtests_qt AND playtests_media_libs)
  target_compile_definitions(playtests_qt PUBLIC RP_PLAYTESTS_HAS_MULTIMEDIA=1)
endif()
add_screen_test(NAME playtests_core_tests DIR playtests SOURCES playtests_core_test.cpp LINK playtests_core)
add_screen_test(NAME playtests_gui_smoke_test DIR playtests SOURCES playtests_gui_smoke_test.cpp
  LINK playtests_qt GUI)
if(TARGET playtests_qt AND BUILD_TESTING)
  # Driver for a real loopback control server; started by test/screens/playtests/run_playtests_live.py.
  add_screen_program(playtests_live_driver DIR playtests SOURCES playtests_live_driver.cpp
    LINK playtests_qt)
  add_screen_ctest(NAME playtests_live_smoke DIR playtests TIMEOUT 120
    COMMAND python3 ${DASHBOARD_TEST_ROOT}/screens/playtests/run_playtests_live.py
      --bin $<TARGET_FILE:playtests_live_driver>)
endif()

# ---- bus, telemetry ----------------------------------------------------------
add_screen(bus ANY_QT API_CLIENT
  CORE bus_model.cpp bus_model.hpp kanban_model.cpp kanban_model.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp bus_screen.cpp bus_screen.hpp bus_row_style.cpp bus_row_style.hpp
    kanban_board.cpp kanban_board.hpp)
add_screen_test(NAME bus_core_tests DIR bus SOURCES bus_core_test.cpp LINK bus_core)
add_screen_test(NAME bus_agent_colors_tests DIR bus SOURCES agent_colors_test.cpp LINK dashboard_core)
add_screen_test(NAME bus_kanban_core_tests DIR bus SOURCES kanban_core_test.cpp LINK bus_core
  DEFINES BUS_FIXTURE_DIR="${DASHBOARD_TEST_ROOT}/screens/bus/fixtures")
add_screen_test(NAME bus_kanban_gui_smoke_test DIR bus SOURCES kanban_gui_smoke_test.cpp LINK bus_qt
  DEFINES BUS_FIXTURE_DIR="${DASHBOARD_TEST_ROOT}/screens/bus/fixtures" GUI ANY_QT)
add_screen_test(NAME bus_gui_smoke_test DIR bus SOURCES bus_gui_smoke_test.cpp LINK bus_qt GUI ANY_QT)

add_screen(telemetry ANY_QT API_CLIENT
  CORE telemetry_theme.hpp telemetry_model.cpp telemetry_model.hpp
  QT register.cpp register.hpp telemetry_screen.cpp telemetry_screen.hpp
    telemetry_widgets.cpp telemetry_widgets.hpp)
add_screen_test(NAME telemetry_core_tests DIR telemetry SOURCES telemetry_core_test.cpp LINK telemetry_core)
add_screen_test(NAME telemetry_gui_smoke_test DIR telemetry SOURCES telemetry_gui_smoke_test.cpp
  LINK telemetry_qt GUI ANY_QT)

# ---- server ------------------------------------------------------------------
# Core: form and settings model, validation, uptime formatting, ServerControl interface.
add_screen(server ANY_QT API_CLIENT
  CORE server_core.cpp server_core.hpp
  CORE_LINK dashboard_core
  QT register.cpp register.hpp server_screen.cpp server_screen.hpp
  QT_LINK screen_common_qt server_core Qt6::Widgets
  API)
add_screen_test(NAME server_core_tests DIR server SOURCES server_core_test.cpp LINK server_core)
add_screen_test(NAME server_gui_smoke_test DIR server SOURCES server_gui_smoke_test.cpp
  LINK server_qt GUI ANY_QT)

# ---- report, crawl, blind, editor --------------------------------------------
add_screen(report ANY_QT API_CLIENT
  CORE report_model.cpp report_model.hpp
  QT register.cpp register.hpp report_screen.cpp report_screen.hpp)
add_screen_test(NAME report_core_tests DIR report SOURCES report_core_test.cpp LINK report_core)
add_screen_test(NAME report_gui_smoke_test DIR report SOURCES report_gui_smoke_test.cpp
  LINK report_qt GUI ANY_QT)

add_screen(crawl ANY_QT API_CLIENT
  CORE crawl_model.cpp crawl_model.hpp
  QT register.cpp register.hpp crawl_screen.cpp crawl_screen.hpp)
add_screen_test(NAME crawl_core_tests DIR crawl SOURCES crawl_core_test.cpp LINK crawl_core)
add_screen_test(NAME crawl_gui_smoke_test DIR crawl SOURCES crawl_gui_smoke_test.cpp
  LINK crawl_qt GUI ANY_QT)

add_screen(blind ANY_QT API_CLIENT
  CORE blind_model.cpp blind_model.hpp best_of_four_model.cpp best_of_four_model.hpp
  QT register.cpp register.hpp blind_screen.cpp blind_screen.hpp
    best_of_four_widget.cpp best_of_four_widget.hpp)
add_screen_test(NAME blind_core_tests DIR blind SOURCES blind_core_test.cpp LINK blind_core)
add_screen_test(NAME blind_gui_smoke_test DIR blind SOURCES blind_gui_smoke_test.cpp
  LINK blind_qt GUI ANY_QT)

add_screen(editor ANY_QT API_CLIENT
  CORE editor_model.cpp editor_model.hpp
  QT register.cpp register.hpp editor_screen.cpp editor_screen.hpp)
add_screen_test(NAME editor_core_tests DIR editor SOURCES editor_core_test.cpp LINK editor_core)
add_screen_test(NAME editor_gui_smoke_test DIR editor SOURCES editor_gui_smoke_test.cpp
  LINK editor_qt GUI ANY_QT)

add_subdirectory(atlas)
