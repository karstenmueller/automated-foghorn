# Circuit simulation

`check_circuit.py` builds small ngspice netlists of the controller's analog
parts and checks the results against the limits of the parts. CI runs it on
every push (job "Circuit simulation (ngspice)").

```sh
sudo apt-get install ngspice
python3 tools/spice/check_circuit.py        # -v prints the netlists
```

| Case | What is checked | Limit |
|---|---|---|
| Relay off, 11 V and 12 V battery, weakest base drive, strongest pull-up | Q2 on, GP14 reads low | ≤ 0.5 V (VIL max 0.8 V − margin) |
| Relay off, 14.8 V charging | GP14 reads low, Q2 base voltage normal | GP14 ≤ 0.5 V, base ≤ 0.9 V |
| Q1 driven from GP15 at 3.3 V, 11 V battery, weakest pull-up | coil fully on, Q2 off, GP14 reads high | COIL− ≤ 0.3 V, GP14 ≥ 2.2 V, coil current ≥ 120 mA |
| Relay not connected | R4 holds Q2 off, GP14 reads high | ≥ 2.2 V |
| Q1 switches off at 14.4 V | D3 clamps the coil's kick; GP14 within absolute maximum | COIL− ≤ 15.9 V; GP14 −0.5 … 3.8 V |
| 40 V spike on the supply for 2 ms | TVS D2 limits the 78L05 input; GP14 safe | ≤ 30 V; GP14 ≤ 3.8 V |
| Switch at Off: Pico unpowered, coil at 14.8 V | nothing drives the unpowered GP14 pad | GP14 ≤ 0.3 V, no current into IOVDD |
| Supply pole open for 30 ms while turning the switch, 11 V | C1 keeps the 78L05 and the Pico up | VSYS ≥ 1.8 V |
| Switching on at 14.8 V | R6 limits the inrush into C1 through the switch contacts | ≤ 1 A |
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
* **Switch gap:** the CKF1050 breaks before it makes; Lorlin gives no gap time, 30 ms is assumed. The supply pole sits before R6, D1 and C1, so C1 bridges the gap.
* **78L05:** behavioural, 1.7 V dropout, loaded with the Pico's 25 mA.
* **P6KE18A:** diode with 17.1 V breakdown; source resistance of battery and wiring 0.5 Ω.

The netlists are not a copy of the stripboard: a wiring mistake on the board
is not found here. The commissioning checklist in the build plan covers that.
