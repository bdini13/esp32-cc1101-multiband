# ESP32 + CC1101 Multiband

[![Status: not yet built](https://img.shields.io/badge/status-not%20yet%20built-orange)](docs/review.md)
[![KiCad 10](https://img.shields.io/badge/KiCad-10.0.6-314CB0?logo=kicad&logoColor=white)](docs/development.md)
[![Firmware: PlatformIO](https://img.shields.io/badge/firmware-PlatformIO-F5822A?logo=platformio&logoColor=white)](firmware/bringup/README.md)
[![License: source-available](https://img.shields.io/badge/license-source--available-lightgrey)](LICENSE)

An ESP32 and a CC1101 sub-GHz radio on one board that plugs into a USB-C wall
adapter. It replaces a breadboard, two modules and a bundle of jumper wires.

![Angled view of the board standing upright: ESP32 module and antenna connector at the top, USB-C at the bottom](docs/images/hero.jpg)

This is a personal, low-volume, AI-assisted project, not a product. The design
(revision A7) passes its automated checks. **No board has been ordered or tested
yet**, and the pictures are KiCad renders.

## What is on it

![Labelled top view of the board](docs/images/overview.png)

| Feature | Details |
|---|---|
| **Controller** | ESP32-WROOM-32E: Wi-Fi, Bluetooth, 8 MB flash |
| **Radio** | TI CC1101 with a 26 MHz crystal |
| **Bands** | 315, 433, 868 and 915 MHz, one at a time, switched by software |
| **Antenna** | One SMA connector, pointing straight out of the top; use an antenna made for the band |
| **Power** | 5 V USB-C, from a wall adapter or a computer |
| **Flashing** | USB serial with automatic reset, like any ESP32 board |
| **Expansion** | 10-pin header, plus an I²C port for Qwiic / STEMMA QT modules |
| **Size** | 28 × 90 mm plus the antenna connector, four layers, three M2.5 holes |

Boards are bought fully assembled, so there is nothing to solder.

## Status

- [x] Circuit and layout
- [x] [Pre-order review](docs/review.md) with radio and power simulations
- [ ] Quote and order of five assembled boards
- [ ] First-board checks: power, USB, wall adapter, reception on each band
- [ ] Receive firmware with band selection
- [ ] Simple Wi-Fi or serial control

The current [firmware](firmware/bringup/README.md) only checks that the ESP32 can
talk to the CC1101. It does not receive or transmit.

## Documentation

| Read this | For |
|---|---|
| [How it works](docs/design.md) | Pins, band selection, power and expansion |
| [Schematic](docs/schematic.pdf) | The full circuit |
| [Review](docs/review.md) | What was checked, simulated and fixed, and what is unknown |
| [Ordering and first power](docs/ordering.md) | Order settings, placement check, first tests |
| [Development](docs/development.md) | Changing the design, running checks, exporting files |

<details>
<summary>Bottom of the board</summary>

![Bottom view: sixteen small parts, labelled test points and the header labels](docs/images/bottom.jpg)

</details>

```text
hardware/     KiCad project, parts lists, and scripts that generate and audit it
firmware/     PlatformIO bring-up program
simulation/   Radio-path and power-input models
tools/        Pre-order checks and order-file export
tests/        Tests for the tools and firmware logic
reports/      Latest check and simulation results
```

## AI, license and safety

Most of the design, code and documentation was made with OpenAI Codex and
Anthropic Claude under the owner's direction. No engineer has reviewed it.

The [license](LICENSE) allows study and private evaluation. Building boards from
these files or using them commercially needs permission. This is
source-available, not open hardware. See also the
[third-party notices](THIRD_PARTY_NOTICES.md).

Being able to tune to a frequency does not make it legal to transmit there.
Follow local radio rules, and use only signals and devices you own or may test.
