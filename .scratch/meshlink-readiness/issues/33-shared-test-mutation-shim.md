---
Type: task
Status: resolved
Blocked by:
---

## Problem

Gated KMP mode asks for wrapper copies in `src/mutflowTest/kotlin`, because
`commonTest` cannot name `MutFlow` when the runtime does not resolve for
every target. Copies drift from the suites they copy; that duplication is the
main cost MeshLink ADR 0022 names.

Ticket 31 showed a copy-free shape on MeshLink:

```kotlin
// commonTest
internal expect object MutationScope {
    fun <T> underTest(block: () -> T): T
    suspend fun <T> coUnderTest(block: suspend () -> T): T
}

// jvmTest (exists only in the gated run)
internal actual typealias MutationScope = io.github.anschnapp.mutflow.MutFlow

// androidHostTest, iosTest, ... (every other test source set)
internal actual object MutationScope {
    actual fun <T> underTest(block: () -> T): T = block()
    actual suspend fun <T> coUnderTest(block: suspend () -> T): T = block()
}
```

On the JVM the call resolves to `MutFlow.underTest`, so MutFlow's
test-class annotator marks the `commonTest` class, and the shared suite runs
once per mutation. Other targets run the block unchanged.

## Constraints

- `expect object` and `actual typealias` are Beta (KT-61573). Projects with
  `-Werror` need `-Xexpect-actual-classes` on test compilations only.
- Needs `commonDependencies = false` (ticket 32).
- U9: a file that calls only `coUnderTest` is not annotated. Until U9 is
  fixed, such a file needs one `underTest` call, or the guidance must say the
  class will fail with "No active MutFlow session".
- One actual per non-JVM test source set. With a hierarchy (`iosTest`,
  `appleTest`) one actual covers several targets.

## Scope

- Decide whether the installer generates the shim (name, package, source
  sets) or the docs describe it; the saboteur and refactor specialist in both
  adapters must then write `MutationScope.underTest` in `commonTest` instead
  of copies.
- Update the contract checker if the coroutine or wrapper rules name
  `MutFlow.underTest` literally.
- Fixture proof in `fixtures/kmp-convention`: a shared test that is
  mutation-tested in the gated run and passes on the other targets.

## Comments

- 2026-12-31: opened from ticket 31.
- 2026-12-31: unblocked; ticket 32 is resolved.
- 2026-12-31: triaged and claimed on `feat/kmp-mutation-scope-shim`. Decisions:
  - The saboteur creates the shim from a documented template; the installer
    only wires the build. Files: `commonTest/…/MutationScope.kt` (expect),
    `mutflowTest/…/MutationScope.mutflow.kt` (typealias to `MutFlow`),
    `jvmTest/…/MutationScope.jvm.kt` (passthrough for an ordinary JVM target),
    and `MutationScope.<sourceSet>.kt` passthroughs in the widest non-JVM test
    source sets, never in `commonTest`.
  - The gated block excludes `**/MutationScope.jvm.kt` from `jvmTest`;
    `install` adds the exclude to unedited earlier blocks.
  - The shim is the default for shared tests. `mutflowTest` copies stay only
    for files that call only `coUnderTest` (U9, no placeholder `underTest`
    calls) and for projects that refuse Beta expect/actual classes.
  - `-Xexpect-actual-classes` goes on test compilations only when the module
    treats warnings as errors.
  - The saboteur compiles ordinary test compilations and reports unbuildable
    targets as unverified; the refactor specialist edits shared tests in place.
  - Aggregate modules move to a follow-up ticket.
- 2026-12-31: the Copilot saboteur has no shell, so the reviewer in both
  adapters runs the ordinary test compile check after the saboteur reports new
  shim files, and reports targets the host cannot build as unverified.
- 2026-12-31: resolved on `feat/kmp-mutation-scope-shim`.
  - The installer adds the `jvmTest` exclude to fresh gated blocks and to
    unedited earlier blocks; an edited anchor stops it with manual steps.
  - The template lives in `.mutation-testing/AGENT-USAGE.md`. Both saboteurs,
    refactor specialists, reviewers and skills use it, and the contract checker
    pins the new rules and the `MutationScope.jvm.kt` name.
  - The fallback copy for coroutine-only files needs an explicit `@MutFlowTest`,
    because U9 applies to `mutflowTest` files too.
  - Proof: `scripts/test-kmp-convention-fixture.py` runs the shared `CoreTest`
    through the shim in the gated run (with a surviving `>` to `>=` mutant),
    runs the annotated coroutine copy, passes ordinary `jvmTest`,
    `iosSimulatorArm64Test` and `testAndroidHostTest`, and shows the gated JVM
    test compile fails with a redeclaration without the exclude.
  - Aggregate modules moved to ticket 34.
