# Build plan: automated fog horn controller (Raspberry Pi Pico)

## Overview

A small box at the chart table gives the COLREGS Rule 35 fog signals automatically. The idea comes from Nick Tyler’s article [“DIY automated fog horn for £30”](https://www.pbo.co.uk/practical-projects/diy-automated-fog-horn-for-30-101300), Practical Boat Owner, 15 January 2026: a rotary switch selects the signal, a relay drives the existing horn, and the manual horn button stays wired in parallel, so it always works.

Design goals: as simple, robust and cheap as possible, programmed over USB. No NMEA 2000, no engine sensing.

Estimated cost: about 100–105 € including the horn, about 50–55 € for the controller alone.

## Sound signals

| Pos | Mode | Signal | Interval |
| --- | --- | --- | --- |
| 0 | Off | – (manual button only) | – |
| 1 | Power-driven, making way | 1 prolonged | 110 s |
| 2 | Power-driven, stopped | 2 prolonged, 2 s apart | 110 s |
| 3 | Sailing (also NUC, RAM, fishing, towing) | 1 prolonged + 2 short | 110 s |
| 4 | At anchor, optional warning | short – prolonged – short | 55 s |
| 5 | Test | 1 short, once | – |

Prolonged = 5 s (rule: 4–6 s), short = 1 s, interval below the 2-minute maximum with margin. A vessel under 12 m may instead give another efficient sound signal (Rule 35(i)); the box makes the full signals easy. At anchor the required signal is the bell; position 4 is the optional warning signal.

If the manual button is pressed during a cycle, the controller skips that cycle’s automatic signal, so the two never overlap.

## Circuit

| Block | Parts | Function |
| --- | --- | --- |
| Input protection | F1 1 A fast, D1 1N4007, D2 P6KE18A, C1 100 µF/35 V | reverse polarity and load-dump spikes |
| 5 V supply | U1 78L05, C2 330 nF, C3 10 µF | 5 V to VSYS (pin 39), GND pin 38 |
| Rotary switch | Lorlin CKF1049 (1 pole × 12, stop set to 6 positions) | positions 1–5 to GP2–GP6 (pins 4, 5, 6, 7, 9), wiper to GND, position 0 unwired = OFF |
| Relay driver | Q1 IRLZ34N, R1 100 Ω gate, R2 100 k gate–GND, D3 1N4007 across the relay coil | GP15 (pin 20) pulls COIL− to ground |
| Coil sense | R3 100 k, R4 22 k, D4 zener 3.3 V | divider from COIL− to GP14 (pin 19); detects a stuck button or a missing relay |
| Status | 5 mm LED in IP67 holder, R5 330 Ω | GP16 (pin 21); on-board LED GP25 mirrors it |

Why a linear regulator: the Pico draws about 25 mA, so the 78L05 drops roughly 0.25 W at 14.4 V. It is nearly indestructible and puts no switching noise near the VHF. USB and the 78L05 may be connected at the same time: the Pico feeds VBUS to VSYS through an on-board diode.

Why one GPIO per switch position: contact resistance in a damp boat cannot shift a reading, as it could with a resistor ladder. A short or an open between positions reads as OFF.

### Safety functions

- The relay output is driven low first, at every reset.
- Hardware watchdog, 2 s.
- One continuous blast is limited to 8 s.
- COIL− held at ground for more than 15 s (stuck button or missing relay): the LED flickers until COIL− is back to normal for 1 s. The automatic signals keep running, so a broken sense wire can never silence a working horn.

### Board

No custom PCB: everything fits on a piece of stripboard of about 50 × 70 mm. The Pico H sits in two 20-pin female headers, so it can be swapped without soldering. The board is screwed to the base of the enclosure on M3 standoffs; switch and LED sit in the lid and are wired to the board with enough slack to open the lid.

| Terminal | Pins | Goes to |
| --- | --- | --- |
| J1 (5.08 mm screw terminal) | +12 V, GND, COIL− | boat wiring through the M16 gland |
| J2 (2.54 mm screw terminal, 6 pins) | COM, P1–P5 | rotary switch: wiper to COM (= GND), positions 1–5 to P1–P5, position 0 left free |
| J3 (2.54 mm screw terminal, 2 pins) | LED+, LED− | status LED in the lid (R5 sits on the board) |

On the board: D1, D2, C1 at J1; U1 with C2/C3 next to the Pico’s VSYS pin; Q1 with R1/R2 between GP15 and J1 COIL−; R3/R4/D4 between J1 COIL− and GP14. Keep the COIL− track short and away from the switch inputs.

![Stripboard layout](images/stripboard.png)

Vector version: [hardware/drawings/stripboard.svg](../hardware/drawings/stripboard.svg)

Build order: cut the strips (column L, rows 1–21) and check them with a meter, then fit the three wire links, then the low parts (resistors, diodes), then the headers, terminals, U1, capacitors and Q1. Before plugging in the Pico, apply 12 V to J1 and measure 5 V between rows 24 and 25.

### Internal wiring list

| From | To |
| --- | --- |
| J1 +12 V | D1 anode; D1 cathode → D2, C1, U1 input |
| U1 output | Pico VSYS (pin 39) |
| J1 GND | Pico GND (pin 38), U1 GND, Q1 source, R2, R4, D4 anode, J2 COM |
| Pico GP15 (pin 20) | R1 → Q1 gate; R2 gate → GND |
| Q1 drain | J1 COIL− |
| J1 COIL− | R3 → GP14 (pin 19); R4 and D4 from GP14 to GND |
| Pico GP2–GP6 (pins 4, 5, 6, 7, 9) | J2 P1–P5 |
| Pico GP16 (pin 21) | R5 → J3 LED+; J3 LED− → GND |

## Enclosure and front panel

- **Enclosure:** Hammond 1555F2GY, polycarbonate, 120 × 90 × 61 mm, IP66, light grey, about 16 € at Bürklin. The lid has a recessed area for a label.
- **Front panel overlay:** 110 × 80 mm, print file [hardware/front-panel/front-panel-110x80mm-254dpi.png](../hardware/front-panel/front-panel-110x80mm-254dpi.png) (1100 × 800 px at 254 dpi = 110 × 80 mm). It doubles as the drilling template: rotary switch Ø 10.2 mm, LED holder Ø 8 mm. Print 1:1 on weatherproof label film and laminate. \[UNSICHER: the size of the lid recess is not in the data I found; measure before printing\]
- **Cable entry:** one M16 gland on the side of the base for +12 V, GND and COIL−. USB stays inside; open the lid to reprogram.

![Front panel overlay, 110 × 80 mm](images/front-panel.png)

## Bill of materials and cost

Prices incl. VAT, without shipping.

| Item | Approx. price |
| --- | --- |
| Raspberry Pi Pico H (with headers) | 5–7 € \[UNSICHER: not looked up\] |
| Small parts: 78L05, diodes, capacitors, IRLZ34N, resistors, stripboard, screw terminals | about 6 € |
| Rotary switch Lorlin CKF1049, IP65 | 5.69 € |
| Knob with pointer | about 3 € \[UNSICHER\] |
| LED with IP67 holder | about 3 € \[UNSICHER\] |
| Enclosure Hammond 1555F2GY | 16.15 € |
| Cable gland M16 | about 1 € |
| Relay K1 12 V / 40 A with socket | 6–8 € \[UNSICHER\] |
| Fuse holder with fuse | about 3 € |
| Label film, laminated | about 2 € |
| Horn: ROCA marine signal horn 12 V, 110 dB at 1 m, IP68, 90 × 80 × 50 mm (SVB 53554, ROCA 460701) | 41.97 € excl. VAT, about 49.94 € incl. VAT |
| **Total** | **about 100–105 €** |

Without the horn the controller costs about 50–55 €. The gap to the PBO original (£30 per the article) comes mostly from the sealed enclosure and the sealed switch. A plain junction box and an open switch save about 15 €, at the cost of moisture resistance.

## Wiring on board

- **Relay K1:** a standard 12 V automotive relay (ISO, 4 pins) with built-in diode, mounted in the quarter berth next to the battery, together with the horn fuse. The place is dry and easy to reach, and the leads to the battery stay short. Where the relay sits does not change the length of the horn circuit: the horn current always runs battery → fuse → relay → horn → battery. If it has no diode, put a 1N4007 across pins 85/86 (cathode to 86).
- **Horn circuit:** battery + → horn fuse → K1 pin 30; K1 pin 87 → horn +; horn − → ground. Cross-section from the table below.
- **Relay coil:** K1 pin 86 → +12 V after the horn fuse; K1 pin 85 → box J1 COIL−.
- **Manual button:** from K1 pin 85 to ground, in parallel with the box. It now switches only the relay coil, so a small cable is enough, and it works with the box off or failed. If the button today switches the horn current directly, rewire it this way.
- **Box supply:** J1 +12 V from its own 1 A fuse, J1 GND to the ground bus. Control wiring: 3 × 0.75 mm² is enough.

**Horn:** ROCA marine signal horn 12 V (SVB 53554), screw-mounted with 40 mm hole spacing, IP68, polarity-free according to the SVB Q&A. SVB lists neither the current draw nor the frequency. Measure the current on the bench (one blast with a clamp meter or the multimeter’s 10 A range) and choose the horn fuse at about 1.5 × that value; size the horn cable from the table below. \[UNSICHER: compact horns of this size typically draw a few amperes; not confirmed for this model\]

![Wiring on board](images/wiring.png)

Vector version: [hardware/drawings/wiring.svg](../hardware/drawings/wiring.svg)

Cross-section for at most 5 % voltage drop (cable length = out and back):

| Length | 5 A | 10 A | 15 A | 20 A |
| --- | --- | --- | --- | --- |
| 4 m | 1.5 mm² | 2.5 mm² | 4 mm² | 6 mm² |
| 8 m | 2.5 mm² | 6 mm² | 10 mm² | 10 mm² |
| 12 m | 4 mm² | 10 mm² | 16 mm² | 16 mm² |

## Firmware

- Folder [`firmware/`](../firmware/): `src/main.c` (Pico SDK, C), `src/sequencer.c` (signal logic, hardware independent), host tests in `test/`, ready-built `foghorn.uf2`.
- **Flash:** hold BOOTSEL, plug in USB, copy `foghorn.uf2` to the RPI-RP2 drive.
- **Build yourself:** `export PICO_SDK_PATH=…; cmake -B build && cmake --build build`.
- **Tested:** sequencer on the host (all tests pass); firmware builds without warnings with Pico SDK 2.1.1. Not yet run on a Pico.

LED codes: position n = n flashes every 5 s; position 0 = short heartbeat every 5 s; steady while the horn sounds; fast flicker = fault. Full table in the README, section [Status LED](../README.md#status-led).

## Commissioning checklist

- [ ] Horn fuse pulled, box on 12 V: LED shows the heartbeat in position 0
- [ ] Positions 1–5: LED code and relay click pattern correct
- [ ] Blast lengths and intervals checked with a stopwatch
- [ ] Relay unplugged: LED flickers after 15 s, automatic signals continue
- [ ] Manual button held 20 s: same fault, clears after release
- [ ] Horn fuse in: one full cycle in each position
- [ ] Box switched off: manual button still sounds the horn

## Sources

- Nick Tyler: [“DIY automated fog horn for £30”](https://www.pbo.co.uk/practical-projects/diy-automated-fog-horn-for-30-101300). Practical Boat Owner, 15 January 2026.
- [COLREGS Part D, Rules 32–35 (UK SI 1989/1798)](https://www.legislation.gov.uk/uksi/1989/1798/schedule/1)
