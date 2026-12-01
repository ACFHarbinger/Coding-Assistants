cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_research LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# Qt-free model: journals, runs, filters, colouring decisions, form validation.
add_library(research_core STATIC
  research_model.cpp
  research_model.hpp
  research_insights.cpp
  research_insights.hpp
  research_evidence.cpp
  research_evidence.hpp
  json_lite.hpp
  benchlab/bench_model.cpp
  benchlab/bench_model.hpp
  benchlab/bench_annotate_model.cpp
  benchlab/bench_annotate_model.hpp
  benchlab/bench_pixels.cpp
  benchlab/bench_pixels.hpp
)
target_include_directories(research_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(research_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(research_core_tests test/research_core_test.cpp)
  target_link_libraries(research_core_tests PRIVATE research_core)
  target_compile_definitions(research_core_tests PRIVATE
    RP_RESEARCH_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures")
  target_compile_options(research_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME research_core_tests COMMAND research_core_tests)

  add_executable(research_insights_tests test/research_insights_test.cpp)
  target_link_libraries(research_insights_tests PRIVATE research_core)
  target_compile_definitions(research_insights_tests PRIVATE
    RP_RESEARCH_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures")
  target_compile_options(research_insights_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME research_insights_tests COMMAND research_insights_tests)

  add_executable(research_evidence_tests test/research_evidence_test.cpp)
  target_link_libraries(research_evidence_tests PRIVATE research_core)
  target_compile_definitions(research_evidence_tests PRIVATE
    RP_RESEARCH_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures")
  target_compile_options(research_evidence_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME research_evidence_tests COMMAND research_evidence_tests)

  # Bench Lab (Qt-free core).
  add_executable(bench_core_tests benchlab/test/bench_core_test.cpp)
  target_link_libraries(bench_core_tests PRIVATE research_core)
  target_compile_definitions(bench_core_tests PRIVATE
    RP_BENCH_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/benchlab/test/fixtures")
  target_compile_options(bench_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME bench_core_tests COMMAND bench_core_tests)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)
if(RP_DASHBOARD_ENABLE_QT)
  find_package(Qt6 QUIET COMPONENTS Widgets Network)
else()
  set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(research_qt STATIC
    research_net.cpp
    research_net.hpp
    research_journals_panel.cpp
    research_journals_panel.hpp
    research_runs_panel.cpp
    research_runs_panel.hpp
    research_insights_panels.cpp
    research_insights_panels.hpp
    research_screen.cpp
    research_screen.hpp
    register.cpp
    register.hpp
    benchlab/bench_widgets.cpp
    benchlab/bench_widgets.hpp
    benchlab/bench_annotate.cpp
    benchlab/bench_annotate.hpp
    benchlab/bench_inspect.cpp
    benchlab/bench_inspect.hpp
  )
  set_target_properties(research_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(research_qt PUBLIC
    screen_common_qt
    research_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(research_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(research_qt PUBLIC dashboard_api)
    target_compile_definitions(research_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(research_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(research_gui_smoke_test test/research_gui_smoke_test.cpp)
    target_link_libraries(research_gui_smoke_test PRIVATE research_qt)
    target_compile_definitions(research_gui_smoke_test PRIVATE
      RP_RESEARCH_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures")
    target_compile_options(research_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME research_gui_smoke_test COMMAND research_gui_smoke_test)
    set_tests_properties(research_gui_smoke_test PROPERTIES
      ENVIRONMENT "QT_QPA_PLATFORM=offscreen"
      TIMEOUT 60)

    add_executable(research_evidence_gui_smoke_test test/research_evidence_gui_smoke_test.cpp)
    target_link_libraries(research_evidence_gui_smoke_test PRIVATE research_qt)
    target_compile_definitions(research_evidence_gui_smoke_test PRIVATE
      RP_RESEARCH_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures")
    target_compile_options(research_evidence_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME research_evidence_gui_smoke_test COMMAND research_evidence_gui_smoke_test)
    set_tests_properties(research_evidence_gui_smoke_test PROPERTIES
      ENVIRONMENT "QT_QPA_PLATFORM=offscreen"
      TIMEOUT 90)

    add_executable(bench_gui_smoke_test benchlab/test/bench_gui_smoke_test.cpp)
    target_link_libraries(bench_gui_smoke_test PRIVATE research_qt)
    target_compile_definitions(bench_gui_smoke_test PRIVATE
      RP_BENCH_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/benchlab/test/fixtures")
    target_compile_options(bench_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME bench_gui_smoke_test COMMAND bench_gui_smoke_test)
    set_tests_properties(bench_gui_smoke_test PROPERTIES
      ENVIRONMENT "QT_QPA_PLATFORM=offscreen"
      TIMEOUT 90)

    # Not a test: renders the screen offscreen (QWidget::grab) against a control
    # server you start yourself. See the header of the source file.
    add_executable(research_offscreen_shots test/research_offscreen_shots.cpp)
    target_link_libraries(research_offscreen_shots PRIVATE research_qt)
    target_compile_options(research_offscreen_shots PRIVATE -Wall -Wextra -Wpedantic)
  endif()
endif()
