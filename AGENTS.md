# Codex engineering handoff

Read [the shared project brief](CLAUDE.md), [roadmap](ROADMAP.md) and
[baseline](reviews/BASELINE.md) first. The brief's shared rules and handoff
format apply to both assistants. Claude coordinates contractor work and
audits returns. Codex owns reproducibility, implementation and testing.

1. Confirm the exact design revision before making claims. Inspect the actual
   routed board, its matching project, the schematic, library files, generator
   and firmware. Distinguish historical snapshots from new evidence.
2. For a finding, record its scope ID, location, impact and reproduction.
   Independently check the reviewer's evidence. Explain any disagreement and
   obtain human disposition of unresolved hardware questions.
3. Keep fixes separate from review-only changes. Follow [REBUILD](hardware/REBUILD.md).
   Update the generating source and regenerate affected outputs. Preserve the
   approved reference, explain any manual edits and check regeneration drift.
   Add a regression check for each reproducible failure where practical.
4. Use [the verification plan](docs/04-verification-plan.md). Report the actual
   command results and any missing tools. Keep fabrication exports, contractor
   material and logs private. Check the staged diff and publication checks.
5. Give Claude the change list, hashes, tests, residual risks and IDs requiring
   re-review. Never clear a human review based on AI or tool output. Never
   manufacture from the placement seed, routing checkpoints or a trial patch.
