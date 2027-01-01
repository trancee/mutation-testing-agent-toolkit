---
Type: bug
Status: resolved
Blocked by:
---

## Problem

MutFlow's summary box cuts each `killed by:` line at a fixed width, and
`MutationResultsParser` reads the names from that box. In the ticket 38 run on
MeshLink's `RouterTest`, 16 of the 20 `testKillerMatrix` keys were cut off,
for example `RouterTest::aHeldFrameGoesAtOnceWhenItsDestinationsRouteReq`
instead of `…RouteRequestPasses()`. The same cut names reach
`mutations[].killedByTest`, `killedByTests` and `redundantGroups`, while
`testMethods` holds the full JUnit names.

The format reference promises class-qualified test identities. A consumer
that matches them exactly sees 37 of 41 tests as killing nothing; the auditor
reported the correct 21 zombies only because it matched prefixes.

## Proposal

Resolve each cut name against the class's JUnit XML test methods: keep it when
it matches exactly, replace it when it is the prefix of exactly one method, and
otherwise keep it and record the ambiguity. Add a parser test with a name
longer than the box. Consider an upstream request for full names or a
machine-readable `STRICT` result.

## Comments

- 2027-01-01: found in ticket 38. All 16 cut names had exactly one full match.
- 2027-01-01: resolved on `fix/killer-test-names`. `JUnitMutationReportReader`
  resolves each killer name against its suite's JUnit test methods before
  qualifying it: a name that starts exactly one method becomes that method,
  any other is kept. An exact name always matches itself, so no separate exact
  check is needed. Rerun on the ticket 38 MeshLink report: all 20 matrix keys
  are full names and exact matching gives the same 21 zombies. No schema
  change; the fields now carry the identities the reference promises. An
  upstream request for full names is not filed.
