---
Type: task
Status: resolved
Blocked by:
---

## Problem

Tickets 31–37 answered the three questions the deleted MeshLink prototype
left open: shared suites run in place through the `MutationScope` shim, the
results plugin is an included build instead of `buildSrc`, and the plugin pins
live in the version catalog. No run has yet exercised them together on current
MeshLink `main`, including the aggregate `:mutation` module that `:meshlink`
needs because it has no JVM target.

## Scope

On a throwaway clone of MeshLink `main`, with Kotlin `2.5.0` and the matching
SKIE, install the toolkit, generate the aggregate module over `:meshlink-core`
and `:meshlink`, share one `commonTest` suite through the shim, and run the
Copilot review workflow. File a ticket for each toolkit gap found. Nothing is
committed in MeshLink.

## Comments

- 2027-01-01: claimed on `test/meshlink-e2e`.
- 2027-01-01: resolved. On MeshLink `main` `4396626c` with Kotlin `2.5.0`,
  `bootstrap.sh aggregate` over `:meshlink-core`, `:meshlink-crypto-sodium` and
  `:meshlink` (tests from `:meshlink`) installed with no `buildSrc`, pins in the
  version catalog, and 23 added and 2 removed lines in 4 tracked files (Kotlin
  bump included); added files total about 4,500 lines. `RouterTest` ran in
  place through the `MutationScope` shim with the generated typealias, using
  `underTest` because `Router` does not suspend: 89 discovered, 30 evaluated
  (standard budget), 24 killed, 6 survived, 0 gaps, score 0.80, 9 s. The
  ordinary iOS and Android host test compilations pass with the shim once
  MeshLink's own Kotlin 2.5 unused-return-value errors are disabled, which is
  MeshLink's known blocker from ticket 31. Follow-ups: tickets 39–41.
