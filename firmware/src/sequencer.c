/*
 * sequencer.c - fog signal sequencer (hardware independent)
 * See sequencer.h for timing constants and the meaning of each mode.
 */
#include "sequencer.h"

/*
 * Each pattern is a list of segment lengths in ticks, alternating
 * ON, OFF, ON, ... starting with ON, terminated by 0.
 */
static const uint16_t PAT_POWER_WAY[]     = { T_PROLONGED, 0 };
static const uint16_t PAT_POWER_STOPPED[] = { T_PROLONGED, T_GAP_TWO_LONG, T_PROLONGED, 0 };
static const uint16_t PAT_SAIL[]          = { T_PROLONGED, T_GAP, T_SHORT, T_GAP, T_SHORT, 0 };
static const uint16_t PAT_ANCHOR[]        = { T_SHORT, T_GAP, T_PROLONGED, T_GAP, T_SHORT, 0 };
static const uint16_t PAT_TEST[]          = { T_SHORT, 0 };

static const uint16_t *pattern_for(fog_mode_t m)
{
    switch (m) {
    case MODE_POWER_WAY:     return PAT_POWER_WAY;
    case MODE_POWER_STOPPED: return PAT_POWER_STOPPED;
    case MODE_SAIL:          return PAT_SAIL;
    case MODE_ANCHOR:        return PAT_ANCHOR;
    case MODE_TEST:          return PAT_TEST;
    default:                 return 0;
    }
}

static uint16_t period_for(fog_mode_t m)
{
    return (m == MODE_ANCHOR) ? T_PERIOD_ANCHOR : T_PERIOD_UNDERWAY;
}

static uint16_t pattern_length(const uint16_t *p)
{
    uint16_t total = 0;
    while (p && *p) {
        total += *p++;
    }
    return total;
}

/* true if position `pos` (ticks from pattern start) falls in an ON segment */
static bool pattern_on_at(const uint16_t *p, uint16_t pos)
{
    bool on = true;
    while (p && *p) {
        if (pos < *p) {
            return on;
        }
        pos -= *p++;
        on = !on;
    }
    return false;
}

uint8_t seq_decode_switch(uint8_t adc)
{
    /* nominal 0, 51, 102, 153, 204, 255; thresholds half way between */
    if (adc <= 25)  return MODE_OFF;
    if (adc <= 76)  return MODE_POWER_WAY;
    if (adc <= 127) return MODE_POWER_STOPPED;
    if (adc <= 178) return MODE_SAIL;
    if (adc <= 229) return MODE_ANCHOR;
    return MODE_TEST;
}

void seq_init(seq_t *s)
{
    s->mode = MODE_OFF;
    s->raw_mode = MODE_OFF;
    s->raw_stable = 0;
    s->cycle_pos = 0;
    s->suppress = false;
    s->test_done = false;
    s->relay = false;
    s->led = false;
    s->on_ticks = 0;
    s->release_mask = 0;
    s->sense_low_ticks = 0;
    s->sense_high_ticks = 0;
    s->manual_active = false;
    s->fault = false;
    s->led_pos = 0;
}

static void update_mode(seq_t *s, uint8_t adc)
{
    uint8_t raw = seq_decode_switch(adc);

    if (raw != s->raw_mode) {
        s->raw_mode = raw;
        s->raw_stable = 0;
        return;
    }
    if (s->raw_stable < T_MODE_STABLE) {
        s->raw_stable++;
        if (s->raw_stable == T_MODE_STABLE && (fog_mode_t)raw != s->mode) {
            /* accepted new mode: start its cycle now */
            s->mode = (fog_mode_t)raw;
            s->cycle_pos = 0;
            s->suppress = false;
            s->test_done = false;
            s->led_pos = 0;
        }
    }
}

static void update_manual(seq_t *s, bool sense_low)
{
    /* While we drive the relay, or just after release, the sense input says nothing. */
    bool ignore = s->relay || s->release_mask > 0;

    if (sense_low && !ignore) {
        s->sense_high_ticks = 0;
        if (s->sense_low_ticks < 0xFFFFu) {
            s->sense_low_ticks++;
        }
        if (s->sense_low_ticks == T_MANUAL_MIN && !s->manual_active) {
            s->manual_active = true;
            /* manual signal given: restart the cycle, skip this cycle's pattern */
            if (!s->fault) {
                s->cycle_pos = 0;
                s->suppress = true;
            }
        }
        if (s->sense_low_ticks >= T_FAULT) {
            s->fault = true;        /* button stuck or relay coil not connected */
        }
    } else if (!sense_low) {
        s->sense_low_ticks = 0;
        s->manual_active = false;
        if (s->sense_high_ticks < 0xFFFFu) {
            s->sense_high_ticks++;
        }
        if (s->fault && s->sense_high_ticks >= T_FAULT_CLEAR) {
            s->fault = false;
        }
    }
}

static bool wanted_relay(seq_t *s)
{
    const uint16_t *p = pattern_for(s->mode);
    if (!p) {
        return false;
    }

    uint16_t len = pattern_length(p);
    bool on = false;

    if (s->mode == MODE_TEST) {
        if (!s->test_done) {
            on = pattern_on_at(p, s->cycle_pos);
            if (s->cycle_pos + 1u >= len) {
                s->test_done = true;
            }
        }
    } else {
        if (!s->suppress) {
            on = pattern_on_at(p, s->cycle_pos);
        }
    }

    /* advance cycle position */
    s->cycle_pos++;
    if (s->cycle_pos >= len) {
        s->suppress = false;           /* manual-signal pause covers one pattern only */
    }
    if (s->mode != MODE_TEST && s->cycle_pos >= period_for(s->mode)) {
        s->cycle_pos = 0;
    }
    if (s->mode == MODE_TEST && s->cycle_pos >= len) {
        s->cycle_pos = len;            /* park */
    }
    return on;
}

static void update_led(seq_t *s)
{
    if (s->fault) {
        s->led = ((s->led_pos / T_LED_FAULT_HALF) & 1u) == 0;
        s->led_pos = (uint16_t)((s->led_pos + 1u) % (2u * T_LED_FAULT_HALF));
        return;
    }
    if (s->relay) {
        s->led = true;                 /* steady while the horn sounds */
        return;
    }
    if (s->mode == MODE_OFF) {
        s->led = s->led_pos < T_LED_IDLE_ON;
        s->led_pos = (uint16_t)((s->led_pos + 1u) % T_LED_IDLE_FRAME);
        return;
    }
    /* N blinks for mode N, then pause */
    uint16_t blink = s->led_pos / T_LED_BLINK_STEP;
    uint16_t in    = s->led_pos % T_LED_BLINK_STEP;
    s->led = (blink < (uint16_t)s->mode) && (in < T_LED_BLINK_ON);
    s->led_pos = (uint16_t)((s->led_pos + 1u) % T_LED_FRAME);
}

void seq_tick(seq_t *s, uint8_t adc, bool sense_low)
{
    update_mode(s, adc);
    update_manual(s, sense_low);

    bool was_on = s->relay;
    bool on = wanted_relay(s);

    /* hard safety limit for one continuous blast */
    if (on) {
        if (s->on_ticks < T_MAX_ON) {
            s->on_ticks++;
        } else {
            on = false;
        }
    } else {
        s->on_ticks = 0;
    }

    if (was_on && !on) {
        s->release_mask = T_SENSE_MASK;
    } else if (s->release_mask > 0) {
        s->release_mask--;
    }

    s->relay = on;
    update_led(s);
}
