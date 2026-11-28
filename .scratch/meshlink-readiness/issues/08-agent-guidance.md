---
Type: docs
Status: ready-for-agent
Blocked by: 05, 06
---

## Problem

The agent profiles assume plain blocking JUnit tests. MeshLink showed three cases they don't cover.

1. **Coroutine tests.** `MutFlow.underTest` takes a non-suspend block (`MutFlow.kt:167`), and sessions are keyed by
   thread (`MutFlow.kt:36,173`). The only working shape wraps the whole `runTest { … }`. That also mutates the
   Arrange phase, so a failure in setup counts as a kill. A mutant that spins a virtual-time loop hangs the
   scheduler (ticket 05).
2. **Robolectric/JUnit 4.** `mutflow-junit4` supports `wrapTestMethods = true` and a custom runner recipe
   (upstream `README.md:211-221`). Agents don't know about it.
3. **Generated tests (Cucumber/Gherkin step glue, KSP-generated tests).** `TestClassAnnotator` only marks classes whose
   source calls `MutFlow.underTest`, so generated classes never run mutations.

## Behaviour

- New `docs/how-to/coroutine-tests.md`:
  - wrap `runTest` in `underTest` and accept the Arrange caveat;
  - add `withTimeout` inside the wrapped block, under the test budget, so a spinning mutant fails instead of
    aborting the JVM;
  - when to prefer a non-suspend seam (pure function extraction).
- `test-saboteur` and `test-refactor-specialist` profiles (both adapters):
  - detect `runTest`, `TestScope` and `StandardTestDispatcher` in candidate tests and apply the rules above;
  - for JUnit 4 suites, prefer `@MutFlowTest(wrapTestMethods = true)` over editing every test.
- `test-auditor`: a survivor reached only by generated tests is reported as "not exercised by mutation-capable tests",
  not as a test gap.
- `README.md` "Known limitations": coroutine tests, generated tests, Android KMP target (link U2, U5, U6).

## Acceptance

- [ ] `scripts/test-documentation-examples.py` compiles and runs the coroutine how-to sample against the fixture.
- [ ] `scripts/check-mutation-agent-contracts.py` asserts both adapters contain the coroutine and JUnit 4 rules.

## Comments
