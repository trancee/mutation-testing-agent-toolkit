# Mutation results JSON format

This reference describes the structured output produced by the `mutationResults` Gradle task for the test-auditor agent.

## Compatibility

The JSON field names, types, and meanings are consumed by toolkit agents and
are part of the report contract. The current format is **schema 3**.
Reports without `schemaVersion` are legacy schema 1. Schema 2 defines score as
`killed / mutationsEvaluated`; schema 3 excludes reviewed equivalent survivors.
Do not reinterpret older reports using the new formula. Upgrade the results
module, Gradle script, both client profiles, external consumers, and CI score
gates together. Schema 2 introduced total/evaluated/gap accounting and
class-qualified test identities; namespace migration is described in the
[upgrade procedure](../how-to/manual-setup.md#upgrade-an-existing-installation).

## File location

```
<project>/build/reports/mutation-results.json
```

## Human-readable summary

The `mutationResults` task also writes
`<project>/build/reports/mutation-results.md` and prints the same summary in the
Gradle output. It includes the score, confidence interval, discovered and
evaluated counts, survivors, timeouts, and execution gaps. The task writes this
summary before returning a nonzero status for test failures or execution gaps,
so it remains available when the build fails.

In GitHub Actions, the task appends the summary as a Markdown table to the
workflow run's job summary using `GITHUB_STEP_SUMMARY`. This is separate from
the machine-readable JSON contract below. A compilation, configuration, or discovery failure that prevents the
results task from running may leave no current summary; do not reuse an older
file as evidence.

## JSON schema

| Field | Type | Description |
|-------|------|-------------|
| `schemaVersion` | number | `3`; reports without this field use the legacy contract |
| `generatedAt` | number | Unix timestamp (milliseconds) when JSON was generated; test XML may have been reused by Gradle |
| `mutationScore` | number/null | `killed / (mutationsEvaluated - equivalentCount)` (0.0–1.0). `null` for a zero denominator or any execution gap. |
| `qualityBand` | string | Excellent / Good / Fair / Poor (see quality bands table). Always present; meaningful only when `mutationScore` is non-null |
| `confidence` | string | Low / Medium / High (based on non-equivalent evaluated outcomes, not discovered totals) |
| `totalMutations` | number | Discovered mutations summed across selected test-class sessions, not globally deduplicated |
| `killed` | number | Mutations caught by at least one test |
| `survived` | number | Mutations not caught by any test |
| `timedOut` | number | Mutations exceeding loop or wall-clock budgets |
| `gaps` | number | Infrastructure-gap records; never subtracted from evaluated mutation counts |
| `mutationsEvaluated` | number | Recorded outcomes: `killed + survived + timedOut` |
| `equivalentCount` | number | Reviewed equivalent survivors among evaluated outcomes; they remain included in `survived` |
| `untestedMutations` | number | `totalMutations - mutationsEvaluated`; budget limits are not execution gaps |
| `unmatchedEquivalents` | array[string] | Optional; absent when empty. Display names of reviewed entries for this module that matched nothing and were not provably stale: the run did not observe their source file, or a test class observing it left discovered mutations untested. Not a gap. |
| `confidenceIntervalLow` | number/null | Wilson score 95% CI lower bound (z=1.96). `null` when mutationScore is null. |
| `confidenceIntervalHigh` | number/null | Wilson score 95% CI upper bound (z=1.96). `null` when mutationScore is null. |
| `testMethods` | array[string] | `testClass::displayName` identities from XML, excluding synthetic `executionError`; may include skipped tests |
| `testKillerMatrix` | object | Map: class-qualified identity → mutation `sourceLocation` strings it killed. Records killers, not every test outcome. Missing entries are not proof a test is unnecessary. |
| `mutations` | array[object] | Per-mutation details |
| `executionGaps` | array[object] | Execution gap entries (see executionGaps[].type) |
| `redundantGroups` | array[object] | Groups of more than 5 tests with the same failure signature (see redundantGroups[].tests) |

### mutations[].sourceLocation

File and line of the mutated code, e.g. `Calculator.kt:8`.

### mutations[].testClass

JUnit suite name associated with this mutation, or `null` for manually assembled
results. Sessions from different classes are not merged by display name.

### mutations[].originalOperator

The original operator or value before mutation, e.g. `>`, `0`, `100`, `&&`.

### mutations[].variantOperator

The mutated operator or value, e.g. `>=`, `1`, `101`, `||`.

### mutations[].result

One of `Killed`, `Survived`, `TimedOut`.

### mutations[].classification

`"equivalent"` for a reviewed equivalent survivor; absent otherwise. The
classification does not alter the recorded outcome or MutFlow's strict exit.

### mutations[].abortedRun

`true` for the identifiable mutation active when MutFlow terminated the test
JVM; otherwise `null`. Its result remains `TimedOut`.

### mutations[].killedByTest

Class-qualified name of the first test that caught the mutation. `null` if the
mutation survived or timed out. The field name is retained from schema 1.

### mutations[].killedByTests

Array of class-qualified killer names. Empty for survivors and timeouts, and
for `Killed` runs recovered from an aborted class, because MutFlow does not
name the killing test while the class is running.
Upstream records every killer but cuts long display names in its console
summary. The report restores a cut name to the one JUnit test method of the
same class that starts with it; a name that matches none or several methods
stays cut and must not be treated as exact zombie or redundancy evidence.

### executionGaps[].type

One of `NO_OUTPUT`, `PARTIAL_RUN`, `TEST_FAILURE`, `ABORTED`, `STALE_EQUIVALENT`, `COMPILATION_FAILURE`, `BACKSTOP_TIMEOUT`,
or `IR_TRANSFORMATION_ERROR`. The current task/parser-produced types are
described below.

### executionGaps[].reason

Human-readable description of why the gap occurred.

### executionGaps[].testClass

Optional test class associated with the gap.

### executionGaps[].affectedSourceLocation

Optional source location associated with the gap.

### executionGaps[].gradleExitCode

Gradle process exit code when the gap occurred, if available.

### executionGaps[].test, mutation, remainingUntested

For `ABORTED`, the test ID and mutation display name are strings when available.
`remainingUntested` is the summary count, or the discovered variants minus
activated mutations when those counts are captured; otherwise it is `null`.

### execution gap types

The task emits `NO_OUTPUT` for missing reports or missing mutation output,
`PARTIAL_RUN` when actual upstream tested counters disagree with detail records
or discovered/tested/remaining counters are missing or inconsistent,
and `TEST_FAILURE` for ordinary/baseline XML failures. Strict survivors and
mutation timeouts remain outcomes, not gaps. All gaps invalidate aggregate
scores and Wilson intervals.

`STALE_EQUIVALENT` means a reviewed entry that applies to this module matched
a killed or timed-out result, or matched nothing although the run observed a
mutation in the entry's source file and every test class that observed that
file ran exhaustively (for example after a line shift). Source files are
compared by bare file name. An entry matching several surviving results, one
per test class, classifies all of them. Any other unmatched entry, such as one
whose file was not observed or was observed by a budget-limited or aborted
class, is listed in `unmatchedEquivalents` instead of being a gap. See
[reviewed equivalents](../how-to/review-equivalent-mutants.md).

`ABORTED` means the worker JVM exited after a test failed to stop on
interruption. A finalizer reads the current test-output log and writes partial
JSON and Markdown while Gradle exits nonzero. The log lives under
`build/test-results/mutation-output/`; JUnit XML may be incomplete or absent.
An aborted class never prints its MutFlow summary, so recovery rebuilds the
runs it finished before the abort from the ordered log: each run starts with a
`Starting mutation run` line, and the build also logs test failures there. A run
with a `MUTANT SURVIVED` failure or a MutFlow survival notice is `Survived`; a
run with a MutFlow timeout failure is `TimedOut`; any other finished run is
`Killed` with no known killers. The aborted class's remaining mutants and any
later classes are untested, so aggregate counts stay incomplete. MutFlow prints the abort diagnostic
just before the JVM exits, so Gradle can lose that line. When the log's last
session stops after a mutation activation without its summary, recovery still
records an `ABORTED` gap with the activated mutation, a `null` test, and a
reason stating that the abort line was not captured. Without either signal,
recovery cannot identify an abort.

If a discovered counter is smaller than the recorded outcome count, the report
retains those outcomes and uses their count as the minimum total, with a
`PARTIAL_RUN` gap. Totals in a gapped report are incomplete evidence, not a
validated discovery count. Strict survivor or timeout exceptions without
captured mutation output also produce gaps.

The executor reports compilation/process failures separately when they prevent
the report task from running. A pre-existing JSON file is not current evidence
after compilation or discovery failure. The report task writes JSON before
restoring nonzero status for JUnit failures; a strict survivor can therefore
produce a complete current report while Gradle fails.

### redundantGroups[].tests

Array of class-qualified test identities that share an identical failure signature.
Only groups of more than 5 tests are listed; smaller groups with a shared
signature are not reported.

### redundantGroups[].count

Number of tests in the group.

### redundantGroups[].failureSignature

Composite mutation keys (`sourceLocation:originalOperator->variantOperator`)
shared across the group.

**Abbreviated example** from the `Calculator` sample. Array fields contain representative entries from the full report.

```json
{
  "schemaVersion": 3,
  "generatedAt": 1788029817104,
  "mutationScore": 1.0,
  "qualityBand": "Excellent",
  "confidence": "Medium",
  "totalMutations": 32,
  "killed": 32,
  "survived": 0,
  "timedOut": 0,
  "gaps": 0,
  "mutationsEvaluated": 32,
  "equivalentCount": 0,
  "untestedMutations": 0,
  "confidenceIntervalLow": 0.8928172849426366,
  "confidenceIntervalHigh": 1.0,
  "testMethods": ["example.CalculatorTest::testValidateInput()"],
  "testKillerMatrix": {
    "example.CalculatorTest::testValidateInput()": ["Calculator.kt:51"]
  },
  "mutations": [
    {
      "sourceLocation": "Calculator.kt:51",
      "originalOperator": "IllegalArgumentException",
      "variantOperator": "IllegalStateException",
      "result": "Killed",
      "killedByTest": "example.CalculatorTest::testValidateInput()",
      "killedByTests": ["example.CalculatorTest::testValidateInput()"],
      "testClass": "example.CalculatorTest"
    }
  ],
  "executionGaps": [],
  "redundantGroups": []
}
```

## Quality bands

These thresholds are toolkit policy and are not inherited from Scott-CC.

| Band | Score |
|------|-------|
| Excellent | >80% |
| Good | >60% and ≤80% |
| Fair | >30% and ≤60% |
| Poor | ≤30% |

When `mutationScore` is null, for example after an execution gap, `qualityBand`
is still written as `Poor` to keep the field non-nullable. It carries no
meaning in that case: read `mutationScore` first and report the band as
unavailable. The Markdown summary already shows "Unavailable".

## Confidence levels

| Level | Non-equivalent evaluated mutation count |
|-------|---------------|
| Low | <10 |
| Medium | 10–50 |
| High | >50 |
