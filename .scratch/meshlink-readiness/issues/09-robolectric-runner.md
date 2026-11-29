---
Type: task
Status: resolved
Blocked by: 01
---

## Problem

The upstream README (`README.md:216-221`) describes the Robolectric runner only in prose:

- subclass `RobolectricTestRunner`;
- route `methodBlock` through `MutFlowRun.wrap`, `methodInvoker` through `MutFlowRun.budget`, and `run` through `MutFlowRun.run`;
- keep `io.github.anschnapp.mutflow` out of the sandbox class loader.

Every Android team would write it again. The `--junit4` install path doesn't ship it.

## Behaviour

The owner approved a **plain Kotlin/JVM companion** instead of the original
Android host-test scope: MutFlow `1.7.1` does not instrument Android host-test
compilations. The companion must already have working Robolectric dependencies
and runtime configuration. This does not resolve upstream Android support.

- `./bootstrap.sh install … --junit4 --robolectric` copies a runner template into the module's test sources
  (`MutFlowRobolectricTestRunner.kt`), pinned to the installed mutflow and Robolectric versions. The
  sandbox exclusion goes through Robolectric's supported API; find the current API online for the pinned version and cite it.
- `test-saboteur` uses `@RunWith(MutFlowRobolectricTestRunner::class)` for
  prepared companion tests, without changing Android host-test classes.
- Document that Robolectric's sandbox thread is why the thread-keyed session needs the runner.

## Acceptance

- [x] A plain JVM companion fixture produces killed and surviving mutations in
      `mutation-results.json` and separately runs an ordinary
      `RobolectricTestRunner` test. This replaces, not satisfies, the original
      Android fixture and `AndroidJUnit4` acceptance criteria.
- [x] `scripts/check-upstream.py` flags relevant `MutFlowRun` public signature
      changes (see ticket 10).

## Comments

Proof: `python3 scripts/test-robolectric-integration.py` exercises SDK 33,
the session guard, multi-SDK rejection, and timeout budget, and runs in CI.
See `docs/how-to/robolectric-jvm-companion.md` for setup, sandbox threading,
the single-variant restriction, and tested version limitations.

Audit 2026-11-29: runner verified against Robolectric 4.18.1. The fixture lacks multi-test, `@Before` and non-interruptible abort coverage. Follow-up: ticket 20.
