---
Type: task
Status: needs-triage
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
