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
including the Unicode arrow. Each entry needs a unique name, a nonblank reason
and reviewer, and an ISO date. The file is user-owned and is not installed or
updated by the toolkit.

Run the module's `mutationResults` task and inspect its current report. A
matching survivor remains listed with `classification: "equivalent"`, and
`equivalentCount` is subtracted from the score and Wilson interval denominator.
Strict MutFlow verification can still fail the task for that survivor.

An entry must match exactly one surviving result in the selected run. Missing,
duplicate-result, killed, or timed-out matches produce a `STALE_EQUIVALENT` gap
and no score. Filtered, budget-limited, or aborted runs may not evaluate a valid
entry; use a complete matching selection before deciding it is stale. Review
identities after code moves and remove or update entries only after checking
the evidence again. Malformed files fail the task rather than being ignored.
