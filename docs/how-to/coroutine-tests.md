# Mutation-test coroutine code on the JVM

Use this approach for JVM tests that use `runTest`. Wrap only the suspending
action in `MutFlow.coUnderTest {}` inside the test body, so setup and
assertions run unmutated. `MutFlow.underTest {}` takes a non-suspending block;
keep it for non-suspending code. The session is looked up from the calling
thread when the block starts; the active mutation is process-wide, so mutated
code reached inside the block sees it on any thread. Follow these rules:

- Call `MutFlow.coUnderTest` from the test body on the test thread, not from a
  coroutine already moved to another dispatcher.
- Mutated code may switch dispatchers inside the block, for example with
  `withContext(Dispatchers.Default)`.
- All launched work must finish before the block returns, so no coroutine
  outlives `coUnderTest`. Work in production or `GlobalScope` scopes, or a
  leaked job, runs unmutated or under the next session's mutant.
- Close test-created objects that run work in their own scope before
  `runTest` returns; see [close objects that own a scope](#close-objects-that-own-a-scope).

Do not wrap the whole `runTest` in `underTest`: setup then runs mutated, and a
mutant that only breaks setup counts as a kill without the action being checked.

## Wrap the suspending action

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

Create the object under test outside the block and wrap only the call:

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
    fun boundaries() = runTest {
        val decision = CoroutineDecision()
        val (small, large) = withTimeout(100.milliseconds) {
            MutFlow.coUnderTest { decision.classify(10) to decision.classify(11) }
        }
        assertEquals("small", small)
        assertEquals("large", large)
    }
}
```

The test scheduler owns the coroutine and its children; the block finishes or
propagates failure before `coUnderTest` returns. The timeout uses virtual time for
scheduler-controlled delays. Set a meaningful bound below the applicable MutFlow
test budget, accounting for virtual versus wall-clock time; the example value
is not a universal budget. `coUnderTest` and `underTest` share one lock, so do
not nest them, and do not call either inside JUnit 4 whole-method wrapping.

For gated KMP, wrap the suspending action in shared tests with
`MutationScope.coUnderTest` from the
[`MutationScope` shim](manual-setup.md#share-tests-through-mutationscope). A
test file whose wrapped calls are all `coUnderTest` needs a copy under
`src/mutflowTest/kotlin` instead, because MutFlow `1.10.0` does not mark it
([anschnapp/mutflow#55](https://github.com/anschnapp/mutflow/issues/55)).
Keep dispatcher injection and test-scheduler ownership consistent with the
original tests. Do not claim coverage for work that can outlive the block.

## Close objects that own a scope

Some production objects launch work in their own scope, for example
`CoroutineScope(SupervisorJob() + dispatcher)`, and tests inject the test
dispatcher. That work runs on the test scheduler but is not a child of the
`runTest` coroutine, so `runTest` does not cancel it. When a mutant keeps such
an object busy, `runTest(timeout = …)` fires and cancels the `coUnderTest`
block, which deactivates the mutant. Work that spins only on a mutated
condition then stops by itself. Work that a mutant left in a stuck state keeps
running: `runTest` cleanup keeps advancing the scheduler until it is idle,
which never happens. The test hangs until MutFlow's own timeout records the
mutant as `TimedOut` and fails the test task, or until MutFlow aborts the test
JVM and later runs go untested.

For example, this class waits in its own scope until nothing pauses it. The
test pauses it during setup and resumes it inside the block. The mutant that
removes the `resume` call leaves the pause in place, so the `yield()` loop
never ends, even after the mutant is deactivated:

```kotlin
package example

import io.github.anschnapp.mutflow.MutationTarget
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.yield

@MutationTarget
class Starter(dispatcher: CoroutineDispatcher) : AutoCloseable {
    private val scope = CoroutineScope(SupervisorJob() + dispatcher)
    private val pauses = mutableSetOf<String>()
    var started = false
        private set

    fun pause(reason: String) {
        pauses += reason
    }

    fun resume(reason: String) {
        pauses -= reason
    }

    fun start() {
        scope.launch {
            while (true) {
                if (pauses.isEmpty()) {
                    started = true
                    return@launch
                }
                yield()
            }
        }
    }

    override fun close() = scope.cancel()
}
```

Close every such object in a `finally` inside `runTest`, so its scope is
cancelled before the cleanup drains the scheduler:

```kotlin
package example

import io.github.anschnapp.mutflow.MutFlow
import io.github.anschnapp.mutflow.junit.MutFlowTest
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import kotlin.time.Duration.Companion.milliseconds

@MutFlowTest
class StarterTest {
    @Test
    fun startsWhenNothingPauses() = starterTest { starters ->
        val starter = Starter(StandardTestDispatcher(testScheduler)).also(starters::add)
        starter.pause("setup")
        MutFlow.coUnderTest {
            starter.start()
            starter.resume("setup")
            delay(1)
        }
        assertTrue(starter.started)
    }

    private fun starterTest(body: suspend TestScope.(MutableList<Starter>) -> Unit) =
        runTest(timeout = 500.milliseconds) {
            val starters = mutableListOf<Starter>()
            try {
                body(starters)
            } finally {
                starters.forEach(Starter::close)
            }
        }
}
```

Register each object as the test creates it, and use the object's public
close or stop API rather than cancelling its internals. Closing runs outside
`coUnderTest`, so it is not mutated. The `runTest` timeout then surfaces as an
ordinary test failure, which MutFlow records as a kill.
Choose a timeout between two bounds. It must exceed the test's slowest normal
duration, including a cold first test in the JVM; otherwise the baseline run
fails. It must also stay well below MutFlow's per-test budget, which by default
is three times the test's baseline duration plus one second; otherwise MutFlow
may interrupt the test first and record `TimedOut`. For fast tests that budget
is just over one second, so 500 to 750 milliseconds leaves margin on both sides.

In the example, all four mutants are killed, including the `resume` removal.
Without the `finally`, that mutant hangs the test and MutFlow aborts the test
JVM. Test what `close()` does in its own test, because the cleanup is not
mutated here. The pattern needs the object to expose a cancelling close; if it
does not, treat the hang as described below.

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
