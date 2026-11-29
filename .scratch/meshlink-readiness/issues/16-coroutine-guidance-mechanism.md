---
Type: docs
Status: resolved
Blocked by: 08
---

## Problem

In mutflow 1.7.1, only the `MutFlow.underTest` entry looks up the session by thread (`MutFlow.kt:173`). Mutation
activation reads the process-wide `MutationRegistry.currentSession` on any thread. Ticket 08's guidance says that
dispatcher hops lose the session. It never names the real risks:

- calling `underTest` off the test thread;
- work that outlives the block, which then runs unmutated or under the next mutant.

The `.github` skill also omits the "Android host tests unsupported" clause that the `.omp` skill has.

## Behaviour

Both saboteurs, both refactor specialists, `docs/how-to/coroutine-tests.md` and `README.md` must say the same three things:

- Call `MutFlow.underTest` on the test thread.
- Mutated code may switch dispatchers inside the block.
- All launched work must finish before the block returns, so no coroutine outlives `underTest`.

The contract regexes must match the corrected text. Both skills must state the Android scope.

## Acceptance

- [x] `scripts/check-mutation-agent-contracts.py` and `scripts/test-agent-guidance-contracts.py` enforce the corrected rule in both adapters.
- [x] `scripts/test-documentation-examples.py` stays green.

## Comments

- 2026-11-29 — Resolved on `fix/agent-contract-guidance`. Both saboteurs, both refactor specialists, both
  `AGENT-USAGE.md` guides, `docs/how-to/coroutine-tests.md`, `README.md` and `docs/reference/capabilities.md` now state
  the three rules: call `MutFlow.underTest` on the test thread; mutated code may switch dispatchers inside the block;
  all launched work must finish before the block returns, so no coroutine outlives `underTest`. The "dispatcher hops
  lose the session" wording is gone. `check-mutation-agent-contracts.py` requires the rule in both adapters' profiles
  and the guides, and rejects the stale wording; `test-agent-guidance-contracts.py` proves removal or stale text fails.
  Both skills state "Android host-test mutation execution remains unsupported"; the parity check now requires it.
  Gates: contracts, adapter parity, guidance contracts, Copilot profiles, documentation examples (coroutine guide
  mutation killed), Copilot bootstrap and offline markdown all pass.
