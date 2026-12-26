<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Build plan: automated fog horn controller (Raspberry Pi Pico)

## Overview

A small box at the chart table gives the COLREGS Rule 35 fog signals automatically. The idea comes from Nick Tyler’s article [“DIY automated fog horn for £30”](https://www.pbo.co.uk/practical-projects/diy-automated-fog-horn-for-30-101300), Practical Boat Owner, 15 January 2026: a rotary switch selects the signal, a relay drives the existing horn, and the manual horn button stays wired in parallel, so it always works.

Design goals: as simple, robust and cheap as possible, programmed over USB. No NMEA 2000, no engine sensing.

Estimated cost: about 100–105 € including the horn, about 50–55 € for the controller alone.

## Sound signals

| Pos | Mode | Signal | Interval |
| --- | --- | --- | --- |
| 0 | Off | – (manual button only) | – |
| 1 | Under power, making way | 1 prolonged | 110 s |
| 2 | Under power, no way | 2 prolonged, 2 s apart | 110 s |
| 3 | Under sail (also NUC, towing) | 1 prolonged + 2 short | 110 s |
| 4 | Being towed (Rule 35(e)) | 1 prolonged + 3 short | 110 s |
| 5 | At anchor, optional warning | short – prolonged – short | 55 s |

A new position starts its signal 1 s after the switch settles, so turning to a position also checks the whole chain from Pico to horn.

Positions 1 and 2 apply whenever the engine drives the boat, motor-sailing included (Rule 3(b)). Position 3 applies under sail alone, also hove-to or drifting, as Rule 35(c) does not depend on way; a vessel not under command or towing gives the same signal.

The positions follow the order of Rule 35: underway first (a, b, c, e), at anchor last (g). Position 4 is for being towed in fog, for example after an engine failure. Rule 35(e) asks for the signal immediately after the towing vessel’s, when practicable: turn to 4 right after hearing it; the box sounds 1 s later and then every 110 s. Turn away and back to re-time it.

Prolonged = 5 s (rule: 4–6 s), short = 1 s, interval below the 2-minute maximum with margin. A vessel under 12 m may instead give another efficient sound signal (Rule 35(i)); the box makes the full signals easy. At anchor the required signal is the bell; position 5 is the optional warning signal.

If the manual button is pressed during a cycle, the controller skips that cycle’s automatic signal, so the two never overlap.

## Circuit

| Block | Parts | Function |
| --- | --- | --- |
| Input protection | F1 1 A fast, R6 68 Ω 1 W, D1 1N4007, D2 P6KE18A, C1 470 µF/35 V | reverse polarity and load-dump spikes; R6 limits the inrush through the switch and the load-dump current through D2, C1 bridges the switch’s gap while turning |
| 5 V supply | U1 78L05, no capacitors of its own: C1 sits at its input, the Pico has 47 µF on VSYS | 5 V to VSYS (pin 39), GND pin 38 |
| Rotary switch | Lorlin CKF1030 (2 poles × 6 positions, stop included, solder tags, break before make) | pole A: positions 1–5 to GP2–GP6 (pins 4, 5, 6, 7, 9), wiper to GND, position 0 unwired = OFF; pole B: +12 V from F1 to J1 +12 V in positions 1–5, so position 0 switches the box off completely |
| Relay driver | Q1 IRLZ34N, gate straight from GP15, R2 100 k gate–GND, D3 1N4007 across the relay coil | GP15 (pin 20) pulls COIL− to ground |
| Coil sense | Q2 BC547, R3 100 k base, R4 47 k base–emitter | COIL− high turns Q2 on, which pulls GP14 (pin 19, internal pull-up) low; GP14 high = COIL− at ground: detects a stuck button or a missing relay |
| Status | 5 mm LED in IP67 holder, R5 330 Ω | GP16 (pin 21); on-board LED GP25 mirrors it |

Why a linear regulator: the Pico draws about 25 mA, so the 78L05 drops roughly 0.25 W at 14.4 V. It is nearly indestructible and puts no switching noise near the VHF. USB and the 78L05 may be connected at the same time: the Pico feeds VBUS to VSYS through an on-board diode. With the switch at Off the box draws nothing; switched on it draws about 29 mA (Pico plus the 78L05’s own 3.8 mA).

Why one GPIO per switch position: contact resistance in a damp boat cannot shift a reading, as it could with a resistor ladder. A short or an open between positions reads as OFF.

Why a transistor for the coil sense: at position 0 the Pico has no power, but the relay coil still holds COIL− at battery voltage. A plain divider would then push current into the unpowered GP14 pin, above the RP2040’s absolute maximum of IOVDD + 0.5 V (datasheet, table 629). Q2 only ever pulls GP14 to ground, so nothing drives the pin while the Pico is off. It also needs only about 1.3 V on COIL− to switch, far below any battery voltage. The simulation in `tools/spice` checks these limits on every push.

Why so few parts: the simulation removes each part in turn and checks that at least one case then fails. R1 (gate resistor), C2 and C3 (regulator capacitors) failed none and were dropped. The 78L05 needs an input capacitor only when it sits far from the supply filter, and C1 is next to it; its output capacitor only improves transient response, and the Pico already has 47 µF on VSYS. GP15 switches the relay about once a second, so a gate resistor has nothing to damp. Each remaining part has a job the simulation proves: R2 turns Q1 off if the Pico loses power during a blast, R4 keeps a missing relay detectable despite D3’s leakage, D2 holds the 78L05 below 30 V in a load dump (battery switched off while the engine charges), and R6 at 68 Ω keeps that load dump within a 1 W resistor’s pulse rating.

### Safety functions

- The relay output is driven low first, at every reset.
- Hardware watchdog, 2 s.
- One continuous blast is limited to 8 s.
- COIL− held at ground for more than 15 s (stuck button or missing relay): the LED flickers until COIL− is back to normal for 1 s. The automatic signals keep running, so a broken sense wire can never silence a working horn.

### Board

No custom PCB: everything fits on a piece of stripboard of about 50 × 70 mm. The Pico H sits in two 20-pin female headers, so it can be swapped without soldering. The board is screwed to the base of the enclosure on M3 standoffs; switch and LED sit in the lid and are wired to the board with enough slack to open the lid.

| Terminal | Pins | Goes to |
| --- | --- | --- |
| J1 (5.08 mm screw terminal) | +12 V, GND, COIL− | GND and COIL− from the boat wiring through the M16 gland; +12 V from switch pole B |
| J2 (2.54 mm screw terminal, 6 pins) | COM, P1–P5 | rotary switch: wiper to COM (= GND), positions 1–5 to P1–P5, position 0 left free |
| J3 (2.54 mm screw terminal, 2 pins) | LED+, LED− | status LED in the lid (R5 sits on the board) |

On the board: R6, D1, D2, C1 at J1; U1 next to the Pico’s VSYS pin; Q1 with R2 between GP15 and J1 COIL−; Q2 with R3/R4 between J1 COIL− and GP14. Keep the COIL− track short and away from the switch inputs. Switch pole B is wired in the incoming +12 V, between the cable from F1 and J1 +12 V, and does not touch the board.

![Stripboard layout](images/stripboard.png)

Vector version: [hardware/drawings/stripboard.svg](../hardware/drawings/stripboard.svg)

Build order: cut the strips (column L, rows 1–21) and check them with a meter, then fit the four wire links, then the low parts (resistors, diodes), then the headers, terminals, U1, C1 and Q1. Before plugging in the Pico, apply 12 V to J1 and measure 5 V between rows 24 and 25.

### Internal wiring list

| From | To |
| --- | --- |
| J1 +12 V | R6 → D1 anode; D1 cathode → D2, C1, U1 input. J1 +12 V comes from switch pole B (positions 1–5 bridged); the pole’s wiper takes +12 V from F1 |
| U1 output | Pico VSYS (pin 39) |
| J1 GND | Pico GND (pin 38), U1 GND, Q1 source, R2, Q2 emitter, R4, J2 COM |
| Pico GP15 (pin 20) | Q1 gate (wire link); R2 gate → GND |
| Q1 drain | J1 COIL− |
| J1 COIL− | R3 → Q2 base; R4 from Q2 base to GND; Q2 collector → GP14 (pin 19) |
| Pico GP2–GP6 (pins 4, 5, 6, 7, 9) | J2 P1–P4 (GP6 stays free; the firmware ignores it) |
| Pico GP16 (pin 21) | R5 → J3 LED+; J3 LED− → GND |

## Enclosure and front panel

- **Enclosure:** Hammond 1555F2GY, polycarbonate, 120 × 90 × 61 mm, IP66, light grey, about 16 € at Bürklin. The lid has a recessed area for a label between the four cover screws. Hammond’s 1555F drawing does not dimension it; measured from the drawing it is about 87 × 83.7 mm (the drawing of the flanged-lid 1555FF gives 88.8 × 83.75 mm).
- **Front panel overlay:** 86 × 82 mm, about 0.5 mm clear of the recess all round; print file [hardware/front-panel/front-panel-86x82mm-254dpi.png](../hardware/front-panel/front-panel-86x82mm-254dpi.png) (860 × 820 px at 254 dpi = 86 × 82 mm). It doubles as the drilling template, measured from the top-left corner: rotary switch Ø 10.2 mm at 15.0 mm across and 34.0 mm down, locating hole Ø 3.2 mm for the switch’s anti-rotation tag at 15.0 mm across and 43.5 mm down (hidden under the knob), LED holder Ø 8 mm at 15.0 mm across and 68.4 mm down, directly below the switch. The legend starts at 40 % of the width, close to the golden-ratio split, and the orange rule above the status area sits at 64 % of the height below the title; each legend row sits at the height of its number. Three type sizes (5.2, 4.0 and 2.8 mm), set in Atkinson Hyperlegible, a typeface from the Braille Institute that keeps similar characters distinct. White on matte black with two orange lines: cockpit practice, and it stays readable under red chart-table light, where orange on white would fade. The signal patterns are not printed: the box sounds the first signal a second after switching. Check the recess with a ruler, then print 1:1 on weatherproof label film and laminate.
- **Rotary switch orientation:** the scale reads like a clock, position 0 (Off) at 12 o’clock and positions 1–5 at 1–5 o’clock, which matches the switch’s 30° indexing. Lorlin’s position 1 is the extreme anticlockwise one, our position 0. The metric spindle (6 mm, 50 mm long) has no flat, so the knob sets the pointer: turn the switch fully anticlockwise, then fit the knob pointing straight up. Cut the spindle to suit the knob. The anti-rotation tag goes into a Ø 3.2 mm hole 9.5 mm below the spindle. The stop limits it to these six detents. Behind the panel the switch needs about 21 mm.
- **Cable entry:** one M16 gland on the side of the base for +12 V, GND and COIL−. USB stays inside; open the lid to reprogram.

![Front panel overlay, 86 × 82 mm](images/front-panel.png)

## Bill of materials and cost

Prices incl. VAT, without shipping.

| Item | Approx. price |
| --- | --- |
| Raspberry Pi Pico H (with headers) | 5–7 € \[UNSICHER: not looked up\] |
| Small parts: 78L05, diodes, capacitors, IRLZ34N, BC547, resistors, stripboard, screw terminals | about 6 € |
| Rotary switch Lorlin CKF1030, 2 poles × 6 positions, solder tags, IP65 | 5.69 € |
| Knob with pointer | about 3 € \[UNSICHER\] |
| LED with IP67 holder | about 3 € \[UNSICHER\] |
| Enclosure Hammond 1555F2GY | 16.15 € |
| Cable gland M16 | about 1 € |
| Relay K1 12 V / 40 A with socket | 6–8 € \[UNSICHER\] |
| Fuse holder with fuse | about 3 € |
| Label film, laminated | about 2 € |
| Horn: Marco MT1-L (low tone), 12 V, 410 Hz, 114 dB(A), 5 A, chrome-plated brass with mounting bracket (Toplicht 3409-001) | from 48.90 € (Toplicht, 24 Dec 2026) |
| **Total** | **about 100–105 €** |

Without the horn the controller costs about 50–55 €. The gap to the PBO original (£30 per the article) comes mostly from the sealed enclosure and the sealed switch. A plain junction box and an open switch save about 15 €, at the cost of moisture resistance.

## Wiring on board

- **Relay K1:** a standard 12 V automotive relay (ISO, 4 pins) with built-in diode, mounted in the quarter berth next to the battery, together with the horn fuse. The place is dry and easy to reach, and the leads to the battery stay short. Where the relay sits does not change the length of the horn circuit: the horn current always runs battery → fuse → relay → horn → battery. If it has no diode, put a 1N4007 across pins 85/86 (cathode to 86).
- **Horn circuit:** battery + → horn fuse → K1 pin 30; K1 pin 87 → horn +; horn − → ground. Cross-section from the table below.
- **Relay coil:** K1 pin 86 → +12 V after the horn fuse; K1 pin 85 → box J1 COIL−.
- **Manual button:** from K1 pin 85 to ground, in parallel with the box. It now switches only the relay coil, so a small cable is enough, and it works with the box off or failed. If the button today switches the horn current directly, rewire it this way.
- **Box supply:** +12 V from its own 1 A fuse to switch pole B in the box, J1 GND to the ground bus. Control wiring: 3 × 0.75 mm² is enough.

**Horn:** Marco MT1-L (low tone), 12 V, 410 Hz, 114 dB(A), 5 A, chrome-plated brass with its own bracket. It sits on the front of the mast just below the spreader, trumpet pointing forward and slightly down so water drains, clear of halyards and sails. A horn with little current suits the mast: compressor horns draw 15–20 A and would need much heavier cable up the mast. Horn fuse: 10 A.

![Wiring on board](images/wiring.png)

Vector version: [hardware/drawings/wiring.svg](../hardware/drawings/wiring.svg)

Cross-section for at most 5 % voltage drop (cable length = out and back):

| Length | 5 A | 10 A | 15 A | 20 A |
| --- | --- | --- | --- | --- |
| 4 m | 1.5 mm² | 2.5 mm² | 4 mm² | 6 mm² |
| 8 m | 2.5 mm² | 6 mm² | 10 mm² | 10 mm² |
| 12 m | 4 mm² | 10 mm² | 16 mm² | 16 mm² |

### Cable runs for a mast-mounted horn

Example installation on a Contessa 32: horn just below the (single) spreader, keel-stepped mast with the cable inside it, battery, horn fuse and relay K1 in the quarter berth about 1.5 m aft of the chart table, controller at the chart table.

Assumptions: spreader 5.94 m (19'6") above the coach roof, horn 0.5 m below it; cable leaves the mast about 1.5 m below deck; mast foot to chart table about 3.5 m of cable run \[UNSICHER: estimated, measure on board\]; 10 % added to every length.

| No. | From → to | Length | Cross-section | Fuse |
| --- | --- | --- | --- | --- |
| 1 | Battery + → horn fuse → K1 pin 30 | 0.5 m | 4 mm² | 10 A, at the battery |
| 2 | K1 pin 87 → horn + (quarter berth → chart table → mast foot → up the mast) | 13.5 m | 4 mm² | – |
| 3 | Horn − → battery − or negative bus (same route) | 13.5 m | 4 mm² | – |
| 4 | K1 pin 86 → +12 V after the horn fuse | 0.2 m | 0.75 mm² | horn fuse |
| 5 | K1 pin 85 → controller COIL− | 2 m | 0.75 mm² | – |
| 6 | Controller +12 V and GND ← switch panel | 1 m each | 0.75 mm² | F1 1 A |
| 7 | Manual button (cockpit) → K1 pin 85 and ground | 2–3 m \[UNSICHER\] | 0.75 mm² | – |

Runs 2 and 3 are one tinned duplex cable 2 × 4 mm², about 14 m. Where the relay sits does not change this: the horn current always flows battery → fuse → relay → horn → battery.

Voltage drop in the horn circuit (26.9 m out and back, 5 A, relative to 12 V), ΔU = ρ × L × I / A with ρ = 0.0175 Ω·mm²/m at 20 °C and 0.0195 at 50 °C:

| Cross-section | 20 °C | 50 °C |
| --- | --- | --- |
| 1.5 mm² | 1.57 V (13.1 %) | 1.75 V (14.6 %) |
| 2.5 mm² | 0.94 V (7.9 %) | 1.05 V (8.8 %) |
| **4 mm²** | **0.59 V (4.9 %)** | 0.66 V (5.5 %) |
| 6 mm² | 0.39 V (3.3 %) | 0.44 V (3.6 %) |

4 mm² meets the usual 5 % limit; only a warm mast takes it just above, which makes the horn very slightly quieter. 6 mm² would reach the 3 % used for critical loads but is much harder to pull through the mast.

- At the mast foot below deck: a disconnect for 2 × 4 mm² (terminal block or two-pole connector) so the mast can be unstepped.
- At the horn: a drip loop before the cable enters the mast; secure the cable inside the mast against slapping, ideally in a conduit.

## Firmware

- Source in the repository folder `firmware/`: `src/sequencer.c` (signal logic, hardware independent), `src/app.c` (GPIOs, 10 ms tick, watchdog), `src/main.c`, host tests in `test/`. The ready-to-flash `foghorn.uf2` is attached to each [GitHub release](../../../releases/latest).
- **Flash:** hold BOOTSEL, plug in USB, copy `foghorn.uf2` to the RPI-RP2 drive.
- **Build yourself:** `export PICO_SDK_PATH=…; cmake -B build && cmake --build build`.
- **Tested:** sequencer and board layer on the host (unit tests, a week of simulated running, 24 h of random inputs), with sanitizers, as 32-bit code, with line coverage above 90 % and static analysis; firmware builds without warnings with Pico SDK 2.1.1. GitHub Actions runs all of this on every push and pull request. Not yet run on a Pico.

LED codes: position n = n flashes every 5 s; position 0 = dark, the box has no power; short heartbeat every 5 s = switch between two detents; steady while the horn sounds; fast flicker = fault. Full table in the README, section [Status LED](../README.md#status-led).

## Commissioning checklist

- [ ] Horn fuse pulled, box on 12 V: LED dark in position 0, one flash every 5 s in position 1
- [ ] Switch fully anticlockwise: pointer at 12 o’clock on 0 (Off); each click clockwise moves one hour on the scale
- [ ] Positions 1–5: LED code and relay click pattern correct
- [ ] Blast lengths and intervals checked with a stopwatch
- [ ] Relay unplugged: LED flickers after 15 s, automatic signals continue
- [ ] Manual button held 20 s: same fault, clears after release
- [ ] Horn fuse in: one full cycle in each position
- [ ] Switch at 0: box draws no current (meter in the +12 V lead), manual button still sounds the horn

## Sources

- Nick Tyler: [“DIY automated fog horn for £30”](https://www.pbo.co.uk/practical-projects/diy-automated-fog-horn-for-30-101300). Practical Boat Owner, 15 January 2026.
- [COLREGS Part D, Rules 32–35 (UK SI 1989/1798)](https://www.legislation.gov.uk/uksi/1989/1798/schedule/1)

## Licence

Open source: firmware and tools under GPL-3.0-or-later, the hardware design under CERN-OHL-S-2.0, this build plan and the other documentation under CC BY-SA 4.0. Anyone may build, change and sell it, as long as what they pass on stays under the same licence with its source. Details: LICENSE.md in the repository.
