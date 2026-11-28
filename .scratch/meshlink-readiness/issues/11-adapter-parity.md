---
Type: task
Status: ready-for-agent
Blocked by: 02, 06
---

## Problem

Tickets 02–09 add installer flags, a results field and agent rules. The OMP and Copilot adapters have drifted
before (see `.scratch/documentation-audit-findings.md`).

## Behaviour

- `scripts/check-mutation-agent-contracts.py` and `scripts/check-copilot-agent-profiles.py` check every new
  flag (`--kotlin-version`, `--print-snippet`, `--gated`, `--robolectric`, `aggregate`) and every new results field
  (`executionGaps[].kind`, `classification`, `abortedRun`). Each one must be named in both adapters' skill text and in `AGENT-USAGE.md`.
- `/mutation-testing` accepts `--gated` and passes `-Pmutflow` to the executor.

## Acceptance

- [ ] Removing one new flag from the Copilot skill text makes the check fail; restoring it makes it pass.

## Comments
