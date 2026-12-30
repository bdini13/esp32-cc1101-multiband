# Bring-up firmware

A first program for a new board. It checks that the ESP32 can talk to the CC1101
and never transmits. It compiles and its logic is tested on a computer, but it
has not run on a real board yet.

```sh
pio run -d firmware/bringup -t upload
pio device monitor -b 115200
```

First-power steps are in the
[ordering guide](../../docs/ordering.md#5-first-power-one-board-only).

## What it does

1. Sets both band switches to their isolated state.
2. Resets the CC1101 over SPI at 1 MHz.
3. Reads PARTNUM and VERSION three times and expects 0x00 and 0x14 each time.
4. Turns off the CC1101's default clock output on GDO0 and reads the setting back.
5. Checks twice that the radio is idle.
6. Turns on the status LED only if everything passed.

It prints one `RESULT=` line. `DIGITAL_CHECK_PASS` means the digital link works.
It says nothing about range, crystal accuracy or band matching. Any other result
names the step that failed. `0xFF` in a field can mean that it was never read. An
older CC1101 with another VERSION is rejected until it has been reviewed.

## Notes for the next firmware

- The [band table](../../docs/design.md#band-selection) gives the switch settings.
  Wait at least 50 µs after every change of a control pin.
- Never use the isolate helper to stop a transmission: a half-finished change can
  briefly select another port.
- Before adding receive or transmit, handle TI's
  [CC1101 errata](https://www.ti.com/lit/er/swrz020e/swrz020e.pdf): the repeated
  last byte in the receive buffer, receive overflow, PLL lock detection, and
  wake-on-radio timing.

## Tests

```sh
python3 tests/test_firmware.py
```

Run it from the repository root. It needs a C++11 compiler and covers 34
scenarios, including stuck lines, wrong identity, timeouts and ignored writes. It
also checks that no pin starts at a wrong level, on this and newer Arduino versions.
PlatformIO is pinned to `espressif32@7.1.3`.
