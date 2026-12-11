# Build helpers for dashboard/src/screens.
#
#   add_screen          the <name>_core and <name>_qt libraries of a screen
#   add_screen_test     a test program and its ctest entry
#   add_screen_program  a program that is not a test (benchmark, live driver)
#   add_screen_demo     the demo program of a screen, built with DASHBOARD_BUILD_DEMOS
#   add_screen_ctest    one more ctest entry
#
# DIR is the screen's folder, relative to the calling CMakeLists.txt. Library sources are
# relative to it; test and program sources to the same folder under test/; demo_main.cpp
# is in the same folder under demo/ (which has no screens/ level). What gets built lands
# in the folder of the build tree that matches DIR.
# Every target gets the warning flags below.

include_guard(GLOBAL)

# `#include "core/..."`, "net/...", "ui/..." and "screens/..." are resolved from src/;
# tests and demos also resolve "support/..." from test/.
set(DASHBOARD_INCLUDE_ROOT "${PROJECT_SOURCE_DIR}/src")
set(DASHBOARD_TEST_ROOT "${PROJECT_SOURCE_DIR}/test")
set(DASHBOARD_DEMO_ROOT "${PROJECT_SOURCE_DIR}/demo")
option(DASHBOARD_BUILD_DEMOS "Build the demo programs under demo/" ON)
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

# Absolute paths for entries given relative to a folder.
function(_screen_paths out base)
  set(paths)
  foreach(entry IN LISTS ARGN)
    if(NOT IS_ABSOLUTE "${entry}")
      get_filename_component(entry "${base}/${entry}" ABSOLUTE)
    endif()
    list(APPEND paths "${entry}")
  endforeach()
  set(${out} "${paths}" PARENT_SCOPE)
endfunction()

# The folder under `root` that matches the screen folder's place under `source_root`.
function(_screen_mirror out root source_root dir)
  get_filename_component(path "${CMAKE_CURRENT_SOURCE_DIR}/${dir}" ABSOLUTE)
  file(RELATIVE_PATH relative "${source_root}" "${path}")
  set(${out} "${root}/${relative}" PARENT_SCOPE)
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
#   [CORE_LINK <libs>]
#   [QT <sources>]          widget library <name>_qt (AUTOMOC, and AUTORCC for .qrc files)
#   [QT_LINK <libs>]        default: screen_common_qt, <name>_core, Widgets, Network, API
#   [API]                   with QT_LINK: also link dashboard_api when it exists
#   [API_CLIENT]            define RP_DASHBOARD_HAS_API_CLIENT when dashboard_api is linked
#   [ANY_QT])               see screen_qt_enabled
function(add_screen name)
  cmake_parse_arguments(PARSE_ARGV 1 ARG
    "ANY_QT;API;API_CLIENT"
    "DIR"
    "CORE;CORE_LINK;QT;QT_LINK")
  if(ARG_UNPARSED_ARGUMENTS)
    message(FATAL_ERROR "add_screen(${name}): unknown arguments ${ARG_UNPARSED_ARGUMENTS}")
  endif()
  if(NOT ARG_DIR)
    set(ARG_DIR ${name})
  endif()

  if(ARG_CORE)
    _screen_paths(sources "${CMAKE_CURRENT_SOURCE_DIR}/${ARG_DIR}" ${ARG_CORE})
    add_library(${name}_core STATIC ${sources})
    target_include_directories(${name}_core PUBLIC "${DASHBOARD_INCLUDE_ROOT}")
    if(ARG_CORE_LINK)
      target_link_libraries(${name}_core PUBLIC ${ARG_CORE_LINK})
    endif()
    target_compile_options(${name}_core PRIVATE ${DASHBOARD_WARNINGS})
    _screen_place(${name}_core "${ARG_DIR}")
  endif()

  screen_qt_enabled(qt_enabled "${ARG_ANY_QT}")
  if(ARG_QT AND qt_enabled)
    _screen_paths(sources "${CMAKE_CURRENT_SOURCE_DIR}/${ARG_DIR}" ${ARG_QT})
    add_library(${name}_qt STATIC ${sources})
    set_target_properties(${name}_qt PROPERTIES AUTOMOC ON)
    if(sources MATCHES "\\.qrc(;|$)")
      set_target_properties(${name}_qt PROPERTIES AUTORCC ON)
    endif()
    target_include_directories(${name}_qt PUBLIC "${DASHBOARD_INCLUDE_ROOT}")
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
#   [SOURCE_DIR <folder of SOURCES, default the screen's folder under test/>]
#   [DEFINES <definitions>] [AUTOMOC] [NO_WARNINGS])
function(add_screen_program target)
  cmake_parse_arguments(PARSE_ARGV 1 ARG
    "AUTOMOC;NO_WARNINGS"
    "DIR;SOURCE_DIR"
    "SOURCES;LINK;DEFINES")
  if(ARG_UNPARSED_ARGUMENTS)
    message(FATAL_ERROR "add_screen_program(${target}): unknown arguments ${ARG_UNPARSED_ARGUMENTS}")
  endif()
  if(NOT ARG_SOURCE_DIR)
    _screen_mirror(ARG_SOURCE_DIR "${DASHBOARD_TEST_ROOT}" "${DASHBOARD_INCLUDE_ROOT}" "${ARG_DIR}")
  endif()
  _screen_paths(sources "${ARG_SOURCE_DIR}" ${ARG_SOURCES})
  add_executable(${target} ${sources})
  target_include_directories(${target} PRIVATE "${DASHBOARD_TEST_ROOT}")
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
    # should search the folder of the test's sources.
    _screen_output_dir(output "${ARG_DIR}")
    get_filename_component(source_dir "${ARG_SOURCE_DIR}" ABSOLUTE)
    set_target_properties(${target} PROPERTIES QT_SKIP_DEFAULT_TESTCASE_DIRS ON)
    target_compile_definitions(${target} PRIVATE
      QT_TESTCASE_BUILDDIR="${output}"
      QT_TESTCASE_SOURCEDIR="${source_dir}")
  endif()
endfunction()

# add_screen_demo(<target> DIR <folder> [LINK <libs>] [DEFINES <definitions>])
function(add_screen_demo target)
  cmake_parse_arguments(PARSE_ARGV 1 ARG "" "DIR" "LINK;DEFINES")
  if(ARG_UNPARSED_ARGUMENTS)
    message(FATAL_ERROR "add_screen_demo(${target}): unknown arguments ${ARG_UNPARSED_ARGUMENTS}")
  endif()
  if(NOT DASHBOARD_BUILD_DEMOS)
    return()
  endif()
  _screen_mirror(source_dir "${DASHBOARD_DEMO_ROOT}" "${DASHBOARD_INCLUDE_ROOT}/screens" "${ARG_DIR}")
  add_screen_program(${target} DIR "${ARG_DIR}" SOURCE_DIR "${source_dir}" SOURCES demo_main.cpp
    LINK ${ARG_LINK} DEFINES ${ARG_DEFINES})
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
