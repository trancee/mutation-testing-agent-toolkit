---
Type: task
Status: ready-for-agent
Blocked by: 11
---

## Problem

`scripts/check-mutation-agent-contracts.py` accepts a parity token anywhere in a file. It compares each surface with a
fixed list, not the adapters with each other. Consequences:

- Removing `--gated` from the setup synopsis passes the check.
- Adding the installer-only options `--kotlin-version` and `--print-snippet` to the synopsis passes the check.
- Saying `--gated` "does not need `--kmp`" passes the check.

The gated hand-off regexes span paragraphs.

## Behaviour

- **Synopsis parsing:** parse the `/mutation-testing setup [...]` synopsis in every surface, including `docs/reference/mutation-testing-command.md`.
- **Option-set checks:**
  - All synopses must have the same option set.
  - The set must exclude `--kotlin-version` and `--print-snippet`.
- **Dependency rules:** require `--gated` → `--kmp` and `--robolectric` → `--junit4`.
- **Hand-off regexes:** must match within a bounded span.
- **New tokens:** `STALE_EQUIVALENT`, `.mutation-testing/equivalents.json`, `--modules` and the aggregate hand-off (`--module :mutation`, `-Pmutflow`).

## Acceptance

- [ ] `scripts/test-adapter-parity.py` has a failing case for each mutation listed under Problem, and for an option present in one adapter only.

## Comments
