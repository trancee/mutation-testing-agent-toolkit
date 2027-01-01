---
Type: task
Status: resolved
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
- 2027-01-01: claimed on `docs/e2e-guidance-polish`. Agreed: reword the
  `jvmTest` passthrough sentence; add the non-metadata, non-main compilation
  snippet; reword the gated exclude comment for both cases and keep the
  exclude; punctuate "Next steps" and use neutral role names; re-render the
  aggregate region after the installer adds the catalog alias; document the
  `redundantGroups` size threshold without changing it.
- 2027-01-01: resolved on `docs/e2e-guidance-polish`. `manual-setup.md`
  names the `jvmTest` passthrough and adds the non-metadata, non-main
  compilation snippet that compiled on MeshLink; the gated exclude comment
  covers both typealias sources (existing installs keep theirs, detection is
  by `MutationScope.jvm.kt`); "Next steps" is punctuated and uses role names;
  the generator re-renders the managed region after the installer adds the
  catalog alias, tested from a MeshLink-like catalog (fails without the fix);
  the format reference states the `redundantGroups` size threshold. A Diataxis
  audit of PRs 79, 80 and this branch also updated the how-to guides, both
  `AGENT-USAGE` guides and both auditor profiles for restored killer names,
  and added a troubleshooting row for the missing native library directory.
