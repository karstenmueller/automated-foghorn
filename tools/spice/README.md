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
| Relay off, 11 V and 12 V battery, resistors at −/+5 % | GP14 reads high | ≥ 2.2 V (VIH min 2.0 V + margin) |
| Relay off, 14.8 V charging, resistors at +/−5 % | GP14 stays in range | ≤ IOVDD + 0.3 V = 3.6 V |
| Q1 driven from GP15 at 3.3 V, 11 V battery | coil fully on, GP14 reads low | COIL− ≤ 0.3 V, GP14 ≤ 0.5 V, coil current ≥ 120 mA |
| Q1 switches off at 14.4 V | D3 clamps the coil's kick; GP14 within absolute maximum | COIL− ≤ 15.9 V; GP14 −0.5 … 3.8 V |
| 40 V spike on the supply for 2 ms | TVS D2 limits the 78L05 input; GP14 safe | ≤ 30 V; GP14 ≤ 3.8 V |
| 78L05 at 14.8 V input | dissipation | ≤ 0.6 W |

RP2040 limits: datasheet tables 629 (absolute maximum, VPIN −0.5 V to
IOVDD + 0.5 V) and 632 (VIH ≥ 2.0 V, VIL ≤ 0.8 V at IOVDD = 3.3 V).

## Models and assumptions

There are no vendor models in the repository, so the parts are modelled
simply. The checks keep a margin for that.

* **IRLZ34N:** level-1 MOSFET, VTO 1.5 V, sized for about 0.05 Ω at 3.3 V gate drive.
* **Relay coil:** 85 Ω and 0.25 H, typical for a 12 V automotive relay; not measured.
* **D4 3.3 V zener:** soft knee (NBV = 3), as small zeners are; this is what holds GP14 below 3 V at 14.8 V.
* **RP2040 pad:** clamp diodes to IOVDD and GND.
* **78L05:** behavioural, 1.7 V dropout, loaded with the Pico's 25 mA.
* **P6KE18A:** diode with 17.1 V breakdown; source resistance of battery and wiring 0.5 Ω.

The netlists are not a copy of the stripboard: a wiring mistake on the board
is not found here. The commissioning checklist in the build plan covers that.
