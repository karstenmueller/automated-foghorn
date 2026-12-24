#!/usr/bin/env python3
"""Check the controller's analog circuit with ngspice.

Each case builds a small netlist from the values in the build plan, runs
ngspice in batch mode and compares the measured voltages with the limits
of the parts (RP2040 datasheet, table 629 and 632; 78L05; IRLZ34N).

    tools/spice/check_circuit.py            run all cases, exit 1 on a failure
    tools/spice/check_circuit.py -v         also print each netlist

Parts that ngspice has no vendor model for are modelled simply; the
models and their assumptions are listed in tools/spice/README.md.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field

# ---- circuit values (keep in step with docs/build-plan.md) -------------------
R1 = 100        # gate series resistor
R2 = 100e3      # gate pull-down
R3 = 100e3      # sense divider, COIL- side
R4 = 33e3       # sense divider, GP14 side
TOL = 0.05      # resistor tolerance used for the worst cases
R_COIL = 85.0   # 12 V automotive relay coil (typical 80-90 ohm)
L_COIL = 0.25   # coil inductance in henry (typical, not measured)
I_PICO = 0.025  # current the Pico draws from VSYS
GPIO_HIGH = 3.3

# ---- limits -----------------------------------------------------------------
IOVDD = 3.3
VIH_MIN = 2.0               # RP2040 table 632
VIL_MAX = 0.8               # RP2040 table 632
VPIN_MAX = IOVDD + 0.5      # RP2040 table 629, absolute maximum
VPIN_MIN = -0.5
REG_VIN_MAX = 30.0          # 78L05 absolute maximum input
REG_P_MAX = 0.6             # 78L05 TO-92 at 25 degC, derated to keep margin
FLYBACK_MAX = 1.5           # COIL- may rise this far above +12 V at switch-off

MODELS = """
.model D1N4007 D(IS=7.0e-9 RS=0.034 N=1.8 BV=1000 IBV=5e-6 CJO=1.6e-11)
.model DTVS18 D(IS=1e-12 RS=0.05 N=1.0 BV=17.1 IBV=1e-3)
.model DZ3V3 D(IS=1e-14 RS=20 N=1.0 BV=3.3 IBV=5e-3 NBV=3)
.model DESD D(IS=1e-15 RS=10 N=1.0)
.model NIRLZ NMOS(LEVEL=1 VTO=1.5 KP=12 LAMBDA=0.01)
"""

SENSE = f"""
R3 coil gp14 {{r3}}
R4 gp14 0 {{r4}}
D4 0 gp14 DZ3V3
* RP2040 pad clamp diodes to IOVDD and GND
Desdh gp14 iovdd DESD
Desdl 0 gp14 DESD
Viovdd iovdd 0 {IOVDD}
"""


@dataclass
class Case:
    name: str
    body: str
    analysis: str
    checks: list[tuple[str, str, float]] = field(default_factory=list)  # (meas, op, limit)
    params: dict[str, float] = field(default_factory=dict)


def coil_and_driver(vbat: str, gate: str) -> str:
    return f"""
Vbat bat 0 {vbat}
* relay coil from +12 V to COIL-, with D3 across it
Rcoil bat cmid {R_COIL}
Lcoil cmid coil {L_COIL}
D3 coil bat D1N4007
* Q1 low side, gate from GP15 through R1, R2 to ground
Vgp15 gpo 0 {gate}
R1 gpo gate {R1}
R2 gate 0 {R2}
M1 coil gate 0 0 NIRLZ
"""


def cases() -> list[Case]:
    hi, lo = 1 + TOL, 1 - TOL
    out = []

    # 1. relay off, lowest battery, divider at its lowest ratio: GP14 must read high
    for vbat in (11.0, 12.0):
        out.append(Case(
            f"GP14 reads high, relay off, {vbat} V battery, worst tolerance",
            coil_and_driver(f"DC {vbat}", "DC 0") + SENSE,
            ".op",
            [("v(gp14)", ">=", VIH_MIN + 0.2)],
            {"r3": R3 * hi, "r4": R4 * lo}))

    # 2. relay off, charging voltage, divider at its highest ratio: GP14 within IOVDD + 0.3
    out.append(Case(
        "GP14 stays in range, relay off, 14.8 V charging, worst tolerance",
        coil_and_driver("DC 14.8", "DC 0") + SENSE,
        ".op",
        [("v(gp14)", "<=", IOVDD + 0.3), ("v(gp14)", ">=", VIH_MIN + 0.2)],
        {"r3": R3 * lo, "r4": R4 * hi}))

    # 3. relay on (Q1 driven by GP15 at 3.3 V): GP14 must read low, coil fully on
    out.append(Case(
        "Q1 switches the coil on from 3.3 V, GP14 reads low",
        coil_and_driver("DC 11.0", f"DC {GPIO_HIGH}") + SENSE,
        ".op",
        [("v(gp14)", "<=", VIL_MAX - 0.3), ("v(coil)", "<=", 0.3), ("i(vbat)", "<=", -0.12)],
        {"r3": R3 * lo, "r4": R4 * hi}))

    # 4. switch-off: D3 clamps the coil's kick, GP14 never leaves the pad's limits
    out.append(Case(
        "Switch-off spike clamped by D3, GP14 within absolute maximum",
        coil_and_driver("DC 14.4", f"PULSE(0 {GPIO_HIGH} 1m 1u 1u 50m 200m)") + SENSE,
        ".tran 1u 120m",
        [("max_coil", "<=", 14.4 + FLYBACK_MAX), ("max_gp14", "<=", VPIN_MAX), ("min_gp14", ">=", VPIN_MIN)],
        {"r3": R3 * lo, "r4": R4 * hi}))

    # 5. 40 V spike on the supply for 2 ms: TVS limits the regulator input, GP14 stays safe
    supply = f"""
Vin src 0 PWL(0 14.4 10m 14.4 10.1m 40 12m 40 12.1m 14.4 30m 14.4)
* 0.5 ohm source resistance of battery and wiring
Rsrc src in 0.5
D1 in vd D1N4007
D2 0 vd DTVS18
C1 vd 0 100u
* 78L05 as a behavioural regulator with 1.7 V dropout and the Pico as load
Breg v5 0 V=min(5, max(0, v(vd)-1.7))
Rload v5 0 {5 / I_PICO}
* COIL- follows the supply through the relay coil when Q1 is off
Rcoil vd coil {R_COIL}
"""
    out.append(Case(
        "40 V supply spike: regulator input and GP14 within limits",
        supply + SENSE,
        ".tran 10u 30m",
        [("max_vd", "<=", REG_VIN_MAX), ("max_gp14", "<=", VPIN_MAX)],
        {"r3": R3 * lo, "r4": R4 * hi}))

    # 6. regulator dissipation at the highest normal input
    p_reg = (14.8 - 0.7 - 5.0) * I_PICO
    out.append(Case(
        f"78L05 dissipation at 14.8 V: {p_reg:.2f} W",
        f"Vx x 0 DC {p_reg}\nRx x 0 1",
        ".op",
        [("v(x)", "<=", REG_P_MAX)]))
    return out


MEAS = {
    "max_coil": "meas tran max_coil MAX v(coil)",
    "max_gp14": "meas tran max_gp14 MAX v(gp14)",
    "min_gp14": "meas tran min_gp14 MIN v(gp14)",
    "max_vd": "meas tran max_vd MAX v(vd)",
}


def netlist(case: Case) -> str:
    body = case.body
    for k, v in case.params.items():
        body = body.replace("{" + k + "}", f"{v:g}")
    lines = ["* " + case.name, MODELS, body, ".control", "set noaskquit", "run" if case.analysis.startswith(".tran") else "op"]
    for meas, _, _ in case.checks:
        if meas in MEAS:
            lines.append(MEAS[meas])
        else:
            lines.append(f"print {meas}")
    lines += [".endc", case.analysis if case.analysis.startswith(".tran") else "", ".end"]
    return "\n".join(lines) + "\n"


def run(case: Case, verbose: bool) -> list[tuple[str, float]]:
    text = netlist(case)
    if verbose:
        print(text)
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as fh:
        fh.write(text)
        path = fh.name
    res = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=120)
    out = res.stdout + res.stderr
    values = []
    for meas, _, _ in case.checks:
        key = re.escape(meas)
        m = re.search(rf"^\s*{key}\s*=\s*([-+0-9.eE]+)", out, re.M | re.I)
        if not m:
            raise RuntimeError(f"no value for {meas} in ngspice output:\n{out}")
        values.append((meas, float(m.group(1))))
    return values


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    failed = 0
    for case in cases():
        values = run(case, args.verbose)
        ok_all = True
        parts = []
        for (meas, op, limit), (_, val) in zip(case.checks, values):
            ok = val >= limit if op == ">=" else val <= limit
            ok_all &= ok
            parts.append(f"{meas} = {val:.3g} ({op} {limit:g}{'' if ok else ' FAILED'})")
        print(f"{'ok  ' if ok_all else 'FAIL'} {case.name}: " + ", ".join(parts))
        failed += not ok_all
    print(f"{failed} of {len(cases())} cases failed" if failed else "all circuit checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
