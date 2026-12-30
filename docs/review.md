# Pre-order review

Reviewed 2026-12-28 to 2026-12-30. Revision A7. **No board has been built.
Everything here is a design check or a simulation, not a measurement.**

The design passes every automated check. Order files also need the owner's
sign-off for this exact version, kept in `hardware/preorder-reviews.json`. The
reviews were done by an AI assistant, not by an RF engineer.

## What A7 changes

A7 is the previous version, A6, with the improvements from a last review before
asking for a quote. The size and the place of every connector are the same.

| Change | Why |
|---|---|
| New values at 14 places in the radio filters | Harmonics are held back far better and a little less signal is lost, see [Radio](#radio) |
| Data lines moved away from the radio | On A6 one SPI line ran 0.2 mm beside the 315 MHz filter for 5 mm, and another beside the crystal's line for 4 mm |
| C71, C72 and C74 wired straight to their chips | On A6 they sat next to the chips but were joined to them through 18 to 31 mm of copper, which made them nearly useless. Now it is about 2 mm |
| R82, R83 and R84 in the serial and SPI lines, R14 and C15 at the reset pin | [Espressif's advice](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/schematic-checklist.html): less noise from the long lines and no accidental resets |
| GPIO5 and 15 on the header instead of the two band-switch signals | Three free input and output pins instead of one |
| Common green LEDs | $0.02 each instead of $0.36. They are dimmer, but easy to see indoors |
| 372 holes, none under 0.3 mm. A6 had 453, many of 0.2 mm | JLCPCB [charges extra](https://jlcpcb.com/help/article/in-what-cases-will-there-be-charged-extra) for small holes, and for more than 378 on a board of this size |
| No hole within 0.1 mm of a solder pad | Nine pads on A6 had a closer one, which could have drawn solder away from the part |

## Earlier versions

A6 was the circuit of A5 on a narrower board. It put the ESP32 upright beside the
radio, 28 mm wide instead of 36 mm, with a common antenna connector that points
straight out of the top edge. These problems were found and fixed on the way:

| Problem | Fix |
|---|---|
| The placement file turned 14 parts the wrong way, among them both band switches and the USB chip. Boards built from it would not have worked | Angles corrected. The audit now compares every one with the assembler's drawing |
| Plugging in a USB cable could ring the 5 V line to 6.8 to 8.2 V in simulation. The USB chip on it is rated for 5.8 V at most | Added a damper: R79, C77 and C78. See [Power](#power) |
| Nothing drained static charge or absorbed a discharge at the antenna | Added R62 (100 kΩ) and D5 (ESD clamp) |
| All printed labels were smaller than the assembler can print reliably | Enlarged to 1.0 mm. The layout rules now reject smaller ones |
| The layout check skipped comparing each part's solder pads with KiCad's libraries, because the board did not name them | Names added. All match except J1 and J3, which are edited copies |
| An unused workaround for a USB chip fault left a solder jumper that must never be closed | Removed, with its three parts |
| The buttons switched about 0.35 mA, but their contacts are specified from 1 mA | R11 and R74 changed to 1 kΩ, which gives 3.3 mA |
| A newer Arduino version would have started the band-switch pins at the wrong level | The firmware now sets each level first, and a test covers it |
| The 3.3 V inductor cost $15.32 and the fuse had 45 in stock | Changed both to common parts at $0.12 and $0.05 |

The expansion header and the I²C port for Qwiic and STEMMA QT modules were added
too, for about $0.30 in parts per board. Battery charging, a built-in display, an
SD card and an RF amplifier were left out because each adds cost, layout risk or
noise near the radio.

## Checks

| Check | Result |
|---|---|
| Electrical rules (ERC) | 0 errors, 1 reviewed exception |
| Layout rules (DRC) | 0 violations, 0 unconnected |
| Schematic against board | Every part, value and pin matches |
| Board-specific audit | 436 of 436 pass |
| Route checks | 7 of 7 pass |
| Tool tests | 136 of 136 pass |
| Firmware logic tests | 34 scenarios and the start-up test pass |
| Firmware build | Compiles; 8 % of flash, 7 % of RAM |
| Fitted parts with an exact part number | 122 of 122 |

The audit also covers things that the standard rules cannot see: part angles,
supplier part numbers, filter values, the [band table](design.md#band-selection),
the header labels, the firmware's pin numbers, and the clear space around both
antennas. New for A7 are the wiring between each chip and its capacitors, data
lines beside the radio, and holes beside solder pads. Each check was tested by
planting faults, and the new ones also find every such fault on the A6 board.

## Part angles

JLCPCB measures an angle from its own drawing of each part number, and those
drawings are often turned from KiCad's. `hardware/jlcpcb-catalog.csv` holds two pad
positions from each drawing, taken from public copies. The way they are combined
was checked against angles that another project read in JLCPCB's own preview
([kicad-jlcpcb-tools, pull request 905](https://github.com/Bouni/kicad-jlcpcb-tools/pull/905)).

The drawings for the exact part numbers of B1 and Y1 were not available. Their
angles come from near-identical parts. J2's angle is also the one that
[another project](https://github.com/gallicchio/ECP5-2ADC-2DAC) reports as right on
its finished boards.

## Radio

`simulation/rf_chain.py` models the path from the SMA connector to the CC1101
with the board's own trace lengths and real part losses. Mismatch loss is signal
reflected at the radio; lower is better. The 95 % figure covers part tolerance
and the things that are not known precisely, such as the switches' and pads' stray
capacitance. "Reference" means the parts of the design that the circuit follows. The
last two columns show how much weaker the second harmonic comes out than the signal
itself, so higher is better.

| Band | Reference parts, 95 % | Fitted parts, 95 % | Fitted, antenna to radio | Second harmonic, A6 | Second harmonic, A7 |
|---|---:|---:|---:|---:|---:|
| 315 MHz | 0.32 dB | 0.14 dB | 3.3 dB | 11 dB | 30 dB |
| 433 MHz | 0.36 dB | 0.40 dB | 3.1 dB | 17 dB | 25 dB |
| 868 MHz | 1.81 dB | 0.72 dB | 2.8 dB | 9 dB | 26 dB |
| 915 MHz | 1.58 dB | 0.74 dB | 2.8 dB | 12 dB | 27 dB |

The 3 dB or so of total loss comes from the balun, two band switches and the
filters. Expect usable reception on every band, but not the range of a tuned
single-band module.

The CC1101 sits 53 mm from the antenna connector, which matters little. The traces
between them lose 0.1 dB at 315 and 433 MHz and 0.3 dB at 868 and 915 MHz, already
counted above. A radio right behind the connector would gain less than 0.2 dB,
because the same parts would still be in the way. TI's
[layout guide](https://www.ti.com/lit/an/swra640h/swra640h.pdf) (section 4.10) asks
that longer traces toward the antenna have an impedance of 50 Ω, and by calculation
these do.

Stronger filtering matters most for transmitting: 25 to 30 dB leaves a thousandth to
a three-hundredth of a harmonic's power. A second model, written separately and not
kept in this repository, gives 26 to 32 dB. A real board can leak around its filters,
so measure harmonics before transmitting at more than low power.

## Wi-Fi

Espressif's [placement drawing](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/pcb-layout-design.html)
asks for at least 15 mm of empty space at the open end of the ESP32's antenna. At
the other end, where the antenna is fed, the board should stop within 2 mm of the
module. Here the open end faces the left edge of the board, into free air, and the
SMA connector sits at the feed end, 2 mm from the module. With the two sides
swapped, the loss would be 1 to 3 dB higher. The CC1101's data sheet gives no
distance to another antenna.

A rough field simulation, made once and not kept in this repository, compared board
widths. Zero is the placement that Espressif recommends:

| Board width | Gap to the connector | Nothing on the SMA | 45 mm antenna | 100 mm antenna |
|---|---:|---:|---:|---:|
| **28 mm, this board** | 2 mm | −1.8 dB | −2.9 dB | −3.4 dB |
| 30 mm | 4 mm | −2.3 dB | −2.7 dB | −3.0 dB |
| 32 mm | 6 mm | −2.4 dB | −2.3 dB | −2.5 dB |
| 36 mm | 10 mm | −2.0 dB | −1.6 dB | −1.6 dB |
| 41 mm | 15 mm | −1.0 dB | −0.9 dB | −0.9 dB |

3 dB is half the power, or roughly 30 % less range in the open. A few more
millimetres would gain little. The real loss may be smaller: for a placement that
Espressif has measured, the same model was more than 2 dB too pessimistic. That
should still suit a home network, but check it on the first board.

The two antennas are 14 mm apart, so about 5 % of the Wi-Fi power reaches the radio
connector. By simulation the band filters take out 33 dB or more of it, but reception
below 1 GHz may drop out briefly while Wi-Fi transmits. Firmware that listens for
weak signals should pause Wi-Fi.

## Power

`simulation/power_input.py` covers plug-in, start-up and steady running.

| Question | Result |
|---|---|
| Highest 5 V level at plug-in, four cable types | 5.15 V from a 5.25 V supply, 5.40 V from a 5.5 V one. Limit 5.8 V |
| The same with an extreme cable and every capacitor 20 % low | 5.30 V and 5.56 V |
| The same four cables without the damper | 6.8 to 8.2 V |
| Start-up | 28 ms ramp, about 3 mA of charging current |
| Converter temperature at 0.56 A in a 40 °C room | About 59 °C |
| Lowest adapter voltage at 0.56 A | About 4.2 V |

The damper capacitors hold about 44 µF, more than the 10 µF that USB lets a device
connect at once. They charge through R79 within about 0.2 ms, which ports normally
tolerate.

## Still unknown

- **The placement preview.** The angles are checked on paper. Only the assembler's
  own [preview](ordering.md#3-check-the-placement-preview) can confirm them.
- **Stock.** The balun, B1, had none.
- **Radio performance.** Exact tuning needs a VNA on a real board.
- **Wi-Fi range**, and how much Wi-Fi disturbs the radio.
- **The crystal and temperatures** have not been measured.
- **Firmware.** The bring-up program only checks the digital link. Receiving and
  band selection still have to be written.
