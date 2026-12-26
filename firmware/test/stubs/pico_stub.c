/* SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
 * SPDX-License-Identifier: GPL-3.0-or-later */
/* Fake GPIO, clock and watchdog for host tests of app.c */
#include <string.h>
#include "pico/stdlib.h"
#include "hardware/watchdog.h"

stub_t stub;

void stub_reset(void)
{
    memset(&stub, 0, sizeof stub);
    for (int i = 0; i < STUB_PINS; i++) stub.level[i] = true;   /* inputs idle high */
}

void gpio_init(uint pin)            { stub.is_out[pin] = false; }
void gpio_put(uint pin, bool v)     { stub.level[pin] = v; }
bool gpio_get(uint pin)             { return stub.level[pin]; }
void gpio_pull_up(uint pin)         { stub.pulled_up[pin] = true; }
void gpio_disable_pulls(uint pin)   { stub.pulled_up[pin] = false; }
void gpio_set_dir(uint pin, bool out)
{
    if (out && !stub.is_out[pin]) {
        stub.dir_out_order[stub.dir_out_count++] = (int)pin;
        stub.level_when_made_out[pin] = stub.level[pin];
    }
    stub.is_out[pin] = out;
}

absolute_time_t get_absolute_time(void)                        { return stub.now_us; }
absolute_time_t make_timeout_time_ms(uint32_t ms)              { return stub.now_us + (uint64_t)ms * 1000u; }
absolute_time_t delayed_by_ms(absolute_time_t t, uint32_t ms)  { return t + (uint64_t)ms * 1000u; }
int64_t absolute_time_diff_us(absolute_time_t f, absolute_time_t t) { return (int64_t)(t - f); }
void sleep_until(absolute_time_t t)                            { if (stub.now_us < t) stub.now_us = t; }

void watchdog_enable(uint32_t delay_ms, bool pause) { (void)pause; stub.wdt_enabled = (int)delay_ms; }
void watchdog_update(void)                         { stub.wdt_feeds++; }
