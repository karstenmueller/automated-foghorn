# SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
# SPDX-License-Identifier: GPL-3.0-or-later
# Fog horn controller - Raspberry Pi Pico (RP2040) firmware
#   export PICO_SDK_PATH=/path/to/pico-sdk
#   cmake -B build && cmake --build build      -> build/foghorn.uf2
cmake_minimum_required(VERSION 3.13)
include(pico_sdk_import.cmake)
project(foghorn C CXX ASM)
set(CMAKE_C_STANDARD 11)
pico_sdk_init()

add_executable(foghorn src/main.c src/app.c src/sequencer.c)
target_compile_options(foghorn PRIVATE -Wall -Wextra -Werror)
target_link_libraries(foghorn pico_stdlib hardware_watchdog)
pico_set_program_name(foghorn "Fog horn controller")
# The version comes from the Git tag: CI passes -DFOGHORN_VERSION=<x.y.z>.
set(FOGHORN_VERSION "0.0.0-dev" CACHE STRING "Firmware version, set by CI from the release tag")
pico_set_program_version(foghorn "${FOGHORN_VERSION}")
# no USB serial: the USB port is used for flashing only
pico_enable_stdio_usb(foghorn 0)
pico_enable_stdio_uart(foghorn 0)
pico_add_extra_outputs(foghorn)
