cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(rp_dashboard_playtests LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

# 1. Qt-free core library (`playtests_core`) - parsing, payloads, upload pre-checks.
add_library(playtests_core STATIC
  json_lite.hpp
  playtests_model.cpp
  playtests_model.hpp
)
target_include_directories(playtests_core PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}
  ${CMAKE_CURRENT_SOURCE_DIR}/../../..
)
target_compile_options(playtests_core PRIVATE -Wall -Wextra -Wpedantic)

if(BUILD_TESTING)
  add_executable(playtests_core_tests test/playtests_core_test.cpp)
  target_link_libraries(playtests_core_tests PRIVATE playtests_core)
  target_compile_options(playtests_core_tests PRIVATE -Wall -Wextra -Wpedantic)
  add_test(NAME playtests_core_tests COMMAND playtests_core_tests)
endif()

# 2. Qt 6 Widgets layer (`playtests_qt`) + registration + offscreen GUI smoke.
find_package(Qt6 QUIET COMPONENTS Widgets Network)
if(Qt6_FOUND AND TARGET dashboard_api)
  find_package(Qt6 QUIET COMPONENTS Multimedia MultimediaWidgets)
  add_library(playtests_qt STATIC
    register.cpp
    register.hpp
    playtests_screen.cpp
    playtests_screen.hpp
    media_panel.cpp
    media_panel.hpp
    telemetry_panel.cpp
    telemetry_panel.hpp
    compare_view.cpp
    compare_view.hpp
    qt_json.hpp
  )
  set_target_properties(playtests_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(playtests_qt PUBLIC
    screen_common_qt
    playtests_core
    Qt6::Widgets
    Qt6::Network
  )
  if(Qt6Multimedia_FOUND AND Qt6MultimediaWidgets_FOUND)
    target_link_libraries(playtests_qt PUBLIC Qt6::Multimedia Qt6::MultimediaWidgets)
    target_compile_definitions(playtests_qt PUBLIC RP_PLAYTESTS_HAS_MULTIMEDIA=1)
  endif()
  if(TARGET dashboard_core)
    target_link_libraries(playtests_qt PUBLIC dashboard_core)
  endif()
  if(TARGET dashboard_api)
    target_link_libraries(playtests_qt PUBLIC dashboard_api)
    target_compile_definitions(playtests_qt PUBLIC RP_DASHBOARD_HAS_API_CLIENT=1)
  endif()
  target_compile_options(playtests_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    add_executable(playtests_gui_smoke_test test/playtests_gui_smoke_test.cpp)
    target_link_libraries(playtests_gui_smoke_test PRIVATE playtests_qt)
    target_compile_options(playtests_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME playtests_gui_smoke_test COMMAND playtests_gui_smoke_test)
    set_tests_properties(playtests_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")

    # Driver for a real loopback control server; started by test/run_playtests_live.py.
    add_executable(playtests_live_driver test/playtests_live_driver.cpp)
    target_link_libraries(playtests_live_driver PRIVATE playtests_qt)
    target_compile_options(playtests_live_driver PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME playtests_live_smoke
             COMMAND python3 ${CMAKE_CURRENT_SOURCE_DIR}/test/run_playtests_live.py
                     --bin $<TARGET_FILE:playtests_live_driver>)
    set_tests_properties(playtests_live_smoke PROPERTIES TIMEOUT 120)
  endif()
endif()
