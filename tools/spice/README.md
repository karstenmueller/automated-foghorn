# Circuit simulation

`check_circuit.py` builds small ngspice netlists of the controller's analog
parts and checks the results against the limits of the parts. CI runs it on
every push (job "Circuit simulation (ngspice)").

```sh
sudo apt-get install ngspice
python3 tools/spice/check_circuit.py            # -v prints the netlists
python3 tools/spice/check_circuit.py --ablate   # every part must be needed
python3 tools/spice/check_circuit.py --margins  # how far the assumptions can move
```

`--ablate` removes each part in turn (a series part is replaced by a wire,
a shunt part is left out) and runs all cases again. Every part must make at
least one case fail; a part that fails none is not needed. CI runs all three.

| Case | What is checked | Limit |
|---|---|---|
| Relay off, 11 V and 12 V battery, weakest base drive, strongest pull-up | Q2 on, GP14 reads low | ≤ 0.5 V (VIL max 0.8 V − margin) |
| Relay off, 14.8 V charging | GP14 reads low, Q2 base voltage normal | GP14 ≤ 0.5 V, base ≤ 0.9 V |
| Q1 driven from GP15 at 3.3 V, 11 V battery, weakest pull-up | coil fully on, Q2 off, GP14 reads high | COIL− ≤ 0.3 V, GP14 ≥ 2.2 V, coil current ≥ 120 mA |
| Relay not connected | Q2 off, GP14 reads high | ≥ 2.2 V |
| Relay not connected, 5 µA reverse current through D3 | R4 keeps Q2 off, the fault is still seen | GP14 ≥ 2.2 V |
| Q1 switches off at 14.4 V | D3 clamps the coil's kick; GP14 within absolute maximum | COIL− ≤ 15.9 V; GP14 −0.5 … 3.8 V |
| 40 V spike on the supply for 2 ms | R6 and C1 filter it; GP14 safe | 78L05 input ≤ 30 V; GP14 ≤ 3.8 V |
| Load dump 35 V for 400 ms (ISO 16750-2 test B, battery switched off while charging) | D2 clamps the 78L05 input; R6 and D2 within their pulse ratings | ≤ 30 V; R6 mean ≤ 9 W; D2 ≤ 5 W |
| Supply reversed | D1 blocks | current ≤ 1 mA, 78L05 input ≥ −0.3 V |
| Switch at Off: Pico unpowered, coil at 14.8 V | nothing drives the unpowered GP14 pad | GP14 ≤ 0.3 V, no current into IOVDD |
| Supply pole open for 30 ms while turning the switch, 11 V | C1 keeps the 78L05 and the Pico up | VSYS ≥ 1.8 V |
| Switching on at 14.8 V | R6 limits the inrush into C1 through the switch contacts | ≤ 1 A |
| Off, Pico unpowered, horn button pressed and released | the jump on COIL− couples into Q1's gate but does not leave Q1 on | gate ≤ 0.5 V, COIL− ≥ 14 V afterwards |
| Switch turned to Off during a blast: GP15 high, then the pad goes open | R2 discharges the gate, the horn stops | gate ≤ 0.5 V, COIL− ≥ 14 V |
| Switch position selected, 100 Ω contact resistance | R7–R11 drive a wetting current through the silver-plated contact; the input reads low | ≥ 1 mA; GP2–GP6 ≤ 0.5 V |
| 78L05 at 14.8 V input | dissipation | ≤ 0.6 W |

RP2040 limits: datasheet tables 629 (absolute maximum, VPIN −0.5 V to
IOVDD + 0.5 V) and 632 (VIH ≥ 2.0 V, VIL ≤ 0.8 V at IOVDD = 3.3 V).

## Models and assumptions

There are no vendor models in the repository, so the parts are modelled
simply. The checks keep a margin for that.

* **IRLZ34N:** level-1 MOSFET, VTO 1.5 V, sized for about 0.05 Ω at 3.3 V gate drive.
* **Relay coil:** 85 Ω and 0.25 H, typical for a 12 V automotive relay; not measured.
* **Q2 BC547:** Gummel-Poon with hFE 110, the datasheet minimum for the B group is higher; a weaker transistor only makes Q2 saturate less deeply, and the cases keep a margin for that.
* **RP2040 pad:** clamp diodes to IOVDD and GND; pull-up 50–80 kΩ (the RP2040's range); with the switch at Off, IOVDD is 0 V and there is no pull-up.
* **Switch gap:** the CK1030 breaks before it makes; Lorlin gives no gap time, 30 ms is assumed. The supply pole sits before R6, D1 and C1, so C1 bridges the gap.
* **78L05:** behavioural, 1.7 V dropout, loaded with the Pico's 28 mA.
* **1.5KE18A:** diode with 17.1 V breakdown; source resistance of battery and wiring 0.5 Ω. For a 0.4 s pulse the 5 W steady-state rating is used as the limit.
* **R6:** Vitrohm PO593 (2 W metal oxide film); its single-pulse curve allows about 10 W for 0.4 s, read from the datasheet chart; the check uses 9 W. At 22 Ω the load dump put 12.5 W into it, so R6 is 68 Ω.
* **R7–R11:** one 1 kΩ pull-up stands for all five; a tarnished contact is assumed as 100 Ω.
* **D3 reverse current:** 5 µA, the 1N4007 maximum at 25 °C and the full 1000 V; at 15 V it is far lower. `--margins` shows the limit (about 12 µA with R4 = 47 k).
* **Q1 gate:** Ciss 880 pF, Crss 150 pF (the highest datasheet value). An unpowered GP15 pad is taken as open; in practice its clamp diodes would also discharge the gate.

The netlists are not a copy of the stripboard: a wiring mistake on the board
is not found here. The commissioning checklist in the build plan covers that.
