---
Type: task
Status: resolved
Blocked by: 06
---

## Problem

The 2026-11-29 audit of ticket 06 found the following:

- **Every module reads the one root equivalents file (high).** Every module that applies the results script reads `.mutation-testing/equivalents.json`. An entry that module `:b` never observes becomes a `STALE_EQUIVALENT` gap in `:b`, which nulls its score and fails the task.
- **Mutations seen by several test classes cannot be classified (high).** Results are per test class, so a mutation observed by two classes matches twice. The match is reported as ambiguous, so it can never be classified unless the run is filtered to one class.
- **Filtered runs fail.** Runs filtered by test class, target or budget report every unobserved entry as a gap.
- **The refactor agents ignore the classification.** Neither refactor specialist skips survivors classified as equivalent.
- **The recovery path is untested.** No test exercises equivalents on the aborted-run recovery path.

## Behaviour

- **Matching:**
  - An entry classifies every result whose display name matches, provided all of them survived.
  - If any match was killed, the entry is a `STALE_EQUIVALENT` gap.
- **Optional `module` field (additive):**
  - An entry may carry an optional Gradle path in a new `module` field.
  - The results task ignores entries whose module is a different project.
- **Entries with no observed match** become a `STALE_EQUIVALENT` gap only if the run observed any mutation in the entry's source file, because that is how a line shift shows up. Otherwise the entry is listed in a new optional `unmatchedEquivalents` array of display names. That array is not a gap.
- **Contract:** schema 3 is unchanged apart from the additive optional fields. ADR 0006 records the narrowed stale rule.
- **Agents:** both refactor specialists skip survivors classified as equivalent. The contract checker enforces this.

## Acceptance

- [x] Unit tests cover:
  - two classes observing one survivor;
  - one class killing an entry's mutation, which must be a gap;
  - an entry whose file was not observed, which is unmatched and not a gap;
  - an observed file without the mutation, which must be a gap;
  - module scoping;
  - the recovery path.
- [x] The integration fixture classifies a mutation that both classes observe in an unfiltered run.
- [x] Docs, both auditors, both refactor specialists, and the schema reference describe the new fields.

## Comments

2026-11-29 (fix/equivalent-scoping): `EquivalentMutations.classify()` now classifies every
surviving per-class match, treats any killed or timed-out match as `STALE_EQUIVALENT`, scopes
entries by the optional `module` Gradle path (both tasks pass `project.path` as an input), and
reports entries for unobserved source files in the optional `unmatchedEquivalents` array.
An absent entry in an observed file stays a gap. The integration fixture adds
`BoundaryCallerTest`, so `BoundaryTest` and `BoundaryCallerTest` both observe and survive the
reviewed `0 → 1` mutation in one run. StrongTest cannot be used here: a survivor would break its
strict passing run. The filtered StrongTest run that kills an entry is still a gap. Proof:

- `gradle -p sample/buildSrc test` (EquivalentMutationsTest: 10 tests, all suites green)
- `python3 scripts/test-mutflow-integration.py`
- `python3 scripts/test-aborted-run.py` (recovery path: stale timed-out entry, ignored `:other` entry, unmatched entry)
- `python3 scripts/check-mutation-agent-contracts.py`, `python3 scripts/test-agent-guidance-contracts.py`,
  `python3 scripts/test-adapter-parity.py`
- `python3 scripts/check-upstream.py --offline`, `./scripts/check-markdown.sh --offline`

2026-11-29 (review follow-up): an absent entry in an observed file is now stale only when every
test class that observed that file ran exhaustively (`Remaining untested: 0`). Budget-limited or
partially aborted classes leave it in `unmatchedEquivalents`. JUnit reports expose the incomplete
classes; the recovery path derives them per session. Files are still compared by bare name (MutFlow
display names carry no package), and a class filter that excludes the only class reaching an entry
while other exhaustive classes observe the file still reports a gap. Proof:

- `gradle -p sample/buildSrc test` (EquivalentMutationsTest: 12 tests, all suites green)
- `python3 scripts/test-mutflow-integration.py` (adds a BudgetTest run with an unmatched Decision.kt entry)
- `python3 scripts/test-aborted-run.py`, `python3 scripts/check-upstream.py --offline`
