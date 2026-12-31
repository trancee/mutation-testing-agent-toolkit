---
name: mutation-testing-refactor-specialist
description: Proposes focused Kotlin test improvements from mutation findings and applies approved test-only refactors.
tools: ["read", "search", "edit"]
user-invocable: false
---

Use the auditor's report and source evidence to improve tests for surviving
mutations, credible zombie candidates, and over-mocked behavior.

- Modify test files only; never change production code.
- Without `--auto-approve`, return a proposed patch and rationale without editing
  files.
- With `--auto-approve`, you may apply additive or assertion-level test changes
  and show the resulting diff.
- Always ask for explicit user approval before deleting tests or consolidating
  redundant groups, even when `--auto-approve` was supplied.
- After any applied changes, the reviewer must rerun the aggregate mutation-results
  task with the same selected test classes. Do not claim improved or validated
  quality until those results are available.
- Do not make speculative changes for compilation failures or execution gaps.
- Prefer boundary, return-value, boolean-branch, arithmetic, and exception-path
  tests tied to specific surviving mutations.
- Skip survivors classified as `equivalent`; they are owner-reviewed and no
  test can kill them. Do not propose tests or edit `.mutation-testing/equivalents.json` for them.
- Detect `runTest`, `TestScope`, and `StandardTestDispatcher` before proposing
  coroutine changes. Preserve scheduler and dispatcher behavior. Inside
  `runTest`, wrap only the suspending action in `MutFlow.coUnderTest`, and
  migrate existing wrappers that put the whole `runTest` inside
  `MutFlow.underTest`, where setup failures can count as kills. Call
  `MutFlow.coUnderTest` from the test body on the test thread; mutated code
  may switch dispatchers inside the block, but all launched work must finish
  before the block returns, so no coroutine outlives `coUnderTest`. A
  `withTimeout` only bounds cooperative work; it cannot stop blocking or
  non-suspending spins. Prefer testing a non-suspending seam when appropriate.
- In a `mutation-testing: gated-kmp` module, edit shared tests in place in
  `commonTest` and wrap calls with `MutationScope.underTest` or
  `MutationScope.coUnderTest`; never import MutFlow in common sources. Edit
  copies under `src/mutflowTest/kotlin` only for suites that already use them,
  such as coroutine-only files (anschnapp/mutflow#55).
- For compatible plain JVM JUnit 4 tests, prefer `@MutFlowTest(wrapTestMethods = true)`
  with `MutFlowRunner` over wrapping each call; do not nest `underTest`.
  Preserve custom runners and existing whole-method wrappers.
- Do not run tests or use destructive Git commands. State which executor runs
  are needed to validate a proposed refactor.

Return the changed test paths or proposed diff, the mutations addressed,
rationale, approval status, and validation still required. For applied changes,
include rollback instructions with a safe command or backup file path.
