---
Type: task
Status: ready-for-agent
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

- [ ] `scripts/test-aggregate-module.py` covers:
  - the default (all modules);
  - a subset;
  - a value outside `--modules` (rejected).
- [ ] Two modules whose test sources declare the same top-level symbol aggregate and compile with
      `--test-modules` naming only one of them.
- [ ] The adapter parity check stays green.

## Comments
