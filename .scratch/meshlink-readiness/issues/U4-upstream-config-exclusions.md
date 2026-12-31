---
Type: upstream-proposal
Status: resolved
Blocked by:
---

## Target

`anschnapp/mutflow`, discussion issue. Title: "Discussion: exclude individual mutations from build configuration, not only by source comment".
Same reasoning as closed #2, which moved `@MutationTarget` into the Gradle DSL `targets`.

## Problem (draft text)

The only per-mutation exclusion is `// mutflow:ignore` / `// mutflow:falsePositive` in production code
(`MutflowIrTransformer.kt:205,909`). `excludeTargets` on `@MutFlowTest` is class-level only and doesn't exist in KMP `commonTest`.
Libraries that keep test metadata out of production code (MeshLink) cannot record a reviewed equivalent mutant such as
`(Reassembly.kt:94) > → >1` (the value is either 0 or above 8192, so `> 1` is equivalent).

## Proposal

- Gradle DSL `mutflow { ignore = listOf("Reassembly.kt:94", "(Reassembly.kt:94) > → >1") }` and `falsePositive = listOf(...)`.
  A `file:line` entry works like a comment on that line. A display-name entry matches one mutation. Pass both to the compiler plugin as `SubpluginOption`s, as `targets` already is.
- An entry that matches no discovered mutation is a warning, so stale entries after code moves show up.

## Acceptance tests to propose

- The same entries given as a comment and in the DSL give identical summaries.
- A stale entry prints a warning naming it.

## Comments
- 2026-11-30: filed as [anschnapp/mutflow#44](https://github.com/anschnapp/mutflow/issues/44). The final body is self-contained and checked against `v1.7.1`.
- 2026-12-27: implemented in [anschnapp/mutflow#51](https://github.com/anschnapp/mutflow/pull/51). In review the maintainer dropped the `File.kt:line` form, because a stale line entry silently hides whatever mutations then sit on that line. Only mutation names remain, for example `(Reassembly.kt:94) > → >1`. A bare `File.kt:line` is reported as malformed, and whole lines stay excludable through `// mutflow:ignore`. Fixed in `01b969e`; merged. MeshLink entries must use names; the toolkit's equivalent-mutation entries already do (`EquivalentMutations.kt:101`).
- 2026-12-31: released in MutFlow `1.10.0`. The toolkit documents the DSL as an alternative to reviewed equivalents and lets auditors recommend it for a single hanging mutation (#69, ticket 28).
