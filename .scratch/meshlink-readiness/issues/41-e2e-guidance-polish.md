---
Type: task
Status: needs-triage
Blocked by:
---

## Problem

Small mismatches found in the ticket 38 run:

- `docs/how-to/manual-setup.md` says "Add a passthrough only when the module
  has an ordinary `jvm()` target"; it means the `jvmTest` passthrough. Libraries
  without `jvm()` still need passthroughs in their other test source sets.
- The guide says to add `-Xexpect-actual-classes` to test compilations but
  gives no snippet; filtering on the compilation name alone also catches the
  metadata compilations.
- In the aggregate module, the gated block's comment says the typealias comes
  from `src/mutflowTest/kotlin`, and its `MutationScope.jvm.kt` exclude does
  nothing; `generateAggregateMutationScope` provides it.
- The gated "Next steps" text runs two sentences together, and steps 2–4 use
  OMP agent names in a flow shared with Copilot.
- The first `aggregate` run renders `id("org.jetbrains.kotlin.multiplatform")`
  although it adds the catalog alias; a rerun switches to the alias.
- `redundantGroups` lists only groups of more than 5 tests; the format
  reference does not say so.

## Comments

- 2027-01-01: found in ticket 38.
