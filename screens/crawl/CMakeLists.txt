cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_crawl LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# 1. Qt-free core library (`crawl_core`) — always builds & runs under ctest.
add_library(crawl_core STATIC
  json_lite.hpp
  crawl_model.cpp
  crawl_model.hpp
)
target_include_directories(crawl_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(crawl_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(crawl_core_tests test/crawl_core_test.cpp)
  target_link_libraries(crawl_core_tests PRIVATE crawl_core)
  target_compile_options(crawl_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME crawl_core_tests COMMAND crawl_core_tests)
endif()

# 2. Qt 6 Widgets layer (`crawl_qt`) + registration + offscreen GUI smoke.
find_package(Qt6 QUIET COMPONENTS Widgets Network)
if(Qt6_FOUND)
  add_library(crawl_qt STATIC
    register.cpp
    register.hpp
    crawl_screen.cpp
    crawl_screen.hpp
  )
  set_target_properties(crawl_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(crawl_qt PUBLIC
    screen_common_qt
    crawl_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(crawl_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(crawl_qt PUBLIC dashboard_api)
    target_compile_definitions(crawl_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(crawl_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(crawl_gui_smoke_test test/crawl_gui_smoke_test.cpp)
    target_link_libraries(crawl_gui_smoke_test PRIVATE crawl_qt)
    target_compile_options(crawl_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME crawl_gui_smoke_test COMMAND crawl_gui_smoke_test)
    set_tests_properties(crawl_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
