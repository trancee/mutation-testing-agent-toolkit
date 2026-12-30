---
Type: task
Status: resolved
Blocked by:
---

## Problem

MutFlow `1.10.0` (toolkit #68) ships `MutFlow.coUnderTest {}` (U2, anschnapp/mutflow#48) and the
`mutflow { ignore; falsePositive }` DSL (U4, anschnapp/mutflow#44). The toolkit still recommends wrapping
the whole `runTest` in `underTest`, so setup runs mutated. Its exclusion docs know only source comments and
`.mutation-testing/equivalents.json`. The capability matrix says U1–U7 were never filed upstream.

## Owner decisions (2026-12-30)

- **Q1:** Recommend `MutFlow.coUnderTest { action }`, called from the `runTest` body around only the suspend action.
  The three rules carry over: call it from the test body; mutated code may switch dispatchers inside the block;
  no coroutine outlives the block. `underTest` stays for non-suspending code. Wrapping the whole `runTest` is an
  anti-pattern because it mutates setup.
- **Q2:** Keep `equivalents.json` as the toolkit's record of reviewed equivalent mutants. Document the DSL as the
  upstream alternative that removes a mutation at compile time, and warn never to list one mutation in both.
- **Q3:** The saboteur keeps `// mutflow:ignore` for whole lines; DSL entries need mutation names from a run.
- **Q4:** The capability matrix marks U2 and U4 supported and links each U-label to its upstream issue and status.

## Acceptance

- [x] `docs/how-to/coroutine-tests.md`, both agent guides, both saboteurs and both refactor specialists state
  the `coUnderTest` rules; the contract checker enforces them and rejects whole-`runTest` wrapping advice.
- [x] `scripts/test-documentation-examples.py` runs the `coUnderTest` guide examples against MutFlow `1.10.0`.
- [x] Equivalent-mutant docs and both auditors describe the DSL alternative and the double-listing conflict.
- [x] Capability matrix rows and tracking labels match upstream state.

## Comments

- 2026-12-30: Resolved on `feat/mutflow-1.10-adoption`.
  - The coroutine guide wraps only the suspending action in `coUnderTest`. The executed `Starter` example now
    shows that a closed `Starter` turns its `isEmpty()` and removed-`resume()` mutants into kills. When the
    `Starter` is left unclosed, the `isEmpty()` mutant no longer hangs, because `coUnderTest` deactivates the
    mutation when `runTest` cancels the block. The removed-`resume()` mutant still leaves state stuck and times out.
  - The contract checker requires `MutFlow.coUnderTest` from the test body. It also rejects old advice to wrap the
    whole `runTest`, and the guidance tests cover the new rules.
  - The auditors now recommend a DSL `ignore` entry for a single hanging mutation instead of saying per-mutation
    exclusions need upstream support.
  - `map.md` and the U2/U4 tickets are not edited here; the unpushed `docs/meshlink-handoff` branch edits the same
    rows.
