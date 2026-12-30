# Pre-order review

Reviewed 2026-12-28 and 2026-12-29. Revision A6. **No board has been built.
Everything here is a design check or a simulation, not a measurement.**

The design passes every automated check. Order files also need the owner's
sign-off for this exact version, kept in `hardware/preorder-reviews.json`. The
reviews were done by an AI assistant, not by an RF engineer.

## What A6 changes

A6 is the circuit of the previous version, A5, on a new and narrower board.

| Change | Effect |
|---|---|
| The ESP32 stands upright beside the radio, with USB-C at the bottom | 28 mm wide. A5 was 36 mm, or 42.5 mm with the ESP32 antenna that hung over its side |
| The antenna connector points straight out of the top edge | A different part, $0.52 instead of $4.54, with 127,000 in stock instead of 847 |
| The ESP32 antenna sits at the top edge beside that connector | Some Wi-Fi range is lost, see [Wi-Fi](#wi-fi) |
| The radio parts moved together with their traces | The matching parts did not have to change, see [Radio](#radio) |
| Three mounting holes instead of four | There is no room for one next to the ESP32 |

Two more problems turned up on the way:

| Problem | Fix |
|---|---|
| The shorter 5 V wiring damps less. In the worst simulated case, an unusually long, thick cable, the line would have reached 6.3 V, over the 5.8 V limit | Added a second damper capacitor, C78. The same case now stays below 5.6 V |
| The layout check skipped comparing each part's solder pads with KiCad's libraries, because the board did not name them | Names added. All match except J1 and J3, which are edited copies |

## Problems found and fixed in A5

First review:

| Problem | Fix |
|---|---|
| Plugging in a USB cable could ring the 5 V line to 6.7–8.1 V in simulation. The USB chip on it is rated for 5.8 V at most | Added a damper, R79 and C77. With ordinary cables the simulated peak no longer exceeds the supply |
| The matching parts copied from the reference design suited its shorter traces and lost more signal at 868/915 MHz here | C42 left empty, L40 changed to 5.6 nH |
| Nothing drained static charge or absorbed a discharge at the antenna | Added R62 (100 kΩ) and D5 (ESD clamp) |
| A ground via overlapped C13's solder pad by 0.05 mm and could draw solder away | Moved the via |
| The 3.3 V inductor cost $15.32 and the fuse had 45 in stock | Changed both to common parts at $0.12 and $0.05. Parts cost fell from about $49 to $34 per board |

Second review:

| Problem | Fix |
|---|---|
| The placement file turned 14 parts the wrong way, among them both band switches and the USB chip. Boards built from it would not have worked | Angles corrected. The audit now compares every one with the assembler's drawing |
| All printed labels were smaller than the assembler can print reliably | Enlarged to 1.0 mm. The layout rules now reject smaller ones |
| The ordering guide left out the assembly service this board needs and about $200 in fees | Added to the [guide](ordering.md#2-order-settings) |
| An unused workaround for a USB chip fault left a solder jumper that must never be closed | Removed, with its three parts |
| The buttons switched about 0.35 mA, but their contacts are specified from 1 mA | R11 and R74 changed to 1 kΩ, which gives 3.3 mA |
| A newer Arduino version would have started the band-switch pins at the wrong level | The firmware now sets each level first, and a test covers it |

## Features added

- The 10-pin expansion header is now fitted instead of bare holes.
- An I²C port takes Qwiic and STEMMA QT displays and sensors without soldering.

Together they add about $0.30 in parts per board. Battery charging, a built-in
display, an SD card and an RF amplifier were left out because each adds cost,
layout risk or noise near the radio.

## Checks

| Check | Result |
|---|---|
| Electrical rules (ERC) | 0 errors, 1 reviewed exception |
| Layout rules (DRC) | 0 violations, 0 unconnected |
| Schematic against board | Every part, value and pin matches |
| Board-specific audit | 384 of 384 pass |
| Route checks | 7 of 7 pass |
| Tool tests | 130 of 130 pass |
| Firmware logic tests | 34 scenarios and the start-up test pass |
| Firmware build | Compiles; 8 % of flash, 7 % of RAM |
| Fitted parts with an exact part number | 115 of 115 |

The audit also covers things that the standard rules cannot see: part angles,
supplier part numbers, the [band table](design.md#band-selection), the header
labels, and the clear space around both antennas. Each was tested by planting
faults.

## Part angles

JLCPCB measures an angle from its own drawing of each part number, and those
drawings are often turned from KiCad's. `hardware/jlcpcb-catalog.csv` holds two pad
positions from each drawing, taken from public copies. The way they are combined
was checked against angles that another project read in JLCPCB's own preview
([kicad-jlcpcb-tools, pull request 905](https://github.com/Bouni/kicad-jlcpcb-tools/pull/905)).

The drawings for the exact part numbers of B1, D3, D4 and Y1 were not available.
Their angles come from near-identical parts. J2's angle is also the one that
[another project](https://github.com/gallicchio/ECP5-2ADC-2DAC) reports as right on
its finished boards.

## Radio

`simulation/rf_chain.py` models the path from the SMA connector to the CC1101
with the board's own trace lengths and real part losses. Mismatch loss is signal
reflected at the radio; lower is better. The 95 % figure covers part tolerance
and the things that are not known precisely, such as the switches' and pads' stray
capacitance.

| Band | Original parts, 95 % | Fitted parts, 95 % | Fitted, antenna to radio |
|---|---:|---:|---:|
| 315 MHz | 0.31 dB | 0.21 dB | 3.3 dB |
| 433 MHz | 0.36 dB | 0.21 dB | 3.5 dB |
| 868 MHz | 1.83 dB | 0.88 dB | 3.4 dB |
| 915 MHz | 1.59 dB | 0.82 dB | 3.1 dB |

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

The model also shows weak harmonic filtering: about 9 dB at the second harmonic
of 868 MHz and 11 dB for 315 and 915 MHz. Measure harmonics before transmitting
at more than low power.

## Wi-Fi

Espressif's [placement drawing](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/pcb-layout-design.html)
asks for at least 15 mm of empty space at the open end of the ESP32's antenna. At
the other end, where the antenna is fed, the board should stop within 2 mm of the
module. On A6 the open end faces the left edge of the board, into free air, and the
SMA connector sits at the feed end, 2 mm from the module. With the two sides
swapped, the loss would be 1 to 3 dB higher. The CC1101's data sheet gives no
distance to another antenna.

A rough field simulation, made once and not kept in this repository, compared board
widths. Zero is the placement that Espressif recommends:

| Board width | Gap to the connector | Nothing on the SMA | 45 mm antenna | 100 mm antenna |
|---|---:|---:|---:|---:|
| **28 mm, A6** | 2 mm | −1.8 dB | −2.9 dB | −3.4 dB |
| 30 mm | 4 mm | −2.3 dB | −2.7 dB | −3.0 dB |
| 32 mm | 6 mm | −2.4 dB | −2.3 dB | −2.5 dB |
| 36 mm | 10 mm | −2.0 dB | −1.6 dB | −1.6 dB |
| 41 mm | 15 mm | −1.0 dB | −0.9 dB | −0.9 dB |

3 dB is half the power, or roughly 30 % less range in the open. A few more
millimetres would gain little. The real loss may be smaller: for a placement that
Espressif has measured, the same model was more than 2 dB too pessimistic. That
should still suit a home network, but check it on the first board.

The two antennas are 14 mm apart, so about 5 % of the Wi-Fi power reaches the radio
connector. The band filters remove most of it, about 21 dB or more, but reception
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
