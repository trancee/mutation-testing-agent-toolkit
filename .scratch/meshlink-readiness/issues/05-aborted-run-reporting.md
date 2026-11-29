---
Type: task
Status: resolved
Blocked by: 01
---

## Problem

When a mutant ignores interruption, mutflow ends the test JVM
(`MutFlowSession.kt:417`, "[mutflow] ABORT: test '…' has not returned … ms after being interrupted").
In MeshLink, mutants that turn `isEmpty()` into `!isEmpty()` inside a coroutine loop spin the `runTest` scheduler. The abort
leaves every later mutation untested. Today the toolkit then fails, or reports a score based only on what finished.
Either way the agent cannot tell "suite is strong" from "run was cut short".

## Behaviour

- Detect the abort in stdout and the JUnit XML. Add these optional fields to `mutation-results.json` (schema 2 stays valid):
  - `executionGaps[]` gets an entry `{ kind: "aborted", test: "<id>", mutation: "<display name>", remainingUntested: N }`.
    `N` comes from the summary "Remaining untested", or from discovered minus tested when the summary is missing.
  - `mutations[]` gets the aborting mutation with `result: "TIMED_OUT"` and `abortedRun: true`.
- `mutationScore` stays null when there is an execution gap (existing rule in `CONTEXT.md`).
- `test-auditor` (both adapters) reports the aborted mutation first and recommends one of:
  - `// mutflow:ignore` on that line;
  - a JVM-only wrapper that bounds the coroutine (`withTimeout` inside the wrapped block; see ticket 08);
  - a rerun with `@MutFlowTest(excludeTargets = [...])`: class-level only, which is too coarse; per-mutation exclusion is U4. Or resume once U3 lands.
- `test-executor` keeps the partial stdout and XML, so the abort is never lost.

## Acceptance

- [x] Fixture: add a gated-on-property test (`-Pfixture.hang=true`) whose mutant spins
      `while (queue.isEmpty()) yield()` under `runTest`. Running `mutationResults` writes JSON with one `aborted` gap
      and `mutationScore: null`, and exits with a documented non-zero code.
- [x] Parser unit tests in `.mutation-testing/mutation-results-src/test` cover: abort with summary, abort without summary.
- [x] `CONTEXT.md` defines "aborted run"; `scripts/check-mutation-agent-contracts.py` knows the new fields.

## Comments

Audit 2026-11-29: acceptance verified, with two narrowings. The exit code is Gradle's generic failure, documented as "nonzero". The gap is `type: "ABORTED"`, not `kind: "aborted"`, which keeps schema 3 additive. Follow-up: ticket 19.
