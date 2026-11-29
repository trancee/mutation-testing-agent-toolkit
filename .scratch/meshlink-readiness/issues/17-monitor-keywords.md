---
Type: task
Status: resolved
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

- [x] `scripts/test-upstream-check.py` has one changelog line per U-ticket capability, and each line is reported.
- [x] A test shows that a missing section and other drift are both reported in one run.

## Comments

- 2026-11-29 (agent): `WATCHED_CAPABILITIES` now uses `\bandroid` prefix matching and adds `tvos`, `watchos`, `apple`,
  `kmp` (for U1 `commonMain` wiring), `resume`, `abort`, `hang`/`hung`, `timeout`, `runTest`, `coroutine`, `suspend`
  inflections, `configuration cache`, `cucumber`, `generated`, `ksp`, and `robolectric`; `hang` and `ksp` use word
  boundaries, so `change`, `changelog`, `overhang`, and `kspanel` don't match. `main()` catches the missing-section
  `ValueError`, adds it to `errors`, and keeps checking, so it still exits 1. Proof:
  `test_every_tracked_capability_is_watched` (one line per U1–U7 capability plus the reviewer's probe lines),
  `test_watched_keywords_ignore_embedded_words`, and `test_missing_release_section_and_other_drift_are_reported_together`
  (missing 1.8.0 section and a Kotlin compiler mismatch both on stderr, exit 1). Both new capability tests fail against
  the previous checker. `python3 scripts/test-upstream-check.py`: 33 tests OK; `check-upstream.py --offline` passes.
  `docs/reference/capabilities.md` now names the gated installed fixture's ordinary (non-`-Pmutflow`) publication.
