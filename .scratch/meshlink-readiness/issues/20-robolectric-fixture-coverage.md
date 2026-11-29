---
Type: task
Status: resolved
Blocked by: 09
---

## Problem

Each Robolectric fixture class has exactly one `@Test` and no `@Before` or `@Rule`. This leaves three paths untested:

- the stop-at-first-failure path, through `StoppedByUserException` on the sandbox thread;
- per-test budget keying;
- setup inside the mutation scope.

## Behaviour

- Add an `@Before` and a second test to the decision fixture. The first test kills a mutant.

## Acceptance

- [x] `scripts/test-robolectric-integration.py` asserts the killer test's identity.
- [x] The second test is not run for a killed mutant.
- [x] The `@Before` code executes under the mutation.

## Comments

- 2026-11-29 (agent): `MutationDecisionTest` now has `@Before observeDecisions()` (calls `Decision.allowed` for ports
  8080 and 0) and two name-ordered tests: `allowedPort` (kills `> → <`) and `setupObservations` (asserts only the
  `@Before` observations, so it would also fail under `> → <`). Proof in `scripts/test-robolectric-integration.py`:
  `> → <` has `killedByTests == ["fixture.MutationDecisionTest::allowedPort"]`, and the
  `mutation-output/test.log` segment for that run contains only `allowedPort`. The second test was stopped, not run.
  `> → >=` is killed only by `setupObservations`, which proves setup ran under the mutation. The JUnit XML
  `system-out` drops the first mutation run's output (it is logged unattributed, `[]`, in `mutation-output`), so the
  log, not the XML, is used. Optional abort: `AbortDecisionTest` busy-spins without checking interrupts, with a 30 s
  in-test guard. The test asserts the `[mutflow] ABORT:` diagnostic, one `ABORTED` gap naming the test, a null
  score, and an `abortedRun` `TimedOut` mutation. MutFlow aborted after a 482 ms budget plus 1000 ms grace. Observed
  limitation: the gap's `testClass` is null for this Robolectric abort because the first mutation run's output is
  unattributed, so the test doesn't assert it. `python3 scripts/test-robolectric-integration.py` passed in 9m30s.
