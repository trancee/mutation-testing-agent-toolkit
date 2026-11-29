---
Type: task
Status: ready-for-agent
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

- [ ] Unit tests cover:
  - several classes;
  - several test-task logs;
  - output with no class name;
  - an apostrophe in a test name.
- [ ] `scripts/test-aborted-run.py` and `scripts/test-kmp-convention-fixture.py` stay green.

## Comments
