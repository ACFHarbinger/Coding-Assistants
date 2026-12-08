# Build helpers for dashboard/screens.
#
#   add_screen          the <name>_core and <name>_qt libraries of a screen
#   add_screen_test     a test program and its ctest entry
#   add_screen_program  a program that is not a test (demo, benchmark, live driver)
#   add_screen_ctest    one more ctest entry
#
# DIR is the screen's folder, relative to the calling CMakeLists.txt. Source files are
# relative to it, and what gets built lands in the same folder of the build tree.
# Every target gets the warning flags below.

include_guard(GLOBAL)

# The folder that `#include "dashboard/..."` is resolved from.
set(DASHBOARD_INCLUDE_ROOT "${PROJECT_SOURCE_DIR}/..")
set(DASHBOARD_WARNINGS -Wall -Wextra -Wpedantic)

# Qt code needs dashboard_api, which exists when Qt is enabled and found. ANY_QT code is
# also built when Qt is installed but RP_DASHBOARD_ENABLE_QT=OFF (screens/CMakeLists.txt
# looks for it).
function(screen_qt_enabled out any_qt)
  if(TARGET dashboard_api OR (any_qt AND DASHBOARD_ANY_QT_FOUND))
    set(${out} TRUE PARENT_SCOPE)
  else()
    set(${out} FALSE PARENT_SCOPE)
  endif()
endfunction()

# Absolute paths for entries given relative to the screen folder.
function(_screen_paths out dir)
  set(paths)
  foreach(entry IN LISTS ARGN)
    if(NOT IS_ABSOLUTE "${entry}")
      get_filename_component(entry "${CMAKE_CURRENT_SOURCE_DIR}/${dir}/${entry}" ABSOLUTE)
    endif()
    list(APPEND paths "${entry}")
  endforeach()
  set(${out} "${paths}" PARENT_SCOPE)
endfunction()

function(_screen_output_dir out dir)
  get_filename_component(path "${CMAKE_CURRENT_BINARY_DIR}/${dir}" ABSOLUTE)
  set(${out} "${path}" PARENT_SCOPE)
endfunction()

function(_screen_place target dir)
  _screen_output_dir(output "${dir}")
  set_target_properties(${target} PROPERTIES
    ARCHIVE_OUTPUT_DIRECTORY "${output}"
    RUNTIME_OUTPUT_DIRECTORY "${output}"
    AUTOGEN_BUILD_DIR "${output}/${target}_autogen"
  )
endfunction()

# add_screen(<name> [DIR <folder, default name>]
#   [CORE <sources>]        Qt-free library <name>_core
#   [CORE_INCLUDES <dirs>]  default: the screen folder and DASHBOARD_INCLUDE_ROOT
#   [CORE_LINK <libs>]
#   [QT <sources>]          widget library <name>_qt (AUTOMOC, and AUTORCC for .qrc files)
#   [QT_INCLUDES <dirs>]
#   [QT_LINK <libs>]        default: screen_common_qt, <name>_core, Widgets, Network, API
#   [API]                   with QT_LINK: also link dashboard_api when it exists
#   [API_CLIENT]            define RP_DASHBOARD_HAS_API_CLIENT when dashboard_api is linked
#   [ANY_QT])               see screen_qt_enabled
function(add_screen name)
  cmake_parse_arguments(PARSE_ARGV 1 ARG
    "ANY_QT;API;API_CLIENT"
    "DIR"
    "CORE;CORE_INCLUDES;CORE_LINK;QT;QT_INCLUDES;QT_LINK")
  if(ARG_UNPARSED_ARGUMENTS)
    message(FATAL_ERROR "add_screen(${name}): unknown arguments ${ARG_UNPARSED_ARGUMENTS}")
  endif()
  if(NOT ARG_DIR)
    set(ARG_DIR ${name})
  endif()

  if(ARG_CORE)
    _screen_paths(sources "${ARG_DIR}" ${ARG_CORE})
    add_library(${name}_core STATIC ${sources})
    if(NOT ARG_CORE_INCLUDES)
      set(ARG_CORE_INCLUDES . "${DASHBOARD_INCLUDE_ROOT}")
    endif()
    _screen_paths(includes "${ARG_DIR}" ${ARG_CORE_INCLUDES})
    target_include_directories(${name}_core PUBLIC ${includes})
    if(ARG_CORE_LINK)
      target_link_libraries(${name}_core PUBLIC ${ARG_CORE_LINK})
    endif()
    target_compile_options(${name}_core PRIVATE ${DASHBOARD_WARNINGS})
    _screen_place(${name}_core "${ARG_DIR}")
  endif()

  screen_qt_enabled(qt_enabled "${ARG_ANY_QT}")
  if(ARG_QT AND qt_enabled)
    _screen_paths(sources "${ARG_DIR}" ${ARG_QT})
    add_library(${name}_qt STATIC ${sources})
    set_target_properties(${name}_qt PROPERTIES AUTOMOC ON)
    if(sources MATCHES "\\.qrc(;|$)")
      set_target_properties(${name}_qt PROPERTIES AUTORCC ON)
    endif()
    if(ARG_QT_INCLUDES)
      _screen_paths(includes "${ARG_DIR}" ${ARG_QT_INCLUDES})
      target_include_directories(${name}_qt PUBLIC ${includes})
    endif()
    if(NOT ARG_QT_LINK)
      set(ARG_QT_LINK screen_common_qt ${name}_core Qt6::Widgets Qt6::Network)
      set(ARG_API TRUE)
    endif()
    target_link_libraries(${name}_qt PUBLIC ${ARG_QT_LINK})
    if(ARG_API AND TARGET dashboard_api)
      target_link_libraries(${name}_qt PUBLIC dashboard_api)
      if(ARG_API_CLIENT)
        target_compile_definitions(${name}_qt PRIVATE RP_DASHBOARD_HAS_API_CLIENT=1)
      endif()
    endif()
    target_compile_options(${name}_qt PRIVATE ${DASHBOARD_WARNINGS})
    _screen_place(${name}_qt "${ARG_DIR}")
  endif()
endfunction()

# add_screen_program(<target> DIR <folder> SOURCES <files> [LINK <libs>]
#   [DEFINES <definitions>] [AUTOMOC] [NO_WARNINGS])
function(add_screen_program target)
  cmake_parse_arguments(PARSE_ARGV 1 ARG
    "AUTOMOC;NO_WARNINGS"
    "DIR"
    "SOURCES;LINK;DEFINES")
  if(ARG_UNPARSED_ARGUMENTS)
    message(FATAL_ERROR "add_screen_program(${target}): unknown arguments ${ARG_UNPARSED_ARGUMENTS}")
  endif()
  _screen_paths(sources "${ARG_DIR}" ${ARG_SOURCES})
  add_executable(${target} ${sources})
  if(ARG_AUTOMOC)
    set_target_properties(${target} PROPERTIES AUTOMOC ON)
  endif()
  target_link_libraries(${target} PRIVATE ${ARG_LINK})
  if(ARG_DEFINES)
    target_compile_definitions(${target} PRIVATE ${ARG_DEFINES})
  endif()
  if(NOT ARG_NO_WARNINGS)
    target_compile_options(${target} PRIVATE ${DASHBOARD_WARNINGS})
  endif()
  _screen_place(${target} "${ARG_DIR}")
  if(Qt6::Test IN_LIST ARG_LINK)
    # Qt6::Test would name the folders of the calling CMakeLists.txt; QFINDTESTDATA
    # should search the screen's.
    _screen_output_dir(output "${ARG_DIR}")
    get_filename_component(source_dir "${CMAKE_CURRENT_SOURCE_DIR}/${ARG_DIR}" ABSOLUTE)
    set_target_properties(${target} PROPERTIES QT_SKIP_DEFAULT_TESTCASE_DIRS ON)
    target_compile_definitions(${target} PRIVATE
      QT_TESTCASE_BUILDDIR="${output}"
      QT_TESTCASE_SOURCEDIR="${source_dir}")
  endif()
endfunction()

# add_screen_ctest(NAME <test> DIR <folder> COMMAND <command...>
#   [GUI] [ENV <VAR=value>...] [TIMEOUT <seconds>] [SKIP_RETURN_CODE <code>])
# GUI runs the test offscreen; ENV adds to that environment.
function(add_screen_ctest)
  cmake_parse_arguments(PARSE_ARGV 0 ARG
    "GUI"
    "NAME;DIR;TIMEOUT;SKIP_RETURN_CODE"
    "COMMAND;ENV")
  if(ARG_UNPARSED_ARGUMENTS)
    message(FATAL_ERROR "add_screen_ctest(${ARG_NAME}): unknown arguments ${ARG_UNPARSED_ARGUMENTS}")
  endif()
  if(NOT BUILD_TESTING)
    return()
  endif()
  _screen_output_dir(output "${ARG_DIR}")
  add_test(NAME ${ARG_NAME} COMMAND ${ARG_COMMAND} WORKING_DIRECTORY "${output}")
  set(environment ${ARG_ENV})
  if(ARG_GUI)
    list(PREPEND environment QT_QPA_PLATFORM=offscreen)
  endif()
  if(environment)
    set_tests_properties(${ARG_NAME} PROPERTIES ENVIRONMENT "${environment}")
  endif()
  if(DEFINED ARG_TIMEOUT)
    set_tests_properties(${ARG_NAME} PROPERTIES TIMEOUT ${ARG_TIMEOUT})
  endif()
  if(DEFINED ARG_SKIP_RETURN_CODE)
    set_tests_properties(${ARG_NAME} PROPERTIES SKIP_RETURN_CODE ${ARG_SKIP_RETURN_CODE})
  endif()
endfunction()

# add_screen_test(NAME <test> DIR <folder> SOURCES <files> [LINK <libs>]
#   [DEFINES <definitions>] [ARGS <arguments>] [AUTOMOC] [NO_WARNINGS]
#   [GUI [ANY_QT]] [ENV <VAR=value>...] [TIMEOUT <seconds>] [SKIP_RETURN_CODE <code>]
#   [LIVE_PORT_ENV <variable>])
# Nothing is built with BUILD_TESTING=OFF, nor a GUI test without its Qt code. With
# LIVE_PORT_ENV the program is always built, and registered only when that environment
# variable names the port of a running control server.
function(add_screen_test)
  cmake_parse_arguments(PARSE_ARGV 0 ARG
    "AUTOMOC;NO_WARNINGS;GUI;ANY_QT"
    "NAME;DIR;TIMEOUT;SKIP_RETURN_CODE;LIVE_PORT_ENV"
    "SOURCES;LINK;DEFINES;ARGS;ENV")
  if(ARG_UNPARSED_ARGUMENTS)
    message(FATAL_ERROR "add_screen_test(${ARG_NAME}): unknown arguments ${ARG_UNPARSED_ARGUMENTS}")
  endif()
  if(NOT BUILD_TESTING)
    return()
  endif()
  screen_qt_enabled(qt_enabled "${ARG_ANY_QT}")
  if(ARG_GUI AND NOT qt_enabled)
    return()
  endif()

  set(flags)
  foreach(flag AUTOMOC NO_WARNINGS)
    if(ARG_${flag})
      list(APPEND flags ${flag})
    endif()
  endforeach()
  add_screen_program(${ARG_NAME} DIR "${ARG_DIR}" SOURCES ${ARG_SOURCES}
    LINK ${ARG_LINK} DEFINES ${ARG_DEFINES} ${flags})

  set(arguments ${ARG_ARGS})
  if(ARG_LIVE_PORT_ENV)
    if(NOT DEFINED ENV{${ARG_LIVE_PORT_ENV}})
      return()
    endif()
    list(APPEND arguments --host 127.0.0.1 --port $ENV{${ARG_LIVE_PORT_ENV}})
  endif()

  set(properties)
  if(ARG_GUI)
    list(APPEND properties GUI)
  endif()
  if(ARG_ENV)
    list(APPEND properties ENV ${ARG_ENV})
  endif()
  if(DEFINED ARG_TIMEOUT)
    list(APPEND properties TIMEOUT ${ARG_TIMEOUT})
  endif()
  if(DEFINED ARG_SKIP_RETURN_CODE)
    list(APPEND properties SKIP_RETURN_CODE ${ARG_SKIP_RETURN_CODE})
  endif()
  add_screen_ctest(NAME ${ARG_NAME} DIR "${ARG_DIR}" COMMAND ${ARG_NAME} ${arguments} ${properties})
endfunction()
