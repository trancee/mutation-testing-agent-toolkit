---
Type: upstream-proposal
Status: resolved
Blocked by:
---

## Target

`anschnapp/mutflow`, discussion issue. Title: "Discussion: `underTest` for suspend code (kotlinx-coroutines-test `runTest`)".

## Problem (draft text)

`MutFlow.underTest(block: () -> T)` is non-suspend (`MutFlow.kt:167`), and the session is looked up by thread id
(`MutFlow.kt:36,129,173`). For `runTest` tests, the only option is to wrap the whole `runTest { … }`:

- the Arrange phase is mutated as well, so a mutant that breaks setup counts as a kill;
- code that resumes on another thread (`Dispatchers.Default`, `withContext`) finds no session. `DESIGN.md:837,865` names
  coroutines as the reason ThreadLocal was rejected, and keeps the door open.

Seen in MeshLink (KMP BLE library): 4 lifecycle tests wrapped around `runTest`, 34 mutations, 13 survivors mostly in wiring
the wrapped tests never reach.

## Proposal

- `suspend fun <T> MutFlow.underTestSuspend(block: suspend () -> T): T`, in a small optional module
  `mutflow-coroutines` (depends on `kotlinx-coroutines-core`, so `mutflow-runtime` stays dependency-free).
- The session travels as a `CoroutineContext.Element` (`MutFlowSessionElement`) installed with `withContext`. Its
  `ThreadContextElement` installs the thread→session mapping on every resume and removes it on suspend. Mutation points then work on any dispatcher thread.
- Native: same element; `ThreadContextElement` is JVM-only, so on Native the element is read through
  `coroutineContext` at the mutation point, or the feature is JVM-only at first. Ask the maintainer.

## Acceptance tests to propose

- A `runTest` test whose code under test hops to `Dispatchers.Default` kills a mutant in that code.
- Arrange code outside `underTestSuspend` is not mutated: a mutant only reachable from setup is reported "not reached", not killed.

## Comments
- 2026-11-30: filed as [anschnapp/mutflow#48](https://github.com/anschnapp/mutflow/issues/48). The final body is self-contained and checked against `v1.7.1`.
- 2026-12-31: resolved upstream in MutFlow `1.10.0` as `MutFlow.coUnderTest {}`, with our abandoned-session fix `de505aa`. The toolkit adopted it in #69 (ticket 28): wrap only the suspending action inside `runTest`.
