---
Type: task
Status: resolved
Blocked by: 07
---

## Problem

`bootstrap.sh aggregate` adds every `--modules` entry's `src/commonTest/kotlin` to the aggregate `commonTest`
(`.mutation-testing/generate-aggregate-module.py`, around line 229). In MeshLink (ticket 12),
`:meshlink-crypto-sodium` and `:meshlink-testing` both generate spec-vector sources that declare
`vectorFiles`, so merging their test sources fails with a `REDECLARATION`. Production sources from both
modules are needed, but tests from only `:meshlink` are. The workaround was a customization below the end
marker that filters `commonTest` back to one directory.

## Behaviour

- Add `--test-modules <paths>`. It must be a subset of `--modules`; the default is all of `--modules`, so
  existing behaviour does not change.
- Only the listed modules contribute `src/commonTest/kotlin` to the aggregate `commonTest`.
- Reject unknown or non-subset values with an `AggregateError`, as the other options do.
- Mirror the option in both adapters' skill and agent text and in `docs/reference/aggregate-module.md`.

## Acceptance

- [x] `scripts/test-aggregate-module.py` covers:
  - the default (all modules);
  - a subset;
  - a value outside `--modules` (rejected).
- [x] Two modules whose test sources declare the same top-level symbol aggregate and compile with
      `--test-modules` naming only one of them.
- [x] The adapter parity check stays green.

## Comments

2026-11-30 (feat/meshlink-acceptance-followups): added `--test-modules`, a subset of `--modules` that defaults to all of them. Only the
selected modules contribute `src/commonTest/kotlin`; the managed region records the subset. Unknown and duplicate
values are rejected. The Gradle fixture adds an `:extra` module whose `commonTest` redeclares `fixture.CoreTest`:
with `--test-modules :core`, the aggregate compiles and runs. Without it, compilation fails with
`CLASSIFIER_REDECLARATION` (checked by hand). The adapters mention only the base `aggregate` command, so they
need no change; the options are in `docs/reference/aggregate-module.md` and the `bootstrap.sh` usage. Proof:

- `python3 scripts/test-aggregate-module.py`
- `python3 scripts/test-adapter-parity.py`
