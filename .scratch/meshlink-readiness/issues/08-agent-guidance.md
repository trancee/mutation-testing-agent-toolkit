---
Type: docs
Status: resolved
Blocked by: 05, 06
---

## Problem

The agent profiles assume plain blocking JUnit tests. MeshLink showed three cases they don't cover.

1. **Coroutine tests.** `MutFlow.underTest` takes a non-suspend block (`MutFlow.kt:167`), and sessions are keyed by
   thread (`MutFlow.kt:36,173`). One JVM shape wraps the whole `runTest { … }`. That also mutates the
   Arrange phase, so a failure in setup counts as a kill. A mutant that spins a virtual-time loop hangs the
   scheduler (ticket 05).
2. **Robolectric/JUnit 4.** `mutflow-junit4` supports `wrapTestMethods = true` and a custom runner recipe
   (upstream `README.md:211-221`). Agents don't know about it.
3. **Generated tests (Cucumber/Gherkin step glue, KSP-generated tests).** `TestClassAnnotator` marks classes whose
   source calls `MutFlow.underTest`; generated classes may lack mutation-capable instrumentation.

## Behaviour

- New `docs/how-to/coroutine-tests.md`:
  - wrap `runTest` in `underTest` and accept the Arrange caveat;
  - use `withTimeout` inside the wrapped block for cooperative work, without claiming it can stop blocking,
    non-suspending spins, or scheduler starvation;
  - when to prefer a non-suspend seam (pure function extraction).
- `test-saboteur` and `test-refactor-specialist` profiles (both adapters):
  - detect `runTest`, `TestScope` and `StandardTestDispatcher` in candidate tests and apply the rules above;
  - for JUnit 4 suites, prefer `@MutFlowTest(wrapTestMethods = true)` over editing every test.
- `test-auditor`: when independent evidence confirms a survivor is reached only by generated tests lacking
  instrumentation, report "not exercised by mutation-capable tests", not an assertion gap.
- `README.md` "Known limitations": coroutine tests, generated tests, Android KMP target (link U2, U5, U6).

## Acceptance

- [x] `scripts/test-documentation-examples.py` compiles and runs the coroutine how-to sample in an isolated JVM fixture,
  verifies a killed boundary mutation, and observes a cooperative timeout.
- [x] `scripts/check-mutation-agent-contracts.py` asserts both adapters contain the coroutine and JUnit 4 rules;
  `scripts/test-agent-guidance-contracts.py` checks that removing each rule is detected.
- [x] `scripts/test-mutflow-integration.py` verifies plain JUnit 4 whole-method wrapping against real MutFlow.

## Comments

The original proposed timeout guarantee was narrowed: virtual time cannot
advance while a non-suspending mutant blocks the scheduler. Preserve abort
evidence rather than claiming `withTimeout` stops such a mutant.

Audit 2026-11-29: the guidance misstates the session mechanism. Only `MutFlow.underTest` entry is thread-keyed; mutation activation is process-wide. Follow-up: ticket 16.
