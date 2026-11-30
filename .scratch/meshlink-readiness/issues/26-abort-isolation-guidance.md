---
Type: docs
Status: resolved
Blocked by: 08
---

## Problem

When a mutant spins and MutFlow aborts the test JVM, the toolkit reports an `ABORTED` gap, but no later
test class in that JVM runs. In ticket 12, `LifecycleMutationTest` aborted on `MeshLink.kt:364`, so
`RadioRegistryMutationTest` never ran. Run on its own, it produced its expected result (1 mutation,
1 survivor). Resuming needs upstream support (U3). The guidance does not tell agents how to get the
remaining evidence in the meantime.

## Behaviour

- When results contain an `ABORTED` gap, agent guidance in both adapters recommends:
  - rerunning each remaining wrapper class in a separate invocation with `-PmutationTest.includes=<class>`;
  - reporting the aborted class's coverage as unavailable, not as zero.
- Explain why in the coroutine and aborted-run guides: the JVM exits, so later classes are untested.

## Acceptance

- [x] Both adapters' guidance includes the procedure, and the adapter parity check stays green.
- [x] The documentation example tests stay green.

## Comments

2026-11-30 (feat/meshlink-acceptance-followups): both auditors now say that an abort ends the JVM, so later test classes did not run; they report
that evidence as unavailable, not zero, and recommend rerunning each remaining class with
`-PmutationTest.includes=<class>`. This is a new shared contract. Both skills, both `AGENT-USAGE.md` files and the
troubleshooting guide carry the procedure. Proof:

- `python3 scripts/check-mutation-agent-contracts.py`
- `python3 scripts/test-adapter-parity.py`
