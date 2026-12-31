---
Type: upstream-proposal
Status: wontfix
Blocked by:
---

## Target

`anschnapp/mutflow`, discussion issue. Title: "Discussion: run existing test classes as mutation tests without editing them (JUnit 6 `wrapTestMethods`, include patterns)".

## Problem (draft text)

- `mutflow-junit4` has `@MutFlowTest(wrapTestMethods = true)` (`MutFlowRun.kt:41`). The JUnit 6 `@MutFlowTest` has no equivalent
  (`mutflow-junit6/.../MutFlowTest.kt:72-81`), and KMP `commonTest` can't name `@MutFlowTest` at all.
- `TestClassAnnotator` only marks classes whose IR contains an `underTest` call. Generated test classes (Cucumber/Gherkin glue,
  KSP-generated tests) and unedited `commonTest` classes never run mutations. MeshLink had to copy 4 `commonTest` cases into
  `jvmTest` just to wrap them.

## Proposal

- Gradle DSL: `mutflow { testClasses = listOf("ch.example.*Test") ; wrapTestMethods = true }`.
  Matching classes are annotated as if they called `underTest`, and each test method body runs inside `underTest`, the same way `wrapTestMethods` works on JUnit 4.
- JUnit 6: `@MutFlowTest(wrapTestMethods = true)` for parity.

## Acceptance tests to propose

- An unedited `commonTest` class matched by `testClasses` runs in `mutflowJvmTest` and kills a mutant.
- A class that also calls `underTest` itself fails with a clear message (the blocks do not nest, as the JUnit 4 README already says).

## Comments
- 2026-11-30: filed as [anschnapp/mutflow#47](https://github.com/anschnapp/mutflow/issues/47). The final body is self-contained and checked against `v1.7.1`.
- 2026-12-03: withdrawn by us and closed upstream. Wrapping whole tests weakens mutflow's action-only guarantee; dedicated tests wrap only the action.
