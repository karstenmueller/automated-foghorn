#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the controller's analog circuit with ngspice.

Each case builds a small netlist from the values in the build plan, runs
ngspice in batch mode and compares the measured voltages with the limits
of the parts (RP2040 datasheet, table 629 and 632; 78L05; IRLZ34N; BC547).

    tools/spice/check_circuit.py            run all cases, exit 1 on a failure
    tools/spice/check_circuit.py -v         also print each netlist
    tools/spice/check_circuit.py --ablate   remove each part in turn; every part
                                            must make at least one case fail
    tools/spice/check_circuit.py --margins  search how far the worst-case
                                            assumptions can move before a case fails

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
R2 = 100e3      # gate pull-down (GP15 drives the gate directly)
R3 = 100e3      # Q2 base resistor from COIL-
R4 = 47e3       # Q2 base-emitter resistor
R7 = 1e3        # R7-R11: external pull-ups on the switch inputs GP2-GP6
R6 = 68.0       # inrush and load-dump limiter between the power switch and D1
C1 = 470e-6     # input reservoir, also bridges the switch's break-before-make gap
R_PU = (50e3, 80e3)   # RP2040 pull-up range (strongest, weakest)
TOL = 0.05      # resistor tolerance used for the worst cases
R_COIL = 85.0   # 12 V automotive relay coil (typical 80-90 ohm)
L_COIL = 0.25   # coil inductance in henry (typical, not measured)
I_PICO = 0.028  # current the Pico draws from VSYS, 3.3 mA of it through one of R7-R11
R_CONTACT = 100.0   # tarnished switch contact, assumed
I_WET_MIN = 1e-3    # wetting current wanted through the silver-plated contacts
I_REG_Q = 0.0038    # 78L05 quiescent current
VSYS_MIN = 1.8      # Pico VSYS minimum (on-board buck-boost)
SWITCH_GAP = 30e-3  # assumed contact gap while turning from one position to the next
GPIO_HIGH = 3.3
V_DUMP = 35.0       # ISO 16750-2 test B (suppressed alternator), 12 V system
I_D3_LEAK = 5e-6    # 1N4007 maximum reverse current, 25 degC at the rated 1000 V
C_GS = 730e-12      # IRLZ34N gate-source (Ciss 880 pF less Crss)
C_GD = 150e-12      # IRLZ34N Crss, highest value found (Philips datasheet maximum)

# ---- limits -----------------------------------------------------------------
IOVDD = 3.3
VIH_MIN = 2.0               # RP2040 table 632
VIL_MAX = 0.8               # RP2040 table 632
VPIN_MAX = IOVDD + 0.5      # RP2040 table 629, absolute maximum
VPIN_MIN = -0.5
REG_VIN_MAX = 30.0          # 78L05 absolute maximum input
REG_P_MAX = 0.6             # 78L05 TO-92 at 25 degC, derated to keep margin
R6_PULSE_MAX = 9.0          # Vitrohm PO593 (2 W), single pulse of 0.4 s, about 10 W read from the datasheet chart
D2_P_MAX = 5.0              # 1.5KE18A steady-state rating (TL 75 degC); the pulse lasts 0.4 s
FLYBACK_MAX = 1.5           # COIL- may rise this far above +12 V at switch-off

MODELS = """
.model D1N4007 D(IS=7.0e-9 RS=0.034 N=1.8 BV=1000 IBV=5e-6 CJO=1.6e-11)
.model DTVS18 D(IS=1e-12 RS=0.05 N=1.0 BV=17.1 IBV=1e-3)
.model DZ3V3 D(IS=1e-14 RS=20 N=1.0 BV=3.3 IBV=5e-3 NBV=3)
.model DESD D(IS=1e-15 RS=10 N=1.0)
.model NIRLZ NMOS(LEVEL=1 VTO=1.5 KP=12 LAMBDA=0.01)
.model QBC547 NPN(IS=1.8e-14 BF=110 VAF=80 RB=10 RC=1 CJE=11p CJC=4p TF=0.5n)
"""

def sense(iovdd: float = IOVDD, pull: str = "{rpu}") -> str:
    """Q2 inverts COIL- into GP14; the pull-up is the RP2040's own."""
    pu = f"Rpu gp14 iovdd {pull}\n" if pull else ""
    return f"""
R3 coil base {{r3}}
R4 base 0 {{r4}}
Q2 gp14 base 0 QBC547
{pu}* RP2040 pad clamp diodes to IOVDD and GND
Desdh gp14 iovdd DESD
Desdl 0 gp14 DESD
Viovdd iovdd 0 {iovdd}
"""


SENSE = sense()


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
* Q1 low side, gate driven by GP15, R2 to ground
Vgp15 gate 0 {gate}
R2 gate 0 {R2}
M1 coil gate 0 0 NIRLZ
"""


def cases() -> list[Case]:
    hi, lo = 1 + TOL, 1 - TOL
    out = []

    # 1. relay off, lowest battery, weakest base drive, strongest pull-up: GP14 must read low
    for vbat in (11.0, 12.0):
        out.append(Case(
            f"GP14 reads low, relay off, {vbat} V battery, worst tolerance",
            coil_and_driver(f"DC {vbat}", "DC 0") + SENSE,
            ".op",
            [("v(gp14)", "<=", VIL_MAX - 0.3)],
            {"r3": R3 * hi, "r4": R4 * lo, "rpu": R_PU[0]}))

    # 2. relay off, charging voltage: GP14 low, Q2 base current small
    out.append(Case(
        "GP14 reads low, relay off, 14.8 V charging, worst tolerance",
        coil_and_driver("DC 14.8", "DC 0") + SENSE,
        ".op",
        [("v(gp14)", "<=", VIL_MAX - 0.3), ("v(base)", "<=", 0.9)],
        {"r3": R3 * lo, "r4": R4 * hi, "rpu": R_PU[0]}))

    # 3. relay on (Q1 driven by GP15 at 3.3 V): Q2 off, GP14 reads high even with the weakest pull-up
    out.append(Case(
        "Q1 switches the coil on from 3.3 V, GP14 reads high",
        coil_and_driver("DC 11.0", f"DC {GPIO_HIGH}") + SENSE,
        ".op",
        [("v(gp14)", ">=", VIH_MIN + 0.2), ("v(coil)", "<=", 0.3), ("i(vbat)", "<=", -0.12)],
        {"r3": R3 * lo, "r4": R4 * hi, "rpu": R_PU[1]}))

    # 3b. coil missing: R4 holds Q2 off, GP14 reads high (fault after 15 s)
    out.append(Case(
        "Relay not connected, GP14 reads high",
        "Vbat bat 0 DC 12\nRopen coil 0 1e9\n" + SENSE,
        ".op",
        [("v(gp14)", ">=", VIH_MIN + 0.2)],
        {"r3": R3 * lo, "r4": R4 * hi, "rpu": R_PU[1]}))

    # 4. switch-off: D3 clamps the coil's kick, GP14 never leaves the pad's limits
    out.append(Case(
        "Switch-off spike clamped by D3, GP14 within absolute maximum",
        coil_and_driver("DC 14.4", f"PULSE(0 {GPIO_HIGH} 1m 1u 1u 50m 200m)") + SENSE,
        ".tran 1u 120m",
        [("max_coil", "<=", 14.4 + FLYBACK_MAX), ("max_gp14", "<=", VPIN_MAX), ("min_gp14", ">=", VPIN_MIN)],
        {"r3": R3 * lo, "r4": R4 * hi, "rpu": R_PU[0]}))

    # 5. 40 V spike on the supply for 2 ms: TVS limits the regulator input, GP14 stays safe
    supply = f"""
Vin src 0 PWL(0 14.4 10m 14.4 10.1m 40 12m 40 12.1m 14.4 30m 14.4)
* 0.5 ohm source resistance of battery and wiring, then R6 behind the power switch
Rsrc src sw 0.5
R6 sw in {R6}
D1 in vd D1N4007
D2 0 vd DTVS18
C1 vd 0 {C1}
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
        {"r3": R3 * lo, "r4": R4 * hi, "rpu": R_PU[0]}))

    # 5b. switch at Off: the Pico is unpowered (IOVDD 0 V, no pull-up) while the
    # relay coil still holds COIL- at battery voltage. Q2 pulls GP14 to ground,
    # so nothing drives the unpowered pad.
    out.append(Case(
        "Off: Pico unpowered, no voltage on GP14",
        coil_and_driver("DC 14.8", "DC 0") + sense(iovdd=0.0, pull=""),
        ".op",
        [("v(gp14)", "<=", 0.3), ("i(viovdd)", ">=", -1e-6)],
        {"r3": R3 * lo, "r4": R4 * hi}))

    # 5c. turning the switch from one position to the next opens the supply
    # pole for a moment (break before make); C1 must keep VSYS up.
    gap = f"""
Vin src 0 DC 11.0
Rsrc src sw0 0.5
* power pole: closed, open for the gap, closed again
Ssw sw0 sw ctl 0 SWMOD
.model SWMOD SW(VT=0.5 VH=0.1 RON=0.05 ROFF=1e9)
Vctl ctl 0 PWL(0 1 20m 1 20.01m 0 {20e-3 + SWITCH_GAP} 0 {20e-3 + SWITCH_GAP + 1e-5} 1 200m 1)
R6 sw in {R6}
D1 in vd D1N4007
C1 vd 0 {C1} IC=10.3
* 78L05: output follows the input less 1.7 V, draws its quiescent current
Breg v5 0 V=min(5, max(0, v(vd)-1.7))
Bq vd 0 I={I_REG_Q}+{I_PICO}*(v(vd)>2)
"""
    out.append(Case(
        f"Supply pole open for {SWITCH_GAP * 1e3:.0f} ms at 11 V: VSYS stays above {VSYS_MIN} V",
        gap,
        ".tran 50u 120m",
        [("min_v5", ">=", VSYS_MIN)]))

    # 5d. switching on: R6 limits the inrush into C1 through the switch contacts
    inrush = f"""
Vin src 0 DC 14.8
Rsrc src sw0 0.05
Ssw sw0 sw ctl 0 SWMOD
.model SWMOD SW(VT=0.5 VH=0.1 RON=0.05 ROFF=1e9)
Vctl ctl 0 PWL(0 0 1m 0 1.001m 1 50m 1)
R6 sw in {R6}
D1 in vd D1N4007
C1 vd 0 {C1} IC=0
Bq vd 0 I={I_REG_Q}+{I_PICO}*(v(vd)>7)
"""
    out.append(Case(
        "Switching on: inrush through the switch contacts limited by R6",
        inrush,
        ".tran 10u 50m uic",
        [("min_isw", ">=", -1.0)]))


    # 5e. reverse polarity on J1: D1 blocks, no current flows and the regulator
    # input never goes negative
    rev = f"""
Vin src 0 DC -14.8
Rsrc src sw 0.05
R6 sw in {R6}
D1 in vd D1N4007
D2 0 vd DTVS18
C1 vd 0 {C1}
* 78L05 and Pico as a resistive load at the normal operating point
Rload vd 0 {10.3 / (I_PICO + I_REG_Q):g}
"""
    out.append(Case(
        "Supply reversed: D1 blocks, regulator input stays at 0 V",
        rev,
        ".op",
        [("abs_iin", "<=", 1e-3), ("v(vd)", ">=", -0.3)]))

    # 5f. relay unplugged: only D3's reverse current reaches COIL-. R4 must keep
    # Q2 off so the fault is still seen.
    out.append(Case(
        f"Relay not connected, {I_D3_LEAK * 1e6:g} uA leakage through D3: GP14 reads high",
        f"""
Vbat bat 0 DC 14.8
D3 coil bat D1N4007
Ileak bat coil DC {{ileak}}
M1 coil gate 0 0 NIRLZ
Vg gate 0 0
""" + SENSE,
        ".op",
        [("v(gp14)", ">=", VIH_MIN + 0.2)],
        {"r3": R3 * lo, "r4": R4 * lo, "rpu": R_PU[1], "ileak": I_D3_LEAK}))

    # 5g. switch at Off, Pico unpowered (GP15 open): the horn button is pressed
    # and released. COIL- jumps to the battery and couples through Q1's
    # gate-drain capacitance into the gate; R2 must drain it, or Q1 stays half on.
    out.append(Case(
        "Off, Pico unpowered: horn button released, Q1 stays off",
        f"""
Vbat bat 0 DC 14.8
Rcoil bat cmid {R_COIL}
Lcoil cmid coil {L_COIL}
D3 coil bat D1N4007
* cockpit horn button pulls COIL- to ground from 5 ms to 105 ms
Sbtn coil 0 bctl 0 SWMOD
.model SWMOD SW(VT=0.5 VH=0.1 RON=0.05 ROFF=1e9)
Vbctl bctl 0 PWL(0 0 5m 0 5.01m 1 105m 1 105.01m 0 400m 0)
M1 coil gate 0 0 NIRLZ
Cgs gate 0 {C_GS}
Cgd coil gate {C_GD}
* GP15 unpowered, taken as open; gate leakage 10 Gohm
R2 gate 0 {R2}
Rgl gate 0 1e10
""",
        ".tran 10u 400m",
        [("gate_late", "<=", 0.5), ("coil_late", ">=", 14.0)]))

    # 5h. the switch goes to Off in the middle of a blast: the Pico loses power
    # while GP15 is high and its pad goes open. R2 must discharge the gate, or
    # Q1 keeps the horn sounding with nothing left to stop it.
    out.append(Case(
        "Power lost during a blast: R2 turns Q1 off, horn stops",
        f"""
Vbat bat 0 DC 14.8
Rcoil bat cmid {R_COIL}
Lcoil cmid coil {L_COIL}
D3 coil bat D1N4007
* GP15 drives 3.3 V, then the unpowered pad lets go at 10 ms
Vgp15 gp 0 DC {GPIO_HIGH}
Spad gp gate pctl 0 SWMOD
.model SWMOD SW(VT=0.5 VH=0.1 RON=100 ROFF=1e10)
Vpctl pctl 0 PWL(0 1 10m 1 10.01m 0 400m 0)
M1 coil gate 0 0 NIRLZ
Cgs gate 0 {C_GS}
Cgd coil gate {C_GD}
R2 gate 0 {R2}
Rgl gate 0 1e10
""",
        ".tran 10u 400m",
        [("gate_late", "<=", 0.5), ("coil_late", ">=", 14.0)]))

    # 5i. load dump with the battery switched off while the engine charges
    # (ISO 16750-2 test B, suppressed alternator: 35 V for 400 ms, Ri 0.5 ohm).
    # D2 must hold the regulator input below its absolute maximum.
    dump = f"""
Vin src 0 PWL(0 14.4 10m 14.4 15m {V_DUMP:g} 415m {V_DUMP:g} 420m 14.4 600m 14.4)
Rsrc src sw 0.5
R6 sw in {R6}
D1 in vd D1N4007
D2 0 vd DTVS18
C1 vd 0 {C1}
Rload vd 0 {10.3 / (I_PICO + I_REG_Q):g}
.save all @d2[id]
"""
    out.append(Case(
        f"Load dump {V_DUMP:g} V for 400 ms: regulator input, R6 and D2 within limits",
        dump,
        ".tran 100u 600m",
        [("max_vd", "<=", REG_VIN_MAX), ("avg_p_r6", "<=", R6_PULSE_MAX), ("max_p_d2", "<=", D2_P_MAX)]))

    # 5j. a selected switch position: the external pull-up drives enough current
    # through the silver-plated contact, and GP2-GP6 still read low when the
    # contact has tarnished.
    out.append(Case(
        f"Switch position selected, {R_CONTACT:g} ohm contact: wetting current, input reads low",
        f"""
Viovdd iovdd 0 DC {IOVDD}
* the RP2040's own pull-up stays on in parallel
Rpu iovdd gp2 {{rpu}}
R7 iovdd gp2 {{r7}}
Rcontact gp2 com {R_CONTACT}
Vcom com 0 DC 0
""",
        ".op",
        [("i(vcom)", ">=", I_WET_MIN), ("v(gp2)", "<=", VIL_MAX - 0.3)],
        {"r7": R7 * lo, "rpu": R_PU[0]}))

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
    "min_v5": "meas tran min_v5 MIN v(v5) from=10m",
    "min_isw": "meas tran min_isw MIN i(vin)",
    "gate_late": "meas tran gate_late FIND v(gate) AT=380m",
    "coil_late": "meas tran coil_late FIND v(coil) AT=380m",
    "avg_p_r6": "let p_r6 = (v(sw)-v(in))*(v(sw)-v(in))/" + f"{R6:g}" + "\nmeas tran avg_p_r6 AVG p_r6 from=15m to=415m",
    "max_p_d2": "let p_d2 = abs(v(vd)*@d2[id])\nmeas tran max_p_d2 MAX p_d2",
    "abs_iin": "let abs_iin = abs(i(vin))\nprint abs_iin",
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


# Parts that the ablation test removes, and how: "open" deletes the part,
# "short" replaces it by a wire. Each must make at least one case fail.
ABLATE = {
    "R2": "open",   # gate pull-down
    "R3": "open",   # Q2 base resistor
    "R4": "open",   # Q2 base-emitter resistor
    "R6": "short",  # inrush limiter
    "R7": "open",   # pull-up on a switch input, stands for R7-R11
    "D1": "short",  # reverse-polarity diode
    "D2": "open",   # TVS
    "D3": "open",   # flyback diode
    "C1": "open",   # reservoir
}


def ablate(body: str, part: str, how: str) -> str:
    out = []
    for line in body.splitlines():
        tok = line.split()
        if tok and tok[0] == part:
            if how == "short":
                out.append(f"R{part}short {tok[1]} {tok[2]} 1m")
            continue
        out.append(line)
    return "\n".join(out)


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


def passes(case: Case, verbose: bool = False) -> tuple[bool, str]:
    """Run one case; a simulation that breaks down counts as a failure."""
    try:
        values = run(case, verbose)
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        return False, f"simulation failed ({str(exc).splitlines()[0]})"
    ok_all, parts = True, []
    for (meas, op, limit), (_, val) in zip(case.checks, values):
        ok = val >= limit if op == ">=" else val <= limit
        ok_all &= ok
        parts.append(f"{meas} = {val:.3g} ({op} {limit:g}{'' if ok else ' FAILED'})")
    return ok_all, ", ".join(parts)


def run_ablation(verbose: bool) -> int:
    """Every part must be needed: without it, at least one case fails."""
    useless = 0
    base = cases()
    for part, how in ABLATE.items():
        broken = []
        for case in base:
            if not any(l.split()[:1] == [part] for l in case.body.splitlines()):
                continue
            mod = Case(case.name, ablate(case.body, part, how), case.analysis, case.checks, case.params)
            ok, detail = passes(mod, verbose)
            if not ok:
                broken.append(f"{case.name}: {detail}")
        word = "shorted" if how == "short" else "removed"
        if broken:
            print(f"needed  {part} ({word}) fails {len(broken)} case(s):")
            for b in broken:
                print(f"          - {b}")
        else:
            print(f"UNUSED  {part} ({word}) fails no case")
            useless += 1
    print(f"{useless} part(s) not needed by any case" if useless else "every part is needed")
    return 1 if useless else 0


def search(name_part: str, attr: str, lo: float, hi: float, steps: int = 14) -> float:
    """Largest value of module setting `attr` in [lo, hi] for which the case passes."""
    g = globals()
    saved = g[attr]
    try:
        def ok(v: float) -> bool:
            g[attr] = v
            case = next(c for c in cases() if name_part in c.name)
            return passes(case)[0]
        if not ok(lo):
            return float("nan")
        if ok(hi):
            return hi
        for _ in range(steps):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if ok(mid) else (lo, mid)
        return lo
    finally:
        g[attr] = saved


def run_margins() -> int:
    gap = search("Supply pole open", "SWITCH_GAP", SWITCH_GAP, 2.0)
    print(f"switch gap C1 bridges at 11 V: {gap * 1e3:.0f} ms (assumed {SWITCH_GAP * 1e3:.0f} ms)")
    leak = search("leakage through D3", "I_D3_LEAK", I_D3_LEAK, 1e-3)
    print(f"D3 leakage that still reads as relay missing: {leak * 1e6:.1f} uA (assumed {I_D3_LEAK * 1e6:g} uA)")
    dump = search("Load dump", "V_DUMP", V_DUMP, 120.0)
    print(f"highest 400 ms load dump within the part limits: {dump:.0f} V (ISO 16750-2 test B: {V_DUMP:g} V)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--ablate", action="store_true", help="remove each part in turn")
    ap.add_argument("--margins", action="store_true", help="search the margins of the assumptions")
    args = ap.parse_args()
    if args.ablate:
        return run_ablation(args.verbose)
    if args.margins:
        return run_margins()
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
