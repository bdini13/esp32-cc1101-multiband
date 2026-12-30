# Third-party notices

LICENSE covers project material only to the extent the owner holds the rights.
It does not replace third-party terms or license any trademark or patent.

## KiCad

The saved design embeds standard-library symbols and footprints, and the renders
use installed component models. KiCad libraries use CC BY-SA 4.0 with an
exception for electronic designs and generated files. The full libraries are not
included here. See the [license and exception](https://www.kicad.org/libraries/license/).

`ESP32-WROOM-32E_NarrowBoard.kicad_mod` is KiCad's ESP32-WROOM-32E footprint with a
smaller keep-out area around the antenna. It stays under KiCad's license, not this
project's. The other custom footprints are described in
[hardware/lib/README.md](hardware/lib/README.md).

## Reference designs and data sheets

- **M5Stack:** the [Cap CC1101](https://docs.m5stack.com/en/cap/Cap_CC1101)
  schematic, Rev 0.3, informed the switched radio layout and the starting filter
  values. Its files are not republished here, and no license to them is claimed.
  This is a different implementation, not an M5Stack product.
- **Espressif:** module and development-board programming conventions.
  [Module data sheet](https://documentation.espressif.com/esp32-wroom-32e_esp32-wroom-32ue_datasheet_en.html),
  [DevKitC guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html).
- **Texas Instruments:** [CC1101](https://www.ti.com/lit/ds/symlink/cc1101.pdf),
  [TPS22918](https://www.ti.com/lit/ds/symlink/tps22918.pdf),
  [LM66100](https://www.ti.com/lit/ds/symlink/lm66100.pdf),
  [TXU0202](https://www.ti.com/lit/ds/symlink/txu0202.pdf),
  [SN74LVC2G125](https://www.ti.com/lit/ds/symlink/sn74lvc2g125.pdf),
  [TPS3808](https://www.ti.com/lit/ds/symlink/tps3808.pdf).
- **Silicon Labs:** [CP2102N data sheet](https://www.silabs.com/documents/public/data-sheets/cp2102n-datasheet.pdf)
  and [errata](https://www.silabs.com/documents/public/errata/cp2102n-errata.pdf).
- **pSemi, Diodes, TTM, Abracon:** land patterns for the
  [PE42442](https://psemi.com/pdf/datasheets/pe42442ds.pdf),
  [AP63203](https://www.diodes.com/assets/Datasheets/AP63200-AP63201-AP63203-AP63205.pdf),
  [B0310J50100AHF](https://cdn.ttm.com/repository/products/wireless-xinger/balun-transformers/B0310J50100AHF/B0310J50100AHF.pdf) and
  [ABM8](https://abracon.com/Resonators/abm8.pdf).

Data sheets remain their publishers' material. Names and marks belong to their
owners, none of whom endorses this project.

## Software

The firmware depends on Arduino and the ESP32 framework through PlatformIO, under
their own licenses. Review those before distributing a compiled program.
