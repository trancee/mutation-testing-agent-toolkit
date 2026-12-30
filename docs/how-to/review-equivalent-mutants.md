# How to review equivalent mutants

An equivalent survivor cannot change the behavior being tested. Investigate
the source and reachable inputs before recording one; a weak test alone is not
evidence of equivalence. Agents may propose entries, but only the owner edits
the review file.

Create `.mutation-testing/equivalents.json` at the project root:

```json
[
  {
    "mutation": "(Boundary.kt:8) 0 → 1",
    "reason": "The value compared is always zero or at least 8192.",
    "reviewedBy": "reviewer",
    "date": "2026-11-29"
  }
]
```

Copy the exact mutation display name from the current MutFlow summary,
including the Unicode arrow. Each entry needs a nonblank reason and reviewer
and an ISO date. In a multi-module build, add an optional `module` with the
Gradle project path, for example `"module": ":core"`; other modules ignore that
entry, while entries without `module` apply to every module. A display name may
repeat only with distinct `module` values. The file is user-owned and is not
installed or updated by the toolkit.

Run the module's `mutationResults` task and inspect its current report. A
matching survivor remains listed with `classification: "equivalent"`, and
`equivalentCount` is subtracted from the score and Wilson interval denominator.
Results are per test class, so a mutation observed by several classes is
classified once per class.
Strict MutFlow verification can still fail the task for that survivor.

An entry classifies every result with its display name only when all of them
survived. A killed or timed-out match produces a `STALE_EQUIVALENT` gap and no
score. If nothing matches but the run observed another mutation in the same
source file and every test class that observed that file ran exhaustively
(`Remaining untested: 0`), the line has probably moved and the entry is also
stale. Otherwise, for example when the file was not observed or an observing
class was budget-limited or aborted before evaluating all of its
mutations, the entry is listed in
`unmatchedEquivalents` without a gap; it was not verified by that run.
Source files are compared by bare file name, because MutFlow display names
carry no package. A filter that excludes the only class reaching the entry
while other exhaustive classes observe the same file still reports it as
stale; widen the filter or rerun the affected module unfiltered. Review
identities after code moves and remove or update entries only after checking
the evidence again. Malformed files fail the task rather than being ignored.

## Choose between reviewed equivalents and MutFlow exclusions

MutFlow `1.10.0` can also exclude a single named mutation in the build file:

```kotlin
mutflow {
    ignore = listOf("(Boundary.kt:8) 0 → 1")
    falsePositive = listOf("(Boundary.kt:12) > → >=")
}
```

Entries use the full display name, optionally followed by an occurrence
suffix such as `#2`; a bare `File.kt:line` is rejected, so exclude whole lines
with a `// mutflow:ignore` or `// mutflow:falsePositive` source comment
instead. A DSL entry removes the
mutation from every target before it runs, so it never appears in the toolkit
report, and MutFlow warns when an entry no longer matches.

Prefer `.mutation-testing/equivalents.json` for reviewed equivalents: the
survivor stays visible with its reason and reviewer, and stale reviews become
`STALE_EQUIVALENT` gaps. Use the DSL `ignore` only when a mutation must not
run at all, for example when it hangs. Do not list one mutation in both: the
DSL removes it, so its `equivalents.json` entry becomes unmatched or stale.
