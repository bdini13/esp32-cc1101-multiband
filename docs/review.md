# Pre-order review

Date: 2026-12-28. Revision A5. **No board has been built. Everything here is a
design check or a simulation, not a measurement.**

The design passes every automated check. The owner signed it off for a quote on
2026-12-29; an order still needs separate approval. The review was done by an AI assistant, not by an
RF engineer.

## Problems found and fixed

| Problem | Fix |
|---|---|
| Plugging in a USB cable could ring the 5 V line to 6.7–7.8 V in simulation. Two chips on it are rated for 6 V at most | Added R79 and C77. The simulated peak is now 5.25 V |
| The matching parts copied from the reference design suited its shorter traces and lost more signal at 868/915 MHz here | C42 left empty, L40 changed to 5.6 nH |
| Nothing drained static charge or absorbed a discharge at the antenna | Added R62 (100 kΩ) and D5 (ESD clamp) |
| A ground via overlapped C13's solder pad by 0.05 mm and could draw solder away | Moved the via |
| The 3.3 V inductor cost $15.32 and the fuse had 45 in stock | Changed both to common parts at $0.12 and $0.05. Parts cost fell from about $49 to $34 per board |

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
| Board-specific audit | 385 of 385 pass |
| Route checks | 7 of 7 pass |
| Tool tests | 120 of 120 pass |
| Firmware logic tests | 34 scenarios pass |
| Firmware build | Compiles; 8 % of flash, 7 % of RAM |
| Fitted parts with an exact part number | 117 of 117 |

## Radio

`simulation/rf_chain.py` models the path from the SMA connector to the CC1101
with the board's own trace lengths and real part losses. Mismatch loss is signal
reflected at the radio; lower is better. The 95 % figure covers part tolerance
and the things that are not known precisely, such as the switches' and pads' stray
capacitance.

| Band | Original parts, 95 % | Fitted parts, 95 % | Fitted, antenna to radio |
|---|---:|---:|---:|
| 315 MHz | 0.33 dB | 0.23 dB | 3.2 dB |
| 433 MHz | 0.32 dB | 0.19 dB | 3.3 dB |
| 868 MHz | 2.02 dB | 1.04 dB | 3.3 dB |
| 915 MHz | 1.84 dB | 0.82 dB | 3.0 dB |

The 3 dB or so of total loss comes from the balun, two band switches and the
filters. Expect usable reception on every band, but not the range of a tuned
single-band module.

The model also shows weak harmonic filtering: about 9 dB at the second harmonic
of 868 MHz and 10 dB for 315 and 915 MHz. Measure harmonics before transmitting
at more than low power.

## Power

`simulation/power_input.py` covers plug-in, start-up and steady running.

| Question | Result |
|---|---|
| Highest 5 V level at plug-in, four cable types | 5.25 V, limit 6 V |
| Start-up | 28 ms ramp, about 3 mA of charging current |
| Converter temperature at 0.56 A in a 40 °C room | About 59 °C |
| Lowest adapter voltage at 0.56 A | About 4.2 V |

## Still unknown

- **Part rotation.** Only the CC1101 was compared with the assembler's drawing.
  The [placement preview](ordering.md#3-check-the-placement-preview) matters.
- **Stock.** The balun, B1, had none.
- **Radio performance.** Exact tuning needs a VNA on a real board.
- **The crystal, temperatures, and Wi-Fi running with the radio** have not been
  measured.
- **Firmware.** The bring-up program only checks the digital link. Receiving and
  band selection still have to be written.
