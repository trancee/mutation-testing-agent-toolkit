# Mutation-test coroutine code on the JVM

Use this approach for JVM tests that use `runTest`. MutFlow `1.7.1` uses a
non-suspending `underTest` block. Only the `underTest` entry looks up the
session by thread; the active mutation is process-wide, so mutated code reached
inside the block sees it on any thread. Follow three rules:

- Call `MutFlow.underTest` on the test thread.
- Mutated code may switch dispatchers inside the block, for example with
  `withContext(Dispatchers.Default)`.
- All launched work must finish before the block returns, so no coroutine
  outlives `underTest`. Work in production or `GlobalScope` scopes, or a leaked
  job, runs unmutated or under the next session's mutant.

Prefer testing a non-suspending business-rule seam directly when that
preserves the behavior under test.

## Wrap the coroutine test

In an existing plain JVM/JUnit 6 MutFlow project, use matching coroutines
versions for the production and test source sets. The repository fixture uses:

```kotlin
implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.11.0")
testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.11.0")
```

For example, target this class:

```kotlin
package example

import io.github.anschnapp.mutflow.MutationTarget
import kotlinx.coroutines.delay

@MutationTarget
class CoroutineDecision {
    suspend fun classify(size: Int): String {
        delay(1)
        return if (size > 10) "large" else "small"
    }
}
```

Wrap the entire `runTest`, not a suspend call inside `underTest`:

```kotlin
package example

import io.github.anschnapp.mutflow.MutFlow
import io.github.anschnapp.mutflow.junit.MutFlowTest
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.withTimeout
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test
import kotlin.time.Duration.Companion.milliseconds

@MutFlowTest
class CoroutineDecisionTest {
    @Test
    fun boundaries() {
        MutFlow.underTest {
            runTest {
                withTimeout(100.milliseconds) {
                    assertEquals("small", CoroutineDecision().classify(10))
                    assertEquals("large", CoroutineDecision().classify(11))
                }
            }
        }
    }
}
```

The test scheduler owns the coroutine and its children; the block finishes or
propagates failure before `underTest` returns. The timeout uses virtual time for
scheduler-controlled delays. Set a meaningful bound below the applicable MutFlow
test budget, accounting for virtual versus wall-clock time; the example value
is not a universal budget. Setup inside `runTest` is also in the mutation scope:
a setup failure can count as a kill, so inspect the failing path. Do not nest
`underTest` inside JUnit 4 whole-method wrapping.

For gated KMP, preserve common tests and place JVM-only wrappers under
`src/mutflowTest/kotlin`; use the project's source sets and available dependencies.
Keep dispatcher injection and test-scheduler ownership consistent with the
original tests. Do not claim coverage for work that can outlive the block.

## Handle hangs and interpret results

`withTimeout` is cooperative: it cannot stop a blocking call, a CPU spin that
never checks cancellation, or a scheduler loop that prevents virtual time from
advancing. A `suspend` declaration alone does not guarantee suspension.
Do not add cancellation checks to production code merely to hide a mutant.
Use bounded, cancellation-cooperative code where its contract requires it;
otherwise preserve the worker-abort evidence and investigate the mutation or
a suitably scoped non-suspending seam. See
[troubleshooting](troubleshoot-mutation-testing.md#investigate-timeouts-without-hiding-them).

Run the selected module's `mutationResults` task and inspect current output,
including `ABORTED` gaps and untested counts. A successful wrapper does not
establish that unrelated coroutine tests, dispatchers, or platforms are covered.
