# About mutflow's test-only mutation compilation

mutflow instruments test compilation so mutation code is present in test runs
without changing production artifacts. This keeps mutation testing integrated
with the normal Gradle test task while avoiding compilation once per mutation.

## Production and test compilation

The Kotlin compiler produces the ordinary production artifact without mutation
instrumentation. During test compilation, mutflow transforms targeted
production logic into guarded variants and includes those variants in the
instrumented test artifact.

```text
Production source
    │
    ▼
Production compilation ───────────────► clean production artifact
    │
    ▼
Test compilation with mutflow
    │  discovers and injects guarded mutation variants
    ▼
Instrumented test artifact
    │
    ├─ baseline run: no mutation active
    ├─ mutation run: activate variant 1
    ├─ mutation run: activate variant 2
    └─ ...
```

The instrumented artifact contains the available variants, while each mutation
run activates one variant. The run records whether tests kill, survive, or time
out that mutation.

## Implications for the toolkit

1. **Production artifacts stay clean.** Mutation instrumentation is applied for
   test compilation rather than shipped with production output.
2. **No per-mutation builds or worktrees are required.** The test artifact
   includes the mutation variants, and the test extension selects variants for
   mutation runs.
3. **JUnit orchestrates the test runs.** Plain JVM projects use either the
   JUnit 6 `@MutFlowTest` extension or the JUnit 4 `MutFlowRunner`, and
   `MutFlow.underTest { }` marks the code whose mutations are activated.
4. **Do not overlap sessions within a JVM.** Upstream guards overlapping sessions;
   separate test JVMs are independent. The toolkit uses one aggregate Gradle
   invocation rather than competing processes sharing output directories.
5. **Compiler-plugin-generated code is excluded when its origin is known.**
   MutFlow 1.10.0 retains the 1.6.2 fix that skips generated classes and
   members, including serialization output; the integration test verifies
   that only the handwritten target is counted.
6. **The results task reads test reports.** The toolkit's `mutationResults`
   task captures mutflow output from JUnit XML and serializes mutation results,
   gaps, per-test killer data, and redundant groups. It also writes and prints
   a Markdown summary, appending the table to the GitHub Actions job summary
   when `GITHUB_STEP_SUMMARY` is available.

Plain JVM uses `test` with JUnit 6 by default or the opt-in JUnit 4 runner.
KMP JVM uses dedicated `mutflow<Target>Test` tasks with compiler-synthesized
JUnit 6 integration on common tests. The JUnit 4 runner is a plain JVM adapter;
Native, Android, and JS execution remain outside toolkit support. Applied
directly, MutFlow attaches its dependencies to common source sets. MutFlow's
[1.10.0 target support table](https://github.com/anschnapp/mutflow/blob/v1.10.0/DESIGN-MULTIPLATFORM.md#supported-targets)
omits iOS and Android Native variants, so selecting only the JVM mutation task
can still produce resolution diagnostics for those common dependencies.
Gated mode keeps MutFlow out of ordinary builds. In a gated run it sets
`commonDependencies = false` and applies Kotlin's default hierarchy template,
so the other targets still resolve and compile; see
[ADR 0005](../adr/0005-gated-kmp-mutation-testing.md).

The schema 3 results task declares its XML inputs, so changed tests and filters
invalidate cached JSON. A repeated invocation can reuse up-to-date test XML and
regenerate JSON; a fresh `generatedAt` is the report-generation timestamp, not
proof that tests executed again. Environment-based mutation overrides require
an explicit rerun when they change. It collects test failures before restoring a failing
Gradle exit status; baseline failures invalidate aggregate scores, whereas
strict survivors and mutation timeouts remain recorded mutation outcomes.
Compilation or discovery failures may prevent report generation, so executors
must not reuse a report from a prior invocation.

Killer data identifies the tests that caught each recorded mutation, not every
test's verdict. Class qualification prevents cross-class display-name
collisions, but upstream can cut long names in its console summary. The report
restores a cut name when exactly one test method of its class starts with it;
a name that matches several stays cut, which limits how confidently an auditor
can match it to an XML identity.

For agent responsibilities and phase ordering, see [About the
mutation-testing agent system](agent-system.md). For the version decision and
current validated baseline, see [ADR-001](../adr/0001-use-mutflow-as-mutation-engine.md).
