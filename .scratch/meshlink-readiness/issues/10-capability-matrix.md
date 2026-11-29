---
Type: task
Status: resolved
Blocked by:
---

## Problem

Users find out what mutflow can't do (iOS, Android KMP target, suspend, hang isolation) only by trying it, as MeshLink did.
`scripts/check-upstream.py` checks versions and API drift, but not capability changes the toolkit is waiting for.

## Behaviour

- `docs/reference/capabilities.md`: one table per platform and test style:
  JVM, KMP `jvm()`, Linux/Mingw, Apple simulator, Android host/Robolectric, Android KMP library target,
  coroutines `runTest`, Cucumber or generated tests, configuration cache, published-artifact hygiene.
  Columns: supported? | since (mutflow/toolkit version) | workaround | tracking ticket (U1–U7 / upstream issue URL).
- `scripts/check-upstream.py` gains a `watched` list (upstream issue numbers and CHANGELOG keywords such as
  `suspend`, `android`, `macos`, `ios`, `exclude`, `wrapTestMethods`). When a new upstream release mentions one,
  the existing upstream-sync issue body lists it under "Capability changes to review".
- Every U-ticket, once filed upstream, records its upstream issue URL here.

## Acceptance

- [x] `scripts/test-upstream-check.py` has a fixture CHANGELOG that mentions `suspend`; the check reports it.
- [x] `README.md` "Known limitations" links to the capability matrix instead of repeating it.

## Comments

- Implemented in `docs/reference/capabilities.md` and `scripts/check-upstream.py`.
  The monitor reads newer Maven-published releases from the latest tagged
  changelog because upstream does not publish GitHub Releases.

Audit 2026-11-29: acceptance verified. The watched keyword list misses most matrix capabilities. Follow-up: ticket 17.
