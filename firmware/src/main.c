/* SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
 * SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * main.c - automatic fog horn controller, Raspberry Pi Pico (RP2040)
 *
 * Based on Nick Tyler, "DIY automated fog horn for £30", Practical Boat
 * Owner, 15 January 2026. A rotary switch selects the
 * COLREGS Rule 35 signal, a relay drives the existing horn, the manual horn
 * button stays wired in parallel and always works.
 *
 * Pins and board handling: see app.c. Signal logic: see sequencer.c.
 *
 * Safety:
 *   - relay output is driven low before anything else and on every reset
 *   - hardware watchdog (2 s) resets the MCU if the main loop stalls
 *   - sequencer limits one continuous blast to 8 s and detects a stuck button
 *     or a disconnected relay (sense low > 15 s -> LED flickers; automatic
 *     signals continue, so a broken sense wire cannot silence the horn)
 *   - a short or an open between switch positions reads as OFF
 */
#include "app.h"

int main(void)
{
    app_init();
    for (;;) {
        app_run_once();
    }
}
