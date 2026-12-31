---
Type: upstream-proposal
Status: resolved
Blocked by:
---

## Target

`anschnapp/mutflow`, issue. Title: "ABORT diagnostic can be lost when the test JVM exits".

## Context

`MutFlowSession.kt:359-361` (1.7.1) runs `println(message)` and then `terminateProcess(1)` (`exitProcess`). Gradle
forwards test-worker stdout asynchronously, so the final `[mutflow] ABORT:` line can be dropped before Gradle reads it.
This happened in toolkit CI on `main` `457f86c`: the worker exited during `HangTest`, but no ABORT line was captured.
The toolkit now infers the abort from an activated mutation that has no summary (`7fdf80f`). That inference loses the
test name and the budget details.

## Proposal

- Make sure the diagnostic is delivered before exit, for example with `System.out.flush()`, `System.err` as well, and a
  short bounded delay before `exitProcess`.
- Or also write it to a file in a predictable location, such as `build/mutflow/abort.txt`, that tools can read after the
  JVM ends.

## Acceptance

- Upstream delivers the ABORT diagnostic reliably, or records why not. If it does, the toolkit can keep the inference only
  as a fallback, and `scripts/test-aborted-run.py` can require the line again.

## Comments
- 2026-11-30: filed as [anschnapp/mutflow#42](https://github.com/anschnapp/mutflow/issues/42). The final body is self-contained and checked against `v1.7.1`.
- 2026-12-31: resolved upstream in MutFlow `1.8.0` (ABORT line delivered before exit). `1.10.0` adds `<TestClass>.abort.json` in `ACCUMULATE` mode only; the toolkit does not read it (ticket 29).
