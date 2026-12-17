# Adapted from the NEST extension module example
# Copyright (C) 2004 The NEST Initiative
# Modified 2026-12-17: minimal build for the Brian2-style Poisson generator.
# SPDX-License-Identifier: GPL-2.0-or-later

cmake_minimum_required(VERSION 3.19)

# Use the nest-config belonging to the NEST installation that will load
# this module, not one from a different Python environment.
if(with-nest)
    set(NEST_CONFIG "${with-nest}")
else()
    find_program(NEST_CONFIG NAMES nest-config REQUIRED)
endif()

function(nest_config option output)
    execute_process(
        COMMAND "${NEST_CONFIG}" "${option}"
        RESULT_VARIABLE result
        OUTPUT_VARIABLE value
        OUTPUT_STRIP_TRAILING_WHITESPACE
    )
    if(NOT result EQUAL 0)
        message(FATAL_ERROR "Failed to run ${NEST_CONFIG} ${option}: ${result}")
    endif()
    set(${output} "${value}" PARENT_SCOPE)
endfunction()

nest_config(--version NEST_VERSION)
if(NOT NEST_VERSION MATCHES "(^|[^0-9])3\\.9([^0-9]|$)")
    message(FATAL_ERROR "This module targets NEST 3.9.x, not ${NEST_VERSION}.")
endif()

# Adopt the compiler and compile/link flags of the installed NEST.
# Explicit CMAKE_CXX_COMPILER is allowed for relocatable binary packages.
nest_config(--compiler NEST_COMPILER)
if(NOT DEFINED CMAKE_CXX_COMPILER)
    set(CMAKE_CXX_COMPILER "${NEST_COMPILER}")
endif()

project(morenimodule LANGUAGES CXX)

nest_config(--prefix NEST_PREFIX)
nest_config(--libdir NEST_LIBDIR)
nest_config(--cflags NEST_CXXFLAGS)
nest_config(--includes NEST_INCLUDES)
nest_config(--libs NEST_LIBS)

if(CMAKE_INSTALL_PREFIX_INITIALIZED_TO_DEFAULT)
    set(CMAKE_INSTALL_PREFIX "${NEST_PREFIX}" CACHE PATH "Installation prefix" FORCE)
endif()

# nest-config commonly reports a relative libdir. Normalize an absolute
# libdir under the NEST prefix so a custom installation prefix works too.
if(IS_ABSOLUTE "${NEST_LIBDIR}")
    file(RELATIVE_PATH NEST_LIBDIR_RELATIVE "${NEST_PREFIX}" "${NEST_LIBDIR}")
    if(NOT NEST_LIBDIR_RELATIVE MATCHES "^\\.\\.")
        set(NEST_LIBDIR "${NEST_LIBDIR_RELATIVE}")
    endif()
endif()

separate_arguments(NEST_COMPILE_OPTIONS NATIVE_COMMAND "${NEST_CXXFLAGS}")
separate_arguments(NEST_INCLUDE_OPTIONS NATIVE_COMMAND "${NEST_INCLUDES}")
separate_arguments(NEST_LINK_LIBRARIES NATIVE_COMMAND "${NEST_LIBS}")

# Avoid hard-coded paths to libpthread from the NEST build environment.
if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    list(TRANSFORM NEST_LINK_LIBRARIES
         REPLACE "^/.*/libpthread\\.so$" "-pthread")
endif()

add_library(morenimodule MODULE
    src/morenimodule.cpp
    src/brian2_poisson_generator.cpp
    src/brian2_poisson_generator.h
)
target_compile_definitions(morenimodule PRIVATE LTX_MODULE)
target_compile_options(morenimodule PRIVATE
    ${NEST_COMPILE_OPTIONS}
    ${NEST_INCLUDE_OPTIONS}
)
target_link_libraries(morenimodule PRIVATE ${NEST_LINK_LIBRARIES})
set_target_properties(morenimodule PROPERTIES PREFIX "")

install(TARGETS morenimodule LIBRARY DESTINATION "${NEST_LIBDIR}/nest")

message(STATUS "NEST version: ${NEST_VERSION}")
message(STATUS "NEST compiler: ${NEST_COMPILER}")
message(STATUS "Module compiler: ${CMAKE_CXX_COMPILER}")
message(STATUS "Module installation: ${CMAKE_INSTALL_PREFIX}/${NEST_LIBDIR}/nest")
