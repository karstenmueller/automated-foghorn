/* SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
 * SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * Host unit tests for app.c (board layer) against the stubbed Pico SDK.
 */
#include <stdio.h>
#include "pico/stdlib.h"
#include "../src/app.h"

static int failures = 0;
#define CHECK(cond, ...) do { if (!(cond)) { failures++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

/* set the switch inputs: bit i set = position i+1 pulled low */
static void set_switch_mask(unsigned mask)
{
    for (int i = 0; i < POS_INPUTS; i++) stub.level[PIN_POS_FIRST + i] = !(mask & (1u << i));
}

static void start(void)
{
    stub_reset();
    app_init();
}

static void test_init_order(void)
{
    start();
    CHECK(stub.dir_out_count >= 1 && stub.dir_out_order[0] == PIN_RELAY, "relay pin is not the first output");
    CHECK(stub.level_when_made_out[PIN_RELAY] == false, "relay pin was high when it became an output");
    CHECK(stub.level[PIN_RELAY] == false, "relay not off after init");
    for (int i = 0; i < POS_INPUTS; i++) {
        CHECK(!stub.is_out[PIN_POS_FIRST + i] && stub.pulled_up[PIN_POS_FIRST + i], "switch input %d not pulled-up input", i + 1);
    }
    CHECK(!stub.is_out[PIN_SENSE] && stub.pulled_up[PIN_SENSE], "sense input must be a pulled-up input");
    CHECK(stub.wdt_enabled == WDT_TIMEOUT_MS, "watchdog not enabled with %d ms", WDT_TIMEOUT_MS);
}

static void test_switch_reading(void)
{
    start();
    set_switch_mask(0);
    CHECK(app_read_switch() == 0, "no input low must read OFF");
    for (int pos = 1; pos <= POS_INPUTS; pos++) {
        set_switch_mask(1u << (pos - 1));
        CHECK(app_read_switch() == pos, "single input %d read as %d", pos, app_read_switch());
    }
    CHECK(MODE_COUNT == POS_INPUTS + 1, "%d switch inputs for %d modes", POS_INPUTS, MODE_COUNT);
    /* GP7, next to the last switch input, is not read: a wire left on it changes nothing */
    set_switch_mask(0);
    stub.level[PIN_POS_FIRST + POS_INPUTS] = false;
    CHECK(app_read_switch() == 0, "GP7 low read as position %d", app_read_switch());
    set_switch_mask(1u << 4);
    CHECK(app_read_switch() == 5, "GP7 low disturbed position 5: %d", app_read_switch());
    stub.level[PIN_POS_FIRST + POS_INPUTS] = true;
    /* every combination of two or more low inputs reads OFF */
    for (unsigned m = 0; m < (1u << POS_INPUTS); m++) {
        if (__builtin_popcount(m) >= 2) {
            set_switch_mask(m);
            CHECK(app_read_switch() == 0, "mask 0x%02x read as %d", m, app_read_switch());
        }
    }
}

static void test_tick_rate_and_watchdog(void)
{
    start();
    long ticks = 0;
    for (int i = 0; i < 6000; i++) ticks += app_run_once();     /* one minute */
    CHECK(ticks == 6000, "%ld ticks in 6000 loops", ticks);
    CHECK(stub.now_us >= 59990000u && stub.now_us <= 60020000u, "clock after 6000 ticks: %llu us", (unsigned long long)stub.now_us);
    CHECK(stub.wdt_feeds == 6000, "watchdog fed %ld times", stub.wdt_feeds);
}

static void test_stall_catch_up(void)
{
    start();
    app_run_once();
    stub.now_us += 55000;                         /* 55 ms stall: 5 ticks late */
    int t = app_run_once();
    CHECK(t >= 5 && t <= 6, "after 55 ms stall: %d ticks", t);

    stub.now_us += 1500000;                       /* 1.5 s stall */
    t = app_run_once();
    CHECK(t == MAX_CATCH_UP, "after long stall: %d ticks (expected cap %d)", t, MAX_CATCH_UP);
    t = app_run_once();
    CHECK(t == 1, "no burst after resync: %d ticks", t);
}

static void test_outputs_follow_sequencer(void)
{
    start();
    stub.level[PIN_SENSE] = false;                /* coil idle, COIL- high, Q2 pulls GP14 low */
    set_switch_mask(1u << 0);                     /* position 1: one prolonged blast */
    bool saw_on = false;
    for (int i = 0; i < 300; i++) {               /* 3 s: 1 s debounce, then the blast starts */
        app_run_once();
        stub.level[PIN_SENSE] = stub.level[PIN_RELAY];    /* relay energised: COIL- low, Q2 off, GP14 high */
        CHECK(stub.level[PIN_RELAY] == app_state()->relay, "relay pin differs from sequencer");
        CHECK(stub.level[PIN_LED] == app_state()->led && stub.level[PIN_LED_OB] == app_state()->led, "LED pins differ");
        if (stub.level[PIN_RELAY]) saw_on = true;
    }
    CHECK(saw_on, "position 1 did not start a blast");

    set_switch_mask(0);                           /* back to OFF in the middle of the blast */
    int off_after = -1;
    for (int i = 0; i < 300 && off_after < 0; i++) {
        app_run_once();
        stub.level[PIN_SENSE] = stub.level[PIN_RELAY];
        if (!stub.level[PIN_RELAY]) off_after = i;
    }
    CHECK(off_after >= 0 && off_after <= 101, "relay still on %d ticks after switching OFF", off_after);
}

static void test_sense_polarity(void)
{
    /* Q2 inverts: GP14 high means COIL- at ground (button held, relay
       driven or coil missing); GP14 low means COIL- at battery voltage. */
    start();
    set_switch_mask(0);
    stub.level[PIN_SENSE] = false;
    for (int i = 0; i < 1600; i++) app_run_once();     /* 16 s, COIL- high */
    CHECK(!app_state()->fault, "fault with COIL- high (GP14 low)");
    stub.level[PIN_SENSE] = true;
    for (int i = 0; i < 1600; i++) app_run_once();     /* 16 s, COIL- at ground */
    CHECK(app_state()->fault, "no fault after 16 s with COIL- at ground (GP14 high)");
}

int main(void)
{
    test_init_order();
    test_switch_reading();
    test_tick_rate_and_watchdog();
    test_stall_catch_up();
    test_outputs_follow_sequencer();
    test_sense_polarity();
    if (failures) {
        printf("%d check(s) failed\n", failures);
        return 1;
    }
    printf("app: all tests passed\n");
    return 0;
}
