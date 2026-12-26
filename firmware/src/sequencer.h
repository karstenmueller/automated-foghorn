/* SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
 * SPDX-License-Identifier: GPL-3.0-or-later */
/*
 * sequencer.h - fog signal sequencer (hardware independent)
 *
 * Pure logic: no register access, so it can be unit-tested on a PC.
 * Called once per 10 ms tick by main.c or by the host tests.
 *
 * Sound signals follow COLREGS Rule 32/35:
 *   short blast     ~1 s       -> 1 s
 *   prolonged blast 4..6 s     -> 5 s
 *   interval        <= 2 min   -> 110 s (margin below the limit)
 */
#ifndef SEQUENCER_H
#define SEQUENCER_H

#include <stdint.h>
#include <stdbool.h>

#define TICK_MS            10u
#define TICKS_PER_S        (1000u / TICK_MS)

/* Blast and gap lengths in ticks */
#define T_SHORT            (1u * TICKS_PER_S)      /* 1 s   */
#define T_PROLONGED        (5u * TICKS_PER_S)      /* 5 s   */
#define T_GAP              (1u * TICKS_PER_S)      /* 1 s   */
#define T_GAP_TWO_LONG     (2u * TICKS_PER_S)      /* 2 s, Rule 35(b) */

/* Cycle periods in ticks */
#define T_PERIOD_UNDERWAY  (110u * TICKS_PER_S)    /* <= 2 min  */
#define T_PERIOD_ANCHOR    (55u * TICKS_PER_S)     /* <= 1 min  */

/* Debounce, detection and safety limits in ticks */
#define T_MODE_STABLE      (1u * TICKS_PER_S)      /* rotary switch must be stable 1 s */
#define T_SENSE_MASK       5u                      /* ignore sense input 50 ms after release */
#define T_MANUAL_MIN       3u                      /* manual press must last >= 30 ms */
#define T_FAULT            (15u * TICKS_PER_S)     /* sense low this long -> fault */
#define T_FAULT_CLEAR      (1u * TICKS_PER_S)      /* sense high this long -> clear fault */
#define T_MAX_ON           (8u * TICKS_PER_S)      /* hard limit for one continuous blast */

/* LED timing in ticks */
#define T_LED_FRAME        (5u * TICKS_PER_S)      /* mode blink code repeats every 5 s */
#define T_LED_BLINK_ON     20u                     /* 200 ms */
#define T_LED_BLINK_STEP   50u                     /* 500 ms per blink */
#define T_LED_IDLE_FRAME   (5u * TICKS_PER_S)      /* mode 0: heartbeat every 5 s */
#define T_LED_IDLE_ON      5u                      /* 50 ms */
#define T_LED_FAULT_HALF   5u                      /* 10 Hz flicker */

typedef enum {
    MODE_OFF = 0,          /* manual only */
    MODE_POWER_WAY,        /* under power, making way:      one prolonged      */
    MODE_POWER_STOPPED,    /* under power, no way:          two prolonged      */
    MODE_SAIL,             /* under sail (also NUC, towing): prolonged + 2 short */
    MODE_TOWED,            /* being towed, Rule 35(e):      prolonged + 3 short */
    MODE_ANCHOR,           /* at anchor, extra warning:     short-prolonged-short */
    MODE_COUNT
} fog_mode_t;

typedef struct {
    /* debounced state */
    fog_mode_t   mode;
    uint8_t  raw_mode;          /* last switch position read */
    uint16_t raw_stable;        /* ticks the raw position has been stable */

    /* signal cycle */
    uint16_t cycle_pos;         /* ticks since start of current cycle */
    bool     suppress;          /* manual signal given: stay silent for this cycle's pattern */

    /* outputs */
    bool     relay;             /* drive relay coil */
    bool     led;
    uint16_t on_ticks;          /* continuous relay-on time (safety limit) */
    uint8_t  release_mask;      /* ticks left to ignore sense after release */

    /* manual press / fault detection */
    uint16_t sense_low_ticks;
    uint16_t sense_high_ticks;
    bool     manual_active;
    bool     fault;

    /* LED */
    uint16_t led_pos;
} seq_t;

void seq_init(seq_t *s);

/*
 * Advance one tick.
 *   position   : rotary switch position 0..5 (anything else reads as OFF)
 *   sense_low  : true when the relay coil low side (COIL-) is pulled to ground,
 *                i.e. the MOSFET or the manual button is energising the relay
 * Results are left in s->relay and s->led.
 */
void seq_tick(seq_t *s, uint8_t position, bool sense_low);

#endif /* SEQUENCER_H */
