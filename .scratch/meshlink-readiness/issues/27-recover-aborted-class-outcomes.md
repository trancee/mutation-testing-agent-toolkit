---
Type: bug
Status: resolved
Blocked by:
---

## Problem

MutFlow prints a class's per-mutation outcomes only in the summary at the end of the class. When it aborts
the test JVM, the aborted class never prints that summary, so the recovered report kept only the aborted
mutation. In the MeshLink re-run, `LifecycleMutationTest` finished 17 mutation runs (14 killed and 2 survived
at `MeshLink.kt:83` and `:149`) before `MeshLink.kt:364` aborted. The report showed only the `:364` `TimedOut`.
`remainingUntested` was also too high, because the activated runs are logged without a class prefix.

## Behaviour

- The Gradle output capture also logs each test failure into the ordered MutFlow log, with a
  `[mutation-results] test failure:` marker. Survivals in STRICT mode and timeouts are only visible as failures.
- Recovery rebuilds the aborted class's finished runs from the output after its baseline. A run is `Survived`
  on a `MUTANT SURVIVED` failure or a lenient/accumulate survival notice, `TimedOut` on a MutFlow timeout
  failure, and otherwise `Killed` with no known killers. The last run stays the `abortedRun` gap.
- This applies with or without a captured ABORT line, only when that output belongs to one test class.
- `remainingUntested` counts activations from the whole session.

## Acceptance

- [x] Kotlin unit tests cover killed, survived (failure marker and notices), timed-out, last-run exclusion,
  lost ABORT, and mixed-class output.
- [x] `scripts/test-aborted-run.py` recovers the hang class's 4 earlier runs on a real abort.
- [x] MeshLink re-run reports Lifecycle 14 killed, 2 survived, 1 `TimedOut`, `remainingUntested` 19.

## Comments

2026-12-01 (fix/recover-aborted-class-outcomes): `MutationOutputCapture` is also a `TestListener`; new
`MutationResultsParser.parseCompletedRuns`; `AbortedRunRecovery` uses the post-baseline output for the class
that owns it. The hang fixture gained `HangTarget.ready`, declared first so MutFlow's stable selection runs
its variants before the hang. Recovered `Killed` outcomes have no killers, so the auditors must not use them as
zombie or redundancy evidence. Proof:

- `python3 scripts/test-aborted-run.py`
- `gradle -p sample/buildSrc test --rerun-tasks`
