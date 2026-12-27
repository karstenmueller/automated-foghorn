# SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Draw the front panel overlay, 100 x 100 mm, light grey and black.

Usage: python3 tools/draw_front_panel.py FONT_REGULAR FONT_BOLD
Needs: pip install cairosvg fonttools brotli, and the two font files of
Atkinson Hyperlegible (SIL OFL), for example from the npm package
@fontsource/atkinson-hyperlegible.
Writes hardware/front-panel/front-panel-{light,dark}-100x100mm.{svg,pdf} and
docs/images/front-panel.png. Dimensions are in millimetres from the top-left
corner of the overlay.
"""
import math
import sys
from pathlib import Path

import cairosvg
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

THEMES = {  # background, text, header band, header text, rule, leader
    "light": ("#e3e4e2", "#141414", "#12355b", "#ffffff", "#12355b", "#5c6166"),
    "dark": ("#141414", "#ffffff", "#ff9f1a", "#141414", "#ff9f1a", "#9a9a9a"),
}
W = H = 100.0
MARGIN = 5.0
SX, SY = 21.0, 45.5          # switch spindle
LED_Y = 88.8                 # LED holder, below the switch
R_NUM = 20.6                 # centre of the numbers; clears a 28 mm knob
LEGEND_X, PITCH = 51.0, 12.4
TITLE, NUM, MAIN, DETAIL = 7.4, 7.6, 6.2, 4.2

if len(sys.argv) != 3:
    sys.exit(__doc__)
regular, bold = (TTFont(p) for p in sys.argv[1:])
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "hardware" / "front-panel"
cap = bold["OS/2"].sCapHeight / bold["head"].unitsPerEm


def text(s, x, y, size, font=regular, anchor="start", spacing=0.0, *, color):
    """Text as outlines, so the print does not depend on installed fonts."""
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    k = size / font["head"].unitsPerEm
    names = [cmap[ord(c)] for c in s]
    width = sum(glyphs[n].width * k + spacing for n in names) - spacing
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    assert x >= MARGIN - 1 and x + width <= W - MARGIN + 1, f"{s!r} runs into the margin"
    d = []
    for n in names:
        pen = SVGPathPen(glyphs, lambda v: f"{v:.3f}")
        glyphs[n].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        d.append(pen.getCommands())
        x += glyphs[n].width * k + spacing
    return f"<path d='{''.join(d)}' fill='{color}'/>"


def line(x1, y1, x2, y2, w, color):
    return (f"<line x1='{x1:.3f}' y1='{y1:.3f}' x2='{x2:.3f}' y2='{y2:.3f}' "
            f"stroke='{color}' stroke-width='{w}' stroke-linecap='round'/>")


def hole(x, y, d, color):
    r = d / 2
    return (f"<circle cx='{x}' cy='{y}' r='{r}' fill='none' stroke='{color}' stroke-width='.15'/>"
            + line(x - r * .5, y, x + r * .5, y, .15, color)
            + line(x, y - r * .5, x, y + r * .5, .15, color))


def draw(theme):
    BG, INK, BAND, BAND_INK, RULE, LEADER = THEMES[theme]
    s = [f"<rect width='{W}' height='{H}' rx='6' fill='{BG}'/>",
         f"<path d='M0 14V6A6 6 0 0 1 6 0H94A6 6 0 0 1 100 6V14Z' fill='{BAND}'/>",
         text("AUTO FOGHORN", W / 2, 7 + TITLE * cap / 2, TITLE, bold, "middle", .9, color=BAND_INK),
         line(MARGIN, 78.6, W - MARGIN, 78.6, .4, RULE)]

    legend = [None, ("Under power", "making way"), ("Under power", "no way"),
              ("Under sail", "also NUC, towing"), ("Being towed", None), ("At anchor", "warning")]
    for n, row in enumerate(legend):
        a = math.radians(30 * n)
        x, y = SX + R_NUM * math.sin(a), SY - R_NUM * math.cos(a)
        s.append(text(str(n), x, y + NUM * cap / 2, NUM, bold, "middle", color=INK))
        s.append(line(SX + 14.9 * math.sin(a), SY - 14.9 * math.cos(a),
                      SX + 16.4 * math.sin(a), SY - 16.4 * math.cos(a), .7, INK))
        if row is None:
            s.append(text("OFF", x - 3.3, y + DETAIL * cap / 2, DETAIL, bold, "end", color=INK))
            continue
        main, detail = row
        ry = SY + (n - 3) * PITCH
        base = ry + MAIN * cap / 2 - (2.3 if detail else 0)
        s.append(text(main, LEGEND_X, base, MAIN, bold, color=INK))
        if detail:
            s.append(text(detail, LEGEND_X, base + 4.7, DETAIL, color=INK))
        s.append(line(x + 3.6, y, LEGEND_X - 2, ry, .2, LEADER))

    # The anti-rotation hole (3.2 mm) is drilled in the lid only, not cut in the
    # film; the small cross marks its centre and disappears under the knob.
    s += [hole(SX, SY, 10.2, INK), hole(SX, LED_Y, 8, INK),
          line(SX - .8, SY + 9.5, SX + .8, SY + 9.5, .15, INK),
          line(SX, SY + 8.7, SX, SY + 10.3, .15, INK),
          text("Status", 30, 87.0, MAIN, bold, color=INK),
          text("Blinks in position 1–5", 30, 91.7, DETAIL, color=INK),
          text("Flicker on fault", 30, 96.2, DETAIL, color=INK)]

    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}mm' height='{H}mm' "
            f"viewBox='0 0 {W} {H}'>" + "\n".join(s) + "</svg>\n")


for theme in THEMES:
    svg = draw(theme)
    stem = OUT / f"front-panel-{theme}-100x100mm"
    stem.with_suffix(".svg").write_text(svg, encoding="utf-8")
    cairosvg.svg2pdf(bytestring=svg.encode(), write_to=str(stem.with_suffix(".pdf")))
    if theme == "light":
        cairosvg.svg2png(bytestring=svg.encode(), output_width=1000, output_height=1000,
                         write_to=str(ROOT / "docs" / "images" / "front-panel.png"))
