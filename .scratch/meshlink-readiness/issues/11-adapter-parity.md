---
Type: task
Status: resolved
Blocked by: 02, 06
---

## Problem

Tickets 02–09 add installer flags, a results field and agent rules. The OMP and Copilot adapters have drifted
before (see `.scratch/documentation-audit-findings.md`).

## Behaviour

- `scripts/check-mutation-agent-contracts.py` checks the supported setup options, root-installer-only options,
  gated execution and schema 3 field names across both skills and both agent usage guides. The Copilot metadata
  checker continues to validate the native agent profiles.
- `/mutation-testing setup` accepts `--gated` with `--kmp`; for a gated module, both reviewers pass `-Pmutflow`
  to their executor, and both executors include it in the Gradle invocation.
- `--kotlin-version` and `--print-snippet` are root installer options, not skill setup options.
- Schema 3 uses `executionGaps[].type` and `mutations[].classification`; `aggregate` is not an implemented
  installer command. Ticket 07 remains an owner decision.

## Acceptance

- [x] Removing `--gated` from the Copilot skill makes the checker exit nonzero; restoring it makes it pass.
- [x] `scripts/test-adapter-parity.py` checks every required option and field in both adapters and guides, the
  installer-only distinction, and gated reviewer/executor handoff.

## Comments

The checker verifies static contracts and installed-file consistency, not live client delegation.

Audit 2026-11-29: the check matches tokens anywhere in a file and does not compare the two adapters with each other. Ticket 07 has since added `bootstrap.sh aggregate`. Follow-up: ticket 18.
