# Hiring kit

**Drafts only.** Nothing here has been posted, sent, signed or ordered. Claude rewrote this
on 2026-12-24 around the [12-check assignment](claude/A3-REVIEW.md#which-of-the-36-checks-to-buy).
Fee limits, scoring answers, names and bids stay in the owner's private records, because
this repository is public and candidates will read it.

## Who to hire

One engineer with sub-GHz layout experience, on a small fixed price, for one review and one
recheck. Do not hire a lab, a technician or a second reviewer now. The factory normally
answers its own process questions when it quotes. Post only after Codex freezes A4
([CL-04](ISSUES.md)), so you do not pay for findings already on the list.

| Option | Use it when |
|---|---|
| **One engineer, 12 checks, fixed price (recommended)** | You want one experienced human to look before the first two boards |
| Free peer review on a hardware forum, then build two | You accept slower, uneven feedback. A public post still needs your approval |
| One engineer for all 36 checks plus a lab | You plan to sell the board |

## Job posting

**Title:** Fixed-price review of a small ESP32 + CC1101 board (KiCad 10, sub-GHz RF)

> I'm building a few boards for my own use and want an experienced engineer to look at the
> design before I order the first two.
>
> It's a 90 × 36 mm four-layer board with an ESP32-WROOM-32E, a CC1101 radio, two PE42442 RF
> switches with three matching paths, one SMA, USB-C and a 3.3 V buck. It receives on 315,
> 433, 868 and 915 MHz, one band at a time, and runs from a USB charger or power bank.
>
> The design was drawn with heavy use of AI tools, and automated checks are clean. No human
> engineer has reviewed it and no board has been built. That is why I'm asking.
>
> **What I need**
> - Open the KiCad files and check 12 listed items: power-up, buck, ESP32 boot, CC1101
>   supplies and crystal, balun, RF switch logic, matching, and assembly risks around the
>   small pads.
> - Tell me what would stop these boards working, and how you would fix it.
> - Give a one-page answer: build, fix first, or stop. "Stop" is a perfectly good answer.
> - Recheck one corrected revision.
>
> **What I don't need:** a redesign, impedance reports, certification, lab work or a repeat of
> the issues already listed in the repository.
>
> **To apply**, please answer the five screening questions, quote a fixed price for the
> review and the recheck separately, and give your turnaround. The person who applies should be
> the person who does the work.
>
> Project: https://github.com/bdini13/esp32-cc1101-multiband

## Screening questions

1. Describe a sub-GHz board you personally laid out or reviewed that was then built. What did
   you measure, and what did you have to change?
2. The radio answers over SPI but barely receives on one band. What do you check first, and in
   what order?
3. Automated electrical and design-rule checks pass with zero errors. Name three faults they
   would still miss on a board like this.
4. The CC1101 needs a particular load impedance, and our balun is a fixed 50 to 100 Ω part. How
   would you judge whether the match is good enough before any board exists?
5. Who will do this work, which parts would you use AI tools for, and is there any item on the list
   you would not feel comfortable signing your name to?

Ask everyone the same five. Reject anyone who will not name the person doing the work, cannot open KiCad 10
files, or offers only an ERC/DRC report.

## Direct message

> Hi [name], I saw your work on [specific project]. I have a small personal board, an
> ESP32 with a CC1101 covering four sub-GHz bands, and I'd like an experienced engineer to
> review it before I order the first two. It's 12 specific checks and a recheck of one revision,
> fixed price. The files are public: [link to frozen commit].
>
> If it interests you, could you send a price for each part, your turnaround and one
> comparable board you've worked on? No need to start anything yet. Thanks, [owner]

## Agreement

> **Template, not legal advice.** Fields in [brackets] need the owner's choice. If you hire through a
> platform, its contract applies too. Check which one wins if they conflict.

**1. Parties.** [Owner's legal name] ("Owner") and [engineer's legal name] ("Engineer"), effective
[date]. The Engineer does the work personally. Subcontracting needs the Owner's written consent.

**2. Work.** The Engineer reviews commit [40-character hash] of the project repository
("Candidate") against these items in `reviews/SCOPE.md`: P02, P04, P06, R01, R03, R04, R05, R06,
M03, M04, I01 and I06.

**3. Milestones and price.**

| | Deliverable | Due | Fixed price |
|---|---|---|---|
| 1 | Review of the Candidate | [7] days after written receipt of files | [amount, currency] |
| 2 | Recheck of one corrected revision, limited to the 12 items and changed areas | [4] days after receipt | [amount, currency] |
| 3 | Optional help with first boards, only if the Owner asks in writing | As agreed | [hourly rate], capped at [hours] |

These prices are the total. Expenses and extra work need written approval first. The Owner may skip
milestones 2 and 3 at no cost.

**4. Acceptance.** Exhibit A decides whether a milestone is complete. The Owner accepts it or lists what is
missing within [5] business days. The Engineer has [5] business days to supply it. Payment never depends on a
favorable verdict. A supported recommendation to stop is complete work.

**5. Payment.** Within [7] days of acceptance, or as the platform's milestone rules provide.

**6. Independence.** The Engineer discloses any interest in a supplier of parts or boards. If the Engineer
edits design files, someone else must check those edits.

**7. AI tools.** Allowed for assistance if disclosed. The Engineer personally verifies and stands behind each
conclusion. [The Engineer will not upload non-public material to an AI service without consent.]

**8. Rights.** The Owner gives the Engineer permission to use the project files for this paid work, notwithstanding
the repository's review license. On payment, the Engineer assigns the deliverables to the Owner, except the
Engineer's pre-existing tools, which the Owner may use as part of the deliverables. The Owner may publish
the technical findings. Using the Engineer's name publicly needs the Engineer's consent.

**9. Confidentiality.** Prices, messages and anything marked private stay private. Files already public are
not confidential.

**10. Limits.** The Engineer gives professional opinions with reasonable care and does not guarantee that a prototype
will work. Neither party orders boards, buys parts, contacts suppliers, transmits or changes the repository
on the other's behalf. [Liability is limited to the fees paid, except for willful misconduct or breach of
confidentiality.]

**11. Ending it.** Either party may stop with written notice. The Owner pays for completed milestones
and [a fair share of] work delivered so far.

**12. General.** Independent contractor. Changes in writing. Governing law: [state]. Signed: [names, dates].

### Exhibit A · Acceptance criteria

A milestone is complete when all of these are true. Claude checks 1–6 and the Owner decides.

1. The report names the reviewer, the date and the exact commit, and the file hashes match the Candidate.
2. The returned CSV has all 12 rows and `reviews/packet.py --check` exits 0 or 2. Exit 2 only means
   some rows say FIX, OPEN or NA.
3. Every row, including each PASS, points to its own evidence: a datasheet page, a calculation or a board
   location. "Looks fine" or an ERC/DRC screenshot alone does not count.
4. Every FIX gives the part and location, what goes wrong, how likely it is, the smallest fix, and
   how to confirm it.
5. The report shows the reviewer's own trace of these four: both RF switches in all three band settings, the crystal load
   calculation, the matching network at four frequencies, and power-up from a charger with no computer.
6. A one-page conclusion says **build two**, **fix first** or **stop**, lists what only a real board can
   show, and is signed by the reviewer.
7. The Engineer answers one round of written questions within [3] business days.

For milestone 2, the report also closes or reopens every earlier FIX by number and names any new problem.

## Factory quote request

> Hi, could you quote this board? It's a quote only, please don't order parts or make tooling yet.
>
> Two assembled units of [frozen A4 package], and separately three more of the same design later. Four
> layers, 90 × 36 mm, 1.6 mm, ENIG, your standard 7628 stackup, no impedance control, ordinary open or
> tented vias. The parts list has [94] placements per board, with through-hole on [J2]. A module
> antenna hangs 6.45 mm past the long edge, so please say how you would panel it.
>
> Please confirm part stock, any substitutions, holes near pads, small-pad solder paste and
> part rotation, and send a placement preview. Itemize boards, assembly, parts, shipping and US duty.

## Follow-up for missing work

> Thanks for the report. Items [IDs] are complete. For [ID], the agreement asks for [evidence], and I could
> only find [what was supplied]. Could you add it, or tell me why it isn't possible and whether that changes
> your conclusion? If this would cost extra, please tell me before starting.
