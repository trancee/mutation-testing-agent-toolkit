# Mutation-testing capabilities

This matrix describes the validated MutFlow `1.10.0` baseline and the current
toolkit checkout, not a promise of support for other versions. The toolkit has
no tagged stable release. "Upstream only" does not mean the toolkit provides
an installer, executor, or results adapter for that path.

## Platforms

| Platform | Toolkit support | Validated baseline | Workaround or limitation | Tracking |
|----------|-----------------|--------------------|--------------------------|----------|
| Plain Kotlin/JVM | Yes; JUnit 4 or 6 | MutFlow `1.10.0`; current checkout | Select `--junit4` for JUnit 4; JUnit 6 is the default | — |
| KMP `jvm()` | Yes; dedicated JVM mutation task | MutFlow `1.10.0`; current checkout | Mixed-target and unknown projects default to [gated mode](../how-to/manual-setup.md#configure-gated-kmp-projects); gated runs can still encounter unsupported target dependencies | U1 |
| Linux `linuxX64`, Windows `mingwX64` | Upstream only | MutFlow `1.10.0`; toolkit adapter not validated | Run through upstream's Native integration; toolkit reporting and agent execution do not support Native | — |
| Apple simulator and macOS Native | No published MutFlow `1.10.0` variants | MutFlow `1.10.0`; current checkout | Gate plugin application for ordinary builds; with the gate on, the fixture's `iosSimulatorArm64` compilation fails because no matching MutFlow variant exists | U1, U7 |
| Android Native | No published MutFlow `1.10.0` variants | MutFlow `1.10.0`; current checkout | Gate plugin application for ordinary builds; gated mutation runs can still fail target dependency resolution | U1 |
| Android host tests | No Android execution adapter | MutFlow `1.10.0`; current checkout | Use a separate JVM companion for compatible code; Android host-test compilations are not instrumented | U5 |
| Robolectric in a Kotlin/JVM companion | Yes; JUnit 4, one SDK variant per test method | MutFlow `1.10.0`, Robolectric `4.18.1`; current checkout | [Configure the companion](../how-to/robolectric-jvm-companion.md); Android host-test mutation execution is not supported | [anschnapp/mutflow#22](https://github.com/anschnapp/mutflow/issues/22), U5 |
| Android KMP library target | No mutation task or toolkit adapter | MutFlow `1.10.0`; current checkout | The Android target resolves MutFlow's `jvm` dependency variants and compiles Android main, but MutFlow creates no mutated Android compilation or task; [`bootstrap.sh aggregate`](aggregate-module.md) generates a gated JVM-only module for JVM-compatible common code and actuals | U5 |
| JavaScript and Wasm | No toolkit adapter | MutFlow `1.10.0`; current checkout | Use a supported JVM mutation target for JVM-compatible shared code | U1 |

## Test styles and build behavior

| Capability | Toolkit support | Validated baseline | Workaround or limitation | Tracking |
|------------|-----------------|--------------------|--------------------------|----------|
| Coroutine `runTest` | Partial | MutFlow `1.10.0`; current checkout | `underTest` is non-suspending and must be called on the test thread. Mutated code may switch dispatchers inside the block, but work that outlives the block runs unmutated or under the next mutant. Wrapping the whole `runTest` also mutates setup. Upstream `1.10.0` adds the suspending `MutFlow.coUnderTest {}`, which this toolkit does not yet document or validate | U2 |
| Hanging mutant / worker abort | Partial recovery | MutFlow `1.10.0`; current checkout | When the abort diagnostic or an unfinished mutation run is captured, the toolkit preserves partial evidence, recovers the outcomes the aborted class finished before the abort, and reports an `ABORTED` gap with no score; it does not resume remaining mutants | [anschnapp/mutflow#23](https://github.com/anschnapp/mutflow/issues/23), U3 |
| Cucumber and generated tests | Not automatically discovered for mutation runs | MutFlow `1.10.0`; current checkout | Mutation-capable test classes need explicit `underTest` instrumentation; generated classes may require handwritten wrappers | U6 |
| Per-mutation exclusions | Upstream source comments and build DSL | MutFlow `1.10.0`; current checkout | `mutflow:ignore` and `mutflow:falsePositive` source comments exclude lines; upstream `1.10.0` adds `mutflow { ignore; falsePositive }` build entries for single named mutations, which the toolkit agents do not yet recommend | U4 |
| Gradle configuration cache | Yes for toolkit JVM and KMP JVM reporting | MutFlow `1.10.0`; current checkout | Other plugins and target builds can impose separate limitations | — |
| Published-artifact hygiene | Ordinary gated build validated | MutFlow `1.10.0`; current checkout | Plugin application adds common dependencies. In the fixture, normalized POM and Gradle module metadata from the ungated build and from `-Pmutflow=false` match the pre-install publication, including Android when an SDK is available | U1 |

## Tracking labels

U1–U7 are local readiness-plan proposal labels, **not filed upstream issues**.
The linked upstream discussions above are closed historical context, not the
unfiled proposals.

| Label | Proposed upstream topic |
|-------|-------------------------|
| U1 | KMP common dependency wiring opt-out |
| U2 | Coroutine-aware `underTest` |
| U3 | Resume after a hung-test abort |
| U4 | Configuration-based exclusions |
| U5 | Android KMP host-test mutation target |
| U6 | JUnit 6 method wrapping and generated test inclusion |
| U7 | Apple simulator and macOS artifacts |
