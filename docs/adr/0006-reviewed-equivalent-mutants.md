# ADR 0006: Reviewed equivalent mutants and schema 3

## Status

Accepted

## Context

Some surviving variants are equivalent for the reachable inputs. MutFlow
reports them as survivors and its strict verification can fail the test.
Schema 2 defines `mutationScore` as `killed / mutationsEvaluated`; changing that
formula without versioning would silently change consumer interpretation.

## Decision

The owner may maintain `.mutation-testing/equivalents.json` as a user-owned
array of reviewed display names, reasons, reviewers, and dates. Agents may
propose entries with evidence but do not write them. An optional `module`
Gradle path scopes an entry to one project; other projects ignore it. An entry
classifies every result with its display name (one per observing test class)
when all of them survived. A killed or timed-out match produces a
`STALE_EQUIVALENT` execution gap. An entry with no match is stale only when the
run observed another mutation in the entry's source file (compared by bare file
name) and every test class that observed that file evaluated all of its
discovered mutations, which is how a line shift appears; otherwise its display
name is listed in the optional `unmatchedEquivalents` array, which is not a gap.

Schema 3 keeps each raw outcome and counts reviewed equivalent survivors
separately. The score and Wilson interval use `mutationsEvaluated -
equivalentCount` as their denominator; zero denominators and execution gaps
make them unavailable. Confidence levels use that same denominator. Existing
schema 2 reports retain their original meaning. Update all consumers and score
gates when migrating.

## Consequences

An entry can become unobservable when a selected run is filtered, budgeted, or
aborted, or when it belongs to another module. Such runs list it as unmatched
rather than failing, so they do not verify it. A class filter that excludes the
only class reaching the entry, while other exhaustive classes observe the same
file, still reports it as stale; so can a same-named file in another package. A stale gap prevents a false
score but does not prove that the underlying entry is obsolete. The narrowed
stale rule and the `module` and `unmatchedEquivalents` fields are additive
schema 3 changes (ticket 15). MutFlow's strict survivor failures remain unchanged.
Display names contain line numbers and can be ambiguous, so reviews must be
revisited after source changes.
