# automated-foghorn

Automatic COLREGS Rule 35 fog signals for a small yacht, built around a
Raspberry Pi Pico. A rotary switch selects the signal, a relay drives the
existing horn, and the manual horn button stays wired in parallel, so it
always works.

Based on Nick Tyler, ["DIY automated fog horn for £30"](https://www.pbo.co.uk/practical-projects/diy-automated-fog-horn-for-30-101300),
Practical Boat Owner, 15 January 2026.

![Front panel](docs/images/front-panel.png)

| Pos | Mode | Signal | Interval |
|---|---|---|---|
| 0 | Off | manual button only | – |
| 1 | Power-driven, making way | 1 prolonged | 110 s |
| 2 | Power-driven, stopped | 2 prolonged | 110 s |
| 3 | Sailing (also NUC, RAM, fishing, towing) | 1 prolonged + 2 short | 110 s |
| 4 | At anchor, optional warning | short – prolonged – short | 55 s |
| 5 | Test | 1 short, once | – |

**Status:** firmware builds and its signal logic passes the host tests.
Not yet run on real hardware.

## Repository layout

| Path | Content |
|---|---|
| [`docs/build-plan.md`](docs/build-plan.md) | complete build plan: circuit, board, enclosure, bill of materials, wiring, commissioning |
| [`firmware/`](firmware/) | Pico SDK source, host tests, ready-to-flash `foghorn.uf2` |
| [`hardware/drawings/`](hardware/drawings/) | stripboard layout and on-board wiring (SVG + PNG) |
| [`hardware/front-panel/`](hardware/front-panel/) | front panel overlay, print file 110 × 80 mm at 254 dpi |
| [`tools/draw_diagrams.py`](tools/draw_diagrams.py) | regenerates the drawings |

## Quick start

1. Build the board from the [stripboard layout](hardware/drawings/stripboard.png).
2. Hold BOOTSEL on the Pico, plug in USB, copy [`firmware/foghorn.uf2`](firmware/foghorn.uf2) to the `RPI-RP2` drive.
3. Wire it as in the [wiring diagram](hardware/drawings/wiring.png) and work through the commissioning checklist in the build plan.

## Building the firmware

```sh
cd firmware
export PICO_SDK_PATH=/path/to/pico-sdk   # tested with 2.1.1
cmake -B build && cmake --build build    # -> build/foghorn.uf2
make -C test                             # host unit tests
```
