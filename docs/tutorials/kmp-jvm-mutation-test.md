# Tutorial: Mutation-test shared Kotlin code on the JVM

We'll create a minimal Kotlin Multiplatform project, mutation-test its common
business logic using the JVM target, and compare budgeted and full reports.
No agent client is needed for this lesson.

## Prerequisites

- Java 26 and Gradle 9.9.3 on `PATH`
- This toolkit cloned to a known absolute path
- Network access for the first build
- No ambient `MUTFLOW_*` overrides

## Step 1: Create the project

```bash
mkdir mutation-kmp-tutorial
cd mutation-kmp-tutorial
mkdir -p src/commonMain/kotlin src/commonTest/kotlin
```

Create `settings.gradle.kts`:

```kotlin
rootProject.name = "mutation-kmp-tutorial"
```

Create `build.gradle.kts`:

```kotlin
plugins {
    kotlin("multiplatform") version "2.4.21"
}

repositories { mavenCentral() }

kotlin {
    jvm()
    jvmToolchain(26)
    sourceSets {
        commonTest.dependencies { implementation(kotlin("test")) }
    }
}
```

We declare only a JVM target. This lesson does not validate Native, Android,
JS, or arbitrary multi-target dependency compatibility.
MutFlow adds dependencies to KMP common source sets. Mixed-target or unknown
projects default to gated mode, which applies MutFlow only for an opted-in
mutation run. This JVM-only lesson uses direct mode. For gated installation and
its remaining platform-resolution limitations, see
[manual setup](../how-to/manual-setup.md#configure-gated-kmp-projects).

## Step 2: Add common business logic and tests

Create `src/commonMain/kotlin/Decision.kt`:

```kotlin
package example

import io.github.anschnapp.mutflow.MutationTarget

@MutationTarget
class Decision {
    fun positive(value: Int): Boolean = value > 0
}
```

Create `src/commonTest/kotlin/DecisionTest.kt`:

```kotlin
package example

import io.github.anschnapp.mutflow.MutFlow
import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class DecisionTest {
    @Test
    fun boundary() {
        assertTrue(MutFlow.underTest { Decision().positive(1) })
        assertFalse(MutFlow.underTest { Decision().positive(0) })
        assertFalse(MutFlow.underTest { Decision().positive(-1) })
    }
}
```

Keep common tests free of JUnit imports and `@MutFlowTest`. Upstream supplies
the JVM annotation in the dedicated mutated test compilation.

## Step 3: Install KMP JVM reporting

```bash
MUTATION_TOOLKIT_DIR="/path/to/mutation-testing-agent-toolkit"
"$MUTATION_TOOLKIT_DIR/bootstrap.sh" install . --kmp
```

Use the absolute path to your clone. The installer adds mutflow, its plugin
repository, and the typed results module. Our annotation imports now resolve.

Append to `build.gradle.kts`:

```kotlin
mutflow {
    maxMutationRuns = 1
}
```

This DSL budget allows one mutation in addition to the baseline; it is not
plain JVM annotation `maxRuns`, which includes the baseline.

## Step 4: Inspect a budgeted run

```bash
gradle mutationResults '-PmutationTest.includes=example.DecisionTest' --console=plain
```

The executed mutation task is `mutflowJvmTest`, not ordinary `jvmTest`. The
task prints an aggregate summary and writes
`build/reports/mutation-results.md` alongside
`build/reports/mutation-results.json`. In GitHub Actions, the table is also
added to the workflow run's job summary. For the pinned plugin, the JSON
contains:

```json
{
  "schemaVersion": 3,
  "totalMutations": 4,
  "mutationsEvaluated": 1,
  "killed": 1,
  "untestedMutations": 3,
  "gaps": 0,
  "mutationScore": 1.0
}
```

This excerpt omits other report fields. A 100% score here describes only one
evaluated mutation, not full discovery coverage.

## Step 5: Evaluate the full scope

Replace `maxMutationRuns = 1` with:

```kotlin
mutflow {
    maxMutationRuns = Int.MAX_VALUE
}
```

Run the same command again. Expect four discovered/evaluated/killed mutations,
zero untested mutations, zero gaps, and a successful build. The report's
identities use `example.DecisionTest::boundary()`. The Markdown summary shows
the same totals and the resulting score.

## Step 6: Aggregate a library without a JVM target

Many KMP libraries have no `jvm()` target because their tests run on Android
or iOS. Adding one would change what they publish. Instead we'll generate a
separate `:mutation` module that compiles their common code for the JVM only
during mutation runs. We'll use the toolkit's convention-plugin fixture, which
needs a Java 21 toolchain:

```bash
cp -R "$MUTATION_TOOLKIT_DIR/fixtures/kmp-convention" ../aggregate-tutorial
cd ../aggregate-tutorial
"$MUTATION_TOOLKIT_DIR/bootstrap.sh" aggregate . --modules :core \
  --main-dependency org.jetbrains.kotlinx:kotlinx-coroutines-core:1.11.0 \
  --test-dependency org.jetbrains.kotlinx:kotlinx-coroutines-test:1.11.0
```

The command writes `mutation/build.gradle.kts`, gates its `include` in
`settings.gradle.kts`, and installs the toolkit in gated mode. In
`mutation/build.gradle.kts`, replace `// Add fully qualified production targets
here.` with `targets.add("fixture.Core")`.

Create `mutation/src/mutflowTest/kotlin/fixture/MutationWrapper.kt`:

```kotlin
package fixture

import io.github.anschnapp.mutflow.MutFlow
import kotlin.test.Test
import kotlin.test.assertEquals

class MutationWrapper {
    @Test
    fun upper() {
        assertEquals("large", MutFlow.underTest { Core().classify(LIMIT + 1) })
    }
}
```

Check that ordinary builds do not see the module, then run it:

```bash
./gradlew -Pfixture.android=false projects --console=plain
./gradlew -Pfixture.android=false -Pmutflow :mutation:mutationResults --console=plain
```

The first command lists only `:core`. The second runs the fixture's common
tests and our wrapper and fails because two boundary mutants in `Core.kt:6`
survive. `mutation/build/reports/mutation-results.json` records them with zero
gaps. For every option, see
[the aggregate module reference](../reference/aggregate-module.md).

## Continue

For named JVM targets, manual wiring, or module-local tasks, see
[manual setup](../how-to/manual-setup.md). For CI policies that reject
budget-limited evidence, see [the GitHub Actions guide](../how-to/run-in-github-actions.md).
