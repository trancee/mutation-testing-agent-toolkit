---
Type: upstream-proposal
Status: wontfix
Blocked by:
---

## Target

`anschnapp/mutflow`, discussion issue. Title: "Discussion: continue the run after an ABORT instead of losing the remaining mutations".
Builds on closed #23 (test budget), which introduced the abort.

## Problem (draft text)

A mutant that never returns after interruption makes the JVM exit
(`MutFlowSession.kt:417`, `terminateProcess`). The reason in the README is correct: the thread holds the lock every later run needs.
But every mutation after it is never tested, and the summary is missing. In MeshLink, a coroutine scheduler loop under `runTest`
(`isEmpty()` → `!isEmpty()`) did this. `runTest(timeout = …)` didn't help, because the virtual-time loop never suspends.

## Proposal

Make the abort resumable, JVM only:

1. Before ending the JVM, write a small state file (`build/mutflow/<testClass>.state.json`) with the mutations tested so far,
   their verdicts, and the aborting mutation recorded as `TIMED_OUT (aborted)`.
2. The Gradle plugin's mutation test task (or a `Test` task `doLast`) sees the non-zero exit plus the state file, and starts
   one new test JVM that skips the recorded mutations. It repeats until done, with a cap such as `maxAborts = 3`.
3. The final summary merges all JVM runs. ACCUMULATE mode already merges across classes, so reuse that format.

Alternative for the maintainer: `forkEvery`-style process-per-mutation mode. Simpler, but much slower.

## Acceptance tests to propose

- A class with 3 mutations where mutation 2 spins ignoring interrupts: the final summary shows 1 and 3 tested and 2 as timed out (aborted), and the build result follows `verificationMode`.

## Comments
- 2026-11-30: filed as [anschnapp/mutflow#45](https://github.com/anschnapp/mutflow/issues/45). The final body is self-contained and checked against `v1.7.1`.
- 2026-12-03: closed upstream as won't do at our request. Closing scope-owning objects and giving `runTest` an explicit timeout turns the hang into a kill, and #42 makes the ABORT line reliable.
