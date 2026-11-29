---
Type: task
Status: resolved
Blocked by: 01
---

## Problem

Some survivors cannot be killed by any test. In MeshLink, `(Reassembly.kt:94) charged > 0 → > 1` can't be killed because
`charged` is either 0 or more than 8192. The only upstream way to exclude a mutation is a `// mutflow:ignore` or
`// mutflow:falsePositive` comment in production code (`MutflowIrTransformer.kt:205,909`). Owners who don't want
test markers in production code (see upstream discussion #2, which led to Gradle-DSL `targets`) have no other option.

## Owner decision

The owner selected option A and approved a schema 3 migration for the changed
score semantics.

| Option | What | Cost |
|---|---|---|
| A (recommended) | Toolkit file `.mutation-testing/equivalents.json`: `[{ "mutation": "(Reassembly.kt:94) > → >1", "reason": "...", "reviewedBy": "...", "date": "..." }]`. `mutationResults` marks matches `classification: "equivalent"`. They are excluded from the score denominator but stay listed. | Display names change when lines move; stale entries must fail loudly. |
| B | Wait for U4 (upstream exclusions in build config) and use that. | Blocked on the maintainer. |
| C | Use `// mutflow:falsePositive` comments and teach the agents to propose them. | Puts test metadata in production code. |

## Behaviour if A

- Schema 3 adds `mutations[].classification` (`"equivalent"`, absent otherwise) and `equivalentCount`.
- Score is `killed / (mutationsEvaluated - equivalent)`. Document the formula in `CONTEXT.md` and an ADR.
- An entry that does not match exactly one evaluated survivor is listed in `executionGaps` as `type: "STALE_EQUIVALENT"`. Filtered, budgeted, or aborted runs can leave a valid entry unobserved.
- `test-auditor` may *propose* an equivalent entry with its argument. Only the user adds it.
- Classification does not change MutFlow's strict survivor failure behavior.

## Acceptance (A)

- [x] Parser and serializer tests cover a match, a stale entry and the score formula.
- [x] Fixture: a boundary survivor marked equivalent raises the score and still lists the mutation.

## Comments

Audit 2026-11-29: unit and integration acceptance are met. Entry scoping is broken for multi-module and multi-class runs, and the refactor agents ignore equivalent survivors. Follow-up: ticket 15.
