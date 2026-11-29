---
Type: task
Status: resolved
Blocked by: 05
---

## Problem

- **Untestable recovery logic.** The recovery logic sits in the Gradle script (`RecoverAbortedMutationResults.recover()` in `.mutation-testing/mutation-results.gradle.kts`), so it cannot be unit-tested. It handles session grouping, class qualification and summed discovery counts. It also duplicates `JUnitMutationReportReader` class qualification.
- **Apostrophes truncate test names.** The `ABORT: test '([^']+)'` pattern cuts a test name at its first apostrophe, so `` `doesn't hang` `` is recorded as `doesn`.
- **Unforced rerun.** The repeated KMP configuration-cache run does not force a test rerun.

## Behaviour

- Move recovery into a pure function in `.mutation-testing/mutation-results-src` and keep `sample/buildSrc` byte-identical. The Gradle task calls that function.
- The abort pattern matches up to `' has not returned`.
- The repeated fixture run uses `--rerun`.

## Acceptance

- [x] Unit tests cover:
  - several classes;
  - several test-task logs;
  - output with no class name;
  - an apostrophe in a test name.
- [x] `scripts/test-aborted-run.py` and `scripts/test-kmp-convention-fixture.py` stay green.

## Comments

2026-11-29 (fix/aborted-recovery, stacked on ticket 15): recovery now lives in the pure
`AbortedRunRecovery.recover()` / `RecoveredRun.toResults()` in `.mutation-testing/mutation-results-src`
(copied byte-identically to `sample/buildSrc`); the Gradle task only reads the log files and the
equivalents file. Class qualification is shared with `JUnitMutationReportReader` through
`MutationResultsParser.qualifyTestClass()`. The abort pattern is `ABORT: test '(.+?)' has not returned`.
The repeated KMP fixture run uses `:core:mutflowJvmTest --rerun` and asserts the test task is not
up to date. Proof:

- `gradle -p sample/buildSrc test` (AbortedRunRecoveryTest: 6 tests; all suites green)
- `python3 scripts/test-aborted-run.py`
- `python3 scripts/test-kmp-convention-fixture.py`
- `python3 scripts/test-mutflow-integration.py`
- `python3 scripts/check-upstream.py --offline`, `./scripts/check-markdown.sh --offline`
