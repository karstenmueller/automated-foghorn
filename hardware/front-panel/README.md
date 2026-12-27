# Front panel

* `front-panel-light-100x100mm.pdf` – print file, light grey, for the light
  grey enclosure.
* `front-panel-dark-100x100mm.pdf` – print file, black, same layout and holes.
* The `.svg` files are the editable versions. `tools/draw_front_panel.py` draws
  all of them.

Both print at exactly 100 × 100 mm when scaling is set to 100 %. Print on
weatherproof label film and laminate; round the corners to 6 mm. The crosses
mark the holes, measured from the top-left corner of the overlay:

* rotary switch Ø 10.2 mm at 21.0 mm across, 45.5 mm down;
* locating hole Ø 3.2 mm for the switch's anti-rotation tag at 21.0 mm
  across, 55.0 mm down (9.5 mm below the spindle). Drill it in the lid only,
  before you apply the overlay, which then covers it;
* LED holder Ø 8 mm at 21.0 mm across, 88.8 mm down, directly below the switch.

Layout: the mode is set large and bold, its detail smaller below it. The rows
are evenly spaced, and a thin line leads from each row to its number. The type
is Atkinson Hyperlegible (Braille Institute, SIL Open Font License), a typeface
that keeps similar characters such as 0/O and 1/l/I distinct. The light version
uses dark blue as its second colour, because orange on light grey would fade
under red chart-table light. The signal patterns are not printed; the box
sounds the first signal a second after switching.

The scale reads like a clock: 0 (Off) at 12 o'clock, positions 1–5 at
1–5 o'clock, matching the switch's 30° indexing. The Lorlin CK1030 has a
metric 6 mm spindle without a flat, so the knob sets the pointer: turn the
switch fully anticlockwise (Lorlin's position 1, our 0), then fit the knob
pointing straight up. The stop limits it to these six detents. Cut the
50 mm spindle to suit the knob.

The knob is 28 mm across; the numbers and scale marks stay visible around it.

Enclosure: ABS box 122 × 120 × 55 mm (Reichelt 5U310700), or in the UK
120 × 120 × 60 mm (CPC EN85479, lid screws 106 mm apart). The overlay fits
between the four lid screws. Centre it on the lid and check the fit with a
paper print before you drill or cut anything.

Licence: CERN-OHL-S-2.0, see [LICENSE.md](../../LICENSE.md).
