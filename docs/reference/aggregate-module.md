# Reference: aggregate mutation module

`bootstrap.sh aggregate` generates a gated, unpublished Kotlin Multiplatform
module named `:mutation`. It has only a `jvm()` target and compiles the common
sources and tests of the selected modules. Use it when a library has no JVM
target, for example when its tests run as Android host tests or on iOS. See
[ADR 0007](../adr/0007-aggregate-kmp-mutation-module.md) for the rationale.

```bash
./bootstrap.sh aggregate [project-path] --modules :a,:b [options]
```

## Options

| Option | Repeatable | Value | Effect |
|--------|------------|-------|--------|
| `project-path` | No | Gradle root directory; default `.` | Root that contains `settings.gradle.kts`. |
| `--modules` | Yes, or comma-separated | Gradle paths such as `:core` | Adds each module's `src/commonMain/kotlin` to `commonMain` and, for modules selected by `--test-modules`, `src/commonTest/kotlin`, when present, to `commonTest`. Required. |
| `--test-modules` | Yes, or comma-separated | Subset of `--modules` | Limits which modules contribute `commonTest` sources. Default: all of `--modules`. Use it when test sources of different modules declare the same symbols, for example generated test vectors. |
| `--jvm-actuals` | Yes, or comma-separated | `:module:sourceSet`, such as `:core:androidMain` | Adds `src/<sourceSet>/kotlin` to `jvmMain`. The module must be listed in `--modules`. |
| `--generated-sources` | Yes, or comma-separated | `:module:task=module-relative/dir` | Adds the directory to `commonMain`, built by the named task. |
| `--native-lib-path` | Yes, or comma-separated | Root-relative or absolute directory, or `:project:task=dir` | Sets `java.library.path` for the module's test tasks. With the `:project:task=` prefix, the test tasks also depend on that task, so a clean checkout builds the library first. Absolute paths are host-specific. |
| `--main-dependency` | Yes, or comma-separated | `group:name[:version]` or `libs.*` accessor | Adds a `commonMain` `implementation` dependency. |
| `--test-dependency` | Yes, or comma-separated | `group:name[:version]` or `libs.*` accessor | Adds a `commonTest` `implementation` dependency. `kotlin("test")` is always added. |
| `--kotlin-version` | No | Version such as `2.5.0` | Passed to the gated installer when it cannot resolve a Kotlin pin. |
| `--print-snippet` | No | — | Prints the generated region and settings block without writing. |

Dependencies, actuals, and generated sources are not inferred. List what the
aggregated sources need to compile on the JVM.

The two `:project:task=` options resolve their directory from different bases.
`--generated-sources` is relative to its module; `--native-lib-path` is
relative to the root directory, so a library built by `:crypto` into
`build/jni` is `:crypto:buildJni=crypto/build/jni`. Before the tests run, the
module's test tasks fail with `--native-lib-path directory not found` and the
resolved path when a listed directory does not exist, instead of letting every
test fail with `UnsatisfiedLinkError`.

## Generated files

| Path | Ownership |
|------|-----------|
| `mutation/build.gradle.kts`, from the `aggregate-module begin` line to the `aggregate-module end` line | Generator. A checksum detects edits; rerunning the command replaces the region. |
| `mutation/build.gradle.kts`, after the end marker | User. Preserved on reruns. Holds the gated MutFlow block, `targets`, and other customizations. |
| `mutation/src/mutflowTest/kotlin/` | User. JVM-only wrapper tests, and an optional `actual` for `MutationScope` that replaces the generated one for its package. |
| `mutation/build/generated/mutationScope/kotlin/` | Generator task `generateAggregateMutationScope`. Rewritten on every build; never edit. |
| `settings.gradle.kts`, the `aggregate-include` block | Generator. Includes `:mutation` only when `mutflow` is empty or `true`, or `mutationTest.enabled` is `true` (case-insensitive); `-Pmutflow=false` leaves it out. Rerunning the command rewrites the block, including older `isPresent` gates. |
| Root `build.gradle.kts`, `.mutation-testing/`, the settings results include, client adapters | Gated installer, as for `bootstrap.sh install --kmp --gated --module :mutation`. |

## Behavior

| Situation | Result |
|-----------|--------|
| Ordinary build, no gate property | `:mutation` is not part of the build and is never published. |
| `-Pmutflow :mutation:mutationResults` | Runs MutFlow's `mutflowJvmTest` and writes `mutation/build/reports/mutation-results.json`. |
| A `--jvm-actuals` or `--generated-sources` file imports `android.*`, `dalvik.*`, `platform.*`, or `kotlinx.cinterop.*` | `checkAggregateJvmSources` fails before compilation and names the option and source set to exclude. |
| Other non-JVM code | The Kotlin compiler fails; the message may not name a source set. |
| Rerun with an unchanged managed region | Region regenerated; content after the end marker and settings unchanged. |
| Managed region edited | Stops without writing; move edits below the end marker. |
| Existing unmanaged `mutation/` directory or `:mutation` reference in settings | Stops without writing. |
| Gated installer preflight fails | Restores the module and settings and stops. |
| An aggregated `commonTest` package declares `expect object MutationScope` | `generateAggregateMutationScope` adds `actual typealias MutationScope = io.github.anschnapp.mutflow.MutFlow` to `jvmTest`, with the declared visibility. |
| Two aggregated `commonTest` files declare `MutationScope` in one package | `generateAggregateMutationScope` fails and names both files; aggregate the tests of only one module with `--test-modules`. |

## MutationScope shim

Shared tests that use the [`MutationScope` shim](../how-to/manual-setup.md#share-tests-through-mutationscope)
compile in the aggregate module without a hand-written typealias. The managed
region registers `generateAggregateMutationScope`, which scans the aggregated
`commonTest` directories for `expect object MutationScope` and writes one
`MutationScope.mutflow.kt` per package to `mutation/build/generated/mutationScope/kotlin`,
a `jvmTest` source directory. It skips a package whose `actual typealias` or
`actual object MutationScope` is already declared under
`mutation/src/mutflowTest/kotlin`.

Keep the `commonTest` declaration and the platform passthroughs in each
library module. The aggregate compiles only the libraries' `commonTest`
directories, so their `MutationScope.jvm.kt` and other passthroughs never reach
it.

## Requirements and limitations

- Kotlin settings (`settings.gradle.kts`); Groovy settings need manual setup.
- Modules use the default directory mapping (`:a:b` maps to `a/b`).
- The KMP plugin is declared without a version, so it must already be on the
  root build classpath. The gated installer adds it with `apply false` when no
  root pin exists. A root catalog alias for `org.jetbrains.kotlin.multiplatform`
  is used when present; otherwise the installer adds one to the root catalog
  (see [version catalog pins](../how-to/manual-setup.md#version-catalog-pins)).
- Common sources compile a second time during mutation runs.
