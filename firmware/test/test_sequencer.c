/* SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
 * SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * Host unit tests for sequencer.c
 *   make test      (gcc, any Unix)
 *
 * The tests simulate the board: the sense input is low whenever the
 * relay coil is energised, by the MOSFET (seq.relay) or the manual button.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../src/sequencer.h"

/* signed tick constants for the tests: long arithmetic stays signed on 32-bit hosts too */
#define TPS          ((long)TICKS_PER_S)
#define L_(x)        ((long)(x))

static int failures = 0;
#define CHECK(cond, ...) do { if (!(cond)) { failures++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

typedef struct {
    seq_t s;
    bool  button;
    bool  coil_connected;
    long  t;                 /* ticks since start */
    /* recorded relay edges */
    long  on_at[64], off_at[64];
    int   n_on, n_off;
} sim_t;

static void sim_init(sim_t *m)
{
    memset(m, 0, sizeof *m);
    seq_init(&m->s);
    m->coil_connected = true;
}

static void sim_run(sim_t *m, fog_mode_t mode, long ticks)
{
    for (long i = 0; i < ticks; i++) {
        bool energised = m->s.relay || m->button;
        bool sense_low = m->coil_connected ? energised : true;  /* no coil: divider pulls low */
        bool before = m->s.relay;
        seq_tick(&m->s, (uint8_t)mode, sense_low);
        if (!before && m->s.relay && m->n_on < 64)  m->on_at[m->n_on++]  = m->t;
        if (before && !m->s.relay && m->n_off < 64) m->off_at[m->n_off++] = m->t;
        m->t++;
    }
}

static long blast_len(const sim_t *m, int i) { return m->off_at[i] - m->on_at[i]; }

static void test_invalid_position_reads_off(void)
{
    seq_t s; seq_init(&s);
    for (long i = 0; i < 30L * 60 * TPS; i++) {
        seq_tick(&s, 6 + (uint8_t)(i % 200), false);
        CHECK(!s.relay, "invalid position sounded the horn");
        if (s.relay) break;
    }
    CHECK(s.mode == MODE_OFF, "invalid position not read as OFF");
}

static void test_off_is_silent(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_OFF, 30L * 60 * TPS);
    CHECK(m.n_on == 0, "MODE_OFF sounded %d times", m.n_on);
}

static void expect_pattern(fog_mode_t mode, const long *lens, int n, long period, const char *name)
{
    sim_t m; sim_init(&m);
    sim_run(&m, mode, 3 * period);   /* three cycles */
    CHECK(m.n_on == 3 * n, "%s: %d blasts, expected %d", name, m.n_on, 3 * n);

    /* first blast starts right after the 1 s debounce */
    CHECK(m.on_at[0] == L_(T_MODE_STABLE), "%s: first blast at %ld, expected %u", name, m.on_at[0], T_MODE_STABLE);

    for (int c = 0; c < 3; c++) {
        for (int k = 0; k < n; k++) {
            int i = c * n + k;
            CHECK(blast_len(&m, i) == lens[k], "%s: blast %d is %ld ticks, expected %ld", name, i, blast_len(&m, i), lens[k]);
        }
        if (c > 0) {
            long gap = m.on_at[c * n] - m.on_at[(c - 1) * n];
            CHECK(gap == period, "%s: cycle start spacing %ld, expected %ld", name, gap, period);
            CHECK(gap <= 120L * TPS, "%s: interval above 2 minutes", name);
        }
    }
}

static void test_patterns(void)
{
    const long way[]     = { L_(T_PROLONGED) };
    const long stopped[] = { L_(T_PROLONGED), L_(T_PROLONGED) };
    const long sail[]    = { L_(T_PROLONGED), L_(T_SHORT), L_(T_SHORT) };
    const long anchor[]  = { L_(T_SHORT), L_(T_PROLONGED), L_(T_SHORT) };
    const long towed[]   = { L_(T_PROLONGED), L_(T_SHORT), L_(T_SHORT), L_(T_SHORT) };
    expect_pattern(MODE_POWER_WAY,     way,     1, L_(T_PERIOD_UNDERWAY), "power way");
    expect_pattern(MODE_POWER_STOPPED, stopped, 2, L_(T_PERIOD_UNDERWAY), "power stopped");
    expect_pattern(MODE_SAIL,          sail,    3, L_(T_PERIOD_UNDERWAY), "sail");
    expect_pattern(MODE_ANCHOR,        anchor,  3, L_(T_PERIOD_ANCHOR),   "anchor");
    expect_pattern(MODE_TOWED,         towed,   4, L_(T_PERIOD_UNDERWAY), "towed");

    /* Rule 35(e): the four blasts follow each other with 1 s gaps */
    sim_t t; sim_init(&t);
    sim_run(&t, MODE_TOWED, 20 * TPS);
    for (int i = 1; i < 4; i++) {
        CHECK(t.on_at[i] - t.off_at[i - 1] == L_(T_GAP), "towed: gap %d is %ld", i, t.on_at[i] - t.off_at[i - 1]);
    }

    /* Rule 35(b): about 2 s between the two prolonged blasts */
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_POWER_STOPPED, 20 * TPS);
    CHECK(m.on_at[1] - m.off_at[0] == L_(T_GAP_TWO_LONG), "two-prolonged gap %ld", m.on_at[1] - m.off_at[0]);
}

static void test_mode_change_restarts(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_SAIL, 30 * TPS);      /* one sail signal */
    int before = m.n_on;
    sim_run(&m, MODE_POWER_WAY, 3 * TPS);  /* switch: new signal after 1 s */
    CHECK(m.n_on == before + 1, "mode change did not sound immediately");
    CHECK(m.on_at[before] == 30L * TPS + L_(T_MODE_STABLE), "new mode blast at %ld", m.on_at[before]);
}

static void test_switch_bounce_ignored(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_OFF, 2 * TPS);
    /* pass over positions for 0.5 s each, never stable for 1 s */
    sim_run(&m, MODE_POWER_WAY, TPS / 2);
    sim_run(&m, MODE_POWER_STOPPED, TPS / 2);
    sim_run(&m, MODE_SAIL, 3 * TPS);
    CHECK(m.n_on == 1, "bounce produced %d blasts", m.n_on);
    CHECK(m.s.mode == MODE_SAIL, "final mode %d", m.s.mode);
}

static void test_manual_restarts_cycle(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_POWER_WAY, 60 * TPS);   /* first auto blast at 1 s */
    CHECK(m.n_on == 1, "expected one auto blast before manual press");

    m.button = true;                                   /* skipper presses at t = 60 s for 2 s */
    sim_run(&m, MODE_POWER_WAY, 2 * TPS);
    m.button = false;
    CHECK(m.s.relay == false, "controller drove relay during manual press");

    /* next auto blast must come one period after the press, not at 111 s */
    sim_run(&m, MODE_POWER_WAY, 200 * TPS);
    CHECK(m.n_on >= 2, "no auto blast after manual press");
    long expected = 60L * TPS + T_MANUAL_MIN - 1 + L_(T_PERIOD_UNDERWAY);
    CHECK(labs(m.on_at[1] - expected) <= 2, "auto blast after manual at %ld, expected about %ld", m.on_at[1], expected);
    CHECK(!m.s.fault, "fault set by short manual press");
}

static void test_auto_blast_not_seen_as_manual(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_SAIL, 10L * 60 * TPS);
    CHECK(!m.s.manual_active && !m.s.fault, "own blasts were taken as manual press");
    CHECK(m.n_on == 3 * 6, "sail blasts in 10 min: %d", m.n_on);
}

static void test_fault_on_missing_coil(void)
{
    sim_t m; sim_init(&m);
    m.coil_connected = false;
    sim_run(&m, MODE_POWER_WAY, 25 * TPS);
    CHECK(m.s.fault, "missing coil not reported");
    m.coil_connected = true;
    sim_run(&m, MODE_POWER_WAY, 2 * TPS);
    CHECK(!m.s.fault, "fault did not clear");
}

static void test_fault_keeps_signalling(void)
{
    /* broken sense wire or missing coil: LED flickers, but the automatic
     * signal must keep running so a wiring fault never silences the horn */
    sim_t m; sim_init(&m);
    m.coil_connected = false;
    sim_run(&m, MODE_POWER_WAY, 250L * TPS);
    CHECK(m.s.fault, "fault not reported");
    CHECK(m.n_on >= 2, "automatic signal stopped during fault: %d blasts", m.n_on);
}

/* count LED flashes and the longest dark gap in a window without blasts */
static void led_stats(sim_t *m, fog_mode_t mode, long ticks, int *flashes, long *max_gap)
{
    bool prev = m->s.led;
    long dark = 0;
    *flashes = 0; *max_gap = 0;
    for (long i = 0; i < ticks; i++) {
        sim_run(m, mode, 1);
        if (m->s.led && !prev) (*flashes)++;
        dark = m->s.led ? 0 : dark + 1;
        if (dark > *max_gap) *max_gap = dark;
        prev = m->s.led;
    }
}

static void test_led_codes(void)
{
    for (int mode = MODE_POWER_WAY; mode < MODE_COUNT; mode++) {
        sim_t m; sim_init(&m);
        sim_run(&m, (fog_mode_t)mode, 12 * TPS);           /* past the first pattern */
        int flashes; long gap;
        led_stats(&m, (fog_mode_t)mode, 50L * TPS, &flashes, &gap); /* 10 frames of 5 s */
        CHECK(m.n_on <= (mode == MODE_ANCHOR ? 7 : mode == MODE_TOWED ? 4 : 3), "mode %d: blasts inside LED window", mode);
        if (mode != MODE_ANCHOR) {   /* anchor repeats every 55 s: window has no blast either way */
            CHECK(flashes == 10 * mode, "mode %d: %d flashes in 50 s, expected %d", mode, flashes, 10 * mode);
        }
        CHECK(gap >= 25 * TPS / 10, "mode %d: pause between codes only %ld ticks", mode, gap);
    }
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_OFF, 2 * TPS);
    int flashes; long gap;
    led_stats(&m, MODE_OFF, 50L * TPS, &flashes, &gap);
    CHECK(flashes == 10, "OFF heartbeat: %d flashes in 50 s", flashes);
}


static void test_off_during_blast(void)
{
    /* switching to OFF in the middle of a prolonged blast stops it after the 1 s debounce */
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_POWER_WAY, L_(T_MODE_STABLE) + 2 * TPS);     /* 2 s into the blast */
    CHECK(m.s.relay, "blast not running");
    long t0 = m.t;
    while (m.s.relay && m.t - t0 < 10 * TPS) sim_run(&m, MODE_OFF, 1);
    CHECK(!m.s.relay && m.t - t0 <= L_(T_MODE_STABLE) + 1, "relay on %ld ticks after OFF", m.t - t0);
    long n = m.n_on;
    sim_run(&m, MODE_OFF, 10L * 60 * TPS);
    CHECK(m.n_on == n, "sounded after switching OFF");
}

static void test_long_manual_press_no_fault(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_SAIL, 30 * TPS);
    m.button = true;
    sim_run(&m, MODE_SAIL, 10 * TPS);       /* 10 s: a long manual signal */
    CHECK(!m.s.fault, "10 s manual press reported as fault");
    sim_run(&m, MODE_SAIL, 6 * TPS);        /* 16 s in total: stuck button */
    CHECK(m.s.fault, "16 s press not reported as fault");
    m.button = false;
    sim_run(&m, MODE_SAIL, 2 * TPS);
    CHECK(!m.s.fault, "fault did not clear after release");
}

static void test_week_interval_exact(void)
{
    /* one week of mode 1: no counter overflow, no drift, every interval 110 s */
    seq_t s; seq_init(&s);
    long last_on = -1, n = 0, bad = 0;
    bool prev = false;
    const long week = 7L * 24 * 3600 * TPS;
    for (long t = 0; t < week; t++) {
        seq_tick(&s, MODE_POWER_WAY, s.relay);
        if (s.relay && !prev) {
            if (last_on >= 0 && t - last_on != L_(T_PERIOD_UNDERWAY)) bad++;
            last_on = t;
            n++;
        }
        prev = s.relay;
    }
    CHECK(bad == 0, "%ld intervals differ from 110 s", bad);
    CHECK(n == week / L_(T_PERIOD_UNDERWAY) + 1, "%ld blasts in a week", n);
}

/* xorshift: reproducible pseudo-random inputs */
static uint32_t rng = 2463534242u;
static uint32_t rnd(void) { rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5; return rng; }

static void test_random_inputs_invariants(void)
{
    /* 24 h of random switch changes, contact bounce and manual presses */
    sim_t m; sim_init(&m);
    fog_mode_t mode = MODE_OFF;
    long on_run = 0, max_on = 0, off_relay = 0, gap = 0, max_gap = 0, stable = 0;
    const long day = 24L * 3600 * TPS;
    for (long t = 0; t < day; t++) {
        uint32_t r = rnd();
        if (r % 60000u == 0) { mode = (fog_mode_t)(rnd() % MODE_COUNT); stable = 0; }   /* new position, about every 10 min */
        fog_mode_t in = mode;
        if (r % 997u == 0) in = (fog_mode_t)(rnd() % MODE_COUNT);                     /* bounce */
        if (r % 30011u == 0) m.button = !m.button;                                       /* manual presses */
        if (m.button && r % 7u == 0) m.button = false;
        sim_run(&m, in, 1);
        stable++;

        on_run = m.s.relay ? on_run + 1 : 0;
        if (on_run > max_on) max_on = on_run;
        if (mode == MODE_OFF && stable > L_(T_MODE_STABLE) + 1 && m.s.relay) off_relay++;
        /* interval: in modes 1-3, with no manual press, a blast starts within 120 s */
        if ((mode == MODE_POWER_WAY || mode == MODE_POWER_STOPPED || mode == MODE_SAIL) && stable > 130 * TPS && !m.button) {
            gap = m.s.relay ? 0 : gap + 1;
            if (gap > max_gap) max_gap = gap;
        } else {
            gap = 0;
        }
    }
    CHECK(max_on <= L_(T_MAX_ON), "continuous blast of %ld ticks", max_on);
    CHECK(off_relay == 0, "%ld ticks of horn in OFF", off_relay);
    CHECK(max_gap < 120L * TPS, "gap of %ld ticks between signals", max_gap);
}

static void test_max_on_limit(void)
{
    /* every pattern segment is below the hard limit */
    CHECK(T_PROLONGED < L_(T_MAX_ON), "prolonged blast exceeds hard limit");
}

static void test_interval_with_clock_error(void)
{
    /* margin: even 2 % slow, the 110 s cycle stays below 120 s (Pico crystal: about 0.003 %) */
    double worst = (double)L_(T_PERIOD_UNDERWAY) / TPS * 1.02;
    CHECK(worst < 120.0, "worst-case interval %.1f s", worst);
    worst = (double)L_(T_PERIOD_ANCHOR) / TPS * 1.02;
    CHECK(worst < 60.0, "worst-case anchor interval %.1f s", worst);
}

int main(void)
{
    test_invalid_position_reads_off();
    test_off_is_silent();
    test_patterns();
    test_mode_change_restarts();
    test_switch_bounce_ignored();
    test_manual_restarts_cycle();
    test_auto_blast_not_seen_as_manual();
    test_fault_on_missing_coil();
    test_fault_keeps_signalling();
    test_led_codes();
    test_off_during_blast();
    test_long_manual_press_no_fault();
    test_week_interval_exact();
    test_random_inputs_invariants();
    test_max_on_limit();
    test_interval_with_clock_error();

    if (failures) {
        printf("%d check(s) failed\n", failures);
        return 1;
    }
    printf("all tests passed\n");
    return 0;
}
