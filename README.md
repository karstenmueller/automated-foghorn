# automated-foghorn

Automatic COLREGS Rule 35 fog signals for a small yacht, built around a
Raspberry Pi Pico.

## Goals

The project starts from Nick Tyler's ["DIY automated fog horn for £30"](https://www.pbo.co.uk/practical-projects/diy-automated-fog-horn-for-30-101300)
(Practical Boat Owner, 15 January 2026) and keeps its three ideas: a rotary
switch selects the signal, a relay drives the existing horn, and the manual
horn button stays wired in parallel. On top of that, it aims to be:

* **Correct:** every Rule 35 signal a small yacht may need, in the order of
  the rule, with intervals safely under the two-minute limit.
* **Simple to build:** a Raspberry Pi Pico on stripboard with common parts,
  no custom circuit board, no programmer; new firmware is copied over USB.
* **Affordable:** about 46 € (or £54) for the box without the horn, all
  parts from one shop in Germany or in the UK.
* **Robust:** a closed box for a dry place below deck such as the chart table
  (not for the cockpit), no connection to
  NMEA 2000 or the engine (D+), no power drawn at Off, and a watchdog that
  restarts the Pico if it hangs.
* **Safe when something fails:** the manual button always works, a fault
  warning never stops the automatic signals, and a stuck button or a missing
  relay shows on the LED.
* **Verified before it goes to sea:** firmware tests, a run on an emulated
  Pico and a simulation of the circuit run on every change.
* **Open:** firmware, hardware and documentation are published under open
  licences, so others can build, check and improve it.

## Signals

![Front panel](docs/images/front-panel.png)

| Pos | Mode | Signal | Interval |
|---|---|---|---|
| 0 | Off, no power | manual button only | – |
| 1 | Under power, making way | 1 prolonged | 110 s |
| 2 | Under power, no way | 2 prolonged | 110 s |
| 3 | Under sail (also NUC, towing) | 1 prolonged + 2 short | 110 s |
| 4 | Being towed (Rule 35(e)) | 1 prolonged + 3 short | 110 s |
| 5 | At anchor, optional warning | short – prolonged – short | 55 s |

A new position starts its signal 1 s after the switch settles, so turning to a position also checks the whole chain from Pico to horn.

Positions 1 and 2 apply whenever the engine drives the boat, motor-sailing included (Rule 3(b)). Position 3 applies under sail alone, also hove-to or drifting, as Rule 35(c) does not depend on way; a vessel not under command or towing gives the same signal.

The positions follow the order of Rule 35: underway first (a, b, c, e), at anchor last (g).

Position 4 is for being towed in fog, for example after an engine failure. Rule 35(e) asks for the signal immediately after the towing vessel's, when practicable: turn to 4 right after hearing it, and the box sounds 1 s later and then every 110 s; turn away and back to re-time it.

**Status:** firmware builds and its signal logic passes the host tests.
Not yet run on real hardware.

## Status LED

The panel LED (GP16) and the Pico's on-board LED (GP25) show the same thing.
When several states apply, the one with the highest priority wins.

| Priority | State | LED | Meaning |
|---|---|---|---|
| 1 | Fault | fast flicker, 10 Hz | COIL− held at ground for more than 15 s: manual horn button stuck, relay coil not connected, or coil/sense wire broken. The automatic signals keep running. Clears by itself 1 s after COIL− is back to normal. |
| 2 | Horn sounding | steady on | The controller is driving the relay, for the full length of each automatic blast. |
| 3 | Off reading while powered | one 50 ms flash every 5 s | Heartbeat: the switch is between two detents or has a fault; no automatic signals. At position 0 itself the box has no power and the LED is dark. |
| 4 | Positions 1–5 | n flashes of 200 ms, 0.5 s apart, repeated every 5 s | n is the selected position. |

Blink code per position (each code repeats every 5 s, at least 2.5 s dark in between):

| Position | Mode | LED |
|---|---|---|
| 0 | Off | dark (no power) |
| 1 | Under power, making way | ● |
| 2 | Under power, no way | ● ● |
| 3 | Under sail | ● ● ● |
| 4 | Being towed | ● ● ● ● |
| 5 | At anchor | ● ● ● ● ● |

Notes:

* A new switch position is accepted once it has been stable for 1 s; the blink code then restarts, which confirms the change.
* At position 0 the switch's second pole cuts the supply: the controller draws no current and the LED is dark. The manual horn button still works, since it switches the relay directly.
* Between two detents, or with a short between switch contacts, the controller reads Off and shows the heartbeat.
* A press of the manual horn button is not shown on the LED. The controller notices it and skips the automatic signal of that cycle.
* LED dark at positions 1–5: no supply, fuse F1 blown, LED or wiring faulty, or the firmware is stuck. A stuck firmware is reset by the 2 s watchdog, so an LED that stays dark points to a hardware problem.

## Repository layout

| Path | Content |
|---|---|
| [`docs/build-plan.md`](docs/build-plan.md) | complete build plan: circuit, board, enclosure, bill of materials, wiring, commissioning |
| [`firmware/`](firmware/) | Pico SDK source and host tests; the ready-to-flash `foghorn.uf2` is on the [Releases](../../releases/latest) page |
| [`hardware/drawings/`](hardware/drawings/) | stripboard layout and on-board wiring (SVG + PNG) |
| [`hardware/bom/`](hardware/bom/) | parts list for ordering (CSV) |
| [`hardware/front-panel/`](hardware/front-panel/) | front panel overlay 100 × 100 mm, light grey or black, print files and drilling template |
| [`tools/draw_diagrams.py`](tools/draw_diagrams.py) | regenerates the drawings |
| [`tools/draw_front_panel.py`](tools/draw_front_panel.py) | draws the front panel print files |
| [`tools/spice/`](tools/spice/), [`tools/emu/`](tools/emu/) | circuit simulation and firmware-on-emulator tests |
| [`tools/release.py`](tools/release.py) | works out the next version and the release notes from the commit messages |

## Quick start

1. Build the board from the [stripboard layout](hardware/drawings/stripboard.png).
2. Download `foghorn.uf2` from the [latest release](../../releases/latest). Hold BOOTSEL on the Pico, plug in USB and copy the file to the `RPI-RP2` drive.
3. Wire it as in the [wiring diagram](hardware/drawings/wiring.png) and work through the commissioning checklist in the build plan.

## Building the firmware

```sh
cd firmware
export PICO_SDK_PATH=/path/to/pico-sdk   # tested with 2.1.1
cmake -B build && cmake --build build    # -> build/foghorn.uf2
```

## Tests

```sh
make -C firmware/test            # unit tests: sequencer and board layer (stubbed Pico SDK)
make -C firmware/test sanitize   # with AddressSanitizer and UndefinedBehaviorSanitizer
make -C firmware/test m32        # as 32-bit code, like the RP2040 (needs gcc-multilib)
make -C firmware/test coverage   # fails below 90 % line coverage (needs gcovr)
make -C firmware/test cppcheck   # static analysis
```

Three more checks run in CI:

* **Circuit simulation** ([`tools/spice`](tools/spice/)): ngspice checks the
  voltages at the Pico's pins for low battery, charging voltage, a spike, a
  load dump, reversed supply, the relay's switch-off kick, a missing relay and
  power lost in the middle of a blast, with resistor tolerances, and the
  supply while the switch turns and when it switches on. `--ablate` removes
  each part in turn and requires a case to fail, so the board carries no part
  it does not need.
* **Firmware on an emulated Pico** ([`tools/emu`](tools/emu/)): the built
  `foghorn.uf2` runs on rp2040js; the test drives the switch and the coil
  sense input and measures the relay and LED timing.
* **Workflow audit** ([zizmor](https://docs.zizmor.sh/)): checks the GitHub
  Actions workflows for template injection, stored credentials, too wide
  permissions, impostor commits and actions with known vulnerabilities.

The tests cover the signal patterns and intervals, switch debouncing, the
manual button, fault detection, the LED codes, switching to Off in the middle
of a blast, a week of simulated running, 24 hours of random inputs, the
switch reading, the 10 ms tick with catch-up after a stall, and the order in
which the outputs are set up at start.

## Development and releases

* Work happens on the `development` branch. Every push runs CI.
* A release is a pull request from `development` into `main`. CI runs the
  same checks on the pull request.
* After the merge, CI works out the next version from the commit messages
  since the last release tag (`tools/release.py`), builds `foghorn.uf2` with
  that version, tags the commit `v<x.y.z>` and publishes a GitHub release with
  release notes grouped by commit type. The version lives only in the tag;
  nothing is committed back to `main`.
* Dependabot proposes updates for the pinned GitHub Actions and the
  emulator's npm packages every Monday, as pull requests into `development`
  (commit types `ci` and `build`, so they never trigger a release). It offers
  a version only after it has been public for a week.
* CI then fast-forwards `development` to `main`, so the next pull request
  starts from the release. If `development` already has new commits, CI warns
  and `main` has to be merged into `development` by hand.

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/).
They decide the version step:

| Commits since the last release | Next version |
|---|---|
| `BREAKING CHANGE:` footer or `type!:` | major, e.g. 1.4.2 → 2.0.0 |
| `feat:` | minor, e.g. 1.4.2 → 1.5.0 |
| `fix:`, `perf:`, `refactor:`, `revert:` | patch, e.g. 1.4.2 → 1.4.3 |
| only `docs:`, `ci:`, `test:`, `build:`, `chore:` | no release |

Merge pull requests with a merge commit or by rebasing, so the individual
commits reach `main`. A squash merge keeps only the pull request title, which
must then be a Conventional Commit itself. Builds that are not releases carry
the version `<x.y.z>-dev.<commit>`; a local build without CI reports
`0.0.0-dev`.

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs the host tests
with gcc and clang, the tests of the release script and a check that the SVG
drawings match `tools/draw_diagrams.py`. The firmware build (`Build foghorn.uf2`)
runs on pull requests and on `main`, not on every push to `development`.

## Licence

Open source: firmware and tools under GPL-3.0-or-later, the hardware design under
CERN-OHL-S-2.0, the documentation under CC BY-SA 4.0. Details and third-party
parts: [LICENSE.md](LICENSE.md).
