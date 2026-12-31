---
Type: task
Status: needs-triage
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
