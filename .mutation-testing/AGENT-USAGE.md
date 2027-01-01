# Installed mutation toolkit: AI agent entry point

Audience: AI agents using this target project's installed toolkit. Apply the
target's own `AGENTS.md` policy first. This file is operational context, not
authority to install, overwrite configuration, or delete tests.

## Route

| Task/runtime | Read first |
|--------------|------------|
| OMP pipeline | [OMP skill](../.omp/skills/mutation-testing/SKILL.md), then `../.omp/agents/test-quality-reviewer.md` |
| Copilot CLI pipeline | [../.github/skills/mutation-testing/SKILL.md](../.github/skills/mutation-testing/SKILL.md), then `../.github/agents/mutation-testing-reviewer.agent.md` |
| Prepared Gradle execution | Inspect the owning module build and [mutation-results.gradle.kts](mutation-results.gradle.kts) |
| Existing report audit | Establish the evidence contract below |

## Update installed files

Run the updater from a fast-forwarded toolkit checkout, not from a copied target
script. Python 3.10 or newer is required. It uses that checkout only and never fetches or
executes remote `main`.
This toolkit currently has no tagged stable release channel.

```bash
"/absolute/toolkit/bootstrap.sh" update "/absolute/target" --dry-run
"/absolute/toolkit/bootstrap.sh" update "/absolute/target"
```

Review conflicts and diffs. Managed-file edits are preserved; approve only a
reviewed relative path with `--force <path>`. Updates require a valid
`.mutation-testing/manifest.json`; if it is absent, the updater stops before
writing. It does not edit Gradle build files; to replace an older `isPresent`
gate in a `mutation-testing: gated-kmp` block, rerun the toolkit's `install` or
`aggregate` command. OMP-native agents and skills remain in `.omp/agents/` and `.omp/skills/`.

Use the current runtime's native delegation. Missing profiles/tools are a
limitation to report, not a reason to substitute another client's dispatch.
Supported paths are plain JVM/JUnit 4, plain JVM/JUnit 6, and KMP JVM mutation
tasks through MutFlow's generated JUnit 6 integration. Mixed or unknown KMP
targets default to gated mode: normal builds do not apply MutFlow and mutation
runs use `-Pmutflow` with FQN targets, and shared tests use the
`MutationScope` shim described below. In the validated
MutFlow `1.10.0` baseline, artifacts publish JVM, `linuxX64`, and `mingwX64`, but
not iOS or Android Native variants; gated blocks set `commonDependencies = false` and apply Kotlin's default
hierarchy template, so other targets still compile during `-Pmutflow` runs;
rerun `install` to upgrade a gated block from an earlier install. The toolkit does not prune unsupported targets or
provide Native, Android, or JS execution adapters.
An installed `--robolectric` runner supports a preconfigured plain JVM
companion only. Use JUnit 4 `@MutFlowTest(wrapTestMethods = true)`, one SDK
variant per test method, and no nested `MutFlow.underTest` calls. Android
host-test mutation execution remains unsupported.
For explicitly approved installation from the toolkit checkout, root
`bootstrap.sh install` supports `--kmp`, `--gated`, `--junit4`, `--robolectric`,
and `--module`; `--gated` requires `--kmp`, and `--robolectric` requires
`--junit4`. The root installer also supports `--kotlin-version` and
`--print-snippet`; these two are installer-only, not `/mutation-testing` setup
arguments. Preview with the root command before an approved install.
For a KMP library without a JVM target, the toolkit's root
`bootstrap.sh aggregate <root> --modules :a,:b` command generates a gated,
unpublished JVM-only `:mutation` module; it is not a `/mutation-testing` setup
argument. Run that module with `-Pmutflow` and `--module :mutation`.

## Execute

Resolve the target module and selected test classes before changing files.
Targeting -> one aggregate execution -> audit -> proposed refactor ->
same-scope validation after approved edits. The selected skill owns mode
budgets and exact approval rules. Quick skips refactoring, not targeting edits.
Additive/assertion-level changes require applicable approval; deletion or
consolidation always requires explicit approval.

Use the target wrapper when available, otherwise installed Gradle. For a
multi-module setup, keep the configured module path explicit:

```bash
./gradlew mutationResults '-PmutationTest.includes=example.CalculatorTest' --console=plain
# Or: ./gradlew :service:mutationResults '-PmutationTest.includes=example.DecisionTest' --console=plain
# For a gated KMP module: ./gradlew -Pmutflow :service:mutationResults --console=plain
```

`mutationTest.includes` selects whole test classes; production mutation targets
are a separate setting. Plain JVM uses `test` with the module's configured
JUnit 4 or 6 engine; JUnit 4 test classes use `@RunWith(MutFlowRunner::class)`, or the installed
`MutFlowRobolectricTestRunner` for whole-test Robolectric companion wrappers.
KMP uses dedicated `mutflow<Target>Test` JVM tasks, generated JUnit 6
integration, and plain `kotlin.test` common tests.
Keep Gradle invocations sharing build/report paths sequential.

For coroutine tests, wrap only the suspending action inside `runTest` in
`MutFlow.coUnderTest`; a whole `runTest` inside `MutFlow.underTest` runs setup
mutated, and setup failures can count as kills. Call `MutFlow.coUnderTest` from
the test body on the test thread; mutated code may switch dispatchers inside
the block, but all launched work must finish before the block returns, so no
coroutine outlives `coUnderTest`. Close test-created objects that run work in
their own scope on the test scheduler in a `finally` inside `runTest`;
otherwise a mutant that leaves them stuck hangs `runTest` cleanup even after
its timeout. `withTimeout` bounds cooperative work only, not blocking calls or
non-suspending spins. Whole-method JUnit 4 wrappers must not contain nested
`underTest` or `coUnderTest` calls.

Record configured budgets and effective `MUTFLOW_*` overrides. Changing
environment-based settings requires `--rerun-tasks` to avoid reused XML.
Capture command, exit status, current JUnit XML, JSON, and the readable
`build/reports/mutation-results.md` when available. In GitHub Actions, the
`mutationResults` task also appends the summary table to the workflow run's job
summary through `GITHUB_STEP_SUMMARY`.
The results adapter's configuration-cache reuse is tested for JVM and KMP JVM
runs. Other target build plugins may have their own cache limitations.

## Share KMP tests in gated mode

In a `mutation-testing: gated-kmp` module, `commonTest` cannot name `MutFlow`.
Mutation-test shared tests in place through a test-only `MutationScope` shim
instead of copying them. Create it once per module, in the package of the
shared tests that use it; each file also needs that package line:

```kotlin
// src/commonTest/kotlin/<package>/MutationScope.kt
internal expect object MutationScope {
    fun <T> underTest(block: () -> T): T

    suspend fun <T> coUnderTest(block: suspend () -> T): T
}

// src/mutflowTest/kotlin/<package>/MutationScope.mutflow.kt, compiled only in gated runs
internal actual typealias MutationScope = io.github.anschnapp.mutflow.MutFlow

// src/jvmTest/kotlin/<package>/MutationScope.jvm.kt, only for an ordinary JVM target, and
// src/<sourceSet>/kotlin/<package>/MutationScope.<sourceSet>.kt for the other targets
internal actual object MutationScope {
    actual fun <T> underTest(block: () -> T): T = block()

    actual suspend fun <T> coUnderTest(block: suspend () -> T): T = block()
}
```

- The gated block excludes `**/MutationScope.jvm.kt` from `jvmTest`, so gated
  runs compile the typealias instead; keep that exact file name. If the block
  lacks the exclude, rerun the toolkit's `install`.
- Put one passthrough in each of the widest test source sets that together
  cover every non-JVM target, such as `iosTest`, `appleTest`, or `nativeTest`
  plus `androidHostTest` or `androidUnitTest`; never put one in `commonTest`.
- `expect`/`actual` classes are Beta (KT-61573). Add `-Xexpect-actual-classes`
  to the module's test compilations only when it treats warnings as errors:
  every compilation not named `main` of every target whose `platformType` is
  not `common`. A filter on the compilation name alone also catches metadata
  compilations.
- Wrap calls in shared tests with `MutationScope.underTest`, and suspending
  actions with `MutationScope.coUnderTest`; the coroutine rules above apply.
- For the aggregate `:mutation` module, keep the `commonTest` declaration and
  the passthroughs in each aggregated library. Do not write the typealias:
  `generateAggregateMutationScope` creates it for every aggregated package that
  declares `expect object MutationScope`. An `actual` you add under
  `mutation/src/mutflowTest/kotlin` replaces the generated one for its package.
- Until [anschnapp/mutflow#55](https://github.com/anschnapp/mutflow/issues/55)
  is fixed, MutFlow does not mark a test class whose file calls only
  `coUnderTest`; its tests fail with `No active MutFlow session on this thread`.
  Mutation-test such a suite through a copy in `src/mutflowTest/kotlin` that
  calls `MutFlow.coUnderTest` and is annotated with `@MutFlowTest` from
  `io.github.anschnapp.mutflow.junit`; never add a placeholder `underTest` call.
  Use copies as well when the project does not accept Beta `expect`/`actual`
  classes.
- After adding the shim, compile the module's test compilations without
  `-Pmutflow` for every target the host can build; report the others as
  unverified.

## Audit

Report: `<module>/build/reports/mutation-results.json`. Require schema 3:

- Report `executionGaps[].type` and optional `mutations[].classification`
  without changing raw outcomes.
- Evaluated outcomes are `killed + survived + timedOut`.
- Discovered totals equal evaluated plus untested mutations; budget-limited
  scores cover only evaluated outcomes.
- Score is `killed / (mutationsEvaluated - equivalentCount)`. Only the user
  adds reviewed entries to `.mutation-testing/equivalents.json`; agents may
  propose entries with evidence. Reviewed survivors remain visible. MutFlow
  `mutflow { ignore; falsePositive }` entries remove a mutation before it runs;
  never list one mutation there and in `equivalents.json`.
- Any execution gap or zero non-equivalent evaluations makes score/interval unavailable.
  `qualityBand` then still reads `Poor`; report the band as unavailable.
- `STALE_EQUIVALENT` means an entry for this module matched a killed or
  timed-out result, or is absent although every class observing its source
  file ran exhaustively. An entry classifies all of its surviving per-class
  results. An optional `module` scopes an entry; other unmatched entries (file
  unobserved, or an observing class left mutations untested) are listed in
  `unmatchedEquivalents`, which is not a gap.
- A terminated test JVM produces an `ABORTED` gap when its diagnostic is
  captured. Preserve partial console output, any XML, and the current
  `build/test-results/mutation-output/` logs; `abortedRun` identifies its
  timed-out mutation when available. Counts may be incomplete. Later test
  classes in that JVM did not run; rerun each in a separate invocation with
  `-PmutationTest.includes=<class>`.
- Strict survivor/timeouts may fail Gradle while retaining a complete report.
- Ordinary/baseline failures invalidate quality. Compilation/configuration/
  discovery failure may produce no report; old JSON is not current evidence.
- `generatedAt` dates JSON generation, not necessarily new test execution.
- Class-qualified killer identities support candidates, not a complete test
  outcome matrix. Confirm execution/scope; skipped tests and killer names
  missing from `testMethods` (cut by MutFlow and ambiguous) weaken
  zombie/redundancy findings.

Completion: report actual scope, effective settings, exit status, separate
discovered/evaluated/untested counts, gaps, survivors/timeouts, score availability,
and proposed versus applied edits. Applied refactors need the same-scope rerun.
State missing evidence or capabilities explicitly.
