---
Type: task
Status: ready-for-agent
Blocked by: 10
---

## Problem

The keyword pattern in `scripts/check-upstream.py` `capability_changes()` misses most of what the capability matrix
tracks:

- `androidTarget` and `androidUnitTest`;
- `tvos` and `watchos`;
- resume after abort or hang;
- `runTest` and coroutines;
- configuration cache.

When nothing matches, the issue body tells the reviewer there is nothing to check. Separately, a missing changelog section
raises before the other collected errors are printed.

## Behaviour

- Watch prefix `android`, plus:
  - `tvos`, `watchos`, `ios`, `apple`;
  - `resume`, `abort`, `hang`, `timeout`;
  - `runTest`, `coroutine`, `suspend`;
  - `configuration cache`;
  - `cucumber`, `generated`, `ksp`;
  - `robolectric`, `wrapTestMethods`.
- A missing changelog section is reported as one of the collected errors. The check still exits nonzero.

## Acceptance

- [ ] `scripts/test-upstream-check.py` has one changelog line per U-ticket capability, and each line is reported.
- [ ] A test shows that a missing section and other drift are both reported in one run.

## Comments
