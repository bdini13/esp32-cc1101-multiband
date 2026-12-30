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
| Size, layers, thickness | 28 × 90 mm, 4 layers, 1.6 mm |
| Stackup | `JLC04161H-7628` (0.2104 mm prepreg); the layout depends on it |
| Copper | 1 oz outer, 0.5 oz inner |
| Finish | ENIG |
| Smallest via | 0.3 mm hole, 0.5 mm pad |
| Smallest track and gap | 0.15 mm |
| Via covering | Tented; no filled or capped vias |
| Assembly service | **Standard.** Economic does not place the ESP32 module |
| Assembly | Both sides, every listed part |
| Through-hole parts | J2 (SMA) and J3 (pin header) |
| Bottom parts | C3, C9, C11, C12, C15, C22, C75, C77, C78, R4, R14, R79, R82, R83, R84, U10 |
| Placement check | Turn on "confirm parts placement" |

**Holding the board.** Standard assembly asks for boards of at least 70 × 70 mm
with a plain strip, called an edge rail, on two sides
([requirements](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)). This
board is only 28 mm wide, so the assembler has to add rails.

Their [terms](https://jlcpcb.com/help/article/terms-and-conditions-of-jlcpcb-assembly-service)
also ask for 2.5 mm between parts and the edge. Seventeen parts sit closer to a long
side than that, the nearest at 0.7 mm, because the board is so narrow. Rails are
meant for this, since they move the edge away from the parts, but expect a question
about it. Tell them:

- Put the rails on the two long sides. The antenna connector passes the top edge
  by about 7 mm, and USB-C opens at the bottom edge.
- Hold them with breakaway tabs (mouse bites), not a V-cut: some parts sit less
  than 1 mm from the long sides. Good places for tabs, measured from the top edge,
  are 30 to 50 and 75 to 83 mm on the left, and 28 to 34 and 41 to 51 mm on the
  right.
- Remove the rails before shipping. Otherwise they
  [arrive attached](https://jlcpcb.com/help/article/how-to-add-edge-rails-fiducials-for-pcb-assembly-order).

The alignment marks (fiducials) that the machines need are already on both sides.
Some are nearer to the edge than the assembler asks for; the rails solve that too.

**Cost.** For five boards, expect about $29 per board in parts plus about $200 in
assembly fees: set-up for two sides, loading 56 part types, a stencil, fixtures
and X-ray. Bare boards, shipping, duty and rail removal are extra. The fees are an
estimate from the [price list](https://jlcpcb.com/help/article/pcb-assembly-price)
of 2026-10-22, so go by the quote. The board has 372 holes, none under 0.3 mm, which
stays below the limits for JLCPCB's
[extra charges](https://jlcpcb.com/help/article/in-what-cases-will-there-be-charged-extra).

## 3. Check the placement preview

**Do this before paying.** Assemblers draw some parts turned relative to KiCad,
and a turned chip means a dead board. The placement file corrects for this, and an
automated check compares each correction with the assembler's drawing of that
part. So nothing should look turned, but the preview has the last word. If a part
differs from the table below, rotate it there.

With USB-C at the bottom and the antenna connector at the top, pin 1 belongs here:

| Part | Pin 1 or marking |
|---|---|
| U4, U9, U11, B1 | Upper left |
| U2, U5, U6, U7, U8, D1, Q1, Q2 | Lower left |
| U3 | Lower right |
| U10 (bottom, seen from below with the antenna connector at the top) | Upper right |
| D3, D4 | Cathode on the left |
| D2 | Cathode on the right |
| U1 | Antenna at the top edge |
| J1 | Opening at the bottom edge |
| J2 | Barrel past the top edge |
| J3 | Pin 1 nearest USB-C, pins pointing up off the board |
| J5 | Opening at the left edge, pin 1 nearest the top |

Look hardest at these:

- **U3, U4, U5 and B1** still fit their pads when turned. Only the pin 1 dot shows
  it.
- **B1 and Y1**: the drawing for the exact part number was not available, so their
  corrections come from near-identical parts.

Y1 sits at a slant on purpose. Y1, D5, the buttons, resistors, capacitors and
inductors work either way round.

## 4. Parts

The [sourcing list](../hardware/sourcing-jlcpcb.csv) has a catalogue number,
stock and price for every part, read on 2026-12-30 from a public copy of the
supplier's catalogue. Live stock may differ.

- **B1, the balun, had zero stock.** Ask the assembler to pre-order it; DigiKey
  listed about 32,000 on 2026-12-29. Do not substitute it: the footprint and
  pinout are specific.
- U3/U4, U6 and Y1 had fewer than 1,000 in stock. Check them again on the day.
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
