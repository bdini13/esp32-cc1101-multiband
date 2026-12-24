# How Claude and Codex evaluate a return

Keep three decisions separate. **Was the contracted work delivered?** A
thorough report recommending a stop can satisfy the job. **Is the design
ready for a controlled prototype?** This needs engineering and supplier
evidence. **May anyone spend money or build?** That requires a specific
owner decision. Bench results are recorded only after actual testing.

## Issue and receive a worksheet

Use [the blank CSV](response.csv) for all 36 items at the [public baseline](BASELINE.md).
For a different commit or smaller assignment, generate a fresh sheet from
the frozen review kit in a git clone with Python 3.9+. Keep one copy and send
a duplicate with [the full scope](SCOPE.md). Attach the approved assignment,
candidate hashes, scope and any supplier document IDs to the engagement.

```sh
candidate=c376e52b40bca0a3dd3e7e043d306d257273e0f8
mkdir -p tmp
python3 reviews/packet.py --commit "$candidate" > tmp/assigned.csv
python3 reviews/packet.py --commit "$candidate" --check tmp/returned.csv
```

For a partial assignment, append the same list such as `--ids Z01 Z02 Z03 Z04`
to both commands. Use the owner-approved candidate and ID list, never values
inferred from the return. Keep the original scope file byte-for-byte, including
line endings. Run against its saved version if this branch has advanced.
Use private durable storage for originals, with ignored `tmp/` for local copies.

**Instructions for the reviewer** · Leave the first five fields unchanged.
Supply the name or agreed alias, ISO date (YYYY-MM-DD), status, evidence file
and location, technical reasoning, required action and recheck method for
every row. Use UTF-8 CSV with the same headers. Quote fields containing commas.
For a pass, describe what must remain unchanged and what would trigger retest.
Attach calculations and the other [contracted deliverables](SCOPE.md).

| Status | Meaning | Treatment |
|---|---|---|
| PASS | Explicitly supported within the assigned scope | Verify the evidence and its limits |
| FIX | A defect needs a change | Create a finding and request independent recheck |
| OPEN | Input, test definition or response is missing | Name the dependency, owner and next action |
| NA | Reviewer claims the item does not apply | Require written rationale and explicit human disposition |

The checker compares IDs, duplicates, candidate commit, scope digest, fixed
columns, dates and required fields. Exit 1 indicates a malformed or incomplete
return. Exit 2 indicates a structurally complete return with FIX, OPEN or NA.
Exit 0 means all assigned rows say PASS. **No exit code verifies authorship,
evidence, engineering quality, all-team coverage or permission to order.**
The checker reads the frozen candidate's six ledger IDs and never writes them. Run
`python3 reviews/test_packet.py` to verify the template and rejection cases.
A shallow clone needs the frozen commit in its local history.

## Audit the evidence

1. **Claude** · Save the original message, report and attachments, receipt date
   and hashes privately. Check authorship, role, independence, signature,
   scope version, PCB and schematic hashes and any supplier package hash
   against the issued packet. Quarantine mismatches. Do not carry approvals
   between similarly named layouts.
2. **Claude** · Run the worksheet check, then open every cited page, drawing,
   raw file, formula and supplier answer. Check units, operating conditions,
   revision, numerical margins and coverage of every sub-question. A generic
   PDF, stock screenshot without date, estimated RF result labeled measured,
   or PASS with no specific evidence needs follow-up. Identify any unsupported
   assumptions or conflicts of interest.
3. **Codex** · Independently reproduce the key calculations, check referenced
   CAD geometry and component pinouts, run [fresh verification](../docs/04-verification-plan.md)
   and compare consumed files and outputs. Check scripts before use. Identify
   what could only be measured by a supplier or technician. Return disagreements
   to the reviewer with the exact conflicting evidence.
4. **Claude** · Combine all assignments by ID. Retain both responses when an
   engineer and a supplier cover the same ID. Identify contradictions and gaps
   against all 36 items. Map each issue to the log below, request corrections
   using the [follow-up draft](HIRING.md), and give the owner a decision memo.
5. **Codex → Claude → reviewer** · Fix issues in a traceable revision, regenerate,
   compare hashes, re-test and send a change list. Get a dated disposition on
   the new files from the relevant humans. Require written confirmation even
   for unchanged areas carried forward. Escalate unresolved disagreements to
   a second qualified reviewer. Keep the affected gate pending.

### Finding log · one row per issue

| Issue / scope IDs | Severity | File, pins, location and evidence | Failure and consequence | Proposed fix / owner | New commit / test | Independent recheck, date and state |
|---|---|---|---|---|---|---|
| [ID] | | | | | | |

- **Blocker** · Risk of damage, unusable power or radio, wrong population,
  infeasible process or wrong revision. Stop the affected release.
- **Major** · Likely functional, yield or test failure. Resolve before release
  or get a documented qualified decision reducing it to a bounded bench risk.
- **Minor** · Low-impact issue. Require an owner, due milestone and disposition.
- **Observation** · Improvement or hypothesis needing evidence. Escalate if it
  could affect the release. Missing mandatory evidence always leaves a gate open.

Keep the original, correction, linked evidence and dated closure. Do not silently
downgrade severity. Physical questions such as measured sensitivity can remain
for the bench when the engineer accepts a defined experiment and stop rule.

### Decision memo · Claude prepares, owner decides

```text
Candidate, scope and package hashes / reviewer identities and roles
Assignment coverage by ID / missing, conflicting or stale evidence
Delivery decision proposed     accept / return for specified corrections
Engineering recommendation     hold / revise and recheck / controlled prototype
Open blockers and major issues / owners / next evidence due
Per-gate status and source     power, rf, impedance, parts, mechanical, independent
Reproduced results / limitations / residual bench risks and stop rules
Cost to next milestone / options / exclusions / time-sensitive quote items
Exact decision requested / owner response and date / what remains unauthorized
```

## From a report to a review decision

For each category in [the ledger](../hardware/preorder-reviews.json), retain
the exact candidate, scope and release hashes, named reviewer, date, actual
signed recommendation, supplier responses, closure table, accepted residual
risks and owner acknowledgement. Require every assigned sub-question to have
a supported decision, no unresolved release blockers or major defects and
the applicable supplier confirmations. A factory quote alone cannot close RF
or independent review. All six categories start pending.

Only record `approved` after explicit human sign-off and owner-authorized
transcription. Use a consented reviewer identifier and stable evidence
reference backed by the private originals. Never publish signatures, addresses,
supplier messages, contracts or private file paths. Keep sign-off changes in
a separate commit. The ledger itself is a preflight input, so distinguish the
reviewed design commit from the later recording commit and verify the design
inputs are identical. Regenerate preflight after recording decisions.

Preflight only checks status and nonempty reviewer and evidence fields for
each unique required ID. It cannot detect expired evidence. Reopen affected
gates for design, BOM, firmware, tool-generated output, factory process,
stackup, supplier or test-plan changes. Refresh stock and quote validity at
order time. Require the independent reviewer to reconcile the final package
again. Never use an older green report to authorize a new build.
