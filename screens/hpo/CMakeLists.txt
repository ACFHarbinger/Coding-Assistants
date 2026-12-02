cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_hpo LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

add_library(hpo_core STATIC
  hpo_model.cpp
  hpo_model.hpp
)
target_include_directories(hpo_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(hpo_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(hpo_core_tests test/hpo_core_test.cpp)
  target_link_libraries(hpo_core_tests PRIVATE hpo_core)
  target_compile_options(hpo_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME hpo_core_tests COMMAND hpo_core_tests)
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)
if(RP_DASHBOARD_ENABLE_QT)
  find_package(Qt6 QUIET COMPONENTS Widgets Network)
else()
  set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(hpo_qt STATIC
    hpo_screen.cpp
    hpo_screen.hpp
    register.cpp
    register.hpp
  )
  set_target_properties(hpo_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(hpo_qt PUBLIC
    hpo_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_api)
    target_link_libraries(hpo_qt PUBLIC dashboard_api)
    target_compile_definitions(hpo_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_include_directories(hpo_qt PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/../../..)
  target_compile_options(hpo_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(hpo_gui_smoke_test test/hpo_gui_smoke_test.cpp)
    target_link_libraries(hpo_gui_smoke_test PRIVATE hpo_qt screen_common_qt)
    add_test(NAME hpo_gui_smoke_test COMMAND hpo_gui_smoke_test)
    set_tests_properties(hpo_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
