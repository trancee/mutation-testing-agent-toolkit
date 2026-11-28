---
Type: task
Status: ready-for-agent
Blocked by: 01
---

## Problem

The upstream README (`README.md:216-221`) describes the Robolectric runner only in prose:

- subclass `RobolectricTestRunner`;
- route `methodBlock` through `MutFlowRun.wrap`, `methodInvoker` through `MutFlowRun.budget`, and `run` through `MutFlowRun.run`;
- keep `io.github.anschnapp.mutflow` out of the sandbox class loader.

Every Android team would write it again. The `--junit4` install path doesn't ship it.

## Behaviour

- `./bootstrap.sh install … --junit4 --robolectric` copies a runner template into the module's test sources
  (`MutFlowRobolectricTestRunner.kt`), pinned to the installed mutflow and Robolectric versions. The
  sandbox exclusion goes through Robolectric's supported API; find the current API online for the pinned version and cite it.
- `test-saboteur` uses `@RunWith(MutFlowRobolectricTestRunner::class)` for classes that use
  `@RunWith(AndroidJUnit4::class)` or `RobolectricTestRunner`.
- Document that Robolectric's sandbox thread is why the thread-keyed session needs the runner.

## Acceptance

- [ ] An Android fixture (plain AGP module or the fixture's Android KMP target, whichever ticket 01 found to work)
      with one Robolectric test and one mutated `@MutationTarget` class gives a killed and a surviving mutation in
      `mutation-results.json`.
- [ ] Without `-Pmutflow` the same test runs under plain `AndroidJUnit4`.
- [ ] `scripts/check-upstream.py` flags changes to `MutFlowRun`'s public signature (see ticket 10).

## Comments
