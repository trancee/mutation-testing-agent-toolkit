---
Type: task
Status: ready-for-human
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

- [ ] The owner records the decision here.
- [ ] The schema documentation, both adapters' result-reading guidance, and the tests match the decision.

## Comments
