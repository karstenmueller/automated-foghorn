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

static int failures = 0;
#define CHECK(cond, ...) do { if (!(cond)) { failures++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static const uint8_t ADC_FOR[MODE_COUNT] = { 0, 51, 102, 153, 204, 255 };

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
        seq_tick(&m->s, ADC_FOR[mode], sense_low);
        if (!before && m->s.relay && m->n_on < 64)  m->on_at[m->n_on++]  = m->t;
        if (before && !m->s.relay && m->n_off < 64) m->off_at[m->n_off++] = m->t;
        m->t++;
    }
}

static long blast_len(const sim_t *m, int i) { return m->off_at[i] - m->on_at[i]; }

static void test_decode(void)
{
    for (int pos = 0; pos < MODE_COUNT; pos++) {
        CHECK(seq_decode_switch(ADC_FOR[pos]) == pos, "nominal pos %d", pos);
        /* +/- 15 counts of tolerance (resistor and VDD error) */
        int lo = ADC_FOR[pos] - 15, hi = ADC_FOR[pos] + 15;
        if (lo < 0) lo = 0;
        if (hi > 255) hi = 255;
        CHECK(seq_decode_switch((uint8_t)lo) == pos, "pos %d low edge", pos);
        CHECK(seq_decode_switch((uint8_t)hi) == pos, "pos %d high edge", pos);
    }
}

static void test_off_is_silent(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_OFF, 30L * 60 * TICKS_PER_S);
    CHECK(m.n_on == 0, "MODE_OFF sounded %d times", m.n_on);
}

static void expect_pattern(fog_mode_t mode, const long *lens, int n, long period, const char *name)
{
    sim_t m; sim_init(&m);
    sim_run(&m, mode, 3 * period);   /* three cycles */
    CHECK(m.n_on == 3 * n, "%s: %d blasts, expected %d", name, m.n_on, 3 * n);

    /* first blast starts right after the 1 s debounce */
    CHECK(m.on_at[0] == T_MODE_STABLE, "%s: first blast at %ld, expected %u", name, m.on_at[0], T_MODE_STABLE);

    for (int c = 0; c < 3; c++) {
        for (int k = 0; k < n; k++) {
            int i = c * n + k;
            CHECK(blast_len(&m, i) == lens[k], "%s: blast %d is %ld ticks, expected %ld", name, i, blast_len(&m, i), lens[k]);
        }
        if (c > 0) {
            long gap = m.on_at[c * n] - m.on_at[(c - 1) * n];
            CHECK(gap == period, "%s: cycle start spacing %ld, expected %ld", name, gap, period);
            CHECK(gap <= 120L * TICKS_PER_S, "%s: interval above 2 minutes", name);
        }
    }
}

static void test_patterns(void)
{
    const long way[]     = { T_PROLONGED };
    const long stopped[] = { T_PROLONGED, T_PROLONGED };
    const long sail[]    = { T_PROLONGED, T_SHORT, T_SHORT };
    const long anchor[]  = { T_SHORT, T_PROLONGED, T_SHORT };
    expect_pattern(MODE_POWER_WAY,     way,     1, T_PERIOD_UNDERWAY, "power way");
    expect_pattern(MODE_POWER_STOPPED, stopped, 2, T_PERIOD_UNDERWAY, "power stopped");
    expect_pattern(MODE_SAIL,          sail,    3, T_PERIOD_UNDERWAY, "sail");
    expect_pattern(MODE_ANCHOR,        anchor,  3, T_PERIOD_ANCHOR,   "anchor");

    /* Rule 35(b): about 2 s between the two prolonged blasts */
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_POWER_STOPPED, 20 * TICKS_PER_S);
    CHECK(m.on_at[1] - m.off_at[0] == T_GAP_TWO_LONG, "two-prolonged gap %ld", m.on_at[1] - m.off_at[0]);
}

static void test_test_mode_once(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_TEST, 10L * 60 * TICKS_PER_S);
    CHECK(m.n_on == 1 && blast_len(&m, 0) == T_SHORT, "test mode: %d blasts", m.n_on);
}

static void test_mode_change_restarts(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_SAIL, 30 * TICKS_PER_S);      /* one sail signal */
    int before = m.n_on;
    sim_run(&m, MODE_POWER_WAY, 3 * TICKS_PER_S);  /* switch: new signal after 1 s */
    CHECK(m.n_on == before + 1, "mode change did not sound immediately");
    CHECK(m.on_at[before] == 30L * TICKS_PER_S + T_MODE_STABLE, "new mode blast at %ld", m.on_at[before]);
}

static void test_switch_bounce_ignored(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_OFF, 2 * TICKS_PER_S);
    /* pass over positions for 0.5 s each, never stable for 1 s */
    sim_run(&m, MODE_POWER_WAY, TICKS_PER_S / 2);
    sim_run(&m, MODE_POWER_STOPPED, TICKS_PER_S / 2);
    sim_run(&m, MODE_SAIL, 3 * TICKS_PER_S);
    CHECK(m.n_on == 1, "bounce produced %d blasts", m.n_on);
    CHECK(m.s.mode == MODE_SAIL, "final mode %d", m.s.mode);
}

static void test_manual_restarts_cycle(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_POWER_WAY, 60 * TICKS_PER_S);   /* first auto blast at 1 s */
    CHECK(m.n_on == 1, "expected one auto blast before manual press");

    m.button = true;                                   /* skipper presses at t = 60 s for 2 s */
    sim_run(&m, MODE_POWER_WAY, 2 * TICKS_PER_S);
    m.button = false;
    CHECK(m.s.relay == false, "controller drove relay during manual press");

    /* next auto blast must come one period after the press, not at 111 s */
    sim_run(&m, MODE_POWER_WAY, 200 * TICKS_PER_S);
    CHECK(m.n_on >= 2, "no auto blast after manual press");
    long expected = 60L * TICKS_PER_S + T_MANUAL_MIN - 1 + T_PERIOD_UNDERWAY;
    CHECK(labs(m.on_at[1] - expected) <= 2, "auto blast after manual at %ld, expected about %ld", m.on_at[1], expected);
    CHECK(!m.s.fault, "fault set by short manual press");
}

static void test_auto_blast_not_seen_as_manual(void)
{
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_SAIL, 10L * 60 * TICKS_PER_S);
    CHECK(!m.s.manual_active && !m.s.fault, "own blasts were taken as manual press");
    CHECK(m.n_on == 3 * 6, "sail blasts in 10 min: %d", m.n_on);
}

static void test_fault_on_missing_coil(void)
{
    sim_t m; sim_init(&m);
    m.coil_connected = false;
    sim_run(&m, MODE_POWER_WAY, 25 * TICKS_PER_S);
    CHECK(m.s.fault, "missing coil not reported");
    m.coil_connected = true;
    sim_run(&m, MODE_POWER_WAY, 2 * TICKS_PER_S);
    CHECK(!m.s.fault, "fault did not clear");
}

static void test_fault_keeps_signalling(void)
{
    /* broken sense wire or missing coil: LED flickers, but the automatic
     * signal must keep running so a wiring fault never silences the horn */
    sim_t m; sim_init(&m);
    m.coil_connected = false;
    sim_run(&m, MODE_POWER_WAY, 250L * TICKS_PER_S);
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
        sim_run(&m, (fog_mode_t)mode, 12 * TICKS_PER_S);           /* past the first pattern */
        int flashes; long gap;
        led_stats(&m, (fog_mode_t)mode, 50L * TICKS_PER_S, &flashes, &gap); /* 10 frames of 5 s */
        CHECK(m.n_on <= (mode == MODE_ANCHOR ? 7 : 3), "mode %d: blasts inside LED window", mode);
        if (mode != MODE_ANCHOR) {   /* anchor repeats every 55 s: window has no blast either way */
            CHECK(flashes == 10 * mode, "mode %d: %d flashes in 50 s, expected %d", mode, flashes, 10 * mode);
        }
        CHECK(gap >= 25 * TICKS_PER_S / 10, "mode %d: pause between codes only %ld ticks", mode, gap);
    }
    sim_t m; sim_init(&m);
    sim_run(&m, MODE_OFF, 2 * TICKS_PER_S);
    int flashes; long gap;
    led_stats(&m, MODE_OFF, 50L * TICKS_PER_S, &flashes, &gap);
    CHECK(flashes == 10, "OFF heartbeat: %d flashes in 50 s", flashes);
}

static void test_max_on_limit(void)
{
    /* every pattern segment is below the hard limit */
    CHECK(T_PROLONGED < T_MAX_ON, "prolonged blast exceeds hard limit");
}

static void test_interval_with_clock_error(void)
{
    /* internal oscillator +/- 2 %: the 110 s cycle stays below 120 s */
    double worst = (double)T_PERIOD_UNDERWAY / TICKS_PER_S * 1.02;
    CHECK(worst < 120.0, "worst-case interval %.1f s", worst);
    worst = (double)T_PERIOD_ANCHOR / TICKS_PER_S * 1.02;
    CHECK(worst < 60.0, "worst-case anchor interval %.1f s", worst);
}

int main(void)
{
    test_decode();
    test_off_is_silent();
    test_patterns();
    test_test_mode_once();
    test_mode_change_restarts();
    test_switch_bounce_ignored();
    test_manual_restarts_cycle();
    test_auto_blast_not_seen_as_manual();
    test_fault_on_missing_coil();
    test_fault_keeps_signalling();
    test_led_codes();
    test_max_on_limit();
    test_interval_with_clock_error();

    if (failures) {
        printf("%d check(s) failed\n", failures);
        return 1;
    }
    printf("all tests passed\n");
    return 0;
}
