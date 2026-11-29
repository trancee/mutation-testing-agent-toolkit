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
propose entries with evidence but do not write them. An entry must match
exactly one surviving result in the selected run. An absent, ambiguous, or
non-surviving match produces a `STALE_EQUIVALENT` execution gap.

Schema 3 keeps each raw outcome and counts reviewed equivalent survivors
separately. The score and Wilson interval use `mutationsEvaluated -
equivalentCount` as their denominator; zero denominators and execution gaps
make them unavailable. Confidence levels use that same denominator. Existing
schema 2 reports retain their original meaning. Update all consumers and score
gates when migrating.

## Consequences

An entry can become unobservable when a selected run is filtered, budgeted, or
aborted. The gap prevents a false score but does not prove that the underlying
entry is obsolete. MutFlow's strict survivor failures remain unchanged.
Display names contain line numbers and can be ambiguous, so reviews must be
revisited after source changes.
