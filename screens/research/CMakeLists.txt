# Research screen family: the screen with its Bench Lab (benchlab/) and the workflow
# graph editor (graphs/).

# ---- research ----------------------------------------------------------------
# Core: journals, runs, filters, colouring decisions, form validation.
add_screen(research DIR .
  CORE research_model.cpp research_model.hpp research_insights.cpp research_insights.hpp
    research_evidence.cpp research_evidence.hpp json_lite.hpp
    benchlab/bench_model.cpp benchlab/bench_model.hpp
    benchlab/bench_annotate_model.cpp benchlab/bench_annotate_model.hpp
    benchlab/bench_pixels.cpp benchlab/bench_pixels.hpp
  QT research_net.cpp research_net.hpp paper_briefing.cpp
    research_journals_panel.cpp research_journals_panel.hpp
    research_runs_panel.cpp research_runs_panel.hpp
    research_insights_panels.cpp research_insights_panels.hpp
    research_screen.cpp research_screen.hpp register.cpp register.hpp
    benchlab/bench_widgets.cpp benchlab/bench_widgets.hpp
    benchlab/bench_annotate.cpp benchlab/bench_annotate.hpp
    benchlab/bench_inspect.cpp benchlab/bench_inspect.hpp
    benchlab/bench_web.cpp benchlab/bench_web.hpp)

set(research_fixtures RP_RESEARCH_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures")
set(bench_fixtures RP_BENCH_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/benchlab/test/fixtures")

add_screen_test(NAME research_core_tests DIR . SOURCES test/research_core_test.cpp
  LINK research_core DEFINES ${research_fixtures})
add_screen_test(NAME research_insights_tests DIR . SOURCES test/research_insights_test.cpp
  LINK research_core DEFINES ${research_fixtures})
add_screen_test(NAME research_evidence_tests DIR . SOURCES test/research_evidence_test.cpp
  LINK research_core DEFINES ${research_fixtures})
# Bench Lab (Qt-free core).
add_screen_test(NAME bench_core_tests DIR . SOURCES benchlab/test/bench_core_test.cpp
  LINK research_core DEFINES ${bench_fixtures})

if(TARGET research_qt)
  # Bench Lab web panel (steps 4-5): Qt WebEngine is optional. Debian/Ubuntu ship it in
  # qt6-webengine-dev; without root, the dev files can be unpacked next to the system's
  # runtime libraries (see benchlab/README.md) and found through RP_QT_WEBENGINE_CMAKE_DIR.
  option(RP_DASHBOARD_WEBENGINE "Build the Bench Lab web panel with Qt WebEngine when found" ON)
  set(RP_QT_WEBENGINE_CMAKE_DIR "$ENV{HOME}/.local/opt/qt6-webengine-dev/root/usr/lib/x86_64-linux-gnu/cmake"
      CACHE PATH "Extra lib/cmake folder holding Qt6WebEngineWidgets (local unpack of qt6-webengine-dev)")
  if(RP_DASHBOARD_WEBENGINE)
    foreach(_rp_mod WebEngineWidgets WebEngineCore WebChannel Positioning WebEngineCoreTools)
      if(NOT Qt6${_rp_mod}_DIR AND EXISTS "${RP_QT_WEBENGINE_CMAKE_DIR}/Qt6${_rp_mod}")
        set(Qt6${_rp_mod}_DIR "${RP_QT_WEBENGINE_CMAKE_DIR}/Qt6${_rp_mod}" CACHE PATH "" FORCE)
      endif()
    endforeach()
    find_package(Qt6 QUIET COMPONENTS WebEngineWidgets)
  endif()
  if(RP_DASHBOARD_WEBENGINE AND TARGET Qt6::WebEngineWidgets)
    target_link_libraries(research_qt PUBLIC Qt6::WebEngineWidgets)
    target_compile_definitions(research_qt PRIVATE RP_BENCH_HAS_WEBENGINE=1)
    message(STATUS "Bench Lab web panel: Qt WebEngine found")
    # Offscreen, GPU off: the pages take their 2D fallbacks (SwiftShader WebGL crashes the
    # in-process GPU thread under the offscreen platform). The sandbox needs user namespaces.
    set(web_env "QTWEBENGINE_CHROMIUM_FLAGS=--no-sandbox --disable-gpu")
    add_screen_test(NAME bench_web_smoke_test DIR . SOURCES benchlab/test/bench_web_smoke_test.cpp
      LINK research_qt
      DEFINES RP_BENCH_HAS_WEBENGINE=1 ${bench_fixtures}
        RP_BENCH_WEB_DIR="${CMAKE_CURRENT_SOURCE_DIR}/../../web/benchlab"
      ARGS analytics.html GUI ENV "${web_env}" TIMEOUT 120)
    add_screen_ctest(NAME bench_web_lab_smoke_test DIR . COMMAND bench_web_smoke_test lab.html
      GUI ENV "${web_env}" TIMEOUT 120)
    # Insights tab: walks insights/index, flow, density, compare against /research/viz/* fixtures.
    add_screen_ctest(NAME bench_web_insights_smoke_test DIR .
      COMMAND bench_web_smoke_test insights/index.html GUI ENV "${web_env}" TIMEOUT 120)
  else()
    message(STATUS "Bench Lab web panel: Qt WebEngine not found (the Analytics/Lab tabs show a notice)")
  endif()
endif()

add_screen_test(NAME research_gui_smoke_test DIR . SOURCES test/research_gui_smoke_test.cpp
  LINK research_qt DEFINES ${research_fixtures} GUI TIMEOUT 60)
add_screen_test(NAME research_evidence_gui_smoke_test DIR . SOURCES test/research_evidence_gui_smoke_test.cpp
  LINK research_qt DEFINES ${research_fixtures} GUI TIMEOUT 90)
add_screen_test(NAME bench_gui_smoke_test DIR . SOURCES benchlab/test/bench_gui_smoke_test.cpp
  LINK research_qt DEFINES ${bench_fixtures} GUI TIMEOUT 90)
if(TARGET research_qt AND BUILD_TESTING)
  # Not a test: renders the screen offscreen (QWidget::grab) against a control
  # server you start yourself. See the header of the source file.
  add_screen_program(research_offscreen_shots DIR . SOURCES test/research_offscreen_shots.cpp
    LINK research_qt)
endif()

# ---- graphs ------------------------------------------------------------------
# ComfyUI API-format workflow viewer/editor. Core: JSON, parse, validate, layout, edit,
# diff. Qt: ResearchGraphEditor and the create_research_graph_editor() factory.
add_screen(research_graphs DIR graphs
  CORE research_graphs_core.cpp research_graphs_core.hpp research_graphs_json.cpp research_graphs_json.hpp
  CORE_INCLUDES "${DASHBOARD_INCLUDE_ROOT}"
  QT research_graph_editor.cpp research_graph_editor.hpp
  QT_LINK research_graphs_core dashboard_core Qt6::Widgets Qt6::Network)

add_screen_test(NAME research_graphs_core_tests DIR graphs SOURCES test/research_graphs_core_test.cpp
  LINK research_graphs_core)
# Port 9 (discard) on loopback: the object_info fetch fails fast and the test never
# talks to a real ComfyUI.
add_screen_test(NAME research_graphs_gui_smoke DIR graphs SOURCES test/research_graph_editor_gui_smoke_test.cpp
  LINK research_graphs_qt screen_common_qt GUI ENV COMFYUI_URL=http://127.0.0.1:9)

# The graph editor fills the Research screen's Graphs tab.
if(TARGET research_qt AND TARGET research_graphs_qt)
  target_link_libraries(research_qt PUBLIC research_graphs_qt)
  target_compile_definitions(research_qt PRIVATE RP_RESEARCH_HAS_GRAPHS=1)
endif()
