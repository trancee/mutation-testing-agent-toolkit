---
Type: task
Status: resolved
Blocked by: 05
---

## Problem

When a run is aborted, `mutation-results.json` has `"mutationScore": null` but `"qualityBand": "Poor"`. The
field is non-nullable and defaults to `Poor` (`MutationResultsParser.kt`, around line 195). The Markdown
summary correctly shows "Unavailable". Consumers that read `qualityBand` alone treat an incomplete run as a
poor one. This was observed in ticket 12.

## Decision needed

`qualityBand` is part of the stable schema 3 contract. Options:

1. Add an additive enum value, for example `Unavailable`, used only when `mutationScore` is null. Check
   whether existing consumers tolerate an unknown enum value.
2. Keep `Poor`, and document that `qualityBand` is meaningful only when `mutationScore` is non-null.
3. Make the field nullable in a schema version bump, with an ADR.

## Acceptance

- [x] The owner records the decision here.
- [x] The schema documentation, both adapters' result-reading guidance, and the tests match the decision.

## Comments

2026-11-30 (feat/meshlink-acceptance-followups): owner decision: keep `Poor` (schema 3 stays unchanged) and document it.
`docs/reference/mutation-results-format.md` states that `qualityBand` is meaningful only when `mutationScore` is
non-null. Both auditors report the band as unavailable in that case, enforced by a new shared contract in
`scripts/check-mutation-agent-contracts.py`; both `AGENT-USAGE.md` files say the same. The existing
`MutationStatsTest` "empty mutations list yields null score and Poor band" already pins the behaviour.
