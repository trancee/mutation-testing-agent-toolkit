# Map: make the toolkit usable on a production KMP Android + iOS library

## Destination

The toolkit can install, run and report mutation tests on
[MeshLink](https://github.com/trancee/MeshLink), a Kotlin Multiplatform BLE
library with Android and iOS targets. Tickets 01–11 change this toolkit.
Tickets U1–U10 propose upstream mutflow changes. Ticket 12 checks the result
against MeshLink's revisit triggers. MeshLink then works without:

- hand-edited Gradle files outside one generated, gated module;
- turning off the configuration cache;
- leaking mutflow into published POMs or Apple/Android dependency resolution;
- losing the run when one mutant hangs a coroutine test.

MeshLink rejected mutflow and this toolkit on 2026-11-28
([MeshLink ADR 0022](https://github.com/trancee/MeshLink/blob/main/docs/adr/0022-no-mutation-testing-tool.md)).
The ADR lists the revisit triggers. Every ticket below removes one stated
reason for that decision or makes it measurable.

The toolkit tickets are done. **MeshLink put the install on hold on 2026-11-30**,
when the ADR 0022 triggers were unmet. Since MutFlow `1.10.0` both triggers
hold upstream, but the hold stands until MeshLink's owner re-evaluates; see the
status note in [handoff.md](handoff.md). The handoff is the brief for the agent
that installs the toolkit in MeshLink and closes the remaining test gaps.

The 2026-12-31 re-evaluation (ticket 31) found that `commonTest` suites can be
mutation-tested without copies, through a test-only shim. It recommends keeping
the hold until MeshLink moves to Kotlin 2.5, and U9 and U10 are fixed or worked
around. Tickets 32 and 33 bring gated KMP mode up to date with those findings.

## Evidence (read before starting any ticket)

- MeshLink ADR 0022: the decision, the measured numbers and the revisit triggers.
- MeshLink branch `prototype/mutflow` (`4b272182`), `prototype-67/README.md`:
  - **Shape A:** a gated `jvm()` target on `meshlink-core`.
  - **Shape B:** a gated `meshlink-mutation` aggregate module.
  - `meshlink-mutation/build.gradle.kts` is the reference for ticket 07.
- Measured results:
  - **Shape A:** 44 mutations, 42 killed, 2 survived, about 4.5 s. Survivor `(Reassembly.kt:94) charged > 0 → > 1` is equivalent.
  - **Shape B:** 34 mutations, 21 killed, 13 survived, 20.5 s (against 27.5 s for the normal Android host suite). This needed temporary `// mutflow:ignore` comments.
  - Without those comments, mutants at `MeshLink.kt:364` and `MeshLink.kt:369` spin the `runTest` scheduler. mutflow then aborts the JVM and the remaining mutations are never tested.
- Installer probe:
  - Command: `./bootstrap.sh install <worktree> --kmp --module :meshlink-core`.
  - Result: `could not resolve a Kotlin JVM or Multiplatform plugin pin`.
  - Source: `.mutation-testing/bootstrap-mutation-testing.sh:231`.
  - Cause: MeshLink applies Kotlin through `build-logic` convention plugins, so the module build has no Kotlin version pin.
- MeshLink enables the configuration cache globally (`gradle.properties:2`). `mutationResults` and `prepareMutationResults` are not compatible (`.mutation-testing/mutation-results.gradle.kts:23-60`).
- Prior upstream analysis: `../mutflow-kmp-upstream-review/research/01-kmp-dependency-variant-resolution.md`, §3–§4. It contains the drafted discussion issue for U1. Reuse it and do not duplicate it.

## Upstream code anchors (mutflow `v1.7.1`)

| Concern | Location |
|---|---|
| commonMain/commonTest dependency wiring before the `enabled` check | `mutflow-gradle-plugin/.../MutflowKmpSupport.kt:54-73` |
| Target handling: JVM and Native only | `MutflowKmpSupport.kt:80-86`; plugin ids `MutflowGradlePlugin.kt:126,131` |
| Thread-keyed sessions | `mutflow-runtime/.../MutFlow.kt:36,129,173` |
| Rationale: no ThreadLocal, test thread only | `DESIGN.md:837,865` |
| JVM abort after the grace period | `mutflow-runtime/.../MutFlowSession.kt:417`; `terminateProcess` in `MutFlowPlatform.jvm.kt:116` |
| Comment-only suppression | `mutflow-compiler-plugin/.../MutflowIrTransformer.kt:205,909` |
| Test-class detection | `mutflow-compiler-plugin/.../TestClassAnnotator.kt` |
| JUnit 4 `wrapTestMethods` and Robolectric recipe | `README.md:211-221` |
| Android local tests and Apple targets out of scope | `DESIGN-MULTIPLATFORM.md:226,229`; `README.md:694-716` |

Upstream rule (`CONTRIBUTING.md`): open a discussion issue before any
behavior change. Documentation fixes may go straight to a PR. Opening an
upstream issue or PR needs explicit owner approval.

## Order

```
01 fixture ─┬─ 02 installer ── 03 gated KMP mode ──┬─ 07 aggregate module ── 12 MeshLink acceptance
            ├─ 04 config cache ─────────────────────┤
            ├─ 05 aborted-run reporting ────────────┤
            └─ 06 equivalent mutants ───────────────┘
08 agent guidance (coroutines, Robolectric, Cucumber)  after 05 and 06
09 Robolectric runner template                         after 01
10 capability matrix + upstream monitor                independent
11 adapter parity check for new options                after 02 and 06
U1–U10 upstream drafts                                 independent; owner opens them
31 re-evaluation on MutFlow 1.10.0 ── 32 gated KMP update ── 33 shared-test shim
                                      (U10 workaround)      (U9 caveat)
```

## Tickets

| # | Title | Type | Status |
|---|---|---|---|
| 01 | Convention-plugin KMP fixture | task | resolved |
| 02 | Installer works with build-logic convention plugins | task | resolved |
| 03 | Gated KMP install mode | task | resolved |
| 04 | Configuration-cache compatible `mutationResults` | task | resolved |
| 05 | Report aborted runs as execution gaps | task | resolved |
| 06 | Equivalent-mutant classification | task | resolved |
| 07 | Aggregate JVM mutation module generator | task | resolved |
| 08 | Agent guidance: coroutines, Robolectric, generated tests | docs | resolved |
| 09 | Robolectric runner template (approved JVM companion scope; Android host tests remain unsupported) | task | resolved |
| 10 | Capability matrix and upstream feature tracking | task | resolved |
| 11 | Adapter parity for new options | task | resolved |
| 12 | MeshLink acceptance run | research | resolved |
| 13 | Installer correctness follow-ups (audit of 02) | task | resolved |
| 14 | Gate hardening (audit of 03) | task | resolved |
| 15 | Equivalent-mutant scoping (audit of 06) | task | resolved |
| 16 | Coroutine guidance mechanism (audit of 08) | docs | resolved |
| 17 | Upstream monitor keywords (audit of 10) | task | resolved |
| 18 | Stronger adapter parity check (audit of 11) | task | resolved |
| 19 | Aborted-run recovery refactor (audit of 05) | task | resolved |
| 20 | Robolectric fixture coverage (audit of 09) | task | resolved |
| 21 | Aggregate `--test-modules` (from 12) | task | resolved |
| 22 | `--native-lib-path` producer task (from 12) | task | resolved |
| 23 | Gated install run hint includes the gate (from 12) | task | resolved |
| 24 | `buildSrc` cost in ordinary builds (from 12) | task | resolved |
| 25 | `qualityBand` when the score is unavailable (from 12) | task | resolved |
| 26 | Abort isolation guidance (from 12) | docs | resolved |
| 27 | Recover outcomes finished before an abort (from 12 re-run) | bug | resolved |
| 28 | Adopt MutFlow `1.10.0` (`coUnderTest`, exclusion DSL) | task | resolved |
| 29 | Read MutFlow's `abort.json` | task | wontfix |
| 30 | Accumulated suite-wide gate | task | needs-triage |
| 31 | MeshLink re-evaluation on MutFlow `1.10.0` | research | resolved |
| 32 | Gated KMP: `commonDependencies = false` and hierarchy template (from 31) | task | resolved |
| 33 | Shared-test mutation shim instead of `mutflowTest` copies (from 31) | task | resolved |
| 34 | Aggregate modules: `MutationScope` shim support (from 33) | task | resolved |
| 35 | Refresh the MeshLink handoff and re-measure install costs | research | resolved |
| 36 | Results plugin without a separate `buildSrc` (from 35) | task | resolved |
| 37 | Plugin pins in the version catalog (from 35) | task | resolved |
| 38 | MeshLink end-to-end run on current `main` | task | resolved |
| 39 | Full test names in killer data (from 38) | bug | resolved |
| 40 | Check `--native-lib-path` before tests (from 38) | enhancement | needs-triage |
| 41 | Guidance polish from the MeshLink run (from 38) | task | needs-triage |
| U1 | Upstream: KMP dependency wiring opt-out | upstream-proposal | resolved in `1.9.0`: [anschnapp/mutflow#43](https://github.com/anschnapp/mutflow/issues/43) |
| U2 | Upstream: coroutine-aware `underTest` | upstream-proposal | resolved in `1.10.0`: [anschnapp/mutflow#48](https://github.com/anschnapp/mutflow/issues/48) |
| U3 | Upstream: resume after a hang abort | upstream-proposal | wontfix (withdrawn): [anschnapp/mutflow#45](https://github.com/anschnapp/mutflow/issues/45) |
| U4 | Upstream: exclusions in build config | upstream-proposal | resolved in `1.10.0`: [anschnapp/mutflow#44](https://github.com/anschnapp/mutflow/issues/44) |
| U5 | Upstream: Android KMP library host-test target | upstream-proposal | filed, open: [anschnapp/mutflow#46](https://github.com/anschnapp/mutflow/issues/46) |
| U6 | Upstream: `wrapTestMethods` on JUnit 6 and test-class include patterns | upstream-proposal | wontfix (withdrawn): [anschnapp/mutflow#47](https://github.com/anschnapp/mutflow/issues/47) |
| U7 | Upstream: Apple simulator artifacts (offer Mac CI) | upstream-proposal | deferred |
| U8 | Upstream: deliver ABORT diagnostic before JVM exit | upstream-proposal | resolved in `1.8.0`: [anschnapp/mutflow#42](https://github.com/anschnapp/mutflow/issues/42) |
| U9 | Upstream: annotate test classes that only call `coUnderTest` | upstream-proposal | filed, open: [anschnapp/mutflow#55](https://github.com/anschnapp/mutflow/issues/55) |
| U10 | Upstream: keep Kotlin's default hierarchy template | upstream-proposal | filed, open: [anschnapp/mutflow#56](https://github.com/anschnapp/mutflow/issues/56) |

## Rules for implementers

- Follow `AGENTS.md`. Keep the OMP (`.omp/`) and Copilot (`.github/`) adapters aligned in the same change.
- Keep the `mutation-results.json` contract stable. Only add optional fields. A breaking change needs a schema version bump and an ADR.
- Pin the latest stable versions, and verify them online at implementation time.
- Each ticket ships its proof command in `scripts/` and runs it in `.github/workflows/ci.yml`.
- Use a feature branch, Conventional Commits, and a PR only with owner approval.

## Not yet specified

- None. U5's variant question is answered in its ticket: the Android KMP target resolves MutFlow's `jvm` variant; only the mutated compilation and task are missing.
