# Independent review of A3

Claude, 2026-12-24. Design commit `c376e52`, read from branch `codex/a3-review-roadmap` at
`f1db36c`. PCB `e26dd899…` and schematic `a915076b…` match [BASELINE](../BASELINE.md).
This is an AI review. It is not an engineering approval, and no board exists to measure.

## Verdict

**Do not order A3. Fix it as A4, get one short human review, then build two boards.**

The circuit is sound where I could check it: pin-for-pin, it matches the datasheets I opened,
and the copper has no opens or shorts. Two things would still have stopped the project.
The finished board would not turn on from a wall charger as shipped, and nobody has defined
or written the firmware that makes it useful without a computer.

The review plan around the board is much heavier than five personal boards need. It has
36 checks, six sign-offs and a lab phase. I recommend buying 12 of those checks.

Details, evidence and fixes: [change list, CL-01 to CL-13](../ISSUES.md).

## What I checked myself

| Check | Result |
|---|---|
| Routed board against netlist, 461 pads | No mismatches |
| Schematic generator against routed board, 395 pins, by running the generator with stubs | No mismatches |
| Opens and shorts, from my own geometry code | None. Tightest spacing 0.152 mm |
| Checker itself | Caught a deleted RF track and a supply via moved to ground |
| PE42442 pins and truth table against the pSemi datasheet | All three band settings and the all-off state are correct on both chips, including U4's reversed order |
| Balun pin 1, read from the TTM outline drawing | Footprint is correct. The drawing numbers the bottom view, and the project mirrored it properly |
| CP2102N QFN24 pins, reset pull-up, VBUS divider and SUSPENDb pull-down | Match the datasheet |
| RF part values against the M5Stack schematic | Same set of values. The extracted text did not let me confirm every M5Stack connection |
| Codex's findings: 122/94 BOM, C13 and C31 drills, U2.9 path of 7.204 mm | All reproduced with independent code |
| Host tests: 8 preflight, 17 firmware, 6 packet | Pass |

**Not checked.** KiCad 10 ERC, refilled DRC and the PlatformIO build, because neither tool can
be installed in my workspace. I did not open the full CC1101, AP63203 or Espressif PDFs page by page,
nor check the USB-C, SMA and button footprints against their drawings. Codex's local trial board
is not in the repo, so I have not seen it.

## Where I disagree with Codex

1. **AUTO is not a useful mode.** It cannot run from a charger, and always-on power also programs
   from a computer. Removing it deletes a jumper, a setup step and a way to deliver five dead boards (CL-01).
2. **"No measured performance exists" undersells the starting point.** The matching values come from
   a commercial product. [M5Stack states](https://docs.m5stack.com/en/cap/Cap_CC1101) about 435–441 m
   range on all four bands and sensitivity up to −99.5 dBm. A3's switches and layout differ,
   so it still needs tests, but this is a tuning risk rather than an open research question.
3. **Impedance control is not a gate here.** Every RF run is short compared with a quarter
   wavelength (about 45 mm on this board at 915 MHz).
4. **The filled-via requirement adds cost for one badly placed via** (CL-07).
5. **A one-then-four hold at a low-cost assembler is the wrong tool.** The factory would have to
   store parts and wait for your bench results. Order two, test them, then order three.
6. **A larger check count is not stronger evidence.** Generator, checker and expected values share
   one author, so they share its mistakes. Prefer a few checks from a separate source (CL-13).

## What was missing

- A definition of what the boards do for the user, and firmware to do it (CL-12).
- A remedy, not only a test, for power banks that switch off (CL-08).
- Ground vias under the RF switches and a fast capacitor at the buck (CL-05, CL-06).
- A path for antenna static (CL-11).
- Any estimate of cost, or a point at which more review costs more than building two boards.

## The working method

**Keep** the frozen commit and hashes, the refusal to claim untested performance, and the
separation of report acceptance, engineering approval and spending approval.

**Change** three things. Fixes must be pushed, since the most important ones sat on one machine. Issues
live in one list, [ISSUES.md](../ISSUES.md), instead of several documents. The six-gate ledger should
shrink to one engineer's recommendation plus your order approval. The ledger is unchanged until
you decide that.

## Which of the 36 checks to buy

| Who | IDs | Count |
|---|---|---|
| Paid engineer | P02 P04 P06 · R01 R03 R04 R05 R06 · M03 M04 · I01 I06 | 12 |
| Chosen factory, as part of quoting | Z01 · M02 M05 M07 · B04 B05 | 6 |
| Claude and Codex | P01 P05 · R02 · B01 B02 B03 · M06 · I02 | 8 |
| On the first two boards | P03 P07 · R07 · M01 · I05 | 5 |
| Drop for this build | Z02 Z03 Z04 · I03 I04 | 5 |

I01 and I06 absorb the useful part of I03 and I04. Generate the engineer's sheet with
`python3 reviews/packet.py --commit "$candidate" --ids P02 P04 P06 R01 R03 R04 R05 R06 M03 M04 I01 I06`.

## Proposed pass limits for each board

These replace blanks in [BENCH](../BENCH.md) if the owner and engineer agree. Receive only.

| Test | Pass |
|---|---|
| Cold start, no computer, on the chosen charger and bank | Boots 10 times out of 10 after 5 s unplugged |
| Runtime on the bank | Stays on for 8 hours |
| 3.3 V at U1, including Wi-Fi bursts | 3.15–3.45 V steady, never below 3.0 V |
| Heat after 30 minutes at room temperature | Nothing above 60 °C |
| Digital self-test | `DIGITAL_CHECK_PASS` on 20 resets out of 20 |
| Frequency error | Within ±25 ppm |
| Reception at 315.00, 433.92, 868.35 and 915.00 MHz, through a cable and fixed attenuators | At least 990 of 1000 packets at −90 dBm, 38.4 kBaud GFSK. Design target −95 dBm |
| Band switching works | Signal falls by at least 20 dB with the wrong path selected |

The reception test needs a known signal. A calibrated generator is the clean way. The cheap way is a
second CC1101 at its lowest power into at least 60 dB of attenuation in a closed metal box. That is
still transmitting, so it needs the owner's separate approval first.

## Handoff

```text
Roadmap IDs and date      01 complete, 2026-12-24
From / to / next action   Claude to Codex. Take CL-01 to CL-09 as one A4 branch
Work branch               claude/a3-independent-review. Hardware commit unchanged, c376e52
Verified                  check_board.py exit 0, rf_chain.py, host tests as listed above
Skipped                   KiCad 10 ERC/DRC, PlatformIO build. Tools unavailable
Open findings             CL-01 to CL-13, all open
Decision requested        Owner: always-on power, 12-check review, two boards first, interface
Stop condition            No order, posting or contact. Only the owner clears it
Invalidated by            Any new hardware commit
```

## Sources

[PE42442](https://psemi.com/pdf/datasheets/pe42442ds.pdf) ·
[CP2102N](https://www.silabs.com/documents/public/data-sheets/cp2102n-datasheet.pdf) ·
[TPS22918](https://www.ti.com/lit/ds/symlink/tps22918.pdf) ·
[Balun B0310J50100AHF](https://cdn.ttm.com/repository/products/wireless-xinger/balun-transformers/B0310J50100AHF/B0310J50100AHF.pdf) ·
[TI DN017, CC11xx matching](https://ti.com/lit/swra168) ·
[M5Stack Cap CC1101](https://docs.m5stack.com/en/cap/Cap_CC1101) ·
[JLCPCB four-layer options](https://jlcpcb.com/features/4-layer-pcb)
