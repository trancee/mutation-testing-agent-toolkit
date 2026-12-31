# Mutation testing command reference

`mutation-testing` runs or configures the mutation-testing pipeline for a Kotlin
project. OMP and GitHub Copilot CLI use separate native skill packages and
dispatch protocols, but expose the same command name in their respective clients.

## Invocation

```text
/mutation-testing [project-path] [--module :path] [--targets <patterns>] [--auto-approve] [--mode quick|standard|deep]
/mutation-testing setup [project-path] [--kmp] [--gated] [--junit4] [--robolectric] [--module :path]
```

The shell form prefixes the skill name with `omp`:

```text
omp mutation-testing [project-path] [options]
```

The toolkit checkout also provides a root command for installing or updating
target files. It is separate from the client skill invocation:

```bash
./bootstrap.sh install [project-path] [--kmp] [--gated] [--junit4] [--robolectric] [--module :path] [--kotlin-version X] [--print-snippet]
./bootstrap.sh update [project-path] [--dry-run] [--force RELATIVE_PATH]...
./bootstrap.sh aggregate [project-path] --modules :a,:b [options]
```

`aggregate` generates a gated JVM-only `:mutation` module for KMP libraries
without a JVM target; see [the aggregate module reference](aggregate-module.md).

`--kotlin-version` and `--print-snippet` are root installer options, not
`/mutation-testing setup` options.

## Copilot CLI invocation

```text
/mutation-testing [project-path] [--module :path] [--targets <patterns>] [--auto-approve] [--mode quick|standard|deep]
/mutation-testing setup [project-path] [--kmp] [--gated] [--junit4] [--robolectric] [--module :path]
```

The Copilot skill delegates to the `mutation-testing-*` custom agents in
`.github/agents/`. It uses Copilot's native `agent` tool, not OMP's `task` or
`hub` tools. For installation and activation steps, see
[How to use mutation testing with Copilot CLI](../how-to/use-with-copilot.md).

## Mutation test command

```text
/mutation-testing [project-path] [options]
```

### Argument

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `project-path` | No | Current directory | Root directory of the Kotlin project. |

### Options

| Option | Value | Default | Description |
|--------|-------|---------|-------------|
| `--module` | Gradle project path such as `:module` | Root project | Selects the module whose `mutationResults` task is run. |
| `--targets` | Comma-separated Gradle test class patterns | No filter on the selected mutation test tasks | Limits the test classes run by the aggregate Gradle invocation. |
| `--auto-approve` | None | Disabled | Permits the refactor specialist to apply additive or assertion-level test refactors. Deleting or consolidating tests always requires explicit user approval. |
| `--mode` | `quick`, `standard`, or `deep` | `standard` | Selects the mutation limit and report detail described under [Execution modes](#execution-modes). |

## Setup command

```text
/mutation-testing setup [project-path] [--kmp] [--gated] [--junit4] [--robolectric] [--module :path]
```

The `setup` subcommand installs and configures the mutation-testing system.

### Argument

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `project-path` | No | Current directory | Root directory of the Kotlin project. |

### Option

| Option | Value | Default | Description |
|--------|-------|---------|-------------|
| `--kmp` | None | Disabled | Configures the selected KMP module. KMP JVM uses MutFlow's generated JUnit 6 integration. |
| `--gated` | None | Automatic for mixed or unknown KMP targets | Requires `--kmp`; applies MutFlow only for opted-in mutation runs. |
| `--junit4` | None | JUnit 6 | Selects the MutFlow JUnit 4 runner for plain JVM. It does not apply to KMP. |
| `--robolectric` | None | Disabled | Requires `--junit4`; installs a managed runner in a preconfigured JVM companion. It does not enable Android host-test mutation execution. |
| `--module` | Gradle project path such as `:module` | Root project | Configures the selected module and applies the matching qualified Gradle task. |

### Effects

| Area | Effect |
|------|--------|
| `.mutation-testing/` | Installs the neutral guide, results script, canonical typed sources, and hash manifest. |
| `.omp/` | Installs OMP-native agents and skills only. Their native discovery paths stay unchanged. |
| `AGENTS.md` | Adds the current toolkit discovery pointer while preserving project policy. Symlinked destinations stop setup. |
| `.github/` | Installs the Copilot skill and five custom agent profiles. Manifest-backed updates preserve local edits and report conflicts. |
| `settings.gradle.kts` | Adds plugin repositories through `pluginManagement` and includes the typed results build. A Groovy `settings.gradle` receives only the include. |
| Selected module build | Configures MutFlow and the results script. Gated KMP applies both only when opted in. JUnit 6 is the default; `--junit4` selects `mutflow-junit4` for plain JVM. |
| `buildSrc/` | Not created or edited. `update` retires generated copies left by older installations. |
| Production sources | In direct mode the setup agent adds `@MutationTarget` and applicable suppressions. In gated KMP mode it configures FQN targets without editing common sources. The shell installer does not annotate source. |
| Test sources | The agent wraps calls in `MutFlow.underTest`. Gated KMP wraps shared tests through the [`MutationScope` shim](../how-to/manual-setup.md#share-tests-through-mutationscope); direct KMP common tests retain `kotlin.test`. With `--robolectric`, the managed runner wraps whole tests, without nested `underTest`. |

For an executable setup walkthrough, see [Tutorial: Bootstrap mutation testing into an existing Kotlin project](../tutorials/bootstrap-existing-project.md).

## Update an existing installation

Updates use the root `bootstrap.sh update` command from a local toolkit
checkout. The `bootstrap.sh install` command is the separate first-install
path. Fast-forward the checkout yourself, review
`--dry-run` output, and use repeated per-file `--force` options only after
reviewing each conflict. A valid `.mutation-testing/manifest.json` is required.
If it is absent or invalid, the updater stops before writing. The manifest
records the source revision and managed-file SHA-256 hashes. See the
[update guide](../how-to/update-installation.md).

## Execution modes

| Mode | Plain JVM run limit per selected test class | Refactor phase | Report detail |
|------|-----------------------------------------------|----------------|---------------|
| `quick` | 10 (`maxRuns=11`, including baseline) | Skipped | Audit and summary report. |
| `standard` | 30 (`maxRuns=31`, including baseline) | Included | Audit, refactoring suggestions, and summary report. |
| `deep` | All available mutations (`maxRuns` omitted) | Included | Full redundant-group details and per-mutation killer data. |

The limit applies independently to each selected test class. It is not a
project-wide mutation ceiling. The command runs the selected classes in one
aggregate `mutationResults` Gradle invocation.

For KMP, the equivalent DSL budget is `maxMutationRuns = 10`, `30`, or
`Int.MAX_VALUE`. It excludes the baseline. Common tests stay plain `kotlin.test`.
Ambient `MUTFLOW_MAX_RUNS` overrides must be reported because they can alter
the effective budget.

## Final report

The pipeline's final report contains:

- Mutation score and quality band
- Confidence level and 95% Wilson confidence interval
- Execution gaps
- Surviving mutations and their source locations
- Zombie-test candidates
- Over-mocked tests
- Refactoring suggestions
- Applied refactoring diffs and rollback instructions, when applicable

Deep mode also includes full redundant-test-group details and per-mutation
killer matrices. See the
[Mutation results JSON format](mutation-results-format.md) for the structured
Gradle report.

## Requirements and constraints

| Item | Requirement or constraint |
|------|---------------------------|
| Project type | Plain Kotlin/JVM with JUnit 4 or 6, or KMP with a JVM target and the generated JUnit 6 integration. Unsupported target variants can cause resolution errors. Uses Gradle Kotlin DSL. |
| Python | 3.10 or newer for the root `bootstrap.sh` install and update commands. |
| Java | 26 (validated baseline). Kotlin 2.5.0 supports this bytecode target. |
| Gradle | `9.9.3` (repository test baseline). Kotlin `2.5.0` lists `9.8.1` as the latest fully supported version. See the [compatibility table](https://kotlinlang.org/docs/gradle-configure-project.html#check-for-compatibility). |
| Kotlin | 2.5.0 (validated baseline with MutFlow 1.10.0). |
| Kotlin Multiplatform | Uses dedicated `mutflow<Target>Test` JVM tasks. Gated runs use `-Pmutflow`, FQN targets, and `commonTest` suites shared through the `MutationScope` shim, or `mutflowTest` copies; unsupported target dependencies can still produce diagnostics. |
| Robolectric | A preconfigured JVM companion with JUnit 4, one SDK variant per test method and the installed runner. See [the companion guide](../how-to/robolectric-jvm-companion.md). |
| Unsupported toolkit adapters | Native, Android, and JS. Upstream support does not imply a toolkit adapter. |
| Bootstrap module support | Supports standard `gradle/libs.versions.toml` Kotlin plugin aliases and default module directories, and writes its MutFlow and Kotlin Multiplatform pins to that catalog ([version catalog pins](../how-to/manual-setup.md#version-catalog-pins)). Custom catalogs or `projectDir` mappings require manual setup. |
| Mutation execution | A per-JVM overlap guard rejects overlapping sessions. It does not queue them or coordinate separate Gradle processes. |
| Configuration cache | Reuse is tested for JVM and KMP JVM mutation runs. Compatibility of other target build plugins is separate. |

## Direct Gradle execution

For a configured project with annotated/wrapped tests:

```bash
gradle mutationResults '-PmutationTest.includes=example.OrderTest,example.PriceTest'
```

For a selected subproject, use its qualified task, such as
`gradle :module:mutationResults`. Gated KMP runs add `-Pmutflow`; the generated
block keeps MutFlow off the other targets, so they still compile. See
[troubleshooting](../how-to/troubleshoot-mutation-testing.md#diagnose-by-symptom)
for gated blocks from earlier installs.

Use the project's `./gradlew` instead of `gradle` when a wrapper is present.
`mutationTest.includes` accepts nonempty comma-separated Gradle test patterns,
not production-class targets. Do not filter individual test methods when you
need a complete mutation session. `mutflow.targets` selects production classes
or files instead.

Plain JVM selects `test`. KMP selects dedicated `mutflow<Target>Test` JVM
tasks. Without a filter, ordinary tests on those tasks can also run. JSON is
written to `build/reports/mutation-results.json`. The human-readable summary
is written to `build/reports/mutation-results.md` and printed in Gradle output.
GitHub Actions also appends that summary to the workflow run's job summary when
`GITHUB_STEP_SUMMARY` is available. Strict survivors, mutation timeouts, test
failures, and gaps produce nonzero status after the reports are written.
Compilation or discovery failures may leave no current report. Never reuse an
earlier report.

Upstream `MUTFLOW_VERIFICATION_MODE` can override verification with `STRICT`,
`LENIENT`, or `DISABLED`. Disabled mutation execution is not a quality result.
Record effective environment overrides alongside the run budget. For a
threshold-based CI policy, see [the GitHub Actions guide](../how-to/run-in-github-actions.md).

For pipeline ordering and agent responsibilities, see [About the mutation-testing agent system](../explanation/agent-system.md). For the mutation engine constraints, see [About mutflow's test-only mutation compilation](../explanation/mutflow-architecture.md).

## Examples

Standard mode against the current directory:

```text
/mutation-testing
```

Quick mode for selected test classes:

```text
/mutation-testing /work/orders --targets "*OrderServiceTest" --mode quick
```

Kotlin Multiplatform setup:

```text
/mutation-testing setup /work/shared-library --kmp
```
