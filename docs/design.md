# How the board works

One USB-C board with an ESP32 module, a CC1101 radio, and software-selected
filters for 315, 433 and 868/915 MHz. The [schematic](schematic.pdf) has every
part and pin.

**Power and USB**

```mermaid
flowchart LR
  USB["USB-C, 5 V"] --> F["Fuse and<br/>surge damper"] --> SW["Soft start and<br/>reverse block"] --> BUCK["3.3 V<br/>converter"] --> LOAD["ESP32 and<br/>CC1101"]
  USB <--> UART["CP2102N<br/>USB to serial"] <--> LOAD
```

**Radio**

```mermaid
flowchart LR
  CC["CC1101"] <--> BAL["Balun"] <--> S1["Band<br/>switch"]
  S1 <--> A["315 MHz filter"] <--> S2["Band<br/>switch"]
  S1 <--> B["433 MHz filter"] <--> S2
  S1 <--> C["868/915 MHz filter"] <--> S2
  S2 <--> SMA["SMA<br/>antenna"]
```

The ESP32 controls the radio over SPI and sets both band switches.

## Pins

| GPIO | Use |
|---:|---|
| 18, 19, 23, 21 | CC1101 SCLK, MISO, MOSI, CSn |
| 26, 27 | CC1101 GDO0, GDO2 |
| 32, 33 | Radio-side band switch (U3), V1 and V2 |
| 16, 17 | Antenna-side band switch (U4), V1 and V2 |
| 4 | Both band switches, V3 |
| 25 | Status LED, on when high |
| 13, 22 | I²C SDA and SCL, with 4.7 kΩ pull-ups |
| 5, 14, 15 | Free |
| 34, 35 | Free, input only |
| 0, 1, 3 | BOOT button, serial TX, serial RX |

GPIO6 to 11 belong to the module's flash. GPIO2 and 12 decide how the ESP32 starts
and are left unconnected. GPIO5, 14 and 15 can go high or pulse for a moment at
start-up, so do not use them for something that must stay off then, such as a relay.

## Expansion

**Header J3**, 2.54 mm, pin 1 nearest the USB connector:
3V3, 5V, GND, 13, 14, 15, 5, 22, 34, 35.

The numbers are GPIOs. The 5V pin comes straight from USB through the fuse, so do
not feed power into it while USB is connected.

**I²C port J5** is a four-pin JST SH connector wired for Qwiic and STEMMA QT
modules: GND, 3.3 V, SDA (GPIO13), SCL (GPIO22). It takes displays and sensors
without soldering. It shares both signals with the header.

## Band selection

| Path | GPIO4 | GPIO32, 33 | GPIO16, 17 |
|---|---:|---|---|
| All isolated (power-up) | 1 | 1, 1 | 1, 1 |
| 315 MHz | 0 | 1, 0 | 1, 1 |
| 433 MHz | 0 | 0, 1 | 0, 1 |
| 868/915 MHz | 0 | 1, 1 | 1, 0 |

Pull-up resistors hold the isolated state until firmware starts. All-zero is
**not** "off": it selects the fourth switch port, which ends in a 49.9 Ω resistor.

To change band, firmware should idle the CC1101, set all five lines high, wait
at least 50 µs after each change, set the new path, then load the frequency
settings and recalibrate. One radio means one band at a time, and the antenna
has to suit the band in use.

## Power

- Any 5 V USB source works, from a wall adapter to a computer. There is no USB-PD
  negotiation, so never use a trigger cable that supplies more than 5 V.
- Use an adapter rated 1 A or more. The board does not ask a computer for
  permission to draw more than 100 mA, as is common for hobby ESP32 boards.
- R79, C77 and C78 stop the 5 V line from ringing when a cable is plugged in.
- U7 starts the main supply slowly. U10 stops current flowing back into USB.
- U8 and U9 keep the USB chip and ESP32 from powering each other.
- U11 holds the ESP32 in reset until its supply is valid. R14 and C15 keep
  interference on that line from resetting it by accident.

## Radio

- The circuit follows the
  [M5Stack Cap CC1101](https://docs.m5stack.com/en/cap/Cap_CC1101) schematic. The
  filter values were chosen by simulation for this board's longer traces and for
  weaker harmonics; see the [review](review.md#radio).
- R82, R83 and R84 slow the edges on the serial and SPI lines, so that less of
  their noise reaches the radio.
- C62 blocks DC at the antenna, R62 drains static charge, and D5 clamps
  electrostatic discharge.
- The crystal is 26 MHz with 15 pF load capacitors. It is rated from −40 to +85 °C.

## Board

28 × 90 mm, four layers, 1.6 mm. With USB-C at the bottom, the ESP32 is at the
upper left and the radio runs down the right side.

- **Width.** 28 mm is about as narrow as this design goes. The ESP32's solder pads
  take 19 mm and the antenna connector 7.3 mm; the rest is the gap between them
  and the margin at each edge.
- **Layers.** The second layer is an unbroken ground plane. Radio and crystal
  traces stay on the top layer, apart from a 4 mm hop on the bottom that brings the
  antenna line out from under the connector's metal base.
- **Wi-Fi antenna.** It ends at the top edge with no copper under it. The ESP32 is
  on the left so that the antenna's open end, the sensitive one, faces off the
  board. Keep metal and cables away from that corner. Sitting beside the antenna
  connector costs some Wi-Fi range; see the [review](review.md#wi-fi).
- **Enclosure.** The SMA barrel passes the top edge by 7.3 mm, and USB-C opens at
  the bottom edge. Three M2.5 holes, measured from the top left corner: 25.0 and
  20.0 mm, 3.0 and 87.0 mm, 25.0 and 87.0 mm.

## Not included

Battery charging, a display, an SD card, native USB, an RF amplifier, and
FCC or CE certification.
