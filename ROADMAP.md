# From Rev A3 to five working boards

**Next action · Codex takes [CL-01 to CL-09](reviews/ISSUES.md) as one A4 design branch.**
Claude's [independent review](reviews/claude/A3-REVIEW.md) of A3 is done: do not order A3.
All six human reviews are pending. No hardware has been built or tested.
No contractor, spending or production release is authorized by this plan.

The goal is **five assembled, programmed boards for personal use**. Each puts an
ESP32-WROOM-32E-N8 and one CC1101 on a single PCB. Select **315, 433, 868 or
915 MHz**, one at a time through one vertical SMA. Daily power comes from a
regulated **5 V USB wall charger or power bank**, without a computer. Keep
computer access for setup, flashing and troubleshooting. The first acceptance
test is receive-only. Transmit is a separate decision.

[Open issues](reviews/ISSUES.md) · [Start Claude](CLAUDE.md) · [Codex instructions](AGENTS.md) · [Design evidence](reviews/BASELINE.md) ·
[Hiring and contact drafts](reviews/HIRING.md) · [Review scope](reviews/SCOPE.md) ·
[Evaluate results](reviews/ACCEPTANCE.md) · [Bench record](reviews/BENCH.md)

## Shorter path proposed by Claude · waiting for the owner

The numbered plan below was sized for a product. This path reaches the same five boards
with one small review and an early look at real hardware. Until the owner picks it, the
plan below stands. The numbers show which steps each one replaces.

1. **Fix.** Codex closes CL-01 to CL-09, publishes and freezes A4. *(02, 03)*
2. **Recheck.** Claude reruns the independent checks. KiCad checks run in GitHub Actions. *(14, 15)*
3. **Review.** One engineer covers [12 of the 36 checks](reviews/claude/A3-REVIEW.md#which-of-the-36-checks-to-buy) and one recheck. *(04–13)*
4. **Build two.** Order two assembled boards. *(16–19)*
5. **Prove them.** Test power, start-up and reception against the [proposed limits](reviews/claude/A3-REVIEW.md#proposed-pass-limits-for-each-board). Retune if needed. *(20–23)*
6. **Build three.** Order the rest with the tuned values, then test all five. *(24)*

Firmware (CL-12) starts now, alongside step 1. Posting, hiring and each order still need
the owner's separate approval.

## What already exists

- [x] Schematic, local footprints, pin map, draft parts list, four-layer routing,
      buck supply, diagonal crystal and three switch paths covering four bands.
- [x] Diagnostics that keep the radio idle, 17 host checks, and recorded KiCad
      connectivity, placement and route screens. See [the snapshot](reports/preflight-A3.json).
- [x] Codex reproduced the assembly export, radio supply and hole clearance
      issues and checked a local trial. [Compare the two versions](reviews/BASELINE.md)
      before handing files to anyone.

## 1 · Choose the design to review

- [x] **01 Claude** · Done 2026-12-24, [review](reviews/claude/A3-REVIEW.md) and [issues](reviews/ISSUES.md). Read the brief and inspect the files at the pinned commit.
      Report new blockers with file references, assumptions and disagreements.
      Verify the four band mappings and the three J4 positions. Flag inaccessible
      evidence explicitly. Draft the job and identify skills needed now.
- [ ] **02 Codex** · Address the BOM mismatch, U2 supply bridge and C13/C31
      overlaps on a separate proposed design branch. Review the local trial
      if available. Include source, generated files, regression tests and a short delta.
      Preserve the baseline. A reviewer can also be hired to assess the original
      with these defects explicitly in scope.
- [ ] **03 Claude + Codex** · Compare the versions. Recommend one for review,
      record the decision and freeze the full commit, file hashes, scope and
      response sheet. Confirm the recipient can open that exact version. Never
      mix the public board with the trial schematic or reports.

## 2 · Commission a design review

- [ ] **04 Claude** · Adapt the [post, messages and contract draft](reviews/HIRING.md).
      Propose reviewer coverage, bid currency, budget and timing for the owner.
      Get approval for the actual posting or outreach and any private attachments.
- [ ] **05 Claude** · Compare qualified bids against the same scope. Check sample
      work, independence, exclusions, revision rounds, fees and turnaround.
      Show the owner the best complete option and any uncovered skills.
- [ ] **06 Owner** · Choose the reviewer or team and explicitly authorize defined
      work, access, fee cap, written terms and milestones. Record who covers each
      ID, including supplier responses and final independent recheck.
- [ ] **07 Claude** · Issue the approved brief and frozen inputs within that
      authority. Obtain written hash acknowledgement. Request fabrication and
      assembly feasibility in parallel where authorized. Price lab work separately.

## 3 · Review, fix and verify

Use the [numbered scope](reviews/SCOPE.md). Each box needs a human decision on
the final candidate and traceable evidence. A single qualified engineer can
cover several areas. The fabricator and assembler must confirm their processes.
Start 14–17 alongside these reviews. The final checks in 12 and 13 depend on
the supplier preview and test plan. Resolve the findings before 18.

- [ ] **08 Power** · P01–P07, including host-free startup, shutdown and temperatures.
- [ ] **09 RF** · R01–R07, including all switch states, four bands and oscillator.
- [ ] **10 Impedance** · Z01–Z04, including the chosen factory's layer stack and returns.
- [ ] **11 Parts** · B01–B05, including reconciled exports and an orderable exact list.
- [ ] **12 Mechanical and assembly** · M01–M07, including drilled pads, paste and fit.
- [ ] **13 Independent review** · I01–I06, including cross-checks, test limits,
      residual risks and a signed recommendation on the final design.
- [ ] **14 Claude** · Audit each delivery as it arrives. Return missing work by ID.
      Keep report acceptance, open technical issues and purchase approval separate.
- [ ] **15 Codex → Claude → engineer** · Reproduce findings, fix in a separate
      branch, regenerate, rerun checks and review the diff. Get affected reviewers
      and suppliers to recheck revisions. Repeat 08–15 until closed. A major
      redesign goes back to 02.

## 4 · Prepare a five-unit order

- [ ] **16 Codex + suppliers** · Prepare private review plots for manufacturing
      feedback as needed during 08–15. Freeze final copper, mask, paste, legends,
      outline, plated and non-plated drills, stackup, fabrication notes, assembly
      drawings, approved BOM, placement CSV, loose items and programming files.
      Record hashes and inspect the plotted layers and supplier placement preview
      against the approved board. Reopen affected reviews after any change.
- [ ] **17 Claude + technician** · Agree source and cable models, runtime,
      environmental range, numerical limits, sample counts and failure actions
      in the [bench plan](reviews/BENCH.md). Get a first-unit hold and a price
      for one plus four, or explain the consequences of a five-at-once build.
      Confirm who configures the bridge, flashes firmware and tests each board.
- [ ] **18 Claude + Codex** · Check the final written quote, stock dates, lead
      time, substitutions, assembly and test costs, shipping and total. Reconcile
      all six signed decisions with the [review ledger](hardware/preorder-reviews.json).
      Run fresh preflight and compare its inputs to the approved files.
- [ ] **19 Owner** · Approve a specific supplier, package hash, quantity, total,
      test plan and first-article hold in writing. A quote or clean preflight
      grants no authority to order. Pause on any supplier deviation.

## 5 · Prove one board, then finish the batch

- [ ] **20 Technician** · Photograph and inspect board 01, check shorts, perform
      current-limited power-up, configure the USB bridge with J4 open, verify
      AUTO and flash diagnostics. Test EXT on the actual wall supply and bank.
      Save scope captures, thermal data, oscillator results and boot logs.
- [ ] **21 Codex + Claude + RF engineer** · Prepare and review a separate
      receive-only test image before the lab session. Specify how to select
      a band and observe reception while running without a host. Verify fault behavior,
      switch timing, idle, calibration and packet logging on hardware. The
      existing diagnostic image cannot receive a packet.
- [ ] **22 Lab** · Measure matching, loss, isolation and reception at **each**
      frequency. Preserve an original reference population during tuning.
      Record every change, repeat affected tests including both shared-band
      settings, and update the design if required.
- [ ] **23 Claude + Codex → owner** · Audit the first-unit evidence and report
      failures or gaps. Obtain the agreed release for the remaining four only
      on a passing configuration. If already assembled, quarantine the batch
      until disposition. Document rework or return to 02 for a respin.
- [ ] **24 Technician + Claude** · Complete the five serial records. Deliver
      tested settings, supported sources and antennas, final jumper position,
      labeled connection instructions, flash/recovery steps, firmware, logs and
      as-built revision. Close only when all five pass the agreed tests.

## Later decisions

- [ ] Define the everyday control interface, optional Wi-Fi/Bluetooth and
      logging. Retest current, radio interference and power-bank runtime.
- [ ] For transmit, separately approve intended regions, antennas, power,
      controlled conducted testing, spectrum, harmonics and operating limits.
- [ ] If pursuing sales, revisit design ownership and third-party rights,
      markets, compliance, enclosure, labeling, production tests, yield, supply,
      cost, support and warranty. No commercial release is planned here.
