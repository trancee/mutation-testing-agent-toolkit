---
Type: docs
Status: ready-for-agent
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

- [ ] `scripts/check-mutation-agent-contracts.py` and `scripts/test-agent-guidance-contracts.py` enforce the corrected rule in both adapters.
- [ ] `scripts/test-documentation-examples.py` stays green.

## Comments
