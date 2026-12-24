/*
 * main.c - automatic fog horn controller, Raspberry Pi Pico (RP2040)
 *
 * Based on Nick Tyler, "DIY automated fog horn for £30", Practical Boat
 * Owner, 15 January 2026. A rotary switch selects the
 * COLREGS Rule 35 signal, a relay drives the existing horn, the manual horn
 * button stays wired in parallel and always works.
 *
 * Pins (Pico board pin numbers in brackets):
 *   GP2..GP6  [4,5,6,7,9]  rotary switch positions 1..5 to GND
 *                          (internal pull-up, low = selected; position 0 unwired = OFF)
 *   GP14      [19]         coil sense: COIL- via 100k / 22k divider + 3.3 V zener
 *                          (low = COIL- at ground = coil energised, by us or by the button)
 *   GP15      [20]         relay MOSFET gate (IRLZ34N), high = horn on
 *   GP16      [21]         panel LED via 330 ohm, high = on
 *   GP25      (on board)   mirrors the panel LED
 *   VSYS      [39]         +5 V from 78L05, GND [38]
 *
 * Safety:
 *   - relay output is driven low before anything else and on every reset
 *   - hardware watchdog (2 s) resets the MCU if the main loop stalls
 *   - sequencer limits one continuous blast to 8 s and detects a stuck button
 *     or a disconnected relay (sense low > 15 s -> LED flickers; automatic
 *     signals continue, so a broken sense wire cannot silence the horn)
 *   - a short or an open between switch positions reads as OFF
 */
#include "pico/stdlib.h"
#include "hardware/watchdog.h"
#include "sequencer.h"

#define PIN_RELAY   15
#define PIN_SENSE   14
#define PIN_LED     16
#define PIN_LED_OB  25

static const uint PIN_POS[5] = { 2, 3, 4, 5, 6 };

#define WDT_TIMEOUT_MS  2000
#define MAX_CATCH_UP    10      /* ticks; after a longer stall, resync instead of bursting */

static seq_t seq;

/* The sequencer decodes a resistor-ladder ADC value; feed it the matching step. */
static uint8_t read_switch_as_adc(void)
{
    int pos = 0, lows = 0;
    for (int i = 0; i < 5; i++) {
        if (!gpio_get(PIN_POS[i])) { pos = i + 1; lows++; }
    }
    if (lows != 1) pos = 0;
    return (uint8_t)(pos * 51);
}

static void out_init(uint pin)
{
    gpio_init(pin);
    gpio_put(pin, 0);
    gpio_set_dir(pin, GPIO_OUT);
}

int main(void)
{
    out_init(PIN_RELAY);                    /* relay off first */
    out_init(PIN_LED);
    out_init(PIN_LED_OB);

    for (int i = 0; i < 5; i++) {
        gpio_init(PIN_POS[i]);
        gpio_set_dir(PIN_POS[i], GPIO_IN);
        gpio_pull_up(PIN_POS[i]);
    }
    gpio_init(PIN_SENSE);
    gpio_set_dir(PIN_SENSE, GPIO_IN);
    gpio_disable_pulls(PIN_SENSE);          /* the divider defines the level */

    seq_init(&seq);
    watchdog_enable(WDT_TIMEOUT_MS, true);  /* pause while a debugger halts the core */

    absolute_time_t next = make_timeout_time_ms(TICK_MS);
    for (;;) {
        sleep_until(next);
        int ticks = 0;
        while (absolute_time_diff_us(next, get_absolute_time()) >= 0 && ticks < MAX_CATCH_UP) {
            seq_tick(&seq, read_switch_as_adc(), !gpio_get(PIN_SENSE));
            next = delayed_by_ms(next, TICK_MS);
            ticks++;
        }
        if (ticks == MAX_CATCH_UP) next = make_timeout_time_ms(TICK_MS);

        gpio_put(PIN_RELAY, seq.relay);
        gpio_put(PIN_LED, seq.led);
        gpio_put(PIN_LED_OB, seq.led);
        watchdog_update();
    }
}
