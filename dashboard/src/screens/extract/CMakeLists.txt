# Extract screen family: the libmpv player (player/) and the side panels.

# ---- player ------------------------------------------------------------------
# Core: Qt-free session logic and the libmpv engine, against libmpv-dev when present and
# otherwise loading libmpv.so.2 at run time. Qt: the widget and its OpenGL surface.
find_package(PkgConfig QUIET)
if(PkgConfig_FOUND)
  pkg_check_modules(MPV QUIET IMPORTED_TARGET mpv)
endif()
if(MPV_FOUND)
  set(player_mpv_define RP_DASHBOARD_HAS_MPV_DEV=1)
  set(player_mpv_lib PkgConfig::MPV)
else()
  set(player_mpv_define RP_DASHBOARD_HAS_MPV_DEV=0)
  set(player_mpv_lib ${CMAKE_DL_LIBS})
endif()

add_screen(extract_player DIR player
  CORE mpv_capi.hpp mpv_engine.cpp mpv_engine.hpp mpv_loader.cpp mpv_loader.hpp
    player_session.cpp player_session.hpp shortcuts.cpp shortcuts.hpp time_format.cpp time_format.hpp
  CORE_LINK ${player_mpv_lib}
  QT extract_player_widget.cpp extract_player_widget.hpp mpv_widget.cpp mpv_widget.hpp
    scrub_bar_widget.cpp scrub_bar_widget.hpp time_input_widget.cpp time_input_widget.hpp
    video_tabs_widget.cpp video_tabs_widget.hpp
  QT_LINK extract_player_core Qt6::Widgets Qt6::OpenGLWidgets)
target_compile_definitions(extract_player_core PUBLIC ${player_mpv_define})

add_screen_test(NAME extract_player_core_tests DIR player SOURCES player_core_test.cpp
  LINK extract_player_core)
add_screen_test(NAME extract_player_mpv_live_test DIR player SOURCES mpv_live_test.cpp
  LINK extract_player_core)
# Demos and GUI tests link screen_common_qt to isolate LayoutStore (test/support/isolated_settings.hpp).
if(TARGET extract_player_qt)
  add_screen_demo(extract_player_demo DIR player
    LINK extract_player_qt screen_common_qt)
endif()
add_screen_test(NAME extract_player_gui_smoke DIR player SOURCES player_gui_smoke_test.cpp
  LINK extract_player_qt screen_common_qt GUI)

# ---- screen and side panels --------------------------------------------------
add_screen(extract_side DIR .
  CORE options/options_model.cpp export/export_model.cpp queue/queue_model.cpp
    recents/recents_model.cpp gallery/gallery_model.cpp folder/folder_thumb_cache.cpp
    image_cutter/image_cutter_model.cpp extract_screen_session.cpp
  CORE_LINK dashboard_core
  QT options/options_panel.cpp options/options_panel.hpp export/export_panel.cpp export/export_panel.hpp
    export/frame_picker_dialog.cpp export/frame_picker_dialog.hpp queue/queue_panel.cpp queue/queue_panel.hpp
    recents/recents_panel.cpp recents/recents_panel.hpp gallery/gallery_panel.cpp gallery/gallery_panel.hpp
    gallery/lightbox_dialog.cpp gallery/lightbox_dialog.hpp folder/folder_media_grid.cpp
    folder/folder_media_grid.hpp image_cutter/image_cutter_panel.cpp image_cutter/image_cutter_panel.hpp
    extract_screen.cpp extract_screen.hpp
  QT_LINK screen_common_qt extract_side_core Qt6::Widgets extract_player_qt
  API)

add_screen_test(NAME extract_side_core_tests DIR . SOURCES extract_side_core_test.cpp
  LINK extract_side_core)
# Driven by hand against a running control server.
add_screen_program(extract_side_live_test DIR . SOURCES extract_side_live_test.cpp
  LINK extract_side_core)
add_screen_test(NAME extract_side_gui_smoke_test DIR . SOURCES extract_side_gui_smoke_test.cpp
  LINK extract_side_qt GUI)
