/* SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
 * SPDX-License-Identifier: GPL-3.0-or-later */
/* Minimal stand-in for the Pico SDK, for host tests of app.c only. */
#ifndef STUB_PICO_STDLIB_H
#define STUB_PICO_STDLIB_H
#include <stdint.h>
#include <stdbool.h>

typedef unsigned int uint;
typedef uint64_t absolute_time_t;      /* microseconds */
#define GPIO_OUT 1
#define GPIO_IN  0
#define STUB_PINS 30

void gpio_init(uint pin);
void gpio_put(uint pin, bool value);
bool gpio_get(uint pin);
void gpio_set_dir(uint pin, bool out);
void gpio_pull_up(uint pin);
void gpio_disable_pulls(uint pin);

absolute_time_t get_absolute_time(void);
absolute_time_t make_timeout_time_ms(uint32_t ms);
absolute_time_t delayed_by_ms(absolute_time_t t, uint32_t ms);
int64_t absolute_time_diff_us(absolute_time_t from, absolute_time_t to);
void sleep_until(absolute_time_t t);

/* test control */
typedef struct {
    bool     level[STUB_PINS];       /* output level, or input level set by the test */
    bool     is_out[STUB_PINS];
    bool     pulled_up[STUB_PINS];
    uint64_t now_us;
    int      wdt_enabled;
    long     wdt_feeds;
    /* order check: was the relay pin's level 0 when it became an output? */
    int      dir_out_order[STUB_PINS];
    int      dir_out_count;
    bool     level_when_made_out[STUB_PINS];
} stub_t;
extern stub_t stub;
void stub_reset(void);
#endif
