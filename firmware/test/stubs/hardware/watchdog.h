/* SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
 * SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef STUB_HARDWARE_WATCHDOG_H
#define STUB_HARDWARE_WATCHDOG_H
#include <stdint.h>
#include <stdbool.h>
void watchdog_enable(uint32_t delay_ms, bool pause_on_debug);
void watchdog_update(void);
#endif
