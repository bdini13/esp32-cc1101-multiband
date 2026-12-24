# Hiring and contact kit

**Drafts for Claude to adapt.** The owner has requested a plan. No messages,
postings, agreements or orders have been sent. Replace bracketed fields from
approved decisions. Keep rates, identities, quotes and signed terms private.

## Buy the work in this order

1. Seek **one independent electrical engineer with sub-GHz RF layout
   experience** who can lead the review and recheck. If a candidate lacks
   switching-power or matching expertise, split those tasks between specialists.
   Price a short initial blocker review before detailed design work.
2. Ask the prospective board factory and assembler for **written feasibility
   and cost** on their process. They cover factory-specific parts of Z, B and M.
   The engineer must still evaluate those answers. Reserve the final independent
   decision until those answers and the corrected files exist.
3. Quote physical bring-up and RF testing separately. A single provider may
   have both services. Agree on the test method before accepting a build quote.

Record the [assigned checks](SCOPE.md) by ID in each agreement. A final
gate may need evidence from two parties. Include a coordinating lead and
a separate verifier for any work that lead implements.

### Suggested assignment to price

| Provider | Starting assignment | When to request an update |
|---|---|---|
| Independent EE/RF lead | P01–P07, R01–R07 and I01–I06. Review Z, B and M answers for I04. | After fixes and receipt of the final supplier package |
| Fabricator | Z01–Z04, M02–M04 and the fabrication portion of M07 | Actual stack, panel, drills or artwork change |
| Assembler with buyer | B01–B05, M01–M07 with the fabricator | Every parts, stencil, placement, package or process change |
| Technician or lab | Help define P07, R07 and I05. Quote [physical work](BENCH.md) separately. | Before build and after any test limit, fixture or tuning change |

The lead also checks the engineering decisions in B03 and B05. Confirm
individual responsibilities and any exclusions before accepting a quote.

## Public job post

**Title** · Independent KiCad 10 electrical and RF review for ESP32 + CC1101
four-band prototype

> I'm building five personal prototypes that replace a development board,
> separate radio module and jumper wires with one assembled PCB. I need an
> experienced engineer to review the routed design before I pay for a build.
> The 90 × 36 mm four-layer board has an ESP32-WROOM-32E, CC1101, two PE42442
> switches, three matching paths, one SMA, USB-C, CP2102N and a 3.3 V buck.
> It must boot from a regulated 5 V wall charger or power bank. It will receive
> on 315, 433, 868 and 915 MHz, one band at a time.
>
> Please inspect the native KiCad files, independently trace the circuit and
> layout, verify switch logic, matching, oscillator, power sequencing, USB,
> impedance, drilled pads and assembly risks. I will request written answers
> from the factory. I need you to identify missing evidence and reconcile the
> factory's answers with the design. Clean software checks alone are insufficient.
>
> Deliver a marked schematic and layout, calculations with references, an
> itemized findings table, proposed fixes and a first-board test plan. Return
> a dated recommendation tied to the exact file hashes. A well-supported
> recommendation to stop is a valid result. Please quote initial review,
> review of one corrected revision, optional design edits and optional lab
> work separately. No board order, transmit testing or certification is included.
>
> Public project for evaluation · https://github.com/bdini13/esp32-cc1101-multiband
>
> Please include a relevant example you can share, your individual role,
> KiCad version, experience with measured sub-GHz designs, what you can
> personally cover, any specialist gaps, deliverables, cost, availability,
> turnaround and recheck terms. I will provide the exact revision and
> numbered scope before work starts.

## Direct contact

**Subject** · Availability for an independent four-band CC1101 PCB review

> Hi [name], your work on [specific verified example] looks relevant to a
> five-unit personal project. Could you independently review the attached
> scope [IDs and version] for a KiCad 10 ESP32 + CC1101 board? I need a clear
> recommendation on what to fix before assembly and how to verify four-band
> reception and host-free USB power on the first board.
>
> Please identify your own responsibilities, any outside help or conflicts,
> the inputs you need, and which answers depend on the factory or a lab.
> Please quote in [currency] for the initial audit, a corrected-revision
> recheck and optional implementation or lab services separately. Include
> turnaround, exclusions and an example of a redacted review or test report.
> This is a request for a proposal only. Please wait for written engagement
> before beginning paid work or sharing files. Thanks, [owner].

## Screening and comparison

Ask candidates for a short explanation of their approach. Avoid requesting
a complete design solution as unpaid screening work.

| Ask | Evidence of a strong fit |
|---|---|
| Which recent board did you personally review, build or measure? | Attributable role, KiCad sample, comparable RF work, measured outcome and a correction |
| How would you separate chip communication from four-band performance? | Calibrated receive source, known packets, levels at the board, separate tests at 868 and 915, instrument limits |
| How would you check a host-free start and power removal? | Distinguishes J4 modes, timing, load limits, reverse current, cold boot and power-bank timeout |
| What would a clean design-rule check miss here? | Return paths, pad-edge drills, paste, actual stackup, rotation conventions and BOM parity |
| How do you handle edits, AI use and a second opinion? | Named human authorship, independent recheck, version control, primary sources and clear limits on disclosure |

Reject a bid for independent sign-off if the reviewer cannot identify who
does the work, cannot inspect native files, would approve their own edits,
offers only automated checks or refuses versioned evidence. Keep qualified
specialists in consideration for narrower roles. Explain unfilled scope.

Score **complete teams** against the same requested work. Suggested weights
are 30 RF and measurements, 20 power/USB, 15 KiCad and manufacturing,
20 evidence and independent recheck, 15 total cost and delivery. For each
category give 0 for missing, half for partial, full for demonstrated, and
cite the bid or sample. Flag unknowns and seek clarification. The score
supports an owner choice. It never awards work.

| Option | Assigned IDs and gaps | Evidence / conflicts | Audit + recheck | Extras / cap / currency | Dates | Score /100 | Recommendation |
|---|---|---|---|---|---|---|---|
| [alias] | | | | | | | |

Compare total cost to reach the same milestone. Include platform fees, taxes,
test equipment, shipping and follow-up. Keep optional redesign and physical
work separate. Present a preferred bid, fallback and the cost of remaining gaps.

## Draft engagement terms

For the owner and provider to agree before paid work. Attach the frozen
[scope](SCOPE.md), [return requirements](ACCEPTANCE.md) and assignment sheet.

| Term | Fill in or agree |
|---|---|
| Parties and authority | [Owner], [provider], [named responsible engineer], [platform], [effective date], [authorized contacts] |
| Inputs | [Full commit, PCB/SCH/archive and scope hashes], [file list], [IDs per person], [explicit exclusions and dependencies]. Start after written receipt and access confirmation. |
| Milestone 1 | [Price and due date] for early blockers, missing files, specialist gaps and factory questions. Pause before extra work. |
| Milestone 2 | [Price and due date] for the full assigned review, evidence, recommendations, findings register and proposed acceptance limits. |
| Milestone 3 | [Price, dates, number of rounds and revision size] for corrected-file recheck, supplier reconciliation, closure register and signed recommendation. Specify who verifies edits independently. |
| Acceptance | [Owner review window] and [correction period] for missing contracted work. Complete, supported adverse findings qualify for acceptance. Record unresolved disagreements. No payment depends on a favorable technical verdict. |
| Payment | [Fixed price or rate and hours cap], [currency, fees, expenses, taxes, payment dates and platform method]. No out-of-scope charges or purchases without a written change order. |
| Rights and privacy | Specify allowed private evaluation, edits, tools, subcontractors and onward sharing. Agree who owns or may use, change, publish and supply deliverables for this build, including editable source and third-party dependencies. Agree approved AI services, confidentiality, retention and deletion. Keep notices. |
| Changes and exit | Define [change approval], [cancellation, handover, payment for completed work, dispute process and applicable platform terms]. Return original evidence and work in progress as agreed. |
| Exclusions | No manufacture, purchasing, subcontracting, public redistribution, firmware deployment, transmission, certification or physical tests unless specifically authorized in writing. |
| Approval | [Owner and provider acceptance, scope version, date and private record reference] |

Check the [project license](../LICENSE) and [third-party notices](../THIRD_PARTY_NOTICES.md).
Document the owner's specific permission for paid review, corrections and any
later supplier use. Keep the scope of those permissions explicit.

## Fabricator and assembler inquiry

**Subject** · Feasibility and itemized estimate only, five four-layer ESP32 boards

> Please review [revision, hashes, drawings] for a quote only. No purchase,
> changes, substitutions, tooling or production are authorized. Please answer
> Z01–Z04, B01–B05 and M01–M07 in the attached scope for your processes.
> Identify which answers require your partner or final fabrication plots.
>
> Confirm the 90 × 36 mm, nominal 1.6 mm ENIG stack, 50 Ω RF and 90 Ω USB,
> actual geometry, reference planes and factory tolerances. Confirm filled
> and copper-capped C21/U5 holes, thermal holes at U1/U2, adjacent drill
> edges, paste and X-ray controls. Return panel and placement previews,
> including antenna overhang, Y1 rotation, balun pin 1, USB shell and SMA.
>
> Quote from the reconciled list [version]. The baseline estimate is 94
> fitted positions per board plus a loose shunt. Flag every discrepancy
> before quoting parts. List exact sources, stock, minimums, losses and lead
> times. Separate fabrication, engineering, tooling, stencil, components,
> placement, through-hole work, inspection, programming, test, freight and
> other charges. State currency and quote validity.
>
> Can you assemble one first and hold the other four pending a written
> decision? If all five must be assembled together, quote that option and
> the first-unit inspection hold. Can you configure and read back the CP2102N
> with J4 open, program the ESP32 on AUTO, and verify EXT with a standalone
> regulated 5 V supply? Identify any services we need to arrange elsewhere.

## Optional lab inquiry

> Please quote the attached [bench plan version] separately for one full
> characterization and five serial-numbered screens. Include instruments,
> calibration, fixtures, accessible reference planes, proposed numeric
> pass/fail criteria, rework and retest costs. Cover both standalone sources,
> USB programming, thermal and oscillator behavior, calibrated matching,
> isolation and conducted receive tests at 315, 433, 868 and 915 MHz.
> Identify any receive firmware you need and who would provide it. Return
> original traces, packet logs and a signed result per board. No transmit
> testing, destructive changes or work may begin without specific approval.

## Missing work or recheck

> Thanks for [report and revision]. We have [accepted evidence IDs]. For
> [specific IDs], the scope calls for [deliverable]. We found [precise
> omission or conflicting observation, file/page]. Please provide [specific
> evidence] or explain the limitation and state whether it changes your
> recommendation. For [new revision and hashes], please retest [IDs], list
> affected dependencies and return the dated closure table under [agreed
> milestone]. Please identify any proposed extra work before incurring cost.
