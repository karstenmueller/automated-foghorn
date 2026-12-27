# SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Draw the stripboard layout and the on-board wiring diagram as SVG + PNG.

Usage: python3 tools/draw_diagrams.py   (needs: pip install cairosvg)
Writes hardware/drawings/{stripboard,wiring}.{svg,png}.
"""
import os
import cairosvg

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hardware", "drawings")

FONT = "font-family='DejaVu Sans, Arial, sans-serif'"

# ------------------------------------------------------------------ stripboard
P, OX, OY = 30, 170, 120
COLS, ROWS = 24, 27
X = lambda c: OX + (c - 1) * P
Y = lambda r: OY + (r - 1) * P
s = []
W, H = OX + COLS * P + 230, OY + ROWS * P + 256
s.append(f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}'>")
s.append(f"<rect width='{W}' height='{H}' fill='white'/>")
s.append(f"<text x='{OX}' y='40' {FONT} font-size='24' font-weight='bold' fill='#1b2a3a'>Stripboard layout – component side, copper strips shown through</text>")
s.append(f"<text x='{OX}' y='68' {FONT} font-size='15' fill='#3d4c5c'>Strips run left–right · 24 × 27 holes, 0.1 in pitch (about 61 × 69 mm) · red ✕ = strip cut</text>")
# board
s.append(f"<rect x='{X(1)-20}' y='{Y(1)-20}' width='{(COLS-1)*P+40}' height='{(ROWS-1)*P+40}' rx='6' fill='#f7f1e3' stroke='#b9a77f'/>")
for r in range(1, ROWS + 1):
    s.append(f"<rect x='{X(1)-12}' y='{Y(r)-9}' width='{(COLS-1)*P+24}' height='18' rx='3' fill='#e9c79a'/>")
    s.append(f"<text x='{X(1)-30}' y='{Y(r)+5}' {FONT} font-size='12' text-anchor='end' fill='#7a6a4a'>{r}</text>")
for c in range(1, COLS + 1):
    s.append(f"<text x='{X(c)}' y='{Y(1)-28}' {FONT} font-size='12' text-anchor='middle' fill='#7a6a4a'>{chr(64+c)}</text>")
    for r in range(1, ROWS + 1):
        s.append(f"<circle cx='{X(c)}' cy='{Y(r)}' r='3.5' fill='white' stroke='#b08a56' stroke-width='1'/>")
# cuts under the Pico (column L = 12) rows 1-21, row 17 at H (Q2 base strip
# isolated from GP13), row 1 at H (3V3 rail of R7-R11 isolated from GP0) and
# row 27 at V (R6 between J1 and D1)
for c, r in [(12, r) for r in range(1, 22)] + [(8, 1), (8, 17), (22, 27)]:
    x, y = X(c), Y(r)
    s.append(f"<path d='M{x-7} {y-7} L{x+7} {y+7} M{x+7} {y-7} L{x-7} {y+7}' stroke='#d0021b' stroke-width='3'/>")

def label(x, y, t, anchor="start", size=13, color="#1b2a3a", weight="normal"):
    s.append(f"<text x='{x}' y='{y}' {FONT} font-size='{size}' text-anchor='{anchor}' fill='{color}' font-weight='{weight}'>{t}</text>")

# Pico H
s.append(f"<rect x='{X(9)-18}' y='{Y(1)-22}' width='{7*P+36}' height='{19*P+44}' rx='6' fill='#2e8b57' fill-opacity='0.18' stroke='#2e8b57' stroke-width='2'/>")
label((X(9)+X(16))/2, Y(10)+5, "Raspberry Pi", "middle", 15, "#1f6b41", "bold")
label((X(9)+X(16))/2, Y(11)+5, "Pico H", "middle", 15, "#1f6b41", "bold")
label((X(9)+X(16))/2, Y(12)+6, "USB at top", "middle", 12, "#1f6b41")
left = {3: "GND", 4: "GP2", 5: "GP3", 6: "GP4", 7: "GP5", 8: "GND", 9: "GP6", 13: "GND", 18: "GND", 19: "GP14", 20: "GP15"}
right = {2: "VSYS", 3: "GND", 5: "3V3", 8: "GND", 13: "GND", 18: "GND", 20: "GP16"}
for r in range(1, 21):
    for c in (9, 16):
        s.append(f"<rect x='{X(c)-6}' y='{Y(r)-6}' width='12' height='12' fill='#1f6b41'/>")
for r, t in left.items():
    label(X(9)+12, Y(r)+4, f"{t}", size=11, color="#1f6b41")
for r, t in right.items():
    label(X(16)-12, Y(r)+4, f"{t}", "end", size=11, color="#1f6b41")
label(X(9)+12, Y(1)+4, "pin 1", size=10, color="#1f6b41")
label(X(16)-12, Y(1)+4, "pin 40", "end", size=10, color="#1f6b41")

def lead(c, r):
    s.append(f"<circle cx='{X(c)}' cy='{Y(r)}' r='5' fill='#555'/>")

def resistor(c, r1, r2, name, val):
    lead(c, r1); lead(c, r2)
    y1, y2 = Y(min(r1, r2)), Y(max(r1, r2))
    s.append(f"<line x1='{X(c)}' y1='{y1}' x2='{X(c)}' y2='{y2}' stroke='#555' stroke-width='2'/>")
    mid = (y1 + y2) / 2
    h = max(14, (y2 - y1) - 24)
    s.append(f"<rect x='{X(c)-6}' y='{mid-h/2}' width='12' height='{h}' rx='5' fill='#d9c08a' stroke='#8a6d2f'/>")
    return mid

def diode(c, rk, ra, name):
    lead(c, rk); lead(c, ra)
    y1, y2 = sorted((Y(rk), Y(ra)))
    s.append(f"<line x1='{X(c)}' y1='{y1}' x2='{X(c)}' y2='{y2}' stroke='#555' stroke-width='2'/>")
    mid = (y1 + y2) / 2
    s.append(f"<rect x='{X(c)-6}' y='{mid-9}' width='12' height='18' rx='3' fill='#333'/>")
    yb = mid - 9 + (2 if Y(rk) < Y(ra) else 14)  # cathode band
    s.append(f"<rect x='{X(c)-6}' y='{yb}' width='12' height='3' fill='#eee'/>")

def link(c, r1, r2, color):
    s.append(f"<line x1='{X(c)}' y1='{Y(r1)}' x2='{X(c)}' y2='{Y(r2)}' stroke='{color}' stroke-width='5' stroke-linecap='round' stroke-opacity='0.85'/>")
    lead(c, r1); lead(c, r2)

# links first, then parts on top
link(2, 18, 25, "#111")      # GND  Pico -> GND bus
link(19, 2, 24, "#d0021b")   # 5 V  -> VSYS
link(13, 22, 25, "#111")     # GND  row 22 (LED-) -> GND bus

# 3V3 from pin 36 (row 5, right) to row 1 left, insulated, on the copper side
s.append(f"<path d='M{X(17)} {Y(5)} L{X(17)} {Y(1)+15} L{X(7)} {Y(1)+15} L{X(7)} {Y(1)}' fill='none' stroke='#e07b00' stroke-width='4' stroke-dasharray='8 5' stroke-linejoin='round'/>")
lead(17, 5); lead(7, 1)
# pull-ups for the switch inputs: 3V3 rail on row 1 to GP2-GP6
for i, r in enumerate((4, 5, 6, 7, 9)):
    resistor(2 + i, 1, r, f"R{7 + i}", "1k")
    label(X(2 + i), Y(1) - 10, f"R{7 + i}", "middle", 10)
label(X(1)-62, Y(1)+4, "3V3 rail", "end", 11, "#e07b00", "bold")

# Left: sense transistor Q2 and gate
resistor(6, 17, 18, "R4", "47k");      label(X(5)+4, Y(15)+4, "R4 47k", size=12)
resistor(7, 17, 23, "R3", "100k");     label(X(7)-10, Y(16)+4, "R3 100k", "end", 12)
# Q2 BC547, flat side down: C row 19 (GP14), B row 17 (base strip), E row 18 (GND), legs formed
for c, r in ((3, 19), (4, 17), (5, 18)):
    lead(c, r)
s.append(f"<path d='M{X(3)-9} {Y(18)+2} L{X(5)+9} {Y(18)+2} A 15 13 0 0 0 {X(3)-9} {Y(18)+2} Z' fill='#222' fill-opacity='0.8'/>")
for c, r in ((3, 19), (4, 17), (5, 18)):
    s.append(f"<line x1='{X(c)}' y1='{Y(18)}' x2='{X(c)}' y2='{Y(r)}' stroke='#555' stroke-width='2'/>")
label(X(4), Y(18)-1, "Q2", "middle", 10, "white", "bold")
label(X(1)-62, Y(17)+4, "Q2 BC547", "end", 12, "#1b2a3a", "bold")
label(X(1)-62, Y(18)+4, "C 19 · B 17 · E 18", "end", 11, "#3d4c5c")
link(5, 20, 21, "#888")                 # GP15 straight to the gate
resistor(6, 21, 25, "R2", "100k");     label(X(6)+10, Y(24)+4, "R2 100k", size=12)
# Q1 upright TO-220: G row 21, D row 23, S row 25 (legs splayed to 0.2 in)
for r in (21, 23, 25):
    lead(4, r)
s.append(f"<rect x='{X(4)-11}' y='{Y(21)+6}' width='22' height='{Y(25)-Y(21)-12}' rx='2' fill='#222' fill-opacity='0.85'/>")
label(X(4), Y(23)+5, "Q1", "middle", 12, "white", "bold")
label(X(1)-48, Y(21)+4, "G", "end", 12); label(X(1)-48, Y(23)+4, "D", "end", 12); label(X(1)-48, Y(25)+4, "S", "end", 12)
label(X(1)-62, Y(22)+4, "Q1 IRLZ34N", "end", 12, "#1b2a3a", "bold")
label(X(1)-62, Y(24)-2, "upright,", "end", 11, "#3d4c5c")
label(X(1)-62, Y(24)+12, "legs 0.2 in", "end", 11, "#3d4c5c")

# J2 rotary switch, column A rows 4-9
s.append(f"<rect x='{X(1)-13}' y='{Y(4)-14}' width='26' height='{5*P+28}' rx='3' fill='#2b6cb0' fill-opacity='0.25' stroke='#2b6cb0' stroke-width='2'/>")
for r, t in zip(range(4, 10), ["P1", "P2", "P3", "P4", "COM", "P5"]):
    lead(1, r); label(X(1)-62, Y(r)+4, t, "end", 12, "#2b6cb0", "bold")
label(X(1)-62, Y(3)-4, "J2 → switch", "end", 12, "#2b6cb0", "bold")

# J3 LED, column N rows 21-22
s.append(f"<rect x='{X(14)-13}' y='{Y(21)-14}' width='26' height='{P+28}' rx='3' fill='#2b6cb0' fill-opacity='0.25' stroke='#2b6cb0' stroke-width='2'/>")
lead(14, 21); lead(14, 22)
label(X(14)-18, Y(21)+4, "LED+", "end", 11, "#2b6cb0", "bold"); label(X(14)-18, Y(22)+4, "LED−", "end", 11, "#2b6cb0", "bold")
label(X(14), Y(23)+8, "J3", "middle", 12, "#2b6cb0", "bold")
resistor(17, 20, 21, "R5", "330"); label(X(17)+10, Y(20)+18, "R5 330Ω", size=12)

# Power: U1 78L05 rows 24 OUT, 25 GND, 26 IN in column Q
for r in (24, 25, 26):
    lead(17, r)
s.append(f"<path d='M{X(17)+8} {Y(24)-10} L{X(17)+8} {Y(26)+10} A 30 40 0 0 1 {X(17)+8} {Y(24)-10} Z' fill='#222' fill-opacity='0.55'/>")
label(X(16)-6, Y(24)+4, "OUT", "end", 11); label(X(16)-6, Y(25)+4, "GND", "end", 11); label(X(16)-6, Y(26)+4, "IN", "end", 11)
label(X(15), Y(27)+5, "U1", "middle", 12, "#1b2a3a", "bold")
diode(19, 26, 27, "D1")
diode(10, 26, 25, "D2"); label(X(10)+12, Y(26)-10, "D2", size=12)
lead(21, 25); lead(21, 26)
s.append(f"<circle cx='{X(21)}' cy='{(Y(25)+Y(26))/2}' r='13' fill='#1f4e8c' fill-opacity='0.8'/>")
label(X(21), (Y(25)+Y(26))/2+5, "+", "middle", 13, "white", "bold")

# R6 68 ohm, 2 W, standing on row 27 across the cut at V: J1 side (W) to D1 side (T)
lead(20, 27); lead(23, 27)
s.append(f"<line x1='{X(20)}' y1='{Y(27)}' x2='{X(23)}' y2='{Y(27)}' stroke='#555' stroke-width='2'/>")
s.append(f"<rect x='{X(20)+10}' y='{Y(27)-6}' width='{3*P-20}' height='12' rx='5' fill='#d9c08a' stroke='#8a6d2f'/>")
label((X(20)+X(23))/2, Y(27)+22, "R6 68Ω 2 W, upright", "middle", 12)

# J1 5.08 mm, column X rows 23, 25, 27, body overhanging the right edge
s.append(f"<rect x='{X(24)-14}' y='{Y(23)-16}' width='44' height='{4*P+32}' rx='3' fill='#2b6cb0' fill-opacity='0.25' stroke='#2b6cb0' stroke-width='2'/>")
for r, t in ((23, "COIL−"), (25, "GND"), (27, "+12 V switched")):
    lead(24, r); label(X(24)+36, Y(r)+4, t, size=13, color="#2b6cb0", weight="bold")
label(X(24)+36, Y(28)+10, "J1 → boat", size=13, color="#2b6cb0", weight="bold")

# net labels on the right for the power strips
for r, t in ((24, "5 V"), (26, "+12 V after D1")):
    label(X(24)+36, Y(r)+4, t, size=12, color="#7a6a4a")
label(X(24)+36, Y(21)+4, "LED+ (right of cut)", size=12, color="#7a6a4a")
label(X(24)+36, Y(22)+4, "GND", size=12, color="#7a6a4a")

# legend
ly = Y(ROWS) + 100
items = [
    ("D1 1N4007", "row 27 → 26, band on 26"),
    ("D2 1.5KE18A", "column J, row 26 → 25, band on 26, holes 1.2 mm"),
    ("C1 470 µF/35 V", "+ on row 26"),
    ("U1 78L05", "OUT 24, GND 25, IN 26, flat side right"),
    ("R2 100 k · R3 100 k", "R4 47 k · R5 330 Ω"),
    ("R6 68 Ω 2 W", "upright, row 27, T to W, across the cut at V"),
    ("Q2 BC547", "C row 19, B row 17, E row 18, legs formed"),
    ("Links", "red 5 V → VSYS · black GND · grey GP15 → G"),
    ("R7–R11 1 k", "row 1 → rows 4, 5, 6, 7, 9 (GP2–GP6)"),
    ("3V3 link", "orange, Q5 → G1, insulated, on the copper side"),
]
for i, (a, b) in enumerate(items):
    x = OX - 120 + (i % 2) * 560
    y = ly + (i // 2) * 26
    label(x, y, a, size=13, weight="bold"); label(x + 190, y, b, size=12, color="#3d4c5c")
s.append("</svg>")
open(os.path.join(OUT, "stripboard.svg"), "w").write("\n".join(s))
cairosvg.svg2png(url=os.path.join(OUT, "stripboard.svg"), write_to=os.path.join(OUT, "stripboard.png"), output_width=W * 2)

# ------------------------------------------------------------------ boat wiring
W2, H2 = 1120, 700
t = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{W2}' height='{H2}' viewBox='0 0 {W2} {H2}'>",
     f"<rect width='{W2}' height='{H2}' fill='white'/>",
     f"<text x='40' y='42' {FONT} font-size='24' font-weight='bold' fill='#1b2a3a'>Wiring on board – horn, relay and controller</text>"]

def L(x, y, txt, anchor="start", size=14, color="#1b2a3a", weight="normal"):
    t.append(f"<text x='{x}' y='{y}' {FONT} font-size='{size}' text-anchor='{anchor}' fill='{color}' font-weight='{weight}'>{txt}</text>")

def wire(pts, color, w):
    d = "M" + " L".join(f"{x} {y}" for x, y in pts)
    t.append(f"<path d='{d}' fill='none' stroke='{color}' stroke-width='{w}' stroke-linejoin='round' stroke-linecap='round'/>")

def dot(x, y, color="#111"):
    t.append(f"<circle cx='{x}' cy='{y}' r='6' fill='{color}'/>")

RED, BLK, YEL = "#d0021b", "#111", "#e0a800"
GB = 620  # ground bus y
# wires first
wire([(110, 270), (110, 150), (210, 150)], RED, 7)               # bat+ -> horn fuse
wire([(110, 230), (210, 230)], RED, 3)                           # bat+ -> F1
wire([(290, 150), (470, 150), (470, 130), (600, 130)], RED, 7)   # horn fuse -> K1 30
wire([(470, 150), (470, 190), (600, 190)], RED, 3)               # -> K1 86
wire([(760, 130), (930, 130)], RED, 7)                           # K1 87 -> horn +
wire([(1030, 170), (1090, 170), (1090, GB)], BLK, 7)                          # horn - -> bus
wire([(290, 230), (360, 230), (360, 350), (560, 350), (560, 400)], RED, 3)  # F1 -> box +12
wire([(680, 260), (680, 400)], YEL, 3)                           # K1 85 <-> box COIL-
wire([(680, 320), (850, 320), (850, 345)], YEL, 3)               # -> button
wire([(850, 395), (850, GB)], BLK, 3)                            # button -> bus
wire([(620, 540), (620, GB)], BLK, 3)                            # box GND -> bus
wire([(110, 370), (110, GB)], BLK, 7)                            # bat- -> bus
wire([(60, GB), (1100, GB)], BLK, 9)                             # ground bus
dot(110, 230, RED); dot(470, 150, RED); dot(680, 320, YEL)
for x in (110, 620, 850, 1090):
    dot(x, GB)
# battery
t.append("<rect x='60' y='270' width='100' height='100' rx='8' fill='#f2f4f7' stroke='#1b2a3a' stroke-width='2'/>")
L(110, 315, "Battery", "middle", 15, weight="bold"); L(110, 337, "12 V", "middle", 14)
L(126, 290, "+", size=18, color=RED, weight="bold"); L(126, 362, "−", size=18, weight="bold")
# fuses
for y, a, b in ((150, "Horn fuse", "10 A"), (230, "F1 1 A", "controller")):
    t.append(f"<rect x='210' y='{y-14}' width='80' height='28' rx='6' fill='#fff' stroke='#1b2a3a' stroke-width='2'/>")
    t.append(f"<line x1='222' y1='{y}' x2='278' y2='{y}' stroke='#1b2a3a' stroke-width='2'/>")
    L(250, y - 22, a, "middle", 13, weight="bold"); L(250, y + 32, b, "middle", 12, "#3d4c5c")
# relay
t.append("<rect x='600' y='100' width='160' height='160' rx='8' fill='#f2f4f7' stroke='#1b2a3a' stroke-width='2'/>")
L(680, 162, "K1", "middle", 18, weight="bold"); L(680, 184, "12 V / 30 A", "middle", 13)
L(680, 218, "D3 across 85/86", "middle", 13)
L(612, 135, "30", size=13, weight="bold"); L(612, 195, "86", size=13, weight="bold")
L(748, 135, "87", "end", 13, weight="bold"); L(690, 252, "85", size=13, weight="bold")
t.append("<rect x='40' y='64' width='750' height='314' rx='12' fill='none' stroke='#7a8a9a' stroke-width='2' stroke-dasharray='10 7'/>")
L(56, 88, "Quarter berth – battery, fuses and relay K1 side by side", size=13, color="#3d4c5c", weight="bold")
L(800, 156, "up the mast", size=12, color="#3d4c5c")
L(598, 396, "Chart table", size=12, color="#3d4c5c", weight="bold")
# horn
t.append("<path d='M930 110 L960 110 L1030 75 L1030 185 L960 150 L930 150 Z' fill='#f2f4f7' stroke='#1b2a3a' stroke-width='2'/>")
L(985, 215, "Horn", "middle", 15, weight="bold")
L(922, 124, "+", "end", 16, RED, "bold"); L(1050, 162, "−", size=16, weight="bold")
# manual button
t.append("<circle cx='850' cy='370' r='26' fill='#fff' stroke='#1b2a3a' stroke-width='2'/>")
t.append("<line x1='835' y1='378' x2='865' y2='362' stroke='#1b2a3a' stroke-width='3'/>")
L(888, 366, "Manual horn button", size=14, weight="bold")
L(888, 386, "switches only the relay coil", size=12, color="#3d4c5c")
L(888, 404, "works with the controller off", size=12, color="#3d4c5c")
# controller
t.append("<rect x='500' y='400' width='240' height='140' rx='10' fill='#e8f1fb' stroke='#2b6cb0' stroke-width='2'/>")
L(620, 455, "Fog horn controller", "middle", 16, "#1b2a3a", "bold")
L(620, 477, "ABS box 122 × 120 × 55 mm", "middle", 13, "#3d4c5c")
L(560, 422, "+12 V", "middle", 12, "#2b6cb0", "bold"); L(680, 422, "COIL−", "middle", 12, "#2b6cb0", "bold")
L(620, 530, "GND", "middle", 12, "#2b6cb0", "bold")
L(500, 568, "J1 via M16 gland", size=12, color="#3d4c5c")
# ground bus label
L(560, GB + 30, "Ground bus / battery −", "middle", 14, weight="bold")
# legend
ly = 670
for i, (col, w, txt) in enumerate(((RED, 7, "horn current, 4 mm² (mast run 13.5 m)"), (RED, 3, "control, 0.75 mm²"),
                                   (YEL, 3, "COIL− (relay pin 85), 0.75 mm²"), (BLK, 3, "ground"))):
    x = (40, 380, 640, 960)[i]
    t.append(f"<line x1='{x}' y1='{ly-5}' x2='{x+36}' y2='{ly-5}' stroke='{col}' stroke-width='{w}'/>")
    L(x + 46, ly, txt, size=12, color="#3d4c5c")
t.append("</svg>")
open(os.path.join(OUT, "wiring.svg"), "w").write("\n".join(t))
cairosvg.svg2png(url=os.path.join(OUT, "wiring.svg"), write_to=os.path.join(OUT, "wiring.png"), output_width=W2 * 2)
print("done", W, H)
