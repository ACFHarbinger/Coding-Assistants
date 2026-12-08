cmake_minimum_required(VERSION 3.22)

# Cast screen: character statistics over the control server's /cast routes.
# `cast_core` parses the replies with Qt's JSON types, so both layers need Qt.

if(RP_DASHBOARD_ENABLE_QT AND Qt6_FOUND)
  add_library(cast_core STATIC
    cast_detail_parse.cpp
    cast_model.cpp
    cast_model.hpp
    cast_parse_common.hpp
    cast_reply.cpp
    cast_reply.hpp
    cast_types.hpp
  )
  target_include_directories(cast_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/../../..)
  target_link_libraries(cast_core PUBLIC Qt6::Core)
  target_compile_options(cast_core PRIVATE -Wall -Wextra -Wpedantic)

  add_library(cast_qt STATIC
    cast_bar_chart.cpp
    cast_chart.cpp
    cast_chart.hpp
    cast_characters_view.cpp
    cast_characters_view.hpp
    cast_charts.hpp
    cast_designer_view.cpp
    cast_designer_view.hpp
    cast_fetch.cpp
    cast_health_view.cpp
    cast_health_view.hpp
    cast_lookalikes_view.cpp
    cast_lookalikes_view.hpp
    cast_matrix_chart.cpp
    cast_overview_view.cpp
    cast_overview_view.hpp
    cast_profile_panel.cpp
    cast_profile_panel.hpp
    cast_relations_view.cpp
    cast_relations_view.hpp
    cast_scatter_chart.cpp
    cast_screen.cpp
    cast_screen.hpp
    cast_squads_view.cpp
    cast_squads_view.hpp
    cast_theme.cpp
    cast_theme.hpp
    cast_view_base.hpp
    cast_widgets.cpp
    cast_widgets.hpp
    register.cpp
    register.hpp
  )
  set_target_properties(cast_qt PROPERTIES AUTOMOC ON)
  target_link_libraries(cast_qt PUBLIC
    cast_core
    screen_common_qt
    dashboard_api
    dashboard_core
    Qt6::Widgets
  )
  target_compile_options(cast_qt PRIVATE -Wall -Wextra -Wpedantic)

  if(BUILD_TESTING)
    set(_cast_fixtures CAST_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/test/fixtures")

    add_executable(cast_core_tests test/cast_core_test.cpp)
    target_link_libraries(cast_core_tests PRIVATE cast_core)
    target_compile_definitions(cast_core_tests PRIVATE ${_cast_fixtures})
    target_compile_options(cast_core_tests PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME cast_core_tests COMMAND cast_core_tests)

    add_executable(cast_gui_smoke_test test/cast_gui_smoke_test.cpp)
    target_link_libraries(cast_gui_smoke_test PRIVATE cast_qt)
    target_compile_definitions(cast_gui_smoke_test PRIVATE ${_cast_fixtures})
    target_compile_options(cast_gui_smoke_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME cast_gui_smoke_test COMMAND cast_gui_smoke_test)
    set_tests_properties(cast_gui_smoke_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")

    add_executable(cast_gui_states_test test/cast_gui_states_test.cpp)
    target_link_libraries(cast_gui_states_test PRIVATE cast_qt)
    target_compile_definitions(cast_gui_states_test PRIVATE ${_cast_fixtures})
    target_compile_options(cast_gui_states_test PRIVATE -Wall -Wextra -Wpedantic)
    add_test(NAME cast_gui_states_test COMMAND cast_gui_states_test)
    set_tests_properties(cast_gui_states_test PROPERTIES ENVIRONMENT "QT_QPA_PLATFORM=offscreen")
  endif()
endif()
