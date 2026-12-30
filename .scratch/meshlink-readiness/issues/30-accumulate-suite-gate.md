---
Type: task
Status: needs-triage
Blocked by:
---

## Problem

MutFlow's default `STRICT` mode gives each test class its own verdict. When
several test classes reach one production class, a mutant that one class
misses counts as that class's survivor even if another class catches it. That
is the right answer when reviewing one test class, but not for a gate
covering the whole suite. In MeshLink's `meshlink/src/commonTest`, for
example, `Router` appears in 7 test files, `Routes` in 9, and `Floods` in 8.

MutFlow `ACCUMULATE` mode (JVM targets only) answers the suite-wide question.
Each class writes `build/mutflow/results/<TestClass>.json`, and
`mutflowAccumulateReport` (KMP: `mutflow<Target>AccumulateReport`) merges
them. A mutant caught by any class, or timed out in any class, counts as
caught; abandoned classes leave `<TestClass>.abort.json`.

## Deferred (2026-12-30)

Not needed for MeshLink adoption: the owner chose to keep toolkit runs on
`STRICT`, because the toolkit reviews selected test classes. Revisit only if a
project wants a suite-wide CI gate.

## Open design questions

- Run `ACCUMULATE` as a separate opt-in gate beside the per-class review
  rather than as a replacement for it.
- Get merged verdicts from MutFlow's report task, from the per-class JSON
  files, or from the toolkit's own merge of the existing per-class results.
- Represent merged verdicts without changing the meaning of existing
  `mutation-results.json` fields. This likely needs additive optional fields
  or a schema version.
- Read `<TestClass>.abort.json` as abort evidence in that mode and ignore
  stale files from earlier runs (ticket 29).
- Interact with `equivalents.json`, budgets, and the KMP gated
  `mutflow<Target>Test` tasks.

## Comments
