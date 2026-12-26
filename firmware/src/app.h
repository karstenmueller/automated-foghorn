/* SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
 * SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * app.h - board layer of the fog horn controller (Raspberry Pi Pico)
 *
 * Connects the hardware-independent sequencer to the Pico's GPIOs, the
 * 10 ms tick and the watchdog. Split from main.c so that the host tests can
 * run it against a stubbed Pico SDK (see test/stubs).
 */
#ifndef APP_H
#define APP_H

#include <stdint.h>
#include "sequencer.h"

#define PIN_RELAY       15
#define PIN_SENSE       14
#define PIN_LED         16
#define PIN_LED_OB      25
#define PIN_POS_FIRST   2      /* GP2..GP6 = switch positions 1..5 */
#define POS_INPUTS      5

#define WDT_TIMEOUT_MS  2000
#define MAX_CATCH_UP    10     /* ticks; after a longer stall, resync instead of bursting */

/* Set up GPIOs (relay output low first), the sequencer and the watchdog. */
void app_init(void);

/* Wait for the next 10 ms tick, run the sequencer for every tick that is due
 * (at most MAX_CATCH_UP), drive the outputs and feed the watchdog.
 * Returns the number of sequencer ticks run. */
int app_run_once(void);

/* Rotary switch position 0..5; none or more than one input low reads as 0 (OFF). */
uint8_t app_read_switch(void);

/* Sequencer state, for the host tests. */
const seq_t *app_state(void);

#endif /* APP_H */
