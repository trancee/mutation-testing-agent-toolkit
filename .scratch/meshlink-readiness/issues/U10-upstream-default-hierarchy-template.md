---
Type: upstream-proposal
Status: filed
Blocked by:
---

## Target

`anschnapp/mutflow`, bug issue. Title: "KMP: applying the plugin disables
Kotlin's default hierarchy template (nativeMain, iosMain, ... drop out)".

## Issue body (as filed)

Applying the mutflow plugin to a Kotlin Multiplatform project stops KGP from
applying the default hierarchy template. Intermediate source sets such as
`nativeMain`, `appleMain` or `iosMain` are then no longer part of any
compilation, and an `expect` with its `actual` there fails to compile. This
happens with only published targets and the default configuration.

KGP warns:

```text
w: ⚠️ Default Kotlin Hierarchy Template Not Applied Correctly
Explicit .dependsOn() edges were configured for the following source sets:
[jvmMutatedMain, jvmMutatedTest, linuxX64MutatedMain, linuxX64MutatedTest]
```

**Cause.** `configureJvmTarget` and `configureNativeTarget` create the
`mutatedMain` and `mutatedTest` compilations with explicit
`dependsOn(<target>Main)` and `dependsOn(<target>Test)` edges
(`MutflowKmpSupport.kt:211,218,351,369` at `v1.10.0`). KGP doesn't apply the
default template when a build has explicit `dependsOn` edges. The comment at
`configureNativeTarget` expects the edge to pull in "commonMain, nativeMain,
...", but `nativeMain` no longer exists then.

**Reproduction** (Kotlin `2.5.0`, mutflow `1.10.0`, Gradle `9.7.1`, any host):

```kotlin
// build.gradle.kts
plugins {
    kotlin("multiplatform") version "2.5.0"
    id("io.github.anschnapp.mutflow") version "1.10.0"
}
kotlin {
    jvm()
    linuxX64()
    sourceSets.commonTest.dependencies { implementation(kotlin("test")) }
}
mutflow { targets = listOf("example.Greeting") }

// src/commonMain/kotlin/example/Greeting.kt
package example

expect fun platformName(): String
class Greeting { fun greet(): String = "Hello, ${platformName()}" }

// src/jvmMain/kotlin/example/Platform.jvm.kt
package example

actual fun platformName(): String = "JVM"

// src/nativeMain/kotlin/example/Platform.native.kt
package example

actual fun platformName(): String = "Native"
```

`./gradlew compileKotlinLinuxX64` fails: "The 'expect' declaration
'example.platformName' from '<commonMain> for Native' has no 'actual'
declaration". Without the plugin it compiles. The same happens with
`commonDependencies = false` and targets mutflow doesn't publish
(`iosSimulatorArm64` with `iosMain`).

**Workaround.** Call `applyDefaultHierarchyTemplate()` in the `kotlin {}`
block. The template then applies, and `compileKotlinLinuxX64` and
`mutflowJvmTest` both pass.

**Possible fixes, open for discussion.** Since this would change what the
plugin does to a user's source-set hierarchy, I'd like your view before any
code:

1. The plugin calls `applyDefaultHierarchyTemplate()` when the user hasn't
   configured a hierarchy.
2. Document the workaround in the KMP setup section.

Either way, an intermediate source set in `example-native` would guard
against regressions. I'm happy to send a PR for whichever you prefer.

## Comments

- 2026-12-31: drafted from ticket 31; reproduced on a clean project (both the
  `linuxX64`/`nativeMain` and the gated `iosSimulatorArm64`/`iosMain` shapes),
  and the workaround checked on both. Not filed; filing needs owner approval.
- 2026-12-31: filed with owner approval as [anschnapp/mutflow#56](https://github.com/anschnapp/mutflow/issues/56) after
  checking `CONTRIBUTING.md`: bug report, no duplicates, fix left open for
  discussion. Body unwrapped for GitHub; package lines and imports added.
