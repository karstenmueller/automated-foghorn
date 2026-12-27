# Fog horn controller – Raspberry Pi Pico

Automatic COLREGS Rule 35 fog signals for a small yacht. Based on Nick Tyler,
"DIY automated fog horn for £30", Practical Boat Owner, 15 January 2026
(https://www.pbo.co.uk/practical-projects/diy-automated-fog-horn-for-30-101300):
a rotary switch selects the signal, a relay drives the existing horn, and the
manual horn button stays wired in parallel.

**Status:** sequencer and board layer host-tested, firmware builds with
Pico SDK 2.1.1. Not yet run on a Pico.

## Flashing (no tools needed)

1. Hold the BOOTSEL button on the Pico and plug in USB.
2. The Pico appears as drive `RPI-RP2`.
3. Copy `foghorn.uf2` from the [latest release](../../../releases/latest) onto it.
   The Pico restarts and runs the controller.

Pull the horn fuse while testing on the bench.

## Modes

| Pos | Mode | Signal |
|---|---|---|
| 0 | Off | – (manual button only) |
| 1 | Under power, making way | 1 prolonged every 110 s |
| 2 | Under power, no way | 2 prolonged every 110 s |
| 3 | Under sail (also NUC, towing) | 1 prolonged + 2 short every 110 s |
| 4 | Being towed, Rule 35(e) | 1 prolonged + 3 short every 110 s |
| 5 | At anchor, warning | short–prolonged–short every 55 s |

Prolonged = 5 s, short = 1 s. LED codes: see [Status LED](../README.md#status-led).

## Pins

| Pico pin | GPIO | Function |
|---|---|---|
| 4, 5, 6, 7, 9 | GP2–GP6 | rotary switch pole A, positions 1–5 to GND (1 kΩ pull-ups R7–R11, plus the internal ones); position 0 unwired = OFF |
| 19 | GP14 | coil sense through NPN Q2 (BC547, base on COIL− via 100 k, 100 k base–emitter), internal pull-up; high = COIL− at ground (coil energised, button pressed or relay missing) |
| 20 | GP15 | relay MOSFET gate (IRLZ34N low side, direct, 100 k to GND) |
| 21 | GP16 | panel LED via 330 Ω |
| – | GP25 | on-board LED, mirrors the panel LED |
| 39 | VSYS | +5 V from 78L05 |
| 38 | GND | ground |

## Safety

* Relay output is driven low first, at every reset.
* Hardware watchdog, 2 s.
* One continuous blast is limited to 8 s.
* COIL− held at ground for more than 15 s (stuck button, relay missing or
  broken sense wire) makes the LED flicker until COIL− is back to normal for
  1 s. The automatic signals keep running, so a broken sense wire can never
  silence a working horn.
* A short or an open between switch positions reads as OFF.
* At position 0 the switch's second pole cuts the supply, so the controller
  draws nothing. Q2 keeps COIL− away from the unpowered GP14 pad.

## Build from source

```
export PICO_SDK_PATH=/path/to/pico-sdk   # tested with 2.1.1
cmake -B build && cmake --build build    # -> build/foghorn.uf2
make -C test                             # host unit tests
```

| File | Content |
|---|---|
| `src/sequencer.c` | signal logic, hardware independent |
| `src/app.c` | GPIOs, 10 ms tick, watchdog (board layer) |
| `src/main.c` | `app_init()` and the main loop |
| `test/test_sequencer.c` | tests of the signal logic |
| `test/test_app.c`, `test/stubs/` | tests of the board layer against a stubbed Pico SDK |
