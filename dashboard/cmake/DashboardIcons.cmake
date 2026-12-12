# The dashboard icon set is Rogue Play's UI art (game/art/ui), which lives in the host repository,
# not here. resources/icons/dashboard_icons.qrc lists it with paths relative to a Rogue Play
# checkout (../../../game/art/ui); this turns that list into <build>/dashboard_icons.qrc with
# absolute paths and leaves out every file that is not there, so the dashboard also builds
# when Coding-Assistants is used on its own.
#
# The art dir is the first of: -DDASHBOARD_UI_ART_DIR=<dir>, $ROGUE_PLAY_HOST_ROOT/game/art/ui,
# and game/art/ui one, two or three directories above dashboard/.
set(DASHBOARD_UI_ART_DIR "" CACHE PATH "game/art/ui of the host (Rogue Play) repository; empty = look for it")

function(dashboard_generate_icons_qrc OUT_VAR)
  set(_dir "${DASHBOARD_UI_ART_DIR}")
  if(NOT _dir)
    set(_candidates)
    if(DEFINED ENV{ROGUE_PLAY_HOST_ROOT} AND NOT "$ENV{ROGUE_PLAY_HOST_ROOT}" STREQUAL "")
      list(APPEND _candidates "$ENV{ROGUE_PLAY_HOST_ROOT}/game/art/ui")
    endif()
    list(APPEND _candidates
      "${PROJECT_SOURCE_DIR}/../game/art/ui"
      "${PROJECT_SOURCE_DIR}/../../game/art/ui"
      "${PROJECT_SOURCE_DIR}/../../../game/art/ui")
    foreach(_c IN LISTS _candidates)
      if(IS_DIRECTORY "${_c}")
        cmake_path(NORMAL_PATH _c OUTPUT_VARIABLE _dir)
        break()
      endif()
    endforeach()
  endif()

  set(_src "${PROJECT_SOURCE_DIR}/resources/icons/dashboard_icons.qrc")
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${_src}")
  file(STRINGS "${_src}" _lines)
  set(_out "<!DOCTYPE RCC><RCC version=\"1.0\">\n  <qresource prefix=\"/\">\n")
  set(_kept 0)
  set(_total 0)
  foreach(_line IN LISTS _lines)
    if(_line MATCHES "<file alias=\"([^\"]+)\">\\.\\./\\.\\./\\.\\./game/art/ui/([^<]+)</file>")
      math(EXPR _total "${_total} + 1")
      if(_dir AND EXISTS "${_dir}/${CMAKE_MATCH_2}")
        string(APPEND _out "    <file alias=\"${CMAKE_MATCH_1}\">${_dir}/${CMAKE_MATCH_2}</file>\n")
        math(EXPR _kept "${_kept} + 1")
      endif()
    endif()
  endforeach()
  string(APPEND _out "  </qresource>\n</RCC>\n")
  set(_qrc "${CMAKE_CURRENT_BINARY_DIR}/dashboard_icons.qrc")
  file(WRITE "${_qrc}" "${_out}")
  if(_dir)
    message(STATUS "Dashboard icons: ${_kept}/${_total} from ${_dir}")
  else()
    message(STATUS "Dashboard icons: host game/art/ui not found; building without the icon set")
  endif()
  set(${OUT_VAR} "${_qrc}" PARENT_SCOPE)
endfunction()
