cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_jobs LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

add_library(jobs_core STATIC
  jobs_model.cpp
  jobs_model.hpp
  json_lite.hpp
)
target_include_directories(jobs_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(jobs_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(jobs_core_tests test/jobs_core_test.cpp)
  target_link_libraries(jobs_core_tests PRIVATE jobs_core)
  target_compile_options(jobs_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME jobs_core_tests COMMAND jobs_core_tests)

  add_executable(jobs_live_test test/jobs_live_test.cpp)
  target_link_libraries(jobs_live_test PRIVATE jobs_core)
  target_compile_options(jobs_live_test PRIVATE -Wall -Wextra -Wpedantic)
  if(DEFINED ENV{RP_JOBS_LIVE_PORT})
    add_test(NAME jobs_live_test
             COMMAND jobs_live_test --host 127.0.0.1 --port $ENV{RP_JOBS_LIVE_PORT})
  endif()
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)
if(RP_DASHBOARD_ENABLE_QT)
  find_package(Qt6 QUIET COMPONENTS Widgets Network)
else()
  set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(jobs_qt STATIC
    jobs_screen.cpp
    jobs_screen.hpp
    register.cpp
    register.hpp
  )
  set_target_properties(jobs_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(jobs_qt PUBLIC
    screen_common_qt
    jobs_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(jobs_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(jobs_qt PUBLIC dashboard_api)
    target_compile_definitions(jobs_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(jobs_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    find_package(Qt6 REQUIRED COMPONENTS Test)
    add_executable(jobs_gui_smoke_test test/jobs_gui_smoke_test.cpp)
    target_link_libraries(jobs_gui_smoke_test PRIVATE jobs_qt Qt6::Test)
    target_compile_options(jobs_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME jobs_gui_smoke_test COMMAND jobs_gui_smoke_test)
    set_tests_properties(jobs_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
