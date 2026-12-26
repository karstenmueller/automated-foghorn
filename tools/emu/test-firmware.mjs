#!/usr/bin/env node
// SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
// SPDX-License-Identifier: GPL-3.0-or-later
// Run the built foghorn.uf2 on an emulated RP2040 (rp2040js) and check what
// the real firmware does at its pins: relay output GP15, LED GP16, switch
// inputs GP2-GP5 and the coil sense input GP14.
//
//   node test-firmware.mjs path/to/foghorn.uf2
//
// The relay coil and the sense transistor Q2 are modelled at the pins:
// while GP15 drives the MOSFET, COIL- is pulled to ground, Q2 turns off and
// GP14 reads high. A pressed manual button or a missing coil does the same
// without GP15.

import { readFileSync } from 'node:fs';
import { ConsoleLogger, LogLevel, Simulator } from 'rp2040js';
import { decodeBlock } from 'uf2';
import { bootromB1 } from './bootrom.js';

const PIN_POS_FIRST = 2, POS_INPUTS = 5, PIN_SENSE = 14, PIN_RELAY = 15, PIN_LED = 16;
const CYCLE_NS = 1e9 / 125e6;
const S = 1e9;

const image = process.argv[2];
if (!image) {
  console.error('usage: node test-firmware.mjs foghorn.uf2');
  process.exit(2);
}
const uf2 = readFileSync(image);

class Board {
  constructor(position) {
    const sim = new Simulator();
    this.clock = sim.clock;
    this.mcu = sim.rp2040;
    this.mcu.logger = new ConsoleLogger(LogLevel.Error);
    this.mcu.loadBootrom(bootromB1);
    for (let off = 0; off + 512 <= uf2.length; off += 512) {
      const { flashAddress, payload } = decodeBlock(uf2.subarray(off, off + 512));
      this.mcu.flash.set(payload, flashAddress - 0x10000000);
    }
    this.button = false;
    this.coilConnected = true;
    this.edges = { [PIN_RELAY]: [], [PIN_LED]: [] };
    for (const pin of [PIN_RELAY, PIN_LED]) {
      let last = false;
      this.mcu.gpio[pin].addListener(() => {
        const v = this.mcu.gpio[pin].outputValue && this.mcu.gpio[pin].outputEnable;
        if (v !== last) {
          this.edges[pin].push({ t: this.clock.nanos, v });
          last = v;
          if (pin === PIN_RELAY) this.updateSense();
        }
      });
    }
    this.setPosition(position);
    this.updateSense();
    this.mcu.core.PC = 0x10000000;
  }

  setPosition(pos) {
    for (let i = 0; i < POS_INPUTS; i++) {
      // contact closed = input pulled to ground
      this.mcu.gpio[PIN_POS_FIRST + i].setInputValue(pos !== i + 1);
    }
    this.mcu.gpio[PIN_POS_FIRST + POS_INPUTS].setInputValue(true);   // GP7 unused
  }

  get relay() {
    const p = this.mcu.gpio[PIN_RELAY];
    return p.outputEnable && p.outputValue;
  }

  updateSense() {
    // COIL- is at ground while the button is pressed or the relay is driven,
    // and with no coil connected (Q2's base resistor pulls it down). Then Q2
    // is off and the pull-up holds GP14 high; otherwise Q2 pulls GP14 low.
    const coilLow = this.button || this.relay || !this.coilConnected;
    this.mcu.gpio[PIN_SENSE].setInputValue(coilLow);
  }

  press(on) { this.button = on; this.updateSense(); }

  run(seconds) {
    const end = this.clock.nanos + seconds * S;
    const { mcu, clock } = this;
    while (clock.nanos < end) {
      if (mcu.core.waiting) {
        const dt = Math.min(clock.nanosToNextAlarm, end - clock.nanos);
        clock.tick(dt > 0 ? dt : CYCLE_NS);
      } else {
        clock.tick(mcu.core.executeInstruction() * CYCLE_NS);
      }
    }
  }

  // [start, end] in seconds of each high period of a pin, from t0 on
  pulses(pin, t0 = 0, t1 = Infinity) {
    const out = [];
    let start = null;
    for (const { t, v } of this.edges[pin]) {
      if (v) start = t;
      else if (start !== null) { out.push([start / S, t / S]); start = null; }
    }
    if (start !== null) out.push([start / S, this.clock.nanos / S]);
    return out.filter(([a]) => a >= t0 && a < t1);
  }
}

let failures = 0;
function check(ok, what) {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`);
  if (!ok) failures++;
}
const near = (a, b, tol = 0.03) => Math.abs(a - b) <= tol;
const fmt = (p) => p.map(([a, b]) => `${a.toFixed(2)}-${b.toFixed(2)}`).join(' ');

// 1. Off: no blast in two minutes, heartbeat every 5 s
{
  const b = new Board(0);
  b.run(120);
  check(b.pulses(PIN_RELAY).length === 0, 'position 0: relay stays off for 120 s');
  const hb = b.pulses(PIN_LED, 10);
  const gaps = hb.slice(1).map((p, i) => p[0] - hb[i][0]);
  check(hb.length >= 20 && hb.every(([a, c]) => near(c - a, 0.05, 0.015)) && gaps.every((g) => near(g, 5, 0.05)),
    `position 0: 50 ms heartbeat every 5 s (${hb.length} flashes)`);
}

// 2. Under sail: prolonged + 2 short, first one 1 s after power-up, then every 110 s
{
  const b = new Board(3);
  b.run(240);
  const p = b.pulses(PIN_RELAY);
  const lens = p.map(([a, c]) => c - a);
  check(p.length === 9, `position 3: 3 signals of 3 blasts in 240 s (${p.length} blasts: ${fmt(p)})`);
  check(p.length >= 3 && near(lens[0], 5) && near(lens[1], 1) && near(lens[2], 1),
    `position 3: prolonged 5 s, short 1 s, short 1 s (${lens.slice(0, 3).map((x) => x.toFixed(2)).join(', ')})`);
  check(p.length >= 3 && near(p[1][0] - p[0][1], 1) && near(p[2][0] - p[1][1], 1), 'position 3: 1 s between blasts');
  check(p.length >= 1 && p[0][0] > 0.9 && p[0][0] < 1.5, `position 3: first blast ${p[0]?.[0].toFixed(2)} s after power-up`);
  const starts = p.filter((_, i) => i % 3 === 0).map(([a]) => a);
  check(starts.length === 3 && starts.slice(1).every((s, i) => near(s - starts[i], 110)),
    `position 3: interval 110 s (${starts.map((s) => s.toFixed(2)).join(', ')})`);
  const leds = b.pulses(PIN_LED, 60, 105);   // between signals: blink code only
  check(leds.length === 27, `position 3: 3 flashes every 5 s between signals (${leds.length} in 45 s)`);
}

// 3. Each position gives its pattern
const patterns = { 1: [5], 2: [5, 5], 4: [5, 1, 1, 1], 5: [1, 5, 1] };
for (const [pos, want] of Object.entries(patterns)) {
  const b = new Board(Number(pos));
  b.run(20);
  const lens = b.pulses(PIN_RELAY).map(([a, c]) => c - a);
  check(lens.length === want.length && lens.every((l, i) => near(l, want[i])),
    `position ${pos}: blasts ${want.join('/')} s (${lens.map((x) => x.toFixed(2)).join('/')})`);
}

// 4. Manual button pressed: the cycle's automatic signal is skipped
{
  const b = new Board(1);
  b.run(10);                     // first automatic blast done
  b.run(60);
  b.press(true); b.run(5); b.press(false);
  b.run(50);                     // the blast due at about 111 s is skipped
  const p = b.pulses(PIN_RELAY, 70);
  check(p.length === 0, `manual signal at 70 s: no automatic blast until 125 s (${fmt(p)})`);
}

// 5. Button stuck: fault after 15 s, LED flickers, automatic signals continue
{
  const b = new Board(1);
  b.run(3);
  b.press(true);
  b.run(20);
  const flick = b.pulses(PIN_LED, 22, 23);
  check(flick.length >= 8, `stuck button: LED flickers after 15 s (${flick.length} flashes in 1 s)`);
  b.press(false);
  b.run(3);
  const after = b.pulses(PIN_LED, 25.5, 30);
  check(after.length <= 2, `stuck button released: flicker stops (${after.length} flashes in 4.5 s)`);
}

// 5b. Relay not connected: COIL- stays at ground. The fault timer runs only
// while the controller is not driving the relay, so with position 3 the
// fault shows 15 s after the first signal ends (at about 10 s).
{
  const b = new Board(3);
  b.coilConnected = false;
  b.updateSense();
  b.run(30);
  const flick = b.pulses(PIN_LED, 27, 28);
  check(flick.length >= 8, `relay missing: LED flickers 15 s after the signal (${flick.length} flashes in 1 s)`);
}

// 6. Switch off in the middle of a prolonged blast: relay drops within about 1 s
{
  const b = new Board(1);
  b.run(3);                       // blast running since about 1 s
  b.setPosition(0);
  b.run(5);
  const p = b.pulses(PIN_RELAY);
  check(p.length === 1 && p[0][1] < 4.3, `switch to Off mid-blast: relay off at ${p[0]?.[1].toFixed(2)} s`);
}

console.log(failures ? `${failures} check(s) failed` : 'all firmware checks passed');
process.exit(failures ? 1 : 0);
