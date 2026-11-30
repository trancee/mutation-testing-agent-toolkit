# Mutation-test Robolectric tests in a JVM companion

Use this path when a Kotlin/JVM module already runs Robolectric tests and
contains JVM-compatible copies of the code under test. MutFlow `1.7.1` does
not instrument Android Gradle Plugin host-test compilations. This guide does
not configure an Android module or create a companion automatically; preserve
the original Android tests and their runner.

## Prepare the companion

Configure the companion's JUnit 4 and Robolectric dependencies and runtime
before installation. The local fixture was tested with Kotlin `2.4.21`,
MutFlow `1.7.1`, Robolectric `4.18.1`, a Java `26` test toolchain, and
Gradle `9.9.3` running on Java `25`; CI uses the same Gradle version on Java
`26`. Kotlin `2.4.21` documents Gradle support through `9.7.0`, so that Gradle
version is outside the documented range.
See the [fixture build](../../fixtures/robolectric-jvm/build.gradle.kts) for
its Maven repositories, AndroidX AAR class extraction, Android framework jar,
and test-worker JVM arguments. Its SDK 33 test is manifest-free; real Android
resources, manifests, and variants require their own configuration.

Install the runner in the selected JVM module:

```bash
"/absolute/toolkit/bootstrap.sh" install "/absolute/project" --junit4 --robolectric --module :mutation
```

Omit `--module` for a root JVM module. `--robolectric` requires `--junit4`;
it does not install Robolectric dependencies or configure an Android plugin.
The installed runner is tracked by the manifest and updated only when it has
not been locally modified. The installer refuses an untracked conflicting file.

## Prepare a mutation test

In the companion, use the installed runner and the **JUnit 4** MutFlow
annotation:

```kotlin
import android.net.Uri
import ch.trancee.mutation.robolectric.MutFlowRobolectricTestRunner
import io.github.anschnapp.mutflow.junit4.MutFlowTest
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

@RunWith(MutFlowRobolectricTestRunner::class)
@MutFlowTest(wrapTestMethods = true)
@Config(sdk = [33], manifest = Config.NONE)
class DecisionMutationTest {
    @Test fun decision() {
        assertTrue(Decision().allowed(Uri.parse("https://example.test:8080").port))
    }
}
```

The fixture's `Decision` class provides `allowed`.
Whole-test wrapping includes setup and rules in the mutation scope. Do not
nest `MutFlow.underTest` inside it. Select one Robolectric SDK variant per
test method; the runner rejects multiple variants because MutFlow's partial-run
check counts methods, not variants. Set per-class mutation budgets in the same
JUnit 4 annotation, preserving `wrapTestMethods = true`.

The runner delegates to `MutFlowRun` inside Robolectric's sandbox helper:
Robolectric executes test bodies on a sandbox thread, while MutFlow sessions are
thread-keyed. It excludes the MutFlow package from sandbox acquisition so the
runner and test share the session. See the released
[Robolectric helper hook](https://github.com/robolectric/robolectric/blob/robolectric-4.18.1/robolectric/src/main/java/org/robolectric/RobolectricTestRunner.java)
and [classloader configuration builder](https://github.com/robolectric/robolectric/blob/robolectric-4.18.1/sandbox/src/main/java/org/robolectric/internal/bytecode/InstrumentationConfiguration.java).

## Run and interpret

```bash
./gradlew :mutation:mutationResults '-PmutationTest.includes=example.DecisionMutationTest' --console=plain
```

Use the module's actual task path and test class. A mutation run stops at its
first failing test, so `killedByTests` names only that test. Strict survivors
and timed-out mutations fail the Gradle task after writing the current JSON and
Markdown reports. A successful Robolectric run simulates a host JVM, not device behavior.
