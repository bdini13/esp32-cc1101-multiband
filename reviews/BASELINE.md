# Which A3 is being reviewed?

**The only design linked for review here is the [public baseline at c376e52](https://github.com/bdini13/esp32-cc1101-multiband/tree/c376e52b40bca0a3dd3e7e043d306d257273e0f8).**
This roadmap branch documents the review. It leaves the design files unchanged.
Use the complete commit below when opening the review. The name “A3” applies
to multiple designs.

```text
Commit       c376e52b40bca0a3dd3e7e043d306d257273e0f8
PCB SHA256   e26dd8993da1c1dd0441d1e1c102102c38fc55201d2f76fd17ef14fa1c1cf404
SCH SHA256   a915076b521d7a1c9dc41c04d9e430d88ee989d7f33fabb327cdf97aae2b0feb
```

Open [the routed PCB](../hardware/A3-routing-candidate.kicad_pcb) with
[its project](../hardware/A3-routing-candidate.kicad_pro) and
[the schematic](../hardware/esp32-cc1101-multiband.kicad_sch) with
[its own project](../hardware/esp32-cc1101-multiband.kicad_pro) in KiCad 10.
Keep the local libraries and tables. The board matching the schematic's base
name is an unrouted placement seed. Exclude A2, critical routes and intermediate
checkpoints from the board under review.

For an independent copy, run from a clone containing the commit. Pick an unused
directory for the worktree. Run the checks in [the verification plan](../docs/04-verification-plan.md)
from that worktree. The review kit lives on the documentation branch.

```sh
git worktree add --detach ../a3-baseline c376e52b40bca0a3dd3e7e043d306d257273e0f8
cd ../a3-baseline
git status --short
shasum -a 256 hardware/A3-routing-candidate.kicad_pcb hardware/esp32-cc1101-multiband.kicad_sch
```

## Existing observations to reproduce

These are leads from the initial Codex inspection. Check for additional defects
independently. The [preflight snapshot](../reports/preflight-A3.json) checks
connectivity and selected design rules. It leaves all six reviews open.

| IDs | Public baseline | Separate local experiment |
|---|---|---|
| B01–B02 | KiCad 10.0.6 native schematic bill exported with DNP excluded yielded 122 references. Placement and positive draft quantities yield 94. The extra 28 are 11 unfitted positions, 12 test pads and five power flags. | Generator and schematic instance attributes corrected. Native exports compared at 94 each. Recheck after regeneration. |
| R01 | Two short traces directly join U2 pins 14 and 15 on the same rail. Evaluate noise coupling against [TI section 7.8](https://www.ti.com/lit/ds/symlink/cc1101.pdf#page=27). | Removed the direct connection and fed C24 upstream while retaining both bypass paths. |
| M03 | Free drill edges overlap C13.2 and C31.2 copper by about 0.050 and 0.132 mm. The via-center screen misses both. | Moved C13's hole from (24, 9.975) to (24.3, 9.975) and C31's from (45.7218, 23.0053) to (45.86, 23.58) mm. Recheck returns and mask. |

**The trial files are outside this repo.** Their reported PCB SHA-256 is
`bf1db86f999786ab881a96b46953dae5033fd6137988c61dc818f6776dbe4716`
and schematic SHA-256 is
`c046d7b8efa0e1145645420b35e7255b1f4ea027c2650143731d46bc022b148e`.
They have no public review commit here. Do not claim to have reviewed them
based on this table. To use them, independently check the patch against the
baseline, inspect both generators, board, schematic and both netlists,
regenerate, rerun checks, and freeze a new accessible commit. Otherwise review
the public baseline and track the open defects. Both versions need engineering
and supplier review.

## Risks common to both versions

- **Host-free power.** J4 open leaves the main supply off. AUTO 1–2 relies on
  USB configuration. EXT 2–3 is the proposed everyday mode after commissioning.
  Review U7 power removal, reverse current, inrush and the actual power bank.
  The [power model](../reports/engineering-budget-A3.json) estimates about
  537 mA input for a 550 mA load at a 4.4 V connector. Keep this case separate
  from the 500 mA computer programming profile.
- **RF.** U2.9 to C22 measures 3.472 mm pin to pad but the modeled path has
  7.204 mm of traces and two layer changes. Check decoupling, reset-time CSn,
  both switch truth tables and the oscillator. The current firmware leaves
  paths isolated. No measured performance exists for any band.
- **Return paths.** An initial sample at 2,439 points along selected top
  RF and USB trace centerlines found gaps in L2 ground coverage near the SMA
  launch and USB D− crossover. Inspect the actual transitions, bottom segment
  and return vias under Z02–Z04. This sample cannot establish impedance.
- **Assembly.** Filled and capped holes at C21 and U5, separate thermal holes
  in U2 and U1 footprints, paste coverage, connector fit and bank/programming
  instructions all remain open. The render omits several physical bodies.
- **Test access.** Map the probes before approving the layout. J3 is normally
  empty. Two signals on J3 already control the radio.

## Recheck recorded 2026-12-24

Codex reran KiCad 10.0.6 checks against the public hardware. All 51 preflight
input hashes matched the published snapshot. ERC, refilled DRC, unconnected
count, schematic parity, 180 artifact checks and six route checks showed no
machine failures. The preflight exit was 2 for six pending reviews. Host
tests and the diagnostic firmware build passed. A separate run of
[the inspection script](inspect_a3.py) reproduced the 122/94 discrepancy
and four drill intersections on the baseline. On the local trial it reported
94/94 and two remaining intersections at C21.1 and U5.25. No hardware was
flashed or tested.

## What Claude should attach after authorization

Provide one clean commit or owner-approved review archive, its file inventory
and SHA-256 values, tool versions, review scope, assigned IDs and blank response
sheet. Include both KiCad projects, libraries, schematic, routed PCB, source
generators, netlists, draft and accessory BOMs, pin map, requirements, diagnostic
firmware, fresh reports, open defects and license notices. Hash any separate
archive, supplier stackup, quote drawings or proposed manufacturing outputs.
Log version and receipt privately. A reviewer must be able to open that exact
package before the engagement clock starts.
