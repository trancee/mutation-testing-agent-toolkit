---
Type: task
Status: resolved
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

- [x] `scripts/test-adapter-parity.py` has a failing case for each mutation listed under Problem, and for an option present in one adapter only.

## Comments

- 2026-11-29 — Resolved on `fix/agent-contract-guidance`. `check-mutation-agent-contracts.py` now parses every
  `/mutation-testing setup [project path] ...` synopsis in both skills, both `AGENT-USAGE.md` guides (none currently
  carry one, so they are optional), `docs/reference/mutation-testing-command.md` and `docs/how-to/use-with-copilot.md`.
  Each synopsis must equal the `bootstrap.sh install` options minus `--kotlin-version`/`--print-snippet`, so the
  adapters also match each other; installer-only options in a synopsis are reported. Both skills, both guides and the
  command reference must state `--gated` requires `--kmp` and `--robolectric` requires `--junit4` (as enforced by
  `.mutation-testing/bootstrap-mutation-testing.sh`); negated wording fails. Gated hand-off regexes are bounded to one
  line or statement. New parity tokens: `STALE_EQUIVALENT`, `.mutation-testing/equivalents.json`, `--modules`,
  `--module :mutation` (`-Pmutflow` already present); both skills and the root guide now document the equivalents file
  and `STALE_EQUIVALENT`. `test-adapter-parity.py` fails for: `--gated` removed from a synopsis but kept in prose,
  installer-only options added to a synopsis, `--gated` "does not need `--kmp`" (and `--robolectric` negation), a
  paragraph-spanning hand-off, and `--offline` added to one adapter's synopsis only. All listed gates pass.
