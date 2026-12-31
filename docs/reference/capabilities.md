# Mutation-testing capabilities

This matrix describes the validated MutFlow `1.10.0` baseline and the current
toolkit checkout, not a promise of support for other versions. The toolkit has
no tagged stable release. "Upstream only" does not mean the toolkit provides
an installer, executor, or results adapter for that path.

## Platforms

| Platform | Toolkit support | Validated baseline | Workaround or limitation | Tracking |
|----------|-----------------|--------------------|--------------------------|----------|
| Plain Kotlin/JVM | Yes; JUnit 4 or 6 | MutFlow `1.10.0`; current checkout | Select `--junit4` for JUnit 4; JUnit 6 is the default | — |
| KMP `jvm()` | Yes; dedicated JVM mutation task | MutFlow `1.10.0`; current checkout | Mixed-target and unknown projects default to [gated mode](../how-to/manual-setup.md#configure-gated-kmp-projects), which sets `commonDependencies = false` and applies Kotlin's default hierarchy template so other targets still compile during a mutation run | U1, U10 |
| Linux `linuxX64`, Windows `mingwX64` | Upstream only | MutFlow `1.10.0`; toolkit adapter not validated | Run through upstream's Native integration; toolkit reporting and agent execution do not support Native | — |
| Apple simulator and macOS Native | No published MutFlow `1.10.0` variants | MutFlow `1.10.0`; current checkout | Gate plugin application; with the gate on, the fixture's `iosSimulatorArm64` main compilation, including its `iosMain` actual, compiles because MutFlow is not resolved for it. No mutation execution | U1, U7, U10 |
| Android Native | No published MutFlow `1.10.0` variants | MutFlow `1.10.0`; current checkout | Gate plugin application; the gated `commonDependencies = false` keeps MutFlow out of its dependency resolution (validated in the fixture for `iosSimulatorArm64` only). No mutation execution | U1, U10 |
| Android host tests | No Android execution adapter | MutFlow `1.10.0`; current checkout | Use a separate JVM companion for compatible code; Android host-test compilations are not instrumented | U5 |
| Robolectric in a Kotlin/JVM companion | Yes; JUnit 4, one SDK variant per test method | MutFlow `1.10.0`, Robolectric `4.18.1`; current checkout | [Configure the companion](../how-to/robolectric-jvm-companion.md); Android host-test mutation execution is not supported | [anschnapp/mutflow#22](https://github.com/anschnapp/mutflow/issues/22), U5 |
| Android KMP library target | No mutation task or toolkit adapter | MutFlow `1.10.0`; current checkout | The Android target resolves MutFlow's `jvm` dependency variants and compiles Android main, but MutFlow creates no mutated Android compilation or task; [`bootstrap.sh aggregate`](aggregate-module.md) generates a gated JVM-only module for JVM-compatible common code and actuals | U5 |
| JavaScript and Wasm | No toolkit adapter | MutFlow `1.10.0`; current checkout | Use a supported JVM mutation target for JVM-compatible shared code | U1 |

## Test styles and build behavior

| Capability | Toolkit support | Validated baseline | Workaround or limitation | Tracking |
|------------|-----------------|--------------------|--------------------------|----------|
| Coroutine `runTest` | Yes via `MutFlow.coUnderTest` | MutFlow `1.10.0`; current checkout | Wrap only the suspending action inside `runTest` and call `coUnderTest` from the test body on the test thread. Mutated code may switch dispatchers inside the block, but launched work that outlives the block runs unmutated or under the next mutant. `withTimeout` stops only cooperative work, and test-created objects that own a scope must be closed in a `finally`; see [coroutine tests](../how-to/coroutine-tests.md). A gated KMP test file that calls only `coUnderTest` needs a `@MutFlowTest` copy in `src/mutflowTest/kotlin` | U2, U9 |
| Hanging mutant / worker abort | Partial recovery | MutFlow `1.10.0`; current checkout | When the abort diagnostic or an unfinished mutation run is captured, the toolkit preserves partial evidence, recovers the outcomes the aborted class finished before the abort, and reports an `ABORTED` gap with no score; it does not resume remaining mutants | [anschnapp/mutflow#23](https://github.com/anschnapp/mutflow/issues/23), U3 |
| Cucumber and generated tests | Not automatically discovered for mutation runs | MutFlow `1.10.0`; current checkout | Mutation-capable test classes need explicit `underTest` instrumentation; generated classes may require handwritten wrappers | U6 |
| Per-mutation exclusions | Yes: source comments, build DSL, and reviewed equivalents | MutFlow `1.10.0`; current checkout | `mutflow:ignore` and `mutflow:falsePositive` source comments exclude whole lines; `mutflow { ignore; falsePositive }` build entries remove single named mutations from every target before they run. The toolkit's `.mutation-testing/equivalents.json` instead keeps reviewed survivors visible and excludes them only from the score; do not list one mutation in both. See [review equivalent mutants](../how-to/review-equivalent-mutants.md) | U4 |
| Gradle configuration cache | Yes for toolkit JVM and KMP JVM reporting | MutFlow `1.10.0`; current checkout | Other plugins and target builds can impose separate limitations | — |
| Published-artifact hygiene | Ordinary gated build validated | MutFlow `1.10.0`; current checkout | Direct plugin application adds common dependencies; the gated block does not. In the fixture, normalized POM and Gradle module metadata from the ungated build and from `-Pmutflow=false` match the pre-install publication, including Android when an SDK is available | U1 |

## Tracking labels

U1–U7, U9, and U10 are readiness-plan labels for upstream topics. Most were filed as
upstream discussions; a resolved topic keeps its label in the tables above so
the row history stays traceable.

| Label | Upstream topic | Upstream status |
|-------|----------------|-----------------|
| U1 | KMP common dependency wiring opt-out | [anschnapp/mutflow#43](https://github.com/anschnapp/mutflow/issues/43), resolved in MutFlow `1.9.0` |
| U2 | Coroutine-aware `underTest` | [anschnapp/mutflow#48](https://github.com/anschnapp/mutflow/issues/48), resolved in MutFlow `1.10.0` (`MutFlow.coUnderTest`) |
| U3 | Resume after a hung-test abort | [anschnapp/mutflow#45](https://github.com/anschnapp/mutflow/issues/45), closed; withdrawn |
| U4 | Configuration-based exclusions | [anschnapp/mutflow#44](https://github.com/anschnapp/mutflow/issues/44), resolved in MutFlow `1.10.0` (`mutflow { ignore; falsePositive }`) |
| U5 | Android KMP host-test mutation target | [anschnapp/mutflow#46](https://github.com/anschnapp/mutflow/issues/46), open |
| U6 | JUnit 6 method wrapping and generated test inclusion | [anschnapp/mutflow#47](https://github.com/anschnapp/mutflow/issues/47), closed; withdrawn |
| U7 | Apple simulator and macOS artifacts | Not filed upstream |
| U9 | Mark test classes whose files call only `coUnderTest` | [anschnapp/mutflow#55](https://github.com/anschnapp/mutflow/issues/55), open; gated KMP uses an annotated JVM-only copy as a workaround |
| U10 | Keep Kotlin's default hierarchy template when the plugin is applied | [anschnapp/mutflow#56](https://github.com/anschnapp/mutflow/issues/56), open; the gated block applies the template as a workaround |
