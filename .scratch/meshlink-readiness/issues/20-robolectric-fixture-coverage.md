---
Type: task
Status: ready-for-agent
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

- [ ] `scripts/test-robolectric-integration.py` asserts the killer test's identity.
- [ ] The second test is not run for a killed mutant.
- [ ] The `@Before` code executes under the mutation.

## Comments
