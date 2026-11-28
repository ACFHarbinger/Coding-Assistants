cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_library LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

add_library(library_core STATIC
  json_lite.hpp
  library_model.cpp
  library_model.hpp
)
target_include_directories(library_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(library_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(library_core_tests test/library_core_test.cpp)
  target_link_libraries(library_core_tests PRIVATE library_core)
  target_compile_options(library_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME library_core_tests COMMAND library_core_tests)

  add_executable(library_live_test test/library_live_test.cpp)
  target_link_libraries(library_live_test PRIVATE library_core)
  target_compile_options(library_live_test PRIVATE -Wall -Wextra -Wpedantic)
  if(DEFINED ENV{RP_LIBRARY_LIVE_PORT})
    add_test(NAME library_live_test
             COMMAND library_live_test --host 127.0.0.1 --port $ENV{RP_LIBRARY_LIVE_PORT})
  endif()
endif()

option(RP_DASHBOARD_ENABLE_QT "Enable Qt 6 widget targets when Qt6 is installed" ON)
if(RP_DASHBOARD_ENABLE_QT)
  find_package(Qt6 QUIET COMPONENTS Widgets Network)
else()
  set(Qt6_FOUND FALSE)
endif()
if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(library_qt STATIC
    library_screen.cpp
    library_screen.hpp
    register.cpp
    register.hpp
  )
  set_target_properties(library_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(library_qt PUBLIC
    screen_common_qt
    library_core
    Qt6::Widgets
    Qt6::Network
  )
  if(TARGET dashboard_core)
    target_link_libraries(library_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(library_qt PUBLIC dashboard_api)
    target_compile_definitions(library_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(library_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(library_gui_smoke_test test/library_gui_smoke_test.cpp)
    target_link_libraries(library_gui_smoke_test PRIVATE library_qt)
    target_compile_options(library_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME library_gui_smoke_test COMMAND library_gui_smoke_test)
    set_tests_properties(library_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
