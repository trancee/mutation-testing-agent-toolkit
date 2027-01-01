# Toolkit usage for AI agents

Audience: AI agents operating this repository or using its checkout to configure
a target project. Entry point: root [AGENTS.md](AGENTS.md). This is an execution
guide, not a human tutorial or an installed client skill. Bootstrap installs a
target-specific [.mutation-testing/AGENT-USAGE.md](.mutation-testing/AGENT-USAGE.md) and appends its
discovery pointer to the target's `AGENTS.md`, preserving existing policy.
Repository policy
remains in `AGENTS.md`; domain terms remain in [CONTEXT.md](CONTEXT.md).

## 1. Route the request

| Request | Action |
|---------|--------|
| Install into a target project | Follow section 2 only with explicit setup approval |
| Update an existing target installation | Follow the safe update procedure in section 2 |
| Run the five-role pipeline | Load the matching native skill in section 3 |
| Execute prepared tests without a client | Follow section 4 |
| Audit existing results | Check evidence in section 5 before assigning a score |
| Diagnose a failed run | Classify exit/report state in section 5, then inspect the first failing boundary |
| Change toolkit code or dependencies | Follow section 6 and repository policy |

Resolve the toolkit checkout and target module separately. Scope writes and
commands to the approved target; inspect its instructions and existing changes.
Supported execution: plain Kotlin JVM with JUnit 4 or JUnit 6, and KMP JVM
mutation tasks through MutFlow's generated JUnit 6 integration. Mixed or
unknown KMP targets default to gated mode: normal builds do not apply MutFlow,
and mutation runs use `-Pmutflow`. In the
validated MutFlow `1.10.0` baseline, the artifacts publish JVM, `linuxX64`, and
`mingwX64`, but not iOS or Android Native variants; gated blocks set `commonDependencies = false` and apply Kotlin's default
hierarchy template, so other targets still compile during `-Pmutflow` runs;
rerun `install` to upgrade a gated block from an earlier install. Gated shared tests
use the test-only `MutationScope` shim in
[.mutation-testing/AGENT-USAGE.md](.mutation-testing/AGENT-USAGE.md#share-kmp-tests-in-gated-mode)
instead of copies; an aggregate `:mutation` module generates the shim's
typealias itself. The toolkit does not prune
unsupported targets or provide Native, Android, or JS execution adapters.

**Ready:** request, client, target module, setup authority, and supported
execution path are explicit. Report unsupported or missing capabilities.

## 2. Install

Inspect the root [bootstrap command](bootstrap.sh) and installer implementation
before executing it. Install and update require Python 3.10 or newer:

```bash
"/absolute/toolkit/bootstrap.sh" install "/absolute/target"
# For a KMP JVM module, select its Gradle path, for example:
"/absolute/toolkit/bootstrap.sh" install "/absolute/target" --kmp --module :module
# For a plain JVM project that uses JUnit 4:
"/absolute/toolkit/bootstrap.sh" install "/absolute/target" --junit4
# For a preconfigured Robolectric JVM companion:
"/absolute/toolkit/bootstrap.sh" install "/absolute/target" --junit4 --robolectric --module :mutation
# Preview build changes without writing:
"/absolute/toolkit/bootstrap.sh" install "/absolute/target" --kmp --module :module --print-snippet
# Generate a gated JVM-only :mutation module for KMP modules without jvm():
"/absolute/toolkit/bootstrap.sh" aggregate "/absolute/target" --modules :core --print-snippet
# Override Kotlin when a convention plugin does not expose a catalog pin:
"/absolute/toolkit/bootstrap.sh" install "/absolute/target" --kmp --module :module --kotlin-version 2.5.0
```

Preflight: compatible Kotlin plugin pin (direct or through the default
`gradle/libs.versions.toml` plugin alias), a top-level `plugins` block
(one-line or multiline; nested-only blocks need manual setup), matching
JVM/KMP mode, a conventional module-directory mapping, for plain JVM a Kotlin
plugin applied in the module rather than by a convention plugin, and no
conflicting legacy namespace or managed OMP/Copilot files. Use the
installer's actual checked pins; the canonical plugin pins live in
[sample/build.gradle.kts](sample/build.gradle.kts). With a root
`gradle/libs.versions.toml` and no custom `versionCatalogs`, the installer adds
its MutFlow (and gated Kotlin Multiplatform) pins to that catalog and applies
them by alias; a conflicting catalog entry stops it before any write.
`--junit4` is for plain
JVM only; KMP JVM uses the generated JUnit 6 integration.
`--robolectric` requires `--junit4`, installs the managed runner in a
preconfigured JVM companion, and does not instrument Android host tests. Use
one SDK variant per test method and the JUnit 4
`@MutFlowTest(wrapTestMethods = true)` without nested `underTest` calls.
`--gated` requires `--kmp` and explicitly selects gated KMP setup. `--kotlin-version` and
`--print-snippet` are root installer options, not `/mutation-testing` setup
arguments; preview with the root command before an approved install.
For a KMP library without a JVM target, the toolkit root command
`bootstrap.sh aggregate <root> --modules :a,:b` generates a gated, unpublished
JVM-only `:mutation` module and installs it in gated mode; it is not a
`/mutation-testing` setup argument. Then select `--module :mutation`. See
[the aggregate reference](docs/reference/aggregate-module.md).
Inspect existing `pluginManagement` for Maven Central: bootstrap preserves an
existing block without repairing its repositories.

Installation places the shared guide, results script, canonical sources, and a
hash manifest under `.mutation-testing/`; OMP files remain under `.omp/agents/`
and `.omp/skills/`, while Copilot files remain under `.github/`. The installer
edits the selected module build and adds the typed results included build to
the root settings, and does not annotate
sources. For custom builds, legacy namespace changes, and schema consumers,
preserve convention code and use the coordinated migration guide.

### Update an existing installation

Use a local toolkit checkout as the source. Fast-forward that checkout first;
the updater does not fetch or execute remote code, and this repository does not
currently publish a tagged stable release channel. It records the checkout commit
SHA in `.mutation-testing/manifest.json` when Git metadata is available.

```bash
git -C "/absolute/toolkit" pull --ff-only
"/absolute/toolkit/bootstrap.sh" update "/absolute/target" --dry-run
"/absolute/toolkit/bootstrap.sh" update "/absolute/target"
```

Review the preview and diffs before applying. A changed managed file is
preserved and reported as a conflict. After reviewing an individual diff, approve
only that file with a repeated `--force <project-relative-path>` option. Updates
require a valid `.mutation-testing/manifest.json`; if it is absent, the updater
stops before writing. The updater does not migrate untracked installations or
rewrite project Gradle build wiring. To replace an older `isPresent` gate in a
`mutation-testing: gated-kmp` block, rerun the same `install` or `aggregate`
command after its preview; an edited predicate stops the installer.
OMP-native discovery files remain under
`.omp/agents/` and `.omp/skills/`.
During a detected schema migration, any preflight conflict blocks all writes;
an unexpected write failure may still require manual reconciliation.

**Installed:** setup exits zero, the expected client files and typed module
exist, and build configuration resolves. A preflight conflict is a stop, not
permission to overwrite customizations.

## 3. Use native client orchestration

| Runtime | Load | Reviewer dispatch |
|---------|------|-------------------|
| OMP | [.omp/skills/mutation-testing/SKILL.md](.omp/skills/mutation-testing/SKILL.md) | `test-quality-reviewer` through OMP `task`/`hub` |
| Copilot CLI | [.github/skills/mutation-testing/SKILL.md](.github/skills/mutation-testing/SKILL.md) | `mutation-testing-reviewer` through native `agent` |

Load the selected skill and its reviewer profile; they own exact role prompts,
mode budgets, and approval behavior. Keep client dispatch native. If profiles
or delegation tools are unavailable, report that limitation.

Handoff order: targeting -> one aggregate execution -> audit -> proposed
refactor -> same-scope validation after approved edits. Quick skips refactoring.
`--targets` selects test classes, not production mutation targets.
`--auto-approve` permits additive/assertion-level refactors; test deletion or
consolidation still needs explicit approval. Quick runs can still edit targeting
configuration. Preserve the original tests' behavioral contracts.

**Delegated:** every phase has returned evidence; proposals and applied changes
are distinguished. Static profile checks are not proof of live client execution.

## 4. Execute prepared tests

Inspect the target build for the task/module and use its wrapper when present:

```bash
./gradlew :service:mutationResults '-PmutationTest.includes=example.OrderTest,example.PriceTest' --console=plain
# For a gated KMP module:
./gradlew -Pmutflow :service:mutationResults --console=plain
```

For a standalone module use `mutationResults` without `:service:`. A
multi-module setup selected with `--module :service` runs
`:service:mutationResults`. Without a wrapper use its installed `gradle`; this
toolkit checkout has no wrapper. Run one aggregate invocation, not competing
per-class Gradle processes sharing build/report paths. Plain JVM selects `test`
with its configured JUnit 4 or 6 engine; KMP selects dedicated
`mutflow<Target>Test` JVM tasks, not ordinary `jvmTest`.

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

Check effective `MUTFLOW_*` overrides and configured mutation budgets.
Environment changes require `--rerun-tasks` to avoid reusing XML from another
verification/budget setting. A JSON timestamp is not a test-execution timestamp.
The task prints a human-readable summary and writes
`build/reports/mutation-results.md`; GitHub Actions runs also append it to the
workflow job summary when `GITHUB_STEP_SUMMARY` is available.
For full-scope evidence, require zero untested mutations as well as zero gaps.

**Executed:** capture command, effective overrides/budget, exit status, current
JUnit XML under the owning module's `build/test-results/`, JSON, and Markdown
summary when present.

## 5. Audit and classify evidence

Read `<module>/build/reports/mutation-results.json` only as current-run evidence.
Contract owners: [MutationResults.kt](.mutation-testing/mutation-results-src/main/kotlin/ch/trancee/mutation/MutationResults.kt),
[the XML reader](.mutation-testing/mutation-results-src/main/kotlin/ch/trancee/mutation/JUnitMutationReport.kt),
and [the results task](.mutation-testing/mutation-results.gradle.kts).

| Evidence | Interpretation |
|----------|----------------|
| `schemaVersion != 3` or absent | Legacy/unsupported contract; migrate before schema 3 analysis |
| Recorded outcomes | `mutationsEvaluated = killed + survived + timedOut` |
| Budget-limited run | `totalMutations = mutationsEvaluated + untestedMutations`; score covers evaluated outcomes only |
| Reviewed equivalent survivor | Remains visible; score is `killed / (mutationsEvaluated - equivalentCount)`; only the user edits `.mutation-testing/equivalents.json`; never also list it in MutFlow `mutflow { ignore; falsePositive }` |
| Any execution gap or zero non-equivalent evaluations | Score and Wilson interval unavailable; gaps never subtract recorded outcomes. `qualityBand` still reads `Poor` and carries no meaning while `mutationScore` is null |
| `STALE_EQUIVALENT` | A reviewed entry for this module matched a killed or timed-out result, or is absent although every class observing its source file ran exhaustively |
| `unmatchedEquivalents` | Optional list of unmatched reviewed entries not provably stale (file unobserved or an observing class left mutations untested); unverified, not a gap |
| Nonzero exit, survivors/timeouts, current JSON without gaps | Recorded mutation outcomes; strict failures do not imply incomplete reporting |
| Worker abort and current recovered JSON | `ABORTED` gap; retain partial output, XML and `build/test-results/mutation-output/` logs. Later test classes in that JVM did not run; rerun each separately with `-PmutationTest.includes=<class>` |
| Ordinary/baseline failure or inconsistent/missing summary | Gap; aggregate quality is not valid |
| Configuration/compilation/discovery failure, missing current JSON | Report failure and unavailable evidence; retained old JSON is not a fallback |

Report `executionGaps[].type`, optional `mutations[].classification`,
`equivalentCount`, and any `abortedRun` timeout without changing raw outcomes.

Confirm class-qualified identities, actual execution, and mutation scope before
reporting zombie candidates. Killer data omits complete per-test outcome
history; skipped tests and killer names missing from `testMethods` (cut by
MutFlow and ambiguous) weaken conclusions. Redundant groups
are review candidates, not deletion authority. Diagnose the first error rather
than weakening assertions, suppressing business logic, or guessing a score.

**Audited:** report scope, exit status, discovered/evaluated/untested counts,
gap types, score availability, survivors/timeouts, identity limitations, and
proposed versus applied changes. Validation after an applied refactor uses the
same selection and effective settings.

## 6. Maintain the toolkit

Canonical results sources/tests: `.mutation-testing/mutation-results-src/`, a
standalone included build. The sample includes it directly; there are no
generated copies. Contract changes
also affect both client skills/profiles, bootstrap, sample, and documentation.
Use [CI](.github/workflows/ci.yml) for the exact authoritative gate sequence:

```bash
gradle -p .mutation-testing/mutation-results-src test --rerun-tasks
python3 scripts/test-mutation-testing-command.py
python3 scripts/test-update-installation.py
bash scripts/test-bootstrap-copilot.sh
python3 scripts/test-mutflow-integration.py
python3 scripts/test-kmp-convention-fixture.py
python3 scripts/test-aggregate-module.py
python3 scripts/test-aborted-run.py
python3 scripts/test-robolectric-integration.py
python3 scripts/test-documentation-examples.py
python3 scripts/test-upstream-check.py
python3 scripts/check-copilot-agent-profiles.py
python3 scripts/check-mutation-agent-contracts.py
python3 scripts/test-agent-guidance-contracts.py
python3 scripts/test-adapter-parity.py
python3 scripts/check-upstream.py --offline
./scripts/check-markdown.sh --offline
```

For dependency work, run `python3 scripts/check-upstream.py` online. Stable
release drift, compiler mismatch, unreleased non-documentation changes, and
network failures are visible review signals; documentation-only upstream drift
and unreleased commits recorded as reviewed in `REVIEWED_UNRELEASED_MASTER` are
reported without blocking the check. Record a reviewed commit only after
writing its review note. Use latest compatible stable releases,
not snapshots. Inspect [the scheduled monitor](.github/workflows/upstream-sync.yml)
and [Dependabot](.github/dependabot.yml) for automation ownership.

**Verified:** changed behavior and applicable CI gates pass, source copies are
synchronized, limitations are disclosed, and external actions have explicit
approval. The results adapter's configuration-cache reuse is tested for JVM
and KMP JVM runs; other target build plugins may have their own limitations.
Fresh live agent orchestration is not established by real Gradle integration tests.
