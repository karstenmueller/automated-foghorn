<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Build plan: automated fog horn controller (Raspberry Pi Pico)

## Overview

A small box at the chart table gives the COLREGS Rule 35 fog signals automatically. The idea comes from Nick Tyler’s article [“DIY automated fog horn for £30”](https://www.pbo.co.uk/practical-projects/diy-automated-fog-horn-for-30-101300), Practical Boat Owner, 15 January 2026: a rotary switch selects the signal, a relay drives the existing horn, and the manual horn button stays wired in parallel, so it always works.

Design goals: as simple, robust and cheap as possible, programmed over USB. No NMEA 2000, no engine sensing.

Estimated cost: about 95 € in Germany or about £92 in the UK including the horn; about 46 € or £44 for the controller alone, plus shipping for the horn and, in Germany, for the controller.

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
| Input protection | F1 1 A fast, R6 68 Ω 2 W, D1 1N4007, D2 1.5KE18A, C1 470 µF/35 V | reverse polarity and load-dump spikes; R6 limits the inrush through the switch and the load-dump current through D2, C1 bridges the switch’s gap while turning |
| 5 V supply | U1 78L05, no capacitors of its own: C1 sits at its input, the Pico has 47 µF on VSYS | 5 V to VSYS (pin 39), GND pin 38 |
| Rotary switch | Lorlin CK1030 (2 poles × 6 positions, stop included, solder tags, break before make), R7–R11 1 k | pole A: positions 1–5 to GP2–GP6 (pins 4, 5, 6, 7, 9), each with a 1 k pull-up to 3V3 (pin 36), wiper to GND, position 0 unwired = OFF; pole B: +12 V from F1 to J1 +12 V in positions 1–5, so position 0 switches the box off completely |
| Relay driver | Q1 IRLZ34N, gate straight from GP15, R2 100 k gate–GND, D3 1N4007 across the relay coil | GP15 (pin 20) pulls COIL− to ground |
| Coil sense | Q2 BC547, R3 100 k base, R4 47 k base–emitter | COIL− high turns Q2 on, which pulls GP14 (pin 19, internal pull-up) low; GP14 high = COIL− at ground: detects a stuck button or a missing relay |
| Status | 5 mm LED in a panel holder, R5 330 Ω | GP16 (pin 21); on-board LED GP25 mirrors it |

Why a linear regulator: the Pico with one pull-up draws about 28 mA, so the 78L05 drops roughly 0.25 W at 14.8 V. It is nearly indestructible and puts no switching noise near the VHF. USB and the 78L05 may be connected at the same time: the Pico feeds VBUS to VSYS through an on-board diode. With the switch at Off the box draws nothing; switched on it draws about 32 mA (Pico, one pull-up and the 78L05’s own 3.8 mA).

Why one GPIO per switch position: contact resistance in a damp boat cannot shift a reading, as it could with a resistor ladder. A short or an open between positions reads as OFF.

Why external pull-ups on the switch: the contacts are silver-plated and tarnish in salt air. The Pico’s own pull-ups (50–80 kΩ) drive only about 0.05 mA through them; 1 kΩ gives 3.3 mA, enough to keep the contacts wetted. The internal pull-ups stay on, so the firmware is unchanged.

Why a transistor for the coil sense: at position 0 the Pico has no power, but the relay coil still holds COIL− at battery voltage. A plain divider would then push current into the unpowered GP14 pin, above the RP2040’s absolute maximum of IOVDD + 0.5 V (datasheet, table 629). Q2 only ever pulls GP14 to ground, so nothing drives the pin while the Pico is off. It also needs only about 1.3 V on COIL− to switch, far below any battery voltage. The simulation in `tools/spice` checks these limits on every push.

Why so few parts: the simulation removes each part in turn and checks that at least one case then fails. R1 (gate resistor), C2 and C3 (regulator capacitors) failed none and were dropped. The 78L05 needs an input capacitor only when it sits far from the supply filter, and C1 is next to it; its output capacitor only improves transient response, and the Pico already has 47 µF on VSYS. GP15 switches the relay about once a second, so a gate resistor has nothing to damp. Each remaining part has a job the simulation proves: R2 turns Q1 off if the Pico loses power during a blast, R4 keeps a missing relay detectable despite D3’s leakage, D2 holds the 78L05 below 30 V in a load dump (battery switched off while the engine charges), and R6 at 68 Ω keeps that load dump within the 2 W resistor’s pulse rating.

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
| J2 (6 solder points) | COM, P1–P5 | rotary switch: wiper to COM (= GND), positions 1–5 to P1–P5, position 0 left free |
| J3 (2 solder points) | LED+, LED− | status LED in the lid (R5 sits on the board) |

On the board: R6 (standing), D1, C1 at J1; D2 on the same strips in column J, where its thicker body has room; R7–R11 from a 3V3 rail on row 1 to GP2–GP6; U1 next to the Pico’s VSYS pin; Q1 with R2 between GP15 and J1 COIL−; Q2 with R3/R4 between J1 COIL− and GP14. Keep the COIL− track short and away from the switch inputs. Switch pole B is wired in the incoming +12 V, between the cable from F1 and J1 +12 V, and does not touch the board.

![Stripboard layout](images/stripboard.png)

Vector version: [hardware/drawings/stripboard.svg](../hardware/drawings/stripboard.svg)

Build order: cut the strips (column L, rows 1–21; H1, H17, V27) and check them with a meter, drill the holes for D2 and J1 to 1.2 mm, then fit the four wire links and the insulated 3V3 link (Q5 to G1, on the copper side), then the low parts (resistors, diodes), then the headers, terminals, U1, C1 and Q1. Before plugging in the Pico, apply 12 V to J1 and measure 5 V between rows 24 and 25.

### Internal wiring list

| From | To |
| --- | --- |
| J1 +12 V | R6 → D1 anode; D1 cathode → D2, C1, U1 input. J1 +12 V comes from switch pole B (positions 1–5 bridged); the pole’s wiper takes +12 V from F1 |
| U1 output | Pico VSYS (pin 39) |
| J1 GND | Pico GND (pin 38), U1 GND, Q1 source, R2, Q2 emitter, R4, J2 COM |
| Pico GP15 (pin 20) | Q1 gate (wire link); R2 gate → GND |
| Q1 drain | J1 COIL− |
| J1 COIL− | R3 → Q2 base; R4 from Q2 base to GND; Q2 collector → GP14 (pin 19) |
| Pico GP2–GP6 (pins 4, 5, 6, 7, 9) | J2 P1–P5 |
| Pico 3V3 (pin 36) | R7–R11 → GP2, GP3, GP4, GP5, GP6 |
| Pico GP16 (pin 21) | R5 → J3 LED+; J3 LED− → GND |

## Enclosure and front panel

- **Enclosure:** ABS box, 122 × 120 × 55 mm, light grey, 10.40 € (Reichelt 5U310700), 48 mm high inside; in the UK 120 × 120 × 60 mm, dark grey (CPC EN85479). It is sold as IP65, but the open switch and LED holder in the lid lower that: treat the finished box as protected against touch only (IP20) and mount it in a dry place below deck, out of the drip line of the companionway. For the cockpit, use a sealed switch, a sealed LED holder and a sealed box.
- **Front panel overlay:** 86 × 82 mm; print file [hardware/front-panel/front-panel-86x82mm-254dpi.png](../hardware/front-panel/front-panel-86x82mm-254dpi.png) (860 × 820 px at 254 dpi = 86 × 82 mm). It fits between the lid screws and doubles as the drilling template, measured from the top-left corner: rotary switch Ø 10.2 mm at 15.0 mm across and 34.0 mm down, locating hole Ø 3.2 mm for the switch’s anti-rotation tag at 15.0 mm across and 43.5 mm down (hidden under the knob), LED holder Ø 8 mm at 15.0 mm across and 68.4 mm down, directly below the switch. The legend starts at 40 % of the width, close to the golden-ratio split, and the orange rule above the status area sits at 64 % of the height below the title; each legend row sits at the height of its number. Three type sizes (5.2, 4.0 and 2.8 mm), set in Atkinson Hyperlegible, a typeface from the Braille Institute that keeps similar characters distinct. White on matte black with two orange lines: cockpit practice, and it stays readable under red chart-table light, where orange on white would fade. The signal patterns are not printed: the box sounds the first signal a second after switching. Check the fit on the lid, then print 1:1 on weatherproof label film and laminate.
- **Rotary switch orientation:** the scale reads like a clock, position 0 (Off) at 12 o’clock and positions 1–5 at 1–5 o’clock, which matches the switch’s 30° indexing. Lorlin’s position 1 is the extreme anticlockwise one, our position 0. The metric spindle (6 mm, 50 mm long) has no flat, so the knob sets the pointer: turn the switch fully anticlockwise, then fit the knob pointing straight up. Cut the spindle to suit the knob. The anti-rotation tag goes into a Ø 3.2 mm hole 9.5 mm below the spindle. The stop limits it to these six detents. Behind the panel the switch needs about 21 mm; place it beside the board, not above it.
- **Cable entry:** one M16 gland on the side of the base for +12 V, GND and COIL−. USB stays inside; open the lid to reprogram.

![Front panel overlay, 86 × 82 mm](images/front-panel.png)

## Bill of materials and cost

The circuit and the board are the same in both countries. In each country everything except the horn comes from one shop that delivers from inside the country, so there is no customs charge: Reichelt in Germany, CPC in the UK. Reichelt does not list the UK as a delivery country. Prices were read on 27 December 2026; check them before ordering.

### Germany: Reichelt

Prices incl. VAT, without shipping. No minimum quantities; the list is also in [hardware/bom/reichelt.csv](../hardware/bom/reichelt.csv).

| Ref | Item | Reichelt no. | Qty | Price |
| --- | --- | --- | --- | --- |
| Pico | Raspberry Pi Pico H (with headers) | [RASP PI PICO H](https://www.reichelt.de/de/de/shop/produkt/raspberry_pi_pico_rp2040_cortex-m0_microusb_header-305824) | 1 | 4.80 € |
| – | Female header 1 × 20, 2.54 mm, gold-plated | [FIS BL1 20 G](https://www.reichelt.de/de/de/shop/produkt/buchsenleiste_2_54mm_1x20_trennbar_vergoldet-283787) | 2 | 5.10 € |
| U1 | Voltage regulator 78L05, TO-92 | [µA 78L05](https://www.reichelt.de/de/de/shop/produkt/spannungsregler_fest_4_75_5_2_v_to-92-23470) | 1 | 0.16 € |
| Q1 | MOSFET IRLZ34N | [IRLZ 34N](https://www.reichelt.de/de/de/shop/produkt/mosfet_n-ch_55v_30a_68w_to-220ab-41777) | 1 | 0.65 € |
| Q2 | Transistor BC547C | [BC 547C](https://www.reichelt.de/de/de/shop/produkt/bipolartransistor_npn_45v_0_1a_0_5w_to-92-5007) | 1 | 0.06 € |
| D1, D3 | Diode 1N4007 | [1N 4007](https://www.reichelt.de/de/de/shop/produkt/gleichrichterdiode_1000_v_1_a_do-41-1729) | 2 | 0.06 € |
| D2 | TVS diode 1.5KE18A | [1,5KE 18A](https://www.reichelt.de/de/de/shop/produkt/tvs-diode_unidirektional_18_v_1500_w_do-201-41859) | 1 | 0.25 € |
| C1 | Electrolytic capacitor 470 µF/35 V, 105 °C | [RAD FC 470/35](https://www.reichelt.de/de/de/shop/produkt/elko_radial_470_uf_35_v_105_c_low_esr_aec-q200-84673) | 1 | 0.50 € |
| R6 | Resistor 68 Ω, 2 W, metal oxide | [2W METALL 68](https://www.reichelt.de/de/de/shop/produkt/widerstand_metalloxidschicht_68_ohm_0414_2_w_5_-2365) | 1 | 0.12 € |
| R2, R3 | Resistor 100 kΩ | [METALL 100K](https://www.reichelt.de/de/de/shop/produkt/widerstand_metallschicht_100_kohm_0207_0_6_w_1_-11458) | 2 | 0.18 € |
| R4 | Resistor 47 kΩ | [METALL 47,0K](https://www.reichelt.de/de/de/shop/produkt/widerstand_metallschicht_47_0_kohm_0207_0_6_w_1_-11823) | 1 | 0.07 € |
| R5 | Resistor 330 Ω | [METALL 330](https://www.reichelt.de/de/de/shop/produkt/widerstand_metallschicht_330_ohm_0207_0_6_w_1_-11733) | 1 | 0.07 € |
| R7–R11 | Resistor 1 kΩ | [METALL 1,00K](https://www.reichelt.de/de/de/shop/produkt/widerstand_metallschicht_1_00_kohm_0207_0_6_w_1_-11403) | 5 | 0.40 € |
| J1 | Screw terminal, 3 pins, 5.08 mm | [CTB0709-3](https://www.reichelt.de/de/de/shop/produkt/loetbare_schraubklemme_-_3-pol_rm_5_08_mm_90_-292713) | 1 | 0.74 € |
| – | Stripboard 75 × 100 mm | [H25SR075](https://www.reichelt.de/de/de/shop/produkt/streifenrasterplatine_hartpapier_75x100mm-8276) | 1 | 1.45 € |
| S1 | Rotary switch Lorlin CK1030, 2 poles × 6 positions, solder tags | [DS 2](https://www.reichelt.de/de/de/shop/produkt/stufen-drehschalter_2_pole_2_x_6_stellungen-7212) | 1 | 2.95 € |
| – | Knob 28 mm with marker line | [KNOPF 28M-6 SW](https://www.reichelt.de/de/de/shop/produkt/potentiometerknopf_fuer_achse_6_mm_schwarz-42105) | 1 | 3.95 € |
| – | Cap for the knob, grey | [DECKEL 28M GR](https://www.reichelt.de/de/de/shop/produkt/abdeckkappe_fuer_knopf_28_zeiger_28_grau-42108) | 1 | 0.67 € |
| LED | LED 5 mm, yellow | [5403Y1C-LHB-B](https://www.reichelt.de/de/de/shop/produkt/led_5mm_bedrahtet_gelb_400_mcd_100_-361949) | 1 | 0.07 € |
| LED | LED holder for an 8 mm hole | [EBF A-5 S](https://www.reichelt.de/de/de/shop/produkt/einbaufassung_fuer_5_mm_leds_aussenreflektor_schwarz-7289) | 1 | 1.20 € |
| – | ABS enclosure 122 × 120 × 55 mm | [5U310700](https://www.reichelt.de/de/de/shop/produkt/industriegehaeuse_122_x_120_x_55_mm_ip65_lichtgrau-324379) | 1 | 10.40 € |
| – | Cable gland M16 with nut | [ISM71502](https://www.reichelt.de/de/de/shop/produkt/kabelverschraubung_m16_grau-284014) | 1 | 1.20 € |
| – | Standoff M3 × 10 mm | [ECON D3X10I5MT](https://www.reichelt.de/de/de/shop/produkt/abstandsbolzen_messing_m3_10_mm_innen_innen-405438) | 4 | 0.48 € |
| K1 | Automotive relay 12 V / 30 A, IWH 019048 | [KFZ 019048](https://www.reichelt.de/de/de/shop/produkt/kfz_-_relais_ein_aus_30_a-325905) | 1 | 4.40 € |
| K1 | Push-on terminal 6.3 mm, 0.5–1.5 mm² (pins 85, 86) | [WE F601638HS](https://www.reichelt.de/de/de/shop/produkt/flachsteckhuelsen_mit_schrumpfschlauch_-_0_5_1_5_mm_rot-189401) | 2 | 0.92 € |
| K1 | Push-on terminal 6.3 mm, 1.5–2.5 mm² (pin 30) | [WE F602638HS](https://www.reichelt.de/de/de/shop/produkt/flachsteckhuelsen_mit_schrumpfschlauch_-_1_5_2_5_mm_blau-189402) | 1 | 0.49 € |
| K1 | Push-on terminal 6.3 mm, 4–6 mm² (pin 87) | [WE F603638HS](https://www.reichelt.de/de/de/shop/produkt/flachsteckhuelsen_mit_schrumpfschlauch_-_4_0_6_0_mm_gelb-189403) | 1 | 0.54 € |
| Horn fuse | In-line blade fuse holder, 2.5 mm² leads | [IMAXX H1335](https://www.reichelt.de/de/de/shop/produkt/kfz-sicherungshalter_normoto_bis_30_a_32_v_ip56-229034) | 1 | 1.80 € |
| Horn fuse | Blade fuse 10 A | [IMAXX F1510](https://www.reichelt.de/de/de/shop/produkt/kfz-sicherung_normoto_10_a_rot-242051) | 1 | 0.33 € |
| F1 | In-line fuse holder 5 × 20 mm | [SCH 86012000](https://www.reichelt.de/de/de/shop/produkt/sicherungshalter_fuer_5_x_20_mm_32_v_6_3_a_schwarz-243298) | 1 | 1.40 € |
| F1 | Fuse 5 × 20 mm, 1 A fast | [SCH 0034.1516](https://www.reichelt.de/de/de/shop/produkt/sicherung_5x20_flink_1a-446661) | 1 | 0.23 € |
| | **Controller** | | | **45.64 €** |
| | Horn: Marco MT1-L (low tone), 12 V, 410 Hz, 114 dB(A), 5 A, chrome-plated brass with mounting bracket (Toplicht 3409-001) | | 1 | from 48.90 € |
| | **Total** | | | **about 95 €** |

### United Kingdom: CPC

Prices excl. VAT. Delivery is free from £20 excl. VAT. Some small parts are sold in fives or tens; the quantities below include the minimums we know of, and the basket may round up others. Prices of the small parts are approximate. The manufacturer part numbers help with ordering elsewhere. The list is also in [hardware/bom/cpc.csv](../hardware/bom/cpc.csv).

| Ref | Item | Manufacturer part no. | CPC no. | Qty | Price |
| --- | --- | --- | --- | --- | --- |
| Pico | Raspberry Pi Pico H (with headers) | RASPBERRY PI PICO H | [SC19560](https://cpc.farnell.com/search?st=SC19560) | 1 | £3.71 |
| – | Female header 1 × 20, 2.54 mm, gold-plated | 2212S-20SG-85 | [CN14539](https://cpc.farnell.com/search?st=CN14539) | 5 | £2.15 |
| U1 | Voltage regulator 78L05, TO-92 | L78L05ABZ | [SC15743](https://cpc.farnell.com/search?st=SC15743) | 1 | £0.21 |
| Q1 | MOSFET IRLZ34N | IRLZ34NPBF | [SC11125](https://cpc.farnell.com/search?st=SC11125) | 1 | £1.28 |
| Q2 | Transistor BC547C | BC547CBU | [SC15784](https://cpc.farnell.com/search?st=SC15784) | 5 | £0.75 |
| D1, D3 | Diode 1N4007 | 1N4007G+ | [SC15525](https://cpc.farnell.com/search?st=SC15525) | 2 | £0.06 |
| D2 | TVS diode P6KE18CA (bidirectional, fits because D1 blocks reverse polarity) | P6KE18CA | [SC18688](https://cpc.farnell.com/search?st=SC18688) | 5 | £2.00 |
| C1 | Electrolytic capacitor 470 µF/35 V, 105 °C | EEUFR1V471L | [CA09988](https://cpc.farnell.com/search?st=CA09988) | 1 | £0.22 |
| R6 | Resistor 68 Ω, 2 W, metal film | MFP2-68R JI | [RE09058](https://cpc.farnell.com/search?st=RE09058) | 1 | £0.49 |
| R2, R3 | Resistor 100 kΩ, 0.6 W | MCMF006FF1003A50 | [RE07823](https://cpc.farnell.com/search?st=RE07823) | 10 | £0.50 |
| R4 | Resistor 47 kΩ, 0.6 W | MCMF006FF4702A50 | [RE07816](https://cpc.farnell.com/search?st=RE07816) | 10 | £0.50 |
| R5 | Resistor 330 Ω, 0.6 W | MCMF006FF3300A50 | [RE07765](https://cpc.farnell.com/search?st=RE07765) | 10 | £0.50 |
| R7–R11 | Resistor 1 kΩ, 0.6 W | MCMF006FF1001A50 | [RE07777](https://cpc.farnell.com/search?st=RE07777) | 10 | £0.50 |
| J1 | Screw terminal, 3 pins, 5.08 mm | MC000049 | [CN22083](https://cpc.farnell.com/search?st=CN22083) | 1 | £0.27 |
| – | Stripboard 100 × 160 mm, cut to 75 × 100 mm | 500-090 | [PC03068](https://cpc.farnell.com/search?st=PC03068) | 1 | £2.09 |
| S1 | Rotary switch Lorlin CK1030, 2 poles × 6 positions, solder tags | CK1030 | [SW04137](https://cpc.farnell.com/search?st=SW04137) | 1 | £2.58 |
| – | Knob 28 mm with marker line, 6 mm shaft | CP-LB28-6-6D | [SW05884](https://cpc.farnell.com/search?st=SW05884) | 1 | £1.41 |
| LED | LED 5 mm, yellow | L-7113LYD | [SC08049](https://cpc.farnell.com/search?st=SC08049) | 1 | £0.04 |
| LED | LED holder for an 8 mm hole | R9-4815L | [SC22005](https://cpc.farnell.com/search?st=SC22005) | 1 | £0.46 |
| – | ABS enclosure 120 × 120 × 60 mm with flanges, dark grey | MC001076 | [EN85479](https://cpc.farnell.com/search?st=EN85479) | 1 | £6.35 |
| – | Cable gland M16 | PP01651 | [CBBR7374](https://cpc.farnell.com/search?st=CBBR7374) | 1 | £0.28 |
| – | Standoff M3 × 10 mm | 005.03.103 | [PC02603](https://cpc.farnell.com/search?st=PC02603) | 4 | £0.80 |
| K1 | Automotive relay 12 V / 40 A with bracket | CB1A-M-12V | [SW06524](https://cpc.farnell.com/search?st=SW06524) | 1 | £3.81 |
| K1 | Push-on terminals 6.3 mm, red, pack of 10 (pins 85, 86) | PP01787 | [CN11429](https://cpc.farnell.com/search?st=CN11429) | 1 | £0.82 |
| K1 | Push-on terminals 6.3 mm, blue, pack of 10 (pin 30) | PP01789 | [CN11431](https://cpc.farnell.com/search?st=CN11431) | 1 | £0.78 |
| K1 | Push-on terminals 6.3 mm, yellow, pack of 10 (pin 87) | PP01790 | [CN11432](https://cpc.farnell.com/search?st=CN11432) | 1 | £1.43 |
| Horn fuse | In-line blade fuse holder, 30 A | MP001007 | [FF03293](https://cpc.farnell.com/search?st=FF03293) | 1 | £2.00 |
| Horn fuse | Blade fuse 10 A | 0287010.PXCN | [FF02738](https://cpc.farnell.com/search?st=FF02738) | 1 | £0.21 |
| F1 | In-line fuse holder 5 × 20 mm | MC11WF031 | [FF03278](https://cpc.farnell.com/search?st=FF03278) | 1 | £0.55 |
| F1 | Fuse 5 × 20 mm, 1 A fast | MC000903 | [FF03071](https://cpc.farnell.com/search?st=FF03071) | 1 | £0.17 |
| | **Controller, excl. VAT** | | | | **£36.92** |
| | **Controller, incl. 20 % VAT** | | | | **£44.30** |
| | Horn: Ongaro Mini Compact 10036, 12 V, 410 Hz, 3–5 A depending on the seller’s data, stainless steel ([Force 4](https://www.force4.co.uk/item/Ongaro/Mini-Compact-Horn-12V/9I9) 160027), incl. VAT | 10036 | | 1 | about £48 |
| | **Total, incl. VAT** | | | | **about £92** |

Differences from the German list: the stripboard is larger and must be cut to size, the enclosure is 5 mm deeper and has mounting flanges, D2 is bidirectional, the relay carries 40 A, and the horn is a different model because we found no UK shop with the Marco MT1-L.

### Both countries

Not included: M3 screws, thin stranded wire for the box, label film and the cable on board.

## Wiring on board

- **Relay K1:** a 12 V / 30 A automotive relay with 4 pins and a mounting tab, connected with 6.3 mm push-on terminals, mounted in the quarter berth next to the battery, together with the horn fuse. The place is dry and easy to reach, and the leads to the battery stay short. Where the relay sits does not change the length of the horn circuit: the horn current always runs battery → fuse → relay → horn → battery. Put D3, a 1N4007, across pins 85/86 at the relay (cathode to 86).
- **Relay requirements:** any relay will do that has a 12 V coil of about 85 Ω or more (at most about 0.17 A at 14.4 V) and a normally open contact rated for at least 10 A at 12 V DC. The horn draws 5 A, but the contact must also carry whatever the 10 A horn fuse lets through; the relays in the parts lists (30 A and 40 A) leave a wide margin. With a stronger horn, size the fuse, the cable and the relay contact together.
- **Before wiring the relay:** read the markings on its case. It must say 12 V and at least 10 A, and the pins must be numbered 30 (from the horn fuse), 87 (to the horn), 85 (COIL−) and 86 (+12 V). Without power, a meter must show the coil between 85 and 86 and no connection between 30 and 87. If the case shows a diode between 85 and 86, leave D3 out and keep +12 V on the pin with the diode’s cathode.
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

Assumptions: spreader 5.94 m (19'6") above the coach roof, horn 0.5 m below it; cable leaves the mast about 1.5 m below deck; mast foot to chart table about 3.5 m of cable run (estimated, measure on board); 10 % added to every length.

| No. | From → to | Length | Cross-section | Fuse |
| --- | --- | --- | --- | --- |
| 1 | Battery + → horn fuse → K1 pin 30 | 0.5 m | 4 mm² | 10 A, at the battery |
| 2 | K1 pin 87 → horn + (quarter berth → chart table → mast foot → up the mast) | 13.5 m | 4 mm² | – |
| 3 | Horn − → battery − or negative bus (same route) | 13.5 m | 4 mm² | – |
| 4 | K1 pin 86 → +12 V after the horn fuse | 0.2 m | 0.75 mm² | horn fuse |
| 5 | K1 pin 85 → controller COIL− | 2 m | 0.75 mm² | – |
| 6 | Controller +12 V and GND ← switch panel | 1 m each | 0.75 mm² | F1 1 A |
| 7 | Manual button (cockpit) → K1 pin 85 and ground | about 2–3 m (estimated, measure on board) | 0.75 mm² | – |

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

- [ ] Relay markings read: 12 V coil, contact at least 10 A, pins 30, 85, 86 and 87 found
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
