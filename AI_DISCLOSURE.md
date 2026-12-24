# AI-assisted development disclosure

This project is directed by Bobby Dini and developed with substantial assistance
from OpenAI Codex. AI assisted with research, design-generation code, schematic
capture, local footprints, layout iterations, routing tools, bring-up firmware,
documentation and automated review.

The owner supplied goals and design preferences. That direction is not a
completed independent engineering review. An AI assistant or software check
is not a substitute for a qualified electrical/RF engineer, fabricator review,
physical measurements or compliance assessment.

The [project workflow](CLAUDE.md) assigns review coordination and evidence
auditing to Claude and implementation and reproducibility checks to Codex.
Those assignments describe planned work. Attribute actual contributions in
each handoff. Human reviewers and suppliers remain responsible for their
own signed findings.

## What the evidence means

- ERC/DRC reports describe configured checks at a recorded revision. They do
  not certify radio behavior, safety or manufacturability.
- Scripted checks cover selected properties, not every possible failure mode.
- KiCad renders/exports show saved design files, not working hardware, and
  may omit components with missing 3D models.
- Manufacturer reference images are attributed, not AI-created project assets.
- Partial routing is experimental and not approved for ordering.
- No physical unit or measured four-band result exists at the A3 review checkpoint.

Before fabrication or sale, independently review pin mappings, footprints,
power/thermal budgets, USB/RF layout, source licenses and compliance. Record
measurements and failures, not just successful tool output. AI assistance does
not establish ownership of third-party material or assure copyrightability of
any particular output.

Issue reports with reproducible evidence and manufacturer references are welcome.
Disclose substantial AI assistance in proposed changes. Do not submit third-party
material without appropriate permission. Contribution licensing must be agreed
before substantive outside contributions are merged; no rights assignment or
contributor license agreement is implied.
