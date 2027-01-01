# How to set up mutation testing manually

Use this guide when the root `bootstrap.sh install` command does not fit your
project, or when you want to control each step yourself.

## Supported build-file layouts

The installer edits `build.gradle.kts` only around its top-level `plugins {}`
and `dependencies {}` blocks. It ignores braces in comments, strings, and
string templates, so it accepts:

- multiline or one-line `plugins` blocks, such as
  `plugins { kotlin("jvm") version "2.5.0" }`, which it expands to one entry
  per line;
- spacing and comment variants such as `plugins{` or `plugins { // build plugins`;
- imports, comments, and a `buildscript {}` block before `plugins {}`. The
  results script is applied directly after the `plugins {}` block.

A build file without a top-level `plugins {}` block, for example one that
declares plugins only inside `allprojects {}`, is refused before any write.
Groovy `build.gradle` files are not edited. A missing top-level
`dependencies {}` block is appended.

## Convention-plugin projects

When Kotlin is applied by `build-logic`, `buildSrc`, or another included build,
the installer resolves the pin in this order:

1. `--kotlin-version`;
2. the module build file's top-level `plugins {}` block;
3. the root `gradle/libs.versions.toml`;
4. the `kotlin` version in an included-build catalog: the
   `gradle/libs.versions.toml` of `build-logic`, `buildSrc`, and each
   `includeBuild("…")` in the root `settings.gradle.kts`, then each
   `versionCatalogs { from(files("…")) }` path in those settings files, resolved
   relative to the settings file that declares it. Comments are ignored;
5. Gradle's `kotlinCompilerClasspath` dependency insight. If Gradle fails, the
   installer prints its output.

The `--kmp` option selects the kind, `jvm` or `multiplatform`, unless the module
build file applies one explicitly. Use `--print-snippet` to preview without
changing files: it runs the toolkit-file conflict dry-run and prints a unified
diff of the exact Gradle edits an install writes.

For KMP modules, convention-plugin module `plugins {}` blocks are preserved and
gated mode is used. A plain JVM module whose Kotlin comes from a convention
plugin is refused before any write, because the installer cannot add the
mutflow plugin there. Apply `id("io.github.anschnapp.mutflow") version "1.10.0"`
and `mutflow { enabled = true }` in the convention plugin, or follow the steps
below.

## Version catalog pins

The installer writes the plugin and runner versions it adds to the root
`gradle/libs.versions.toml` when that file exists and the root
`settings.gradle.kts` declares no `versionCatalogs {}`. It appends any of these
entries the catalog does not already have:

```toml
[versions]
mutflow = "1.10.0"

[libraries]
mutflow-junit4 = { module = "io.github.anschnapp.mutflow:mutflow-junit4", version.ref = "mutflow" }

[plugins]
mutflow = { id = "io.github.anschnapp.mutflow", version.ref = "mutflow" }
kotlin-multiplatform = { id = "org.jetbrains.kotlin.multiplatform", version.ref = "kotlin" }
```

The build files then use aliases:

- In gated mode, the root build applies `alias(libs.plugins.mutflow) apply false`
  and `alias(libs.plugins.kotlin.multiplatform) apply false`.
- In a direct module, the module applies `alias(libs.plugins.mutflow)`.
- In JUnit 4 mode, the module depends on `testImplementation(libs.mutflow.junit4)`.

The `mutflow-junit4` library entry is added only in JUnit 4 mode, and the
`kotlin-multiplatform` plugin entry only when a gated root has no Kotlin
Multiplatform pin yet. Existing entries are reused when they resolve to the
supported versions:

- An existing plugin or library entry for the same ID or module keeps its own
  alias.
- An existing `kotlin` version key is reused for the Kotlin Multiplatform entry.

The installer stops without writing when any of these holds:

- an existing entry or version key resolves to another version;
- an existing entry has no resolvable version;
- the alias `mutflow`, `mutflow-junit4` or `kotlin-multiplatform` already names
  another entry.

Projects without that catalog, or with custom `versionCatalogs`, get literal
pins such as `id("io.github.anschnapp.mutflow") version "1.10.0" apply false`.
Pins written by an earlier install are left as they are.

## Prerequisites

- Java 26
- Gradle 9.9.3 to reproduce the repository's integration-tested baseline
- Kotlin 2.5.0
- Python 3.10 or newer (required by the root `bootstrap.sh` install/update command)

Kotlin `2.5.0` lists Gradle `9.8.1` as its latest fully supported version.
The toolkit integration tests pass on Gradle `9.9.3`, but that does not extend
Kotlin's documented support range. Check the
[Kotlin Gradle plugin compatibility table](https://kotlinlang.org/docs/gradle-configure-project.html#check-for-compatibility)
when choosing a version for your project.

## Copy files

Commit or save your target project's existing changes first. Review and merge
toolkit-owned files rather than overwriting customizations.

Copy these shared assets from the toolkit checkout into your project root:

- `.mutation-testing/AGENT-USAGE.md`, the client-neutral installed agent guide
- `.mutation-testing/mutation-results.gradle.kts`
- `.mutation-testing/mutation-results-src/`, the typed results module, built as a Gradle included build

The root installer creates `.mutation-testing/manifest.json`. Do not copy or
edit that metadata file by hand. A manual installation without a manifest
cannot use `bootstrap.sh update`. The updater stops before writing. Update the
files manually. Do not copy internal installer or updater scripts into the
target project.

Copy each client layer you plan to use:

| Client | Files |
|--------|-------|
| OMP | `.omp/agents/` and `.omp/skills/mutation-testing/` |
| Copilot CLI | `.github/skills/mutation-testing/` and all five `.github/agents/mutation-testing-*.agent.md` profiles |

Gradle-only execution needs neither client. For a dual-client installation,
copy both client layers. The root installer installs both adapters when the
project fits its supported layout.

Append a mutation-testing pointer to the existing `AGENTS.md` without
replacing project policy: `For mutation-testing setup, execution, audits, or
troubleshooting, read [.mutation-testing/AGENT-USAGE.md](.mutation-testing/AGENT-USAGE.md) first.`
The setup command installs this guide and adds the pointer once. Conflicts and
symlinked destinations stop setup before modification.

## Add plugin management

Edit `settings.gradle.kts` to add the plugin management block:

```kotlin
pluginManagement {
    repositories {
        mavenCentral()
        gradlePluginPortal()
    }
}
```

mutflow is published to Maven Central only, not the Gradle Plugin Portal. `mavenCentral()` is required.

In the same file, include the typed results build after the `plugins` or
`dependencyResolutionManagement` blocks:

```kotlin
includeBuild(".mutation-testing/mutation-results-src")
```

For Groovy `settings.gradle`, use `includeBuild '.mutation-testing/mutation-results-src'`.
The include is unconditional; Gradle compiles the results build only when the
results script resolves it.

## Add the mutflow plugin

Edit `build.gradle.kts` to apply the plugin:

```kotlin
plugins {
    id("io.github.anschnapp.mutflow") version "1.10.0"
    // ... existing plugins
}
```

## Apply the results task

Apply the custom Gradle task that captures mutation results:

```kotlin
apply(from = rootProject.file(".mutation-testing/mutation-results.gradle.kts"))
```

## Typed results module

The mutation-results task delegates to `ch.trancee.mutation` classes built from
`.mutation-testing/mutation-results-src/`. That directory is a standalone
Gradle build named `mutation-testing-results`, with group
`ch.trancee.mutation`. The results script adds it to its own `buildscript`
classpath, and the settings `includeBuild` substitutes the local build for
that coordinate, so no version or publication is needed.

The build applies Kotlin JVM and serialization plugins, not `kotlin-dsl`.
The toolkit does not create or edit `buildSrc/`; an existing user-owned
`buildSrc` stays independent. The toolkit validates MutFlow `1.10.0` with Kotlin
`2.5.0`; keep the compiler pinned to this tested version unless you update
and revalidate the pair. The setup command resolves direct Kotlin
plugin pins and aliases in the default `gradle/libs.versions.toml` catalog,
including version references, and adds its own pins there as described in
[version catalog pins](#version-catalog-pins). Custom catalog names, nonstandard plugin blocks,
and custom `projectDir` mappings require manual setup.

## Add test dependencies

Add JUnit Jupiter dependencies. The mutflow plugin supplies its matching
JUnit 6 integration automatically:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter-api:6.1.3")
    testImplementation("org.junit.platform:junit-platform-launcher:6.1.3")
}

tasks.test {
    useJUnitPlatform()
}
```

### Use JUnit 4 in a plain JVM module

Pass `--junit4` to the root `bootstrap.sh install` command instead of the
default JUnit 6 adapter. For manual
setup, keep the project's JUnit 4 engine and add the MutFlow runner:

```kotlin
dependencies {
    testImplementation("io.github.anschnapp.mutflow:mutflow-junit4:1.10.0")
    testImplementation("junit:junit:4.13.2")
}

extra["mutationTest.junitFramework"] = "junit4"
```

The results script selects Gradle's JUnit 4 runner for the `test` task. A
mutation-tested class uses `@RunWith(MutFlowRunner::class)` from
`io.github.anschnapp.mutflow.junit4`. If you need a per-class budget, use
that package's `@MutFlowTest(maxRuns = ...)`. Do not combine JUnit 4 and
JUnit 6 integrations in one test source set. Existing custom JUnit 4 runners
need a manual MutFlow adapter.
For a preconfigured Kotlin/JVM Robolectric companion, see
[the Robolectric guide](robolectric-jvm-companion.md); Android host-test
compilations are not instrumented.

## Configure mutflow

Add the mutflow configuration block to `build.gradle.kts`:

```kotlin
mutflow {
    enabled = true
}
```

## Annotate your code

Add `@MutationTarget` to business-logic classes. Plain JVM projects that use
JUnit 6 use `@MutFlowTest`. Plain JVM projects that use JUnit 4 use
`@RunWith(MutFlowRunner::class)`. KMP common tests stay plain `kotlin.test`.
The targeting agent handles these annotations through either client entry
point. To annotate code by hand, see the
[bootstrap tutorial](../tutorials/bootstrap-existing-project.md) for examples
of `@MutationTarget` and `MutFlow.underTest`. Put `@file:MutationTarget`
before the package declaration for top-level functions. Target nested classes
independently.

## Configure gated KMP projects

For mixed or unknown target sets, the installer defaults to gated mode. To
request it explicitly, run:

```bash
"/absolute/toolkit/bootstrap.sh" install "/absolute/target" --kmp --gated --module :module
```

In the generated `mutation-testing: gated-kmp` block, add production class
patterns to the `MutflowExtension`, for example `targets.add("example.Decision")`.
Wrap calls in shared tests through the
[`MutationScope` shim](#share-tests-through-mutationscope), not `MutFlow`
directly. Run `./gradlew -Pmutflow :module:mutationResults`.
The gate is on only when `mutflow` is empty or `true`, or when
`mutationTest.enabled` is `true`; both comparisons ignore case. Any other
value, such as `-Pmutflow=false`, leaves MutFlow unapplied and does not fail
configuration. The predicate uses Gradle providers, so it works with the
configuration cache.

Earlier installs enabled the gate whenever `mutflow` was set, even to `false`.
`bootstrap.sh update` does not edit build files. To upgrade, rerun the same
`bootstrap.sh install … --kmp --module :module` command, or rerun
`bootstrap.sh aggregate` for an aggregate module. The installer replaces only
the unedited generated predicate in the `mutation-testing: gated-kmp` block,
and the aggregate generator rewrites its managed settings block. If you edited
the predicate, the installer stops; replace it by hand with:

```kotlin
val mutationTestingEnabled =
    providers.gradleProperty("mutflow").map { it.isEmpty() || it.equals("true", ignoreCase = true) }
        .getOrElse(false) ||
        providers.gradleProperty("mutationTest.enabled").map { it.equals("true", ignoreCase = true) }
            .getOrElse(false)
```

The ordinary build does not apply MutFlow. In a gated run, the generated block
sets `commonDependencies.set(false)`, so MutFlow adds its runtime only to JVM
test source sets and leaves `commonMain`, `commonTest`, and iOS and Android
dependency resolution unchanged. The block also calls
`applyDefaultHierarchyTemplate()`: MutFlow `1.10.0` adds `dependsOn` edges that
turn off Kotlin's implicit default hierarchy, which would drop intermediate
source sets such as `iosMain` and `nativeMain`
([anschnapp/mutflow#56](https://github.com/anschnapp/mutflow/issues/56)). With
both settings, the module's other targets still compile with `-Pmutflow`.
Mutation tests still run on the JVM only, so a gated run does not validate
other targets' tests.

If the module configures its own hierarchy with `applyHierarchyTemplate` or
explicit `dependsOn` edges, delete the `applyDefaultHierarchyTemplate()` line.
Keep the comment above it: while that comment remains, reinstalling does not
add the call back.

Blocks from earlier installs lack these settings. Rerun the same
`bootstrap.sh install` command to add them to an unedited block. If you edited
the block, the installer stops; add `commonDependencies.set(false)` inside
`MutflowExtension` and `applyDefaultHierarchyTemplate()` inside
`KotlinMultiplatformExtension` by hand. A block without the `jvmTest` exclude
described in the next section gets it the same way.

### Share tests through MutationScope

Shared tests in `commonTest` compile for every target, so they cannot name
`MutFlow`. A test-only `MutationScope` object stands in for it: in a gated run
it is a typealias to `MutFlow`, and in every other compilation it just runs the
block. Put these files in the package of the shared tests that use it, and keep
the file names:

```kotlin
// src/commonTest/kotlin/example/MutationScope.kt
package example

internal expect object MutationScope {
    fun <T> underTest(block: () -> T): T

    suspend fun <T> coUnderTest(block: suspend () -> T): T
}
```

```kotlin
// src/mutflowTest/kotlin/example/MutationScope.mutflow.kt, compiled only with -Pmutflow
package example

internal actual typealias MutationScope = io.github.anschnapp.mutflow.MutFlow
```

```kotlin
// src/jvmTest/kotlin/example/MutationScope.jvm.kt, and one copy per other test source set,
// such as src/iosTest/kotlin/example/MutationScope.iosTest.kt
package example

internal actual object MutationScope {
    actual fun <T> underTest(block: () -> T): T = block()

    actual suspend fun <T> coUnderTest(block: suspend () -> T): T = block()
}
```

Then wrap calls in shared tests, for example
`assertEquals("large", MutationScope.underTest { Decision().classify(11) })`, and
use `MutationScope.coUnderTest` for suspending actions inside `runTest`, as in
[coroutine tests](coroutine-tests.md).

- Add the `jvmTest` passthrough only when the module has an ordinary `jvm()`
  target. Always add one in the widest test source sets that together cover the
  other targets, such as `iosTest`, `appleTest`, or `nativeTest`, plus
  `androidHostTest` or `androidUnitTest`. Never put one in `commonTest`.
- The gated block excludes `**/MutationScope.jvm.kt` from `jvmTest`, so a gated
  run compiles the typealias instead. Without the exclude, the gated JVM test
  compilation fails with `Redeclaration: actual typealias MutationScope`.
- `expect`/`actual` classes are Beta
  ([KT-61573](https://youtrack.jetbrains.com/issue/KT-61573)) and Kotlin warns
  about them. If the module treats warnings as errors, add
  `-Xexpect-actual-classes` to its test compilations only. Inside the module's
  `kotlin { }` block, skip the metadata target: its compilations are not named
  `main`, so a filter on the compilation name alone also catches them.

  ```kotlin
  targets
      .matching { it.platformType != org.jetbrains.kotlin.gradle.plugin.KotlinPlatformType.common }
      .configureEach {
          compilations
              .matching { it.name != org.jetbrains.kotlin.gradle.plugin.KotlinCompilation.MAIN_COMPILATION_NAME }
              .configureEach {
                  compileTaskProvider.configure { compilerOptions.freeCompilerArgs.add("-Xexpect-actual-classes") }
              }
      }
  ```

- MutFlow `1.10.0` marks a test class only when its file calls `underTest`
  ([anschnapp/mutflow#55](https://github.com/anschnapp/mutflow/issues/55)). For
  a file whose wrapped calls are all `coUnderTest`, keep the shared test
  unwrapped and add a copy under `src/mutflowTest/kotlin` that calls
  `MutFlow.coUnderTest` and is annotated with `@MutFlowTest` from
  `io.github.anschnapp.mutflow.junit`. Do not add a placeholder `underTest`
  call. Use copies as well if the project does not accept Beta `expect`/`actual`
  classes.
- An aggregate `:mutation` module generates the typealias for every
  aggregated package that declares the shim; see the
  [aggregate reference](../reference/aggregate-module.md#mutationscope-shim).
  Keep the `commonTest` declaration and the passthroughs in each library.
- After adding the shim, run the ordinary test compilations without
  `-Pmutflow`, for example `./gradlew :module:compileTestKotlinJvm`, for every
  target your host can build.

When a module has no JVM target and adding `jvm()` would change its
publications, generate a separate aggregate module instead:
`bootstrap.sh aggregate "/absolute/target" --modules :module`. See
[the aggregate module reference](../reference/aggregate-module.md).

## Configure KMP JVM projects

For KMP, replace the plain JVM plugin and test-dependency instructions above
with this module build (keep the settings include for the typed results build):

```kotlin
plugins {
    kotlin("multiplatform") version "2.5.0"
    id("io.github.anschnapp.mutflow") version "1.10.0"
}

apply(from = rootProject.file(".mutation-testing/mutation-results.gradle.kts"))

repositories { mavenCentral() }

kotlin {
    jvm()
    jvmToolchain(26)
    sourceSets {
        commonTest.dependencies { implementation(kotlin("test")) }
    }
}
```

Keep common tests free of JUnit annotations. Upstream adds `@MutFlowTest` in
the mutated JVM compilation. `targets` contains production class or file
patterns, not source-set or task names.

```kotlin
mutflow {
    enabled = true
    maxMutationRuns = 30
}
```

Run `gradle mutationResults`. The adapter selects dedicated
`mutflow<Target>Test` JVM tasks and their report directories. Normal `jvmTest`
is not a mutation run.
KMP JVM uses MutFlow's generated JUnit 6 integration. Use `--junit4` only for
plain JVM modules.
MutFlow dependencies are added to common source sets, so all declared targets
must resolve compatible variants. In the validated `1.10.0` baseline, MutFlow
publishes JVM, `linuxX64`, and `mingwX64`, but not iOS or Android Native
variants. Selecting only `mutflowJvmTest` does not avoid those dependencies.
For mixed targets, use the gated procedure above instead of direct application.

For a conventional multi-module project with a catalog alias and the default
module directory mapping, install from the build root and select the module:

```bash
"/absolute/toolkit/bootstrap.sh" install "/absolute/target" --kmp --module :module
./gradlew -Pmutflow :module:mutationResults
```

The toolkit files and the settings include are installed at the root. Only the selected
module build file receives the gated mutflow and results wiring when the
target set is mixed or unknown. For a recognized JVM-only module, omit
`-Pmutflow` unless you requested `--gated`.

The gate keeps MutFlow and the typed results build out of ordinary builds.
Gradle reads the included build's settings, but compiles it only when an
opted-in run applies the results script. Published artifacts are unaffected.
Measured on `fixtures/kmp-convention` (Gradle 9.9.3, macOS arm64, warm daemon,
`help` task, `-Pfixture.android=false`, median of five runs):

| Build | Without install | With gated install |
|-------|-----------------|--------------------|
| First build of a fresh checkout | 6.5 s | 7.2 s |
| Later builds, configuration cache off | 1.2 s | 1.3 s |
| Later builds, configuration cache reused | 0.7 s | 1.0 s |

Before the included build, the toolkit generated a `buildSrc` that Gradle
compiled for every build, and edits to it invalidated every build script.

## Verify setup

Run from the configured module, using its wrapper when available:

```bash
gradle mutationResults '-PmutationTest.includes=example.CalculatorTest'
```

Replace the filter with your test class. Expect
`build/reports/mutation-results.md` for the human-readable summary and
`build/reports/mutation-results.json` with `schemaVersion: 3` and current
class-qualified identities. GitHub Actions also adds the summary table to the
workflow run's job summary. Strict survivors/timeouts fail the task after
writing both reports. Compilation or no-match discovery failures may produce
no current report. For direct filters and exit semantics, see the
[command reference](../reference/mutation-testing-command.md#direct-gradle-execution).

## Upgrade an existing installation

Use the root command from a toolkit checkout that has been fast-forwarded to an
approved source revision. The updater reads only that local checkout. It does
not fetch or execute remote code. This repository currently has no tagged stable
release channel, so updates use the exact local checkout and record its Git
revision when available.

```bash
git -C "/absolute/toolkit" pull --ff-only
"/absolute/toolkit/bootstrap.sh" update "/absolute/target" --dry-run
"/absolute/toolkit/bootstrap.sh" update "/absolute/target"
```

The updater requires a valid `.mutation-testing/manifest.json`. If it is absent
or invalid, the updater stops before writing. It does not adopt an untracked
installation. The manifest records the source revision and SHA-256 hashes for
managed toolkit files. Files matching
their last installed hash can be updated. Local edits, missing managed files,
symlinks, and incompatible file types are preserved and reported. After
reviewing a specific diff, approve only that exact project-relative file with a
repeated `--force <path>` option. Do not use `--force` as a blanket merge
strategy.

The dry run previews creates, updates, removals, conflicts, and diffs.
Installations from before the included build carry generated copies under
`buildSrc/`. When the results script is current, the updater removes those
copies if they still match their recorded hashes, and deletes `buildSrc/` when
only Gradle outputs remain. Edited copies are preserved and reported as
conflicts until you approve each removal with `--force <path>`. The updater
also appends `includeBuild(".mutation-testing/mutation-results-src")` to the
root `settings.gradle.kts` or `settings.gradle` when it is missing; a missing
settings file is a conflict. It does not otherwise rewrite Gradle build wiring
or change dependency pins. The
results module may migrate the report schema; update external consumers and
CI gates together. OMP-native agents and skills remain under
`.omp/agents/` and `.omp/skills/`.

For older `io.omp.mutation` namespace installations, namespace changes are not a
path-only migration. Manually compare the legacy sources and tests, preserve
unrelated convention code, update imports and the results script together, and
validate schema 3 consumers. Never delete legacy code merely to clear an
installer conflict. See the
[results contract](../reference/mutation-results-format.md).

After updating, inspect the selected module build and settings include, and
run the configured `mutationResults` task. Compilation or discovery
failure invalidates retained JSON. Use current JUnit XML and reports as
described in the [results contract](../reference/mutation-results-format.md).

## Configure a multi-module project

The root `bootstrap.sh install` command can configure one conventional Gradle
module at a time with `--module :path`. The typed results build is included
once from the root settings. Module-local results go under the selected module's build
directory:

```bash
./gradlew :service:mutationResults
```

The toolkit does not install every subproject automatically or combine
module reports into one score. Repeat setup for each supported module. Use
qualified tasks. See
[multi-module CI](run-in-github-actions.md#adjust-a-multi-module-build).
