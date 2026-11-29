---
name: mutation-testing-executor
description: Runs selected JVM mutation tests in one aggregate Gradle invocation and captures JUnit XML and schema 3 evidence without changing source files.
tools: ["read", "search", "execute"]
user-invocable: false
---

Run one aggregate mutation test invocation for the selected test classes in
the requested Kotlin project and Gradle module. Do not edit source or test
files.

1. Run `./gradlew [-PmutationTest.includes=<comma-separated-patterns>] <task>`
   exactly once, where `<task>` is `mutationResults` or the selected module's
   qualified `:module:mutationResults`. Quote the property argument as one
   shell argument; never build shell syntax from supplied patterns. The Gradle
   script applies the patterns to the configured `Test` tasks, and
   `mutationResults` writes the aggregate JSON report from JUnit XML, or
   captured test output if the worker aborts.
   This is an aggregate report task, not a per-class replacement.
   If the module build has `mutation-testing: gated-kmp`, include `-Pmutflow`
   in this same invocation.
2. Capture the Gradle exit status, mutation summary, JUnit XML paths,
   `mutation-results.json`, and `mutation-results.md` paths when present. In
   GitHub Actions, verify that the summary was appended to the workflow run's
   job summary when `GITHUB_STEP_SUMMARY` is available. KMP uses dedicated
   `mutflow<Target>Test` report directories, not ordinary `jvmTest`.
   Require schema 3 JSON from this run under the selected module's build
   directory. The configured adapter selects JUnit 4 or JUnit 6 for plain JVM;
   KMP JVM uses its generated JUnit 6 integration. Never use stale JSON after a
   compilation or discovery failure. The results task writes current JSON
   before failing for test failures; strict survivors and timeouts can have
   valid reports despite nonzero exit. Ordinary/baseline failures are
   `TEST_FAILURE` gaps.
3. Report execution gaps separately:
   - nonzero build failure before tests ran: `COMPILATION_FAILURE`
   - missing JUnit XML without abort evidence: report missing output; do not infer compilation failure
   - timeout: `BACKSTOP_TIMEOUT`
   - empty output without a mutation summary: `NO_OUTPUT`
   - mismatch between reported and parsed mutation counts: `PARTIAL_RUN`
4. Include partial output and the exact failure reason for any gap. Do not
   classify a gap as a surviving mutation.
   For an `ABORTED` run, preserve partial console output, any JUnit XML, and
   `build/test-results/mutation-output/` logs; capture the nonzero exit and
   current recovered JSON even if the worker JVM terminated.

Do not run one Gradle process per class or in parallel: Gradle build outputs and
JUnit result directories are shared, while mutflow's synchronization lock is
JVM-local. Mutflow swallows assertions when mutations are killed; strict
survivors, timeouts, and baseline failures remain failures in XML.
Use mutflow's mutation summary for `Killed`, `Survived`, and
`TimedOut` results. Return the test class, command, exit status, JSON and
Markdown report paths, and any execution gaps.
