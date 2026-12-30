---
Type: task
Status: wontfix
Blocked by:
---

## Problem

Follow-up 2 from the MutFlow `1.10.0` review (#67) proposed reading MutFlow's
`<TestClass>.abort.json` in `AbortedRunRecovery` before falling back to the
console `ABORT` line (upstream anschnapp/mutflow#42, U8).

## Answer (2026-12-30)

Not applicable to toolkit runs; closed without a code change.

- MutFlow `1.10.0` writes the abort file only in `ACCUMULATE` verification
  mode (`MutFlowSession.writeAbortFile` returns early otherwise). The Gradle
  plugin defaults to `STRICT`, the toolkit never sets `ACCUMULATE`, and its
  documented overrides are `STRICT`, `LENIENT`, and `DISABLED`.
- The toolkit's per-class review design depends on `STRICT` verdicts: the
  results key tests as `testClass::displayName`, and the killer matrix,
  zombie and redundant-group analysis, and auditor advice all depend on
  per-class verdicts.
- Recovery already covers the case the file was meant to fix. The results
  plugin captures each test's output with a Gradle `TestOutputListener`, and
  when the `ABORT` line is lost, `parseInterruptedRun` rebuilds the test,
  mutation, and `ABORTED` gap from the last activation without a summary
  (ticket 27). The file would add only `limitMs`, `graceMs`, and the message.
- Reading the file anyway would add code that normal toolkit runs never reach,
  plus stale-file handling for `build/mutflow/results`.

If the toolkit ever supports `ACCUMULATE`, reading the abort file belongs to
that work; see ticket 30.

## Comments
