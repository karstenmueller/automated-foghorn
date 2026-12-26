/* SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
 * SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * app.c - board layer of the fog horn controller (Raspberry Pi Pico)
 *
 * Pins (Pico board pin numbers in brackets):
 *   GP2..GP6  [4,5,6,7,9]  rotary switch positions 1..5 to GND
 *                          (internal pull-up, low = selected; position 0 unwired = OFF)
 *   GP14      [19]         coil sense: NPN Q2 (BC547) with its base on COIL- via 100k,
 *                          collector to GP14 with the internal pull-up
 *                          (high = COIL- at ground = coil energised, by us or by the
 *                          button, or coil missing; low = COIL- at battery voltage)
 *   GP15      [20]         relay MOSFET gate (IRLZ34N), high = horn on
 *   GP16      [21]         panel LED via 330 ohm, high = on
 *   GP25      (on board)   mirrors the panel LED
 *   VSYS      [39]         +5 V from 78L05, GND [38]
 */
#include "pico/stdlib.h"
#include "hardware/watchdog.h"
#include "app.h"

static seq_t seq;
static absolute_time_t next;

static void out_init(uint pin)
{
    gpio_init(pin);
    gpio_put(pin, 0);           /* level set before the pin becomes an output */
    gpio_set_dir(pin, GPIO_OUT);
}

uint8_t app_read_switch(void)
{
    int pos = 0, lows = 0;
    for (uint i = 0; i < POS_INPUTS; i++) {
        if (!gpio_get(PIN_POS_FIRST + i)) {
            pos = (int)i + 1;
            lows++;
        }
    }
    return (uint8_t)(lows == 1 ? pos : 0);
}

void app_init(void)
{
    out_init(PIN_RELAY);        /* relay off first */
    out_init(PIN_LED);
    out_init(PIN_LED_OB);

    for (uint i = 0; i < POS_INPUTS; i++) {
        gpio_init(PIN_POS_FIRST + i);
        gpio_set_dir(PIN_POS_FIRST + i, GPIO_IN);
        gpio_pull_up(PIN_POS_FIRST + i);
    }
    gpio_init(PIN_SENSE);
    gpio_set_dir(PIN_SENSE, GPIO_IN);
    gpio_pull_up(PIN_SENSE);                /* Q2 pulls it low while COIL- is high */

    seq_init(&seq);
    watchdog_enable(WDT_TIMEOUT_MS, true);  /* pause while a debugger halts the core */
    next = make_timeout_time_ms(TICK_MS);
}

int app_run_once(void)
{
    sleep_until(next);
    int ticks = 0;
    while (absolute_time_diff_us(next, get_absolute_time()) >= 0 && ticks < MAX_CATCH_UP) {
        seq_tick(&seq, app_read_switch(), gpio_get(PIN_SENSE));
        next = delayed_by_ms(next, TICK_MS);
        ticks++;
    }
    if (ticks == MAX_CATCH_UP) {
        next = make_timeout_time_ms(TICK_MS);   /* resync after a long stall */
    }

    gpio_put(PIN_RELAY, seq.relay);
    gpio_put(PIN_LED, seq.led);
    gpio_put(PIN_LED_OB, seq.led);
    watchdog_update();
    return ticks;
}

const seq_t *app_state(void)
{
    return &seq;
}
