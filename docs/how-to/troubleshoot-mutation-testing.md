# How to troubleshoot mutation-testing runs

Use this guide when setup, execution, or analysis fails. Preserve the command,
effective `MUTFLOW_*` overrides, Gradle exit status, console output, and current
JUnit XML before deciding whether the problem is a mutation outcome or an
execution gap.

## Establish whether the report is current

Run one aggregate `mutationResults` invocation for the intended test classes.
Use `--rerun-tasks` when changing environment-based budgets or verification:

```bash
gradle mutationResults '-PmutationTest.includes=example.CalculatorTest' --rerun-tasks --console=plain
```

Use the project's wrapper and qualified module task when appropriate. Check
`build/reports/mutation-results.md` for the human-readable summary and
`build/reports/mutation-results.json` for schema 3 details; in GitHub Actions,
the same table appears in the workflow run's job summary. Then examine
`executionGaps`, evaluated/untested counts, and matching JUnit XML. A new
`generatedAt` means JSON was generated, not necessarily that tests executed
again.

Compilation, configuration, or discovery failure can prevent the current JSON
and Markdown reports from being generated. Do not reuse reports from an earlier
invocation, even when they still exist after an early configuration failure.

## Diagnose by symptom

| Symptom | Check | Action |
|---------|-------|--------|
| Bootstrap rejects compiler or plugin layout | Explicit Kotlin pin, module type, catalog aliases | Use the compatible pair and [manual setup](manual-setup.md); do not bypass the preflight |
| Bootstrap cannot add an entry to `gradle/libs.versions.toml` | The named catalog entry, version key or alias | Align it with the supported version or rename the clashing alias; see [version catalog pins](manual-setup.md#version-catalog-pins) |
| Plugin cannot resolve | Existing `pluginManagement.repositories` | Include Maven Central; bootstrap leaves an existing plugin-management block unchanged |
| Bootstrap rejects differing Copilot or toolkit files | Installed customizations | Follow [upgrade/merge instructions](manual-setup.md#upgrade-an-existing-installation), preserving unrelated files |
| No tests match the filter | Fully qualified class name and selected task | Correct `mutationTest.includes`; remove method-only filtering for complete sessions |
| KMP runs ordinary `jvmTest` only | Applied results script, mutflow enabled, JVM target | Invoke `mutationResults`; it must select `mutflow<Target>Test` |
| Common tests fail to compile | JUnit imports or `@MutFlowTest` in common sources | Use `kotlin.test`; follow [KMP setup](manual-setup.md#configure-kmp-jvm-projects) |
| KMP dependency resolution reports no matching variant for iOS or Android Native | Directly applied MutFlow attaches dependencies to common source sets; the validated `1.10.0` artifacts do not publish those variants | Use [gated mode](manual-setup.md#configure-gated-kmp-projects), which sets `commonDependencies = false`; for a gated block from an earlier install, rerun the same `install` command |
| With `-Pmutflow` only, an `expect` declaration has no `actual` for iOS or Native, and Kotlin warns "Default Kotlin Hierarchy Template Not Applied Correctly" | MutFlow's `dependsOn` edges turn off the implicit default hierarchy, so source sets such as `iosMain` drop out ([anschnapp/mutflow#56](https://github.com/anschnapp/mutflow/issues/56)) | Keep `applyDefaultHierarchyTemplate()` in the gated block; rerun `install` to add it to an earlier unedited block |
| With `-Pmutflow`, the JVM test compilation fails with `Redeclaration: actual typealias MutationScope` | The gated block lacks the `jvmTest` exclude for `MutationScope.jvm.kt`, or the passthrough has another file name | Rerun `install` to add the exclude to an unedited block, and keep the [shim file names](manual-setup.md#share-tests-through-mutationscope) |
| Mutation tests fail with `No active MutFlow session on this thread` | The test file wraps calls only with `coUnderTest`, so MutFlow `1.10.0` does not mark the class ([anschnapp/mutflow#55](https://github.com/anschnapp/mutflow/issues/55)) | Use a `src/mutflowTest/kotlin` copy annotated with `@MutFlowTest`, as in [Share tests through MutationScope](manual-setup.md#share-tests-through-mutationscope); do not add a placeholder `underTest` call |
| Strict survivors fail Gradle but JSON has no gaps | `survived`, verification mode, current XML | Strengthen tests; for a deliberate threshold policy use the [CI guide](run-in-github-actions.md) |
| Baseline/ordinary tests fail | `TEST_FAILURE` and XML failure/error entries | Fix the original failing test before interpreting mutation quality |
| The aggregate `:mutation` tests fail with `--native-lib-path directory not found` | The resolved path in the message; relative `--native-lib-path` values start at the root directory, not the producer's module | Rerun `bootstrap.sh aggregate` with a root-relative path, such as `crypto/build/jni` for a library `:crypto` builds into `build/jni`; see the [aggregate module reference](../reference/aggregate-module.md) |
| Test JVM aborts | `ABORTED`, partial console output, `build/test-results/mutation-output/`, and any XML | Inspect the aborted mutation first; keep the nonzero exit and do not compute a score. Later test classes in that JVM did not run: rerun each in its own invocation with `-PmutationTest.includes=<class>` |
| `NO_OUTPUT` or `PARTIAL_RUN` | Missing summary, counters, or truncated output | Inspect XML and console; do not calculate a complete score |
| Score is null | Zero evaluations or any gap | Resolve gaps and confirm mutation execution was not disabled |
| High score but untested mutations remain | Annotation/DSL budget and `MUTFLOW_MAX_RUNS` | Run deep/full scope or explicitly report budget-limited evidence |
| A second active session fails | JUnit parallelism or concurrent runs sharing output | Avoid overlapping sessions within one JVM and competing Gradle processes |
| Configuration-cache serialization fails | Gradle's configuration-cache report and installed toolkit version | Update the toolkit and inspect the report for the plugin or task causing the failure |
| Client skill or role is unavailable | Installed skill/profile paths and active workspace | Start a fresh session; do not replace missing native delegation with another client's tools |

## Investigate timeouts without hiding them

`TimedOut` is a recorded mutation outcome. A loop mutation or blocked call may
be intentional fault detection; an abandoned process or missing report is a
different problem. Inspect the affected source, actual timeout exception, and
loop/per-test budget configuration.

Do not automatically raise budgets, weaken assertions, or suppress business
logic. If suppression is justified by accepted scope or an equivalent/noisy
mutation, record the reason on the affected line and rerun. See
[handling infinite loops](interpret-results.md#step-6-handle-infinite-loops).
For an aborted coroutine test, a JVM-only wrapper may put `withTimeout` around
`MutFlow.coUnderTest` only if the coroutine cooperates with cancellation. If the
test creates objects that run work in their own scope on the test scheduler,
close them in a `finally` inside `runTest`; see
[close objects that own a scope](coroutine-tests.md#close-objects-that-own-a-scope).
A class-level `excludeTargets` rerun is coarser than excluding one mutation.

## Investigate suspicious test-quality findings

Confirm the test executed in the selected mutation scope before calling it a
zombie candidate. `testMethods` can include skipped tests. A killer name that
is missing from `testMethods` was cut by MutFlow and matched several tests, so
the report kept it cut. Missing or ambiguous killer identities are not
permission to delete tests.

Review redundant groups against distinct business assertions. Deleting or
consolidating tests requires explicit approval, and any applied refactor must
be followed by the same selected aggregate validation.

## Report unresolved failures

Include the project/module type, toolchain/plugin pins, task and filters,
effective overrides, exit status, and the relevant error/report excerpts.
Remove credentials and unrelated private data. State missing evidence and
unsupported targets explicitly rather than supplying a plausible default score.
Use [repository checks](run-checks.md) to distinguish a toolkit regression from
a target-project setup failure.
