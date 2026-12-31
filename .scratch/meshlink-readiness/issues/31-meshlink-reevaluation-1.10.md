---
Type: research
Status: resolved
Blocked by:
---

## Goal

Re-evaluate MeshLink ADR 0022 now that both revisit triggers hold upstream
(MutFlow `1.9.0` `commonDependencies = false`, MutFlow `1.10.0`
`MutFlow.coUnderTest {}`). Answer the open question from the handoff: can
`commonTest` suites be mutation-tested without wrapped `jvmTest` copies?

## Setup (2026-12-31)

- MeshLink `main` `15f36e3a`, throwaway detached worktree, no MeshLink commits.
- MutFlow `1.10.0`, the toolkit pin. Toolkit itself not installed: the
  experiment checks MutFlow's shape on MeshLink first.
- Shape A, as in the prototype: a `jvm()` target and the plugin on
  `meshlink-core`, both only with `-Pmutflow`, and
  `mutflow { commonDependencies = false; targets = ["…Reassembly"] }`.

## Findings

1. **Kotlin 2.5 is a prerequisite.** MutFlow `1.8.0` and later need Kotlin
   `2.5.x`; MeshLink is on `2.4.21`. SKIE `0.10.17` (2026-12-28) adds Kotlin
   `2.5.0` support. With Kotlin `2.5.0`, `meshlink-core` compiles and its 91
   host tests pass, but `:meshlink` has 8 new "Unused return value" errors
   under `-Werror` (6 in `commonMain`, 2 in `androidMain`). Detekt
   `2.0.0-alpha.6` was not checked.
2. **Shared tests work without copies through a test-only shim.** `commonTest`
   declares `internal expect object MutationScope` with `underTest` and
   `coUnderTest`. The `jvmTest` actual is
   `internal actual typealias MutationScope = io.github.anschnapp.mutflow.MutFlow`;
   the `androidHostTest` and `iosTest` actuals run the block. In JVM IR the
   call resolves to `MutFlow.underTest`, so MutFlow's test-class annotator
   marks the `commonTest` class. Ticket 33 tracks the toolkit side.
   - Cost: `expect`/`actual` classes are Beta (KT-61573), so MeshLink's
     `-Werror` test compilations need `-Xexpect-actual-classes`.
   - `ReassemblyTest`, kept once in `commonTest` with each body wrapped:
     44 mutations, 43 killed, 1 survived (`Reassembly.kt:95` `0 → 1` on
     `stream.charged == 0`, likely the equivalent survivor the prototype
     recorded at `:94`). About 3 s warm for `mutflowJvmTest`.
   - Without `-Pmutflow`: 92 Android host tests and 90 iOS simulator tests
     pass; MutFlow is not applied.
3. **A file that calls only `coUnderTest` is never annotated** (U9). It fails
   with `No active MutFlow session on this thread`. One `underTest` call in
   the same file makes the `coUnderTest` tests run under the session.
4. **The plugin disables the default hierarchy template** (U10). With
   `-Pmutflow`, `iosTest` dropped out and the iOS test compilation lost its
   `actual`. Calling `applyDefaultHierarchyTemplate()` in the gated block
   restores it. `:meshlink` has `iosMain` and `iosAdaptersMain`, so it would
   lose production code in gated runs without the workaround.
5. **The toolkit's gated KMP mode predates `commonDependencies = false`**
   (ticket 32): `docs/how-to/manual-setup.md` still says gated runs add
   common dependencies and that platform tasks may fail, and prescribes
   wrapper copies in `src/mutflowTest/kotlin`.
6. **Not re-tested:** Robolectric and cucumber-kmp suites, iOS mutation runs,
   the `MeshLink.kt` spin mutants (Shape B), and `jvm` actuals for the 18
   `expect fun` in `meshlink-crypto-sodium`.

## Recommendation

Keep the hold. The ADR's duplication cost has a solution, but adoption first
needs MeshLink's Kotlin 2.5 upgrade (worth doing on its own) and U9 and U10
fixed upstream or worked around. Re-run this experiment with the toolkit's
gated install once tickets 32 and 33 land.

## Evidence

- Session patch of the MeshLink worktree: `meshlink-mutflow-eval.patch`
  (gated block, shim files, wrapped `ReassemblyTest`, Kotlin and SKIE pins).
- Minimal reproductions for U9 and U10 are in their tickets.

## Comments

- 2026-12-31: experiment run and recorded; no MeshLink change made.
