# Engineering changes for Codex

Shared issue list for the [frozen A3 baseline](BASELINE.md), commit `c376e52`.
Claude opened CL-01 to CL-13 on 2026-12-24. Codex reproduces each one, fixes it on a
separate design branch and fills in the status line. Claude rechecks and closes.
Nothing here is a human engineering approval.

Reproduce the measurements with `python3 reviews/claude/check_board.py` and
`python3 reviews/claude/rf_chain.py`. Saved output: [board](claude/board-results.json),
[RF](claude/rf-results.txt). Reasoning and limits: [independent review](claude/A3-REVIEW.md).

| Order | IDs | Rule |
|---|---|---|
| 1 | CL-01 to CL-04 | Must close before any order |
| 2 | CL-05 to CL-09 | Cheap while the layout is open. Put them in the same revision. |
| 3 | CL-10 to CL-13 | No copper change. Work on them in parallel. |

## Must close before any order

### CL-01 · Make the board turn on by itself

**Problem.** As drawn, a finished board does nothing on a wall charger. J4 ships open, so
U7 stays off. AUTO cannot help: J4.1 is the CP2102N's SUSPENDb pin (U5.15), which stays
low until a USB host finishes enumeration. A charger or bank never enumerates.
[CP2102N datasheet, section 4.1](https://www.silabs.com/documents/public/data-sheets/cp2102n-datasheet.pdf).
Only EXT meets the requirement, and EXT also works on a computer.

**Change.** Remove J4, its shunt and R70. Connect U7.3 (ON) to VBUS_PROTECTED through a
0 Ω link and leave U5.15 open. Keep U7 for its soft start and keep R71. ON accepts up to
5.5 V, [TPS22918 datasheet](https://www.ti.com/lit/ds/symlink/tps22918.pdf). Delete the
"configure 500 mA first" step from the docs and back silkscreen.
If you want zero copper change, fit the shunt on 2–3 at assembly and drop AUTO.

**Trade-off.** The board no longer obeys USB suspend and draws more than 100 mA before
enumeration, as ordinary ESP32 dev boards do. That matters if boards are ever sold.

**Done when.** The netlist shows U7.3 above 1 V whenever VBUS is present, with no jumper and
no data lines. Requirements, pin map, BENCH and README agree. Scope P02, P03.
**Status.** Open

### CL-02 · Move the two drills that cut into capacitor pads

**Problem.** Confirmed with a separate parser: the via at (24, 9.975) overlaps C13.2 by
0.050 mm and the via at (45.7218, 23.0053) overlaps C31.2 by 0.132 mm. Open holes there
can pull solder off a power capacitor and a crystal capacitor.

**Change.** Publish the moves from the local trial. Move C21's via off its pad too (CL-07).

**Done when.** `drill_edge_to_smd_pad` lists no negative gap except thermal vias in a QFN
exposed pad. Scope M03. **Status.** Open; Codex reports a local fix that is not in the repo

### CL-03 · Fix the parts-list flags in the schematic

**Problem.** Confirmed: every one of the 122 symbols is flagged "in BOM" and none is flagged
DNP. A native export therefore adds 11 parts that must stay empty (C8, C43, C46, C48,
C50–C54, D5, J3), 12 test pads and five power flags to the 94 real parts.

**Change.** Set the DNP and in-BOM flags in `generate_schematic.py`, not in a later CSV step.

**Done when.** `schematic_bom` shows equal counts and empty `extra` and `missing` lists.
Scope B01. **Status.** Open; Codex reports a local fix that is not in the repo

### CL-04 · Publish the trial and freeze one candidate

**Problem.** The R01, M03 and BOM fixes exist only on one machine. Nobody else can review
them, and paying someone to review `c376e52` would buy findings you already have.

**Change.** Push the trial to a design branch, add CL-01 and CL-05 to CL-09, regenerate, name
it A4, and freeze that commit. Send only A4 to a human reviewer.

**Done when.** One pushed commit holds source, board, netlists, BOM and reports, and
`BASELINE.md` names it. Roadmap 02, 03. **Status.** Open

## Same revision, low cost

### CL-05 · Ground the RF switches under the chip

**Problem.** U3 and U4 have no holes in their exposed pads. Their ground current leaves
through narrow top traces to two vias (U3) or three (U4), each 1.3–1.5 mm beyond the pad
edge. U2 has nine holes in its pad. Shared ground inductance eats into the isolation the
PE42442 was chosen for.

**Change.** Add about five 0.3 mm ground vias inside each exposed pad, in the 0.35 mm gaps
between the four paste windows, tented on the bottom.

**Done when.** `qfn_exposed_pad_grounding` shows at least five holes for U3 and U4. Scope R04,
M04. **Status.** Open

### CL-06 · Add a small capacitor at the buck input

**Problem.** The only input capacitor on U6 is the 22 µF C1. Its ground end sits 6.9 mm from
U6's ground pin, and nothing small sits beside the chip. That loop carries the fast edges
most likely to raise the noise floor of a 315/433 MHz receiver.

**Change.** Place one more of the 100 nF 0402 parts already on the BOM directly across U6.3 and
U6.4 with its own ground via.
Turn or move C1 to shorten the loop if it fits.

**Done when.** The new part is within 1.5 mm of both pins on the top layer. Scope P04.
**Status.** Open

### CL-07 · Drop the filled-and-capped via requirement

**Problem.** The docs require resin-filled, copper-capped vias at C21 and U5. JLCPCB
[charges extra for that on four layers](https://jlcpcb.com/features/4-layer-pcb). U1 and U2
already use 21 open 0.2 mm holes in their thermal pads, so the rule is not applied evenly.

**Change.** Move C21's via at least 0.15 mm (drill edge) off the pad. In U5's pad use about
five 0.3 mm thermal vias, tented on the bottom, in place of the single 0.2 mm one.

**Done when.** No signal or capacitor pad contains a hole, and the fill note is gone.
Scope M03, M04. **Status.** Open

### CL-08 · Plan for power banks that switch off

**Problem.** Receiving with Wi-Fi off should draw roughly 45–75 mA from 5 V (estimate:
ESP32 30–68 mA, CC1101 about 16 mA, LEDs, 88 % buck, 9.5 mA for the CP2102N). Many banks
[shut off somewhere below 50–200 mA](https://0110.be/posts/Powering_low_current_electronics_projects_with_power_banks).
The roadmap tests for this but the design offers no remedy.

**Change.** Name one bank with an always-on or low-current mode as the supported source. Add
an unfitted keep-alive load: a small transistor on GPIO13 or GPIO14 switching about 100 mA
from VBUS_PROTECTED. Fit it only if the chosen bank needs it.

**Done when.** The footprints exist as DNP and the requirement names the bank.
Scope P07. **Status.** Open; bank model is an owner decision

### CL-09 · Small layout items

- The board has no fiducials, with four 0.5 mm-pitch QFNs on it. Add three on the top side.
- U2.9 reaches C22 through 7.20 mm of track and two layer changes (confirmed). Shorten it only
  if you reroute that corner anyway. Do not hold the build for it.
- Remove the J4 text on the back if CL-01 removes J4. **Status.** Open

## No copper change

### CL-10 · Expect to retune the 868/915 branch

**Evidence.** A first-order model of the fitted values gives about 0.3 dB of mismatch at 315,
0.8 dB at 433 and 1.7 dB at 868 and 915. The 10 nH L51 in series is the main cause.
All four bands still look usable untuned, at roughly 3–4.5 dB total loss.

**Change.** Build with the current values. Buy tuning parts: L51 at 2.2, 3.3 and 6.8 nH, C50 at
1.5 and 2.7 pF, C47 at 6.8 and 8.2 pF. Change a value only after a measurement.
**Status.** Open; low confidence in the exact decibels

### CL-11 · Give the antenna port a path for static

**Evidence.** One SMA serves four bands, so antennas get swapped often. D5 is unfitted and the
antenna node has no dependable DC path to ground. U4's RF pins are rated 4 kV HBM.

**Change.** Fit 100 kΩ on the empty C54 pads. Fit D5 with an RF ESD diode of 0.3 pF or less.
**Status.** Open

### CL-12 · Write the firmware the boards will ship with

**Problem.** "Programmed" has no definition. The current image isolates every RF path and cannot
receive. The roadmap puts the user interface under *Later decisions*, yet a board
with no computer attached needs one to be useful.

**Change.** Start now, using any existing CC1101 module and dev board. Proposed first version:
the ESP32 serves a small Wi-Fi page showing band, signal strength and recent packets. A short
BOOT press steps through the bands, and the LED blinks 1–4 times to show which. Keep transmit
compiled out. This needs no new hardware. **Status.** Open; interface is an owner decision

### CL-13 · Run the KiCad checks where both assistants can see them

**Problem.** ERC, DRC and preflight run only on Codex's machine. I could not run KiCad 10 in my
workspace. Also, 122 of the 180 "artifact checks" assert that a pin has the net the generator
gave it. They catch regressions, not design mistakes.

**Change.** Add a GitHub Actions job on the official
[`kicad/kicad:10.0` image](https://kicad.org/download/docker) for ERC, refilled DRC, the
BOM comparison and both Claude scripts on each push. Report net assertions and design
checks as separate counts. **Status.** Open

## Work to stop

| Item | Why it can go |
|---|---|
| 90 Ω USB modelling, tolerances and coupons (Z03) | The CP2102N is a 12 Mbit/s full-speed part with about 14 mm of track per line. |
| 50 Ω field solving, corners and test coupons (Z02, Z04) | The longest RF net is 11.6 mm. Shifting the model's line impedance to 40 or 60 Ω moves the result by at most 0.25 dB. Order the standard 7628 stackup. |
| L2 gap at the SMA | It is the clearance hole around the connector's own pin. The rest of the RF path has unbroken ground beneath it. |
| Joined U2.14 and U2.15 (R01) | Same supply net, both with nearby capacitors. Keep the trial fix but do not spend review time on it. |
| U7 reverse-current study (P03) | C1 stores about 0.3 mJ at 5 V. Unplugging is not a hazard at this scale. |
| Holding Wi-Fi back over the 537 mA case | That is a computer-port limit at a 4.4 V connector. Wall chargers supply 1 A or more, and typical ESP32 Wi-Fi transmit current is 240 mA. Test it on board 01. |
