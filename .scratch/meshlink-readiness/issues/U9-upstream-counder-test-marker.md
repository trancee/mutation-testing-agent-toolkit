---
Type: upstream-proposal
Status: filed
Blocked by:
---

## Target

`anschnapp/mutflow`, bug issue. Title: "KMP: a commonTest class that only
calls `coUnderTest` is not annotated on the jvm() target".

## Issue body (as filed)

In a Kotlin Multiplatform project, a `commonTest` class whose file calls
`MutFlow.coUnderTest {}` but never `MutFlow.underTest {}` fails on
`mutflowJvmTest`:

```text
java.lang.IllegalStateException: No active MutFlow session on this thread.
Use @MutFlowTest annotation or call underTest(run, selection, shuffle) directly.
```

The README's KMP section says "Suspending actions use `MutFlow.coUnderTest {}`
on every target" (`README.md:738`).

**Cause.** `TestClassAnnotator` synthesizes `@MutFlowTest` only when the file
contains a call named `underTest` on `MutFlow`
(`TestClassAnnotator.kt:52,113` at `v1.10.0`). `coUnderTest` doesn't match,
so the class runs as a plain test and `coUnderTest` finds no session.

**Reproduction** (Kotlin `2.5.0`, mutflow `1.10.0`, Gradle `9.7.1`):

```kotlin
// build.gradle.kts
plugins {
    kotlin("multiplatform") version "2.5.0"
    id("io.github.anschnapp.mutflow") version "1.10.0"
}
kotlin {
    jvm()
    sourceSets {
        commonMain.dependencies { implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.11.0") }
        commonTest.dependencies {
            implementation(kotlin("test"))
            implementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.11.0")
        }
    }
}
mutflow { targets = listOf("example.Calculator") }

// src/commonMain/kotlin/example/Calculator.kt
package example

class Calculator {
    suspend fun isPositive(value: Int): Boolean = value > 0
}

// src/commonTest/kotlin/example/CalculatorTest.kt
package example

import io.github.anschnapp.mutflow.MutFlow
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class CalculatorTest {
    private val calculator = Calculator()

    @Test
    fun positive() = runTest { assertTrue(MutFlow.coUnderTest { calculator.isPositive(1) }) }

    @Test
    fun zero() = runTest { assertFalse(MutFlow.coUnderTest { calculator.isPositive(0) }) }
}
```

`./gradlew mutflowJvmTest`: both tests fail with the exception above. Adding
one test that calls `MutFlow.underTest { true }` to the same file makes the
run pass: 4 mutations discovered, 4 killed.

**Suggested fix.** Treat `coUnderTest` as a marker too (a set of marker
names instead of one), with a `TestClassAnnotator` test for a
`coUnderTest`-only file. I'm happy to send a PR if this direction works for
you.

## Comments

- 2026-12-31: drafted from ticket 31; reproduced on a clean project. Not
  filed; filing needs owner approval.
- 2026-12-31: filed with owner approval as [anschnapp/mutflow#55](https://github.com/anschnapp/mutflow/issues/55) after
  checking `CONTRIBUTING.md`: bug report, no duplicates, fix left open for
  discussion. Body unwrapped for GitHub; package lines and imports added.
