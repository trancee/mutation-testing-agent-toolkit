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
source file, the line has probably moved and the entry is also stale. If the run
did not observe the file at all, for example because it was filtered,
budget-limited, or aborted, the entry is listed in `unmatchedEquivalents`
without a gap; it was not verified by that run. Review
identities after code moves and remove or update entries only after checking
the evidence again. Malformed files fail the task rather than being ignored.
