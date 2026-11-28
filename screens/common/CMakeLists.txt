cmake_minimum_required(VERSION 3.22)

# Shared screen widgets & QSettings layout helper (status strip #252, layout store #258).
# Qt 6 Widgets only; every dashboard screen links this target.
find_package(Qt6 QUIET COMPONENTS Widgets)
if(Qt6_FOUND)
  add_library(screen_common_qt STATIC
    layout_store.cpp
    layout_store.hpp
    screen_status_strip.cpp
    screen_status_strip.hpp
  )
  set_target_properties(screen_common_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(screen_common_qt PUBLIC Qt6::Widgets)
  if(TARGET dashboard_core)
    target_link_libraries(screen_common_qt PUBLIC dashboard_core)
  else()
    target_sources(screen_common_qt PRIVATE
      ${CMAKE_CURRENT_SOURCE_DIR}/../../core/layout_keys.cpp
      ${CMAKE_CURRENT_SOURCE_DIR}/../../core/url_policy.cpp
    )
    target_include_directories(screen_common_qt PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/../../..)
  endif()
  target_include_directories(screen_common_qt PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
  target_compile_options(screen_common_qt PRIVATE -Wall -Wextra -Wpedantic)
endif()
