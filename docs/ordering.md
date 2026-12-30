# Ordering and first power

The boards arrive fully assembled: there is no jumper to fit, nothing to solder
and no USB chip to program. Setup is flashing the ESP32 over USB. No board has
been built yet, so check the first one before powering the rest.

## 1. Make the files

Order files are written only when every automated check passes and the owner has
signed off the exact design. The steps are in
[development](development.md#export-order-files). For JLCPCB, upload:

1. `jlcpcb-gerbers.zip`: the bare board
2. `jlcpcb-bom.csv`: the parts list
3. `jlcpcb-cpl.csv`: the part positions

## 2. Order settings

| Setting | Value |
|---|---|
| Quantity | 5 boards, fully assembled |
| Size, layers, thickness | 90 × 36 mm, 4 layers, 1.6 mm |
| Stackup | `JLC04161H-7628` (0.2104 mm prepreg); the layout depends on it |
| Copper | 1 oz outer, 0.5 oz inner |
| Finish | ENIG |
| Smallest via | 0.2 mm hole, 0.5 mm pad |
| Smallest track and gap | 0.15 mm |
| Via covering | Tented; no filled or capped vias |
| Assembly service | **Standard.** Economic does not place the ESP32 module |
| Assembly | Both sides, every listed part |
| Through-hole parts | J2 (SMA) and J3 (pin header) |
| Bottom parts | C3, C9, C22, C75, C77, R79, U10 |
| Placement check | Turn on "confirm parts placement" |

**Holding the board.** Standard assembly asks for boards of at least 70 × 70 mm
with a plain strip, called an edge rail, on two sides
([requirements](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)). This
board is only 36 mm high, so expect the order form to add rails or enlarge it.
Tell the assembler:

- The ESP32 antenna overhangs the top edge by about 6.5 mm, so that edge cannot
  carry a rail.
- Remove the rails before shipping. Otherwise they arrive attached.

The alignment marks (fiducials) that the machines need are already on both sides.

**Cost.** For five boards, expect about $34 per board in parts plus about $200 in
assembly fees: set-up for two sides, loading 58 part types, a stencil, fixtures
and X-ray. Bare boards, shipping, duty and rail removal are extra. The fees are an
estimate from the [price list](https://jlcpcb.com/help/article/pcb-assembly-price)
of 2026-10-22, so go by the quote.

## 3. Check the placement preview

**Do this before paying.** Assemblers draw some parts turned relative to KiCad,
and a turned chip means a dead board. The placement file corrects for this, and an
automated check compares each correction with the assembler's drawing of that
part. So nothing should look turned, but the preview has the last word. If a part
differs from the table below, rotate it there.

With USB-C on the left and the ESP32 antenna at the top, pin 1 belongs here:

| Part | Pin 1 or marking |
|---|---|
| U2, U5, U6, U7, U8, U9, U11, D1, Q1, Q2 | Upper left |
| U3 | Lower left |
| U4, B1 | Upper right |
| U10 (bottom, seen from below with the antenna at the top) | Upper left |
| D3, D4 | Cathode on the left |
| D2 | Cathode at the bottom |
| U1 | Antenna past the top edge |
| J1 | Opening at the left edge |
| J3 | Pin 1 on the left, pins pointing up |
| J5 | Opening at the bottom edge, pin 1 on the left |

Look hardest at these:

- **U3, U4, U5 and B1** still fit their pads when turned. Only the pin 1 dot shows
  it.
- **B1, D3, D4 and Y1**: the drawing for the exact part number was not available, so
  their corrections come from near-identical parts.

Y1 sits at a slant on purpose. Y1, D5, the buttons, resistors, capacitors and
inductors work either way round.

## 4. Parts

The [sourcing list](../hardware/sourcing-jlcpcb.csv) has a catalogue number,
stock and price for every part, read on 2026-12-28. The number and name of every
part were checked again on the supplier's own pages on 2026-12-29.

- **B1, the balun, had zero stock.** Ask the assembler to pre-order it; DigiKey
  listed about 32,000 on 2026-12-29. Do not substitute it: the footprint and
  pinout are specific.
- U3/U4, U6, J2 and Y1 had fewer than 1,000 in stock. Check them again on the day.
- Substitutes are marked in the Notes column.

## 5. First power, one board only

Attach an antenna or a 50 Ω load before any transmitting.

1. Look for missing or visibly crooked parts.
2. Plug it into a computer. The power LED should light and a serial port should
   appear. Unplug at once if anything gets hot. If no port appears, unplug the
   cable and plug it in again: some computers miss this USB chip the first time.
3. If a multimeter is handy, `5V` to `GND` should read about 5 V, and `3V3` to
   `GND` 3.2 to 3.4 V.
4. Flash the [bring-up firmware](../firmware/bringup/README.md). At 115200 baud
   it should report `RESULT=DIGITAL_CHECK_PASS`, which shows that the ESP32 can
   talk to the CC1101.
5. Turn the USB cable over and check that the serial port still appears.
6. Move the board to the wall adapter. The status LED should light again with no
   computer attached.
7. Only then power the other boards.
