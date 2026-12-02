cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_bench_review LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

add_library(bench_review_core STATIC
  json_lite.hpp
  bench_review_model.cpp
  bench_review_model.hpp
)
target_include_directories(bench_review_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(bench_review_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(bench_review_core_tests test/bench_review_core_test.cpp)
  target_link_libraries(bench_review_core_tests PRIVATE bench_review_core)
  target_compile_options(bench_review_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME bench_review_core_tests COMMAND bench_review_core_tests)
endif()

find_package(Qt6 QUIET COMPONENTS Widgets Network)
if(Qt6_FOUND)
  add_library(bench_review_qt STATIC
    register.cpp
    register.hpp
    bench_review_screen.cpp
    bench_review_screen.hpp
  )
  set_target_properties(bench_review_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(bench_review_qt PUBLIC
    screen_common_qt
    bench_review_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(bench_review_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(bench_review_qt PUBLIC dashboard_api)
    target_compile_definitions(bench_review_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(bench_review_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(bench_review_gui_smoke_test test/bench_review_gui_smoke_test.cpp)
    target_link_libraries(bench_review_gui_smoke_test PRIVATE
      bench_review_qt
    )
    target_compile_options(bench_review_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME bench_review_gui_smoke_test COMMAND bench_review_gui_smoke_test)
    set_tests_properties(bench_review_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
