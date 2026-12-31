# Handoff: mutation testing in MeshLink with the Mutation Testing Agent Toolkit

> **Status: on hold (MeshLink owner decision, 2026-11-30).** MeshLink keeps
> [ADR 0022](https://github.com/trancee/MeshLink/blob/main/docs/adr/0022-no-mutation-testing-tool.md).
> Do not install the toolkit until its revisit triggers hold upstream: a
> `suspend`-capable `underTest` ([anschnapp/mutflow#48](https://github.com/anschnapp/mutflow/issues/48)),
> and either Android KMP host-test mutation ([#46](https://github.com/anschnapp/mutflow/issues/46))
> or annotations kept out of `commonMain` ([#43](https://github.com/anschnapp/mutflow/issues/43)).
> On 2026-11-30 mutflow was still `1.7.1` and all three issues were unanswered.
>
> **Update 2026-12-31: both triggers now hold upstream; re-evaluation is
> pending, not approved.** MutFlow `1.10.0` is the toolkit pin (toolkit #68).
>
> - **`suspend` support:** `MutFlow.coUnderTest {}` shipped in `1.10.0` (#48).
>   The toolkit recommends it around only the suspending action (toolkit #69).
> - **Annotations out of `commonMain`:** `mutflow { commonDependencies = false }`
>   shipped in `1.9.0` (#43). Gated mode already names targets in the build file
>   instead of `@MutationTarget`, and the `1.10.0` `mutflow { ignore; falsePositive }`
>   DSL (#44) replaces production `// mutflow:ignore` comments for single
>   mutations.
> - **Android host-test mutation (#46):** still open; not needed, because the
>   trigger accepts either branch.
>
> Triggers met do not answer the review findings below. A re-evaluation must
> first show whether `commonTest` suites can call `underTest`/`coUnderTest`
> without wrapped `jvmTest` copies, and measure `buildSrc` and version-pin
> costs on current MeshLink `main`. Only MeshLink's owner can lift the hold
> and amend ADR 0022.
>
> **Re-evaluation 2026-12-31 (ticket 31): keep the hold.** On MeshLink `main`
> `15f36e3a`, `ReassemblyTest` ran once in `commonTest` via a test-only
> `expect object` shim (ticket 33): 44 mutations, 43 killed, 1 equivalent
> survivor, about 3 s, with Android host and iOS tests still green. The
> remaining blockers:
>
> - MutFlow `1.10.0` needs Kotlin 2.5. MeshLink is on `2.4.21`. On 2.5,
>   `:meshlink` has 8 unused-return-value errors under `-Werror`.
> - U9 ([anschnapp/mutflow#55](https://github.com/anschnapp/mutflow/issues/55)): a file that calls only `coUnderTest` is not annotated.
>   Worked around since toolkit #74: shared tests run through the
>   `MutationScope` shim, and a coroutine-only `mutflowTest` copy carries an
>   explicit `@MutFlowTest`. Still open upstream.
> - U10 ([anschnapp/mutflow#56](https://github.com/anschnapp/mutflow/issues/56)): the plugin disables the default hierarchy template, so `iosMain`
>   drops out unless `applyDefaultHierarchyTemplate()` is called.
>   Worked around since toolkit #73: the gated block calls it. Still open
>   upstream.
>
> **Re-measurement 2026-12-31 (ticket 35): only the Kotlin 2.5 move still
> blocks MeshLink.** Before installing, the measurement bumped `kotlin` to
> `2.5.0` and `skie` to `0.10.17` in `gradle/libs.versions.toml`, on a
> throwaway detached worktree of MeshLink `main` `ea9e61ee`. The toolkit was
> then installed from toolkit `main` `a0fe669` with
> `bootstrap.sh install <path> --kmp --gated --module :meshlink-core`. The
> results, and the three questions below:
>
> - **Copying suites:** answered. `commonTest` suites call `MutationScope`,
>   which is `MutFlow` in `mutflowTest` and a passthrough elsewhere, so no
>   wrapped copies drift (ticket 33, toolkit #74). The 2026-12-31 experiment
>   ran `ReassemblyTest` this way.
> - **Tracked changes:** 39 lines in 3 files, not counting the Kotlin bump:
>   - `AGENTS.md` +2;
>   - root `build.gradle.kts` +2;
>   - `meshlink-core/build.gradle.kts` +33, the gated block.
>
>   `settings.gradle.kts` is untouched, because no aggregate module is needed.
> - **Added files:** about 7,000 lines:
>   - `buildSrc/` 2,717;
>   - `.mutation-testing/` 3,313;
>   - `.omp/` 500;
>   - `.github/` 462.
>
>   That is close to the earlier 7,400 estimate.
> - **`buildSrc`:** still required and still beside MeshLink's `build-logic`
>   convention. Open question.
> - **Build time:** no longer a cost. After the one-time `buildSrc` compile,
>   `./gradlew help` takes about 3.4–3.8 s cold and 0.7 s warm with the
>   toolkit installed, against about 3.3–4.0 s cold and 0.7 s warm without it.
>   `-Pmutflow help` takes 13.7 s the first time, while the configuration
>   cache is populated, then about 3.5–3.7 s cold and 0.7 s warm. The earlier
>   15.6 s most likely included the `buildSrc` compile.
> - **Version pins:** the root build still pins
>   `kotlin("multiplatform") version "2.5.0"` and
>   `id("io.github.anschnapp.mutflow") version "1.10.0"` outside the version
>   catalog. Open question.
> - **Spelling gate:** `typos` still fails on `Recognises` in
>   `buildSrc/.../MutationResultsParser.kt:52`.
>
> Only MeshLink's owner can lift the hold and amend ADR 0022.
>
> Review findings, checked against MeshLink `main` `88eb82d8`:
>
> - **The survivors come from stale copies.** `Reassembly.kt:88` (8192→8193)
>   is killed by `meshlink-core/.../ReassemblyTest.kt:109` (ticket 83), but
>   `ReassemblyMutationTest.kt` was copied before that test existed.
>   `RadioRegistryMutationTest` calls `release(port, Any())`. The real holder
>   test is `meshlink/.../RadioRegistryTest.kt:20`. Wrapped copies drift from
>   the suites they copy, which is the duplication cost ADR 0022 names.
> - **Size:** the install adds about 7,400 lines: `buildSrc` 2,717,
>   `.mutation-testing/` 3,265, and the adapters about 900.
> - **Build time:** `buildSrc` sits beside MeshLink's `build-logic` convention.
>   `./gradlew help` takes 15.6 s against 3.9 s on `main`.
> - **Version pins:** the root `build.gradle.kts` pins `kotlin("multiplatform")`
>   and mutflow outside the version catalog and the dependency register.
> - **Spelling gate:** `typos` fails on `Recognises`.
> - **Platform:** the aggregate `mutation` module is macOS arm64 only.
>
> The worktree `MeshLink-mutflow-toolkit` (branch `prototype/mutflow-toolkit`)
> was deleted. Before any future attempt, start from MeshLink `main` and
> answer three things: how mutation tests avoid copying suites, how to avoid
> `buildSrc`, and how mutflow fits the version catalog.
>
> The sections below describe that deleted prototype. They are kept as history;
> update them before reusing any step.

## Goal

Land mutation testing in MeshLink with the toolkit at
`/Users/phil/Projects/mutation-testing-agent-toolkit`
(`trancee/mutation-testing-agent-toolkit`, `main` at `5df433b` or newer). Then
close the test gaps that the current run reports. The toolkit side is finished.
All remaining work is in MeshLink.

Read `.mutation-testing/AGENT-USAGE.md` in the MeshLink worktree before
running anything. It is the agent-facing operating guide; `AGENTS.md`
points to it.

## Where things are

- Worktree: `/Users/phil/Projects/MeshLink-mutflow-toolkit`, branch
  `prototype/mutflow-toolkit`, based on MeshLink `main` at `791a0f84`. Nothing
  is committed yet. Follow MeshLink's own git workflow: feature branch, PR,
  Conventional Commits, and ask the user before pushing.
- Tracked modifications:
  - `AGENTS.md`: a pointer to `.mutation-testing/AGENT-USAGE.md`;
  - `build.gradle.kts`, `settings.gradle.kts` and
    `meshlink-core/build.gradle.kts`: toolkit wiring.
- Untracked, all part of the change:
  - `.mutation-testing/`: the guide, the results plugin sources, the manifest,
    `equivalents.json` and the templates;
  - `.github/agents/`, `.github/skills/` and `.omp/`: the Copilot and OMP
    adapters;
  - `buildSrc/`;
  - `meshlink-core/src/mutflowTest/`: `ReassemblyMutationTest.kt`;
  - `mutation/`: the generated aggregate module, plus
    `LifecycleMutationTest.kt` and `RadioRegistryMutationTest.kt` under
    `mutation/src/mutflowTest/kotlin/ch/trancee/meshlink/internal/`.
- Do not commit `build/` outputs.

## Step 1: Update the install to the current toolkit

The install predates toolkit PR #60: the saboteur and auditor profiles
differ. From the toolkit checkout (`git pull --ff-only` first), run:

```sh
./bootstrap.sh update /Users/phil/Projects/MeshLink-mutflow-toolkit --dry-run
./bootstrap.sh update /Users/phil/Projects/MeshLink-mutflow-toolkit
```

`update` uses `.mutation-testing/manifest.json` and refuses to overwrite
locally edited managed files. Report any conflict instead of using `--force`
blindly.

## Step 2: Know the two mutation setups

### `:meshlink-core` (gated KMP module)

- Targets `ch.trancee.meshlink.internal.Reassembly`.
- Tests are in `meshlink-core/src/mutflowTest/kotlin`.
- Run: `./gradlew :meshlink-core:mutationResults -Pmutflow --rerun-tasks --console=plain`
- Last result: 44 evaluated, 42 killed, 2 survived, 0 gaps, score 97.67%.
  - `Reassembly.kt:94` `0 -> 1` is recorded as equivalent in
    `.mutation-testing/equivalents.json`.
  - `Reassembly.kt:88` `8192 -> 8193` is a real survivor: a boundary at the
    reassembly size limit.

### `:mutation` (generated aggregate, JVM only)

- Built from `:meshlink-core`, `:meshlink-crypto-sodium`, `:meshlink` and
  `:meshlink-testing`.
- `:meshlink-crypto-sodium` `androidMain` provides the JVM actuals.
- Uses the generated sources of `:meshlink:generateBuildInfo`.
- Loads libsodium JNI from `meshlink-crypto-sodium/build/libsodium/jni/macos-arm64`.
  Test tasks depend on `:meshlink-crypto-sodium:buildSodiumJniMacosArm64`, so
  this runs on macOS arm64 only.
- Targets `ch.trancee.meshlink.internal.RadioRegistry` and
  `ch.trancee.meshlink.MeshLink`.
- The module is included only when `-PmutationTest.enabled=true` is set.
  Without it, the error is "project 'mutation' not found".
- Run: `./gradlew :mutation:mutationResults -PmutationTest.enabled=true --rerun-tasks --console=plain`
- The region between the `aggregate-module` markers in
  `mutation/build.gradle.kts` is generated. Change it only by rerunning
  `bootstrap.sh aggregate`; hand edits are reported as conflicts.
- Content after the end marker is preserved. It holds the `targets` list and
  the "Ticket 12 customization", which keeps only `meshlink/src/commonTest`
  because the other modules' generated vectors clash.
- Last result: 37/37 evaluated, 22 killed, 15 survived, 0 timed out, 0 gaps,
  score 59.46%. The task exits 1 because strict mode reports each survivor as
  a test failure. That is expected until the gaps are closed.

### Rules for both

- Run one Gradle invocation at a time; they share report paths.
- Changing `MUTFLOW_*` environment overrides needs `--rerun-tasks`.
- Results are in `<module>/build/reports/mutation-results.json` (schema 3) and
  `mutation-results.md`.
- A run is complete evidence only with `gaps == 0` and
  `untestedMutations == 0`.

## Step 3: Keep the hang fix (already applied, do not regress)

The mutant `MeshLink.kt:364` `blockers.isEmpty() -> !isEmpty()` makes a node
spin forever.

- MeshLink runs in `CoroutineScope(SupervisorJob() + port.dispatcher)`, which
  is not a child of `runTest`.
- `runTest(timeout = …)` fires, but its cleanup then drains the test scheduler
  forever.
- Before the fix, mutflow aborted the whole test JVM.

`LifecycleMutationTest` therefore:

- wraps each test in a `lifecycleTest {}` helper: `MutFlow.underTest { runTest(timeout = 750.milliseconds) { try { body() } finally { nodes.forEach(MeshLink::close); nodes.clear() } } }`;
- registers every node it creates via `node()` with `.also(nodes::add)`.

Rules for any new coroutine mutation test:

- Close every object the test creates that runs work in its own scope, in a
  `finally` inside `runTest`.
- The `runTest` timeout must exceed the slowest normal run, including the cold
  first test in the JVM (about 0.4 s here), so 250 ms failed the baseline.
- It must also stay well below mutflow's per-test budget of 3 × baseline +
  1 s, so 1 s raced it and produced `TimedOut`.
- See the toolkit's `docs/how-to/coroutine-tests.md`, section "Close objects
  that own a scope".

## Step 4: Close the gaps

Each survivor below is from the last `:mutation` run. For each one, write a
test that passes on the original code and fails on the mutant. Assert
observable behavior (state flows, radio and port effects, emitted events),
not internals. Rerun the selected module after each batch.

| Location | Mutation | Test class |
| --- | --- | --- |
| `MeshLink.kt:83` | `platformLog` → `!platformLog` | `LifecycleMutationTest` |
| `MeshLink.kt:149` | `==` → `!=` | `LifecycleMutationTest` |
| `MeshLink.kt:369` | `running` → `!running` | `LifecycleMutationTest` |
| `MeshLink.kt:371` | `collectLatest {}` removed | `LifecycleMutationTest` |
| `MeshLink.kt:382` | `session()` removed | `LifecycleMutationTest` |
| `MeshLink.kt:383` | `coroutineScope {}` removed | `LifecycleMutationTest` |
| `MeshLink.kt:407` | `l2capUpgrade` → `!l2capUpgrade` | `LifecycleMutationTest` |
| `MeshLink.kt:411` | `launch {}` removed | `LifecycleMutationTest` |
| `MeshLink.kt:411` | `collect {}` removed | `LifecycleMutationTest` |
| `MeshLink.kt:416` | `launch {}` removed | `LifecycleMutationTest` |
| `MeshLink.kt:423` | `launch {}` removed | `LifecycleMutationTest` |
| `MeshLink.kt:425` | `any()` → `!any()` | `LifecycleMutationTest` |
| `MeshLink.kt:426` | `centralOnly` → `!centralOnly` | `LifecycleMutationTest` |
| `MeshLink.kt:427` | `l2capUpgrade` → `!l2capUpgrade` | `LifecycleMutationTest` |
| `PlatformPort.kt:107` | `release()` removed | `RadioRegistryMutationTest` |
| `Reassembly.kt:88` | `8192` → `8193` | `ReassemblyMutationTest` (`:meshlink-core`) |

What the survivors suggest about missing tests:

- **Lines 369–427** are the session and linking path in `watch()` and the
  session setup. The lifecycle tests only check state transitions, never that
  a running node starts a session, links peers, or honors `l2capUpgrade` and
  `centralOnly`.
- **Line 83:** platform logging is not asserted.
- **Line 149:** an equality check whose inverse is unobserved; read it first.
- **`PlatformPort.kt:107`:** nothing checks that releasing a radio claim
  frees it for the next node.
- **`Reassembly.kt:88`:** add a test exactly at the 8192-byte limit.

### Rules

- Prefer extending the existing `mutflowTest` classes. Use `MutFlow.underTest`
  around the whole `runTest`, never inside it.
- Mark a mutation equivalent in `.mutation-testing/equivalents.json` only with
  a written reason. Use `// mutflow:ignore` only for justified noise. Never
  suppress business logic just to turn the build green.
- Do not weaken assertions, raise budgets, or change production code just to
  kill a mutant. If a survivor reveals a real production bug, report it
  separately.
- Ask the user before deleting or consolidating tests.

## Step 5: Optional follow-ups

- Apply the same node-closing `finally` to the original
  `meshlink-testing` `MeshLinkLifecycleTest`. Its nodes are never closed,
  which does no harm without mutations.
- Upstream mutflow proposals U1–U8 live in the toolkit repo under
  `.scratch/meshlink-readiness/issues/U*.md`. All but U7 were filed; see the
  map for their upstream status.

## Definition of done

- The install matches the current toolkit (`bootstrap.sh update` reports no
  pending changes).
- Both modules run with `gaps == 0` and `untestedMutations == 0`.
- Every remaining survivor is killed by a new test, or is documented as
  equivalent with a reason.
- `:mutation:mutationResults` and `:meshlink-core:mutationResults` exit 0.
- MeshLink's normal test suite and CI still pass with mutation testing off
  (default builds must not apply mutflow).
- The changes are on a MeshLink feature branch with a detailed PR description,
  pushed only after the user approves.
