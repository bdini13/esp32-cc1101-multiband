# First board and batch acceptance record

**Blank worksheet for the technician and RF lab.** No electrical or radio
measurements have been made. Complete the limits with the responsible engineers
before approving the build. Record a test even if it fails. No transmit tests
are included. Use a separate worksheet per configuration.

## Agree the experiments before ordering

| What to freeze | Agreed values and evidence |
|---|---|
| Board revision, PCB/SCH hashes, as-fitted BOM, component lots and serial | |
| Test procedure version, technician, reviewer, date and environment | |
| Instruments, calibration, fixtures, probe loading and measurement uncertainty | |
| Wall adapter, bank, cable, approved input range, current limits and idle/run time | |
| Cold starts, disconnect time, quick restarts, load-step amplitude, slew and duration | |
| Rail min/max, ripple bandwidth, maximum current, thermal limits and soak | |
| Clock startup deadline, frequency error, SPI timing and switch settling | |
| Test firmware commits and binary hashes, boot mode, flash and bridge configuration | |
| Per-band signal, sensitivity, match, isolation, path loss and packet thresholds | |
| Required repeats, failure handling, allowed rework and who may release the hold | |

An empty limit means the test is undefined. Resolve it before relying on a
result. Full characterization applies to the first article. Screen all five
for assembly, power, programming, digital identity and reception on all four
bands. Specify any additional checks needed per serial.

## Board 01 · technician sequence

1. Compare markings, component orientations, jumper, connector and mounting
   fit to the assembly drawing. Photograph both sides. Review solder joints,
   exposed-pad X-rays and shorts checks before energizing. Start with approved
   current-limited equipment, Wi-Fi off and an unbiased 50 Ω RF termination.
   Stop and investigate abnormal current, heat, shorts or unstable rails.
2. With **J4 open**, verify CP2102N enumeration and main rail off. Configure
   and read back the bus-powered 500 mA descriptor and SUSPENDb settings.
   Save the readback. Disconnect all power before each shunt change.
3. With **AUTO 1–2** on an approved computer, check the configuration-to-power
   sequence, suspend/resume, UART, DTR/RTS and manual BOOT/RESET. Program the
   [A3 diagnostics](../firmware/bringup/README.md). Verify 8 MB flash, log at
   115200 baud and save the complete RESULT lines over repeated starts.
   Expect stable PARTNUM 0x00, VERSION 0x14 and MARCSTATE 0x01 (IDLE).
   Investigate other versions. Verify isolation during reset with a scope.
4. Remove the host and power. Use **EXT 2–3** only on a verified regulated
   5 V standalone source. Test cold boot, sustained idle, load, unplug and
   rapid restart on both wall supply and bank, without USB data. Verify the
   bank remains on for the agreed duration. Never use a PD-trigger cable,
   apply power to J4, join all three pins or add a supply at J3.
5. Measure at U1 as well as test pads. Stop for a supply dip below 3.0 V
   or any approved limit violation. Capture startup, U7 shutdown, reverse
   current, RF supply noise and load transients. Use an appropriately rated
   source for load steps. Record actual crystal startup and frequency using
   the approved low-loading method. Preserve every raw trace.

| Electrical test | Limits | Measured worst case and conditions | Evidence / disposition |
|---|---|---|---|
| TP1 ground, TP2 protected input, TP3 main rail, U1 pin 2 | | | |
| U7 pins 1 and 6 during startup, removal and quick restart | | | |
| Input peak and idle, F1 drop, converter and inductor temperatures | | | |
| RF rail noise, oscillator startup and frequency error | | | |
| USB behavior, resets, switch isolation, SPI and digital log | | | |
| Standalone wall and bank boot, lowest load, elapsed runtime and restart | | | |

## Four conducted receive tests

The current diagnostics never select an active path. Review a separate RX-only
image first. Require stable IDLE, isolate, wait, set both selectors, wait,
enable, configure and calibrate. Check the [pin map and timing](../docs/03-pin-map.md),
power-up and re-isolation after faults before applying an RF stimulus.

Use a calibrated source and 50 Ω fixtures. Keep DC off the SMA. Record the
reference plane, fixture/cable loss, level at the board, uncertainty, modulation,
packet format, rate, bandwidth, packet count and allowed error rate. Save
instrument traces, Touchstone data where applicable, raw packet logs and
calibration details. Identify how each measurement isolates the path being
reported. A one-port reflection measurement alone cannot establish insertion
loss, isolation or sensitivity.

| Band and U3 → U4 path | Actual frequency, level and profile | Required / actual correct packets out of total | Match, loss, isolation files | Pass or fail |
|---|---|---|---|---|
| 315 MHz · RF1 → RF3 | | | | |
| 433 MHz · RF2 → RF2 | | | | |
| 868 MHz · RF3 → RF1 | | | | |
| 915 MHz · RF3 → RF1 | | | | |

Retain original population data and keep an unmodified comparison unit when
available. Agree on a reversible tuning plan if only one unit exists. Log
each changed part, the reason, before/after results and a rollback. Repeat all
affected tests including both upper bands. Obtain approval for the as-built
configuration before copying rework or releasing the other four.

## Five serial records

| Serial | Inspection / power / bank | USB / digital | 315 | 433 | 868 | 915 | Rework, final J4 and record link |
|---|---|---|---|---|---|---|---|
| 01 | | | | | | | |
| 02 | | | | | | | |
| 03 | | | | | | | |
| 04 | | | | | | | |
| 05 | | | | | | | |

Record the first-unit decision, signatory, date, remaining conditions and
owner release reference. Quarantine failed units until rework and retest.
Deliver the shunt loose by default. If the owner requests a ready-to-use
standalone handoff after commissioning, fit and label tested EXT mode and
include instructions to unplug and select AUTO before computer use. Provide
the verified supply, cable, antenna and firmware information with the batch.
