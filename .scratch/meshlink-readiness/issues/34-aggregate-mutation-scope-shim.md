---
Type: task
Status: resolved
Blocked by:
---

## Problem

Ticket 33 shares gated KMP tests through a `MutationScope` shim, but only for
modules with a gated block. A generated aggregate `:mutation` module compiles
the libraries' `commonTest` sources itself, so a shared test that calls
`MutationScope` needs the typealias in the aggregate module and must not see
the libraries' JVM passthroughs.

## Scope

- Decide how `bootstrap.sh aggregate` provides the typealias and keeps
  `MutationScope.jvm.kt` passthroughs out of the aggregated sources.
- Prove it with the aggregate fixture test and update the aggregate module
  reference and both adapters.

## Comments

- 2026-12-31: opened from ticket 33.
- 2026-12-31: claimed on `feat/aggregate-mutation-scope`. Library passthroughs
  live in platform test source sets that the aggregate never compiles, so they
  need no exclusion. Decisions: the managed region registers a
  configuration-cache-safe task that scans the aggregated `commonTest`
  directories for `expect object MutationScope`, and generates a matching
  `actual typealias MutationScope = io.github.anschnapp.mutflow.MutFlow` per
  package (same visibility) under `mutation/build/generated/` for `jvmTest`;
  packages the user already covers in `mutation/src/mutflowTest/kotlin` are
  skipped; one package declared in two aggregated test modules fails early,
  naming both files and `--test-modules`. Prove it in
  `test-aggregate-module.py`; update the aggregate reference, the shim
  section, AGENT-USAGE, both adapters, contract checks and ADR 0007.
- 2026-12-31: resolved on `feat/aggregate-mutation-scope`. The managed region
  registers `generateAggregateMutationScope`, wired into `jvmTest` through
  `srcDir`; `test-aggregate-module.py` proves a shared `MutationScope` test
  kills a mutant, a duplicate package fails naming the file and
  `--test-modules`, and a user `actual` replaces the generated file. The
  installer's plugin detection now matches the quoted plugin ID, so the
  generated `MutFlow` class reference no longer reads as a stale plugin pin.
  Removing the wiring or the user-package skip makes the test fail.
