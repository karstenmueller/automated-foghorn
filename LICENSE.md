# Licences

Copyright 2026 Karsten <https://github.com/karstenmueller>

This project is open source. Each part is under the licence that suits it:

| Part | Licence | Text |
|---|---|---|
| Firmware and tools: `firmware/`, `tools/`, `.github/` | GNU General Public License v3.0 or later | [LICENSES/GPL-3.0-or-later.txt](LICENSES/GPL-3.0-or-later.txt) |
| Hardware design: `hardware/` (stripboard layout, wiring, front panel) | CERN Open Hardware Licence v2, Strongly Reciprocal | [LICENSES/CERN-OHL-S-2.0.txt](LICENSES/CERN-OHL-S-2.0.txt) |
| Documentation: `README.md`, `docs/`, the other `README.md` files | Creative Commons Attribution-ShareAlike 4.0 | [LICENSES/CC-BY-SA-4.0.txt](LICENSES/CC-BY-SA-4.0.txt) |

Anyone may use, build, change and sell what is here, provided that what they
pass on, changed or not, stays under the same licence and comes with its
source: the code for the firmware, the design files for the hardware.

Third-party parts keep their own licences:

* `firmware/pico_sdk_import.cmake`: Raspberry Pi Ltd, BSD-3-Clause
  ([LICENSES/BSD-3-Clause.txt](LICENSES/BSD-3-Clause.txt)).
* `tools/emu/bootrom.js`: the RP2040 bootrom (Raspberry Pi Ltd, BSD-3-Clause)
  as an array from rp2040js (Uri Shaked, MIT, [LICENSES/MIT.txt](LICENSES/MIT.txt)).
* The front panel is set in Atkinson Hyperlegible (Braille Institute, SIL Open
  Font License 1.1); the font is not part of this repository.
* The idea of an automated fog horn with a rotary switch, a relay and the manual
  button in parallel comes from Nick Tyler's article "DIY automated fog horn for
  £30" (Practical Boat Owner). Copyright covers code, text and drawings, not the
  idea.

Source location for the hardware (CERN-OHL-S-2.0, section 4):
<https://github.com/karstenmueller/automated-foghorn>
