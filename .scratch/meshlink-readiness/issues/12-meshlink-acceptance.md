---
Type: research
Status: resolved
Blocked by: 03, 04, 05, 07
---

## Goal

Repeat MeshLink ticket 67's prototype with the improved toolkit, and report against MeshLink ADR 0022's revisit
triggers. Needs owner approval in MeshLink (a throwaway `prototype/*` branch there, per MeshLink's `AGENTS.md`).

## Steps

1. In a MeshLink worktree on `prototype/mutflow-toolkit`:
   `./bootstrap.sh install <worktree> --kmp --gated --module :meshlink-core` (no hand edits).
2. `./bootstrap.sh aggregate <worktree> --modules :meshlink-core,:meshlink --jvm-actuals :crypto-sodium:androidMain`.
3. Run with the configuration cache on: `./gradlew -Pmutflow :meshlink-core:mutationResults :mutation:mutationResults`.
4. Compare with `prototype-67/README.md`. Without `// mutflow:ignore`:
   - kills and survivors;
   - wall time;
   - does the `MeshLink.kt:364` spin produce an `aborted` gap instead of a lost run (ticket 05);
   - is `Reassembly.kt:94` marked equivalent (ticket 06).
5. Check that `./gradlew build publishToMavenLocal` without `-Pmutflow` matches `main`. The POM and `.module` contain no `mutflow`.

## Output

A comment here and in MeshLink ticket notes: per-trigger pass/fail table, numbers, and a recommendation
(revisit ADR 0022 or not). No MeshLink merge without the owner's decision.

## Comments

### Acceptance run report

**Setup**
- MeshLink `main` `791a0f84`; throwaway local worktree on `prototype/mutflow-toolkit`. Nothing was committed
  or pushed to MeshLink.
- Toolkit `main` `1dfe356`; MutFlow `1.7.1`; Kotlin `2.4.21`; Gradle `9.7.1` with the configuration cache on.
- The wrapped tests were copied unchanged from `prototype/mutflow`: `ReassemblyMutationTest`,
  `LifecycleMutationTest` and `RadioRegistryMutationTest`. No `// mutflow:ignore` was added and production
  source was not changed.

**Recommendation: do not revisit ADR 0022 yet.** Both revisit triggers depend on upstream MutFlow and are
still unmet. The toolkit-side blockers that the ADR lists are fixed or reduced.

#### ADR 0022 revisit triggers

| Trigger | Result | Evidence |
|---------|--------|----------|
| `underTest` accepts `suspend` code | Fail (upstream) | MutFlow `1.7.1` `underTest` is still non-suspending. `MeshLink.kt:364` still spins the `runTest` scheduler |
| Plugin instruments the Android KMP target, or annotations stay out of `commonMain` | Fail (upstream) | Under the gate, the plugin adds `mutflow-annotations` to `commonMain`. iOS reports non-fatal dependency-resolution diagnostics. Mutation runs only on the gated `jvm()` target |

#### Toolkit blockers listed in the ADR

| Blocker | Status | Evidence |
|---------|--------|----------|
| Installer stops on convention plugins | Fixed | `install --kmp --gated --module :meshlink-core` succeeded with no hand edits. It resolved Kotlin `2.4.21` from the included-build catalog |
| No configuration-cache support | Fixed | The entry is stored and reused. A warm core run takes 2.6 s with the cache reused |
| Lost run when a mutant spins | Fixed (partial) | `(MeshLink.kt:364) isEmpty() → !isEmpty()` now produces an `ABORTED` gap with recovered JSON and Markdown, instead of a lost run. Remaining test classes in the same JVM do not run (U3) |
| No equivalent-mutant marking | Fixed | `.mutation-testing/equivalents.json` reclassifies `(Reassembly.kt:94) 0 → 1`, giving `equivalentCount` 1 and a score of 42/43 |
| Manual Shape B setup | Reduced | `bootstrap.sh aggregate` generated `:mutation`. One customization below the end marker was still needed (see gaps) |

#### Numbers compared with prototype 67

| Run | Prototype 67 | Toolkit run |
|-----|--------------|-------------|
| `:meshlink-core` (`Reassembly`) | 44 mutations, 42 killed, 2 survived | 44 mutations, 42 killed, 2 survived, 0 gaps. Score 97.7% (Excellent) after 1 equivalent |
| Core survivors | `Reassembly.kt:88` (8192 → 8193), `:94` | Same. `:88` is a real gap and `:94` is equivalent |
| `:mutation` (`MeshLink`, `RadioRegistry`) | 34 mutations, 21 killed, 13 survived, **only with** `// mutflow:ignore` on lines 364 and 369 | No ignores: an `ABORTED` gap on `MeshLink.kt:364` (test `secondNodeOnTheSamePlatformRadioRunsOnceTheFirstStops`). 36 discovered, 1 timed out, 35 untested, score unavailable |
| `RadioRegistryMutationTest` alone | 1 mutation, 1 survivor (`PlatformPort.kt:107 release() → removed`) | Same. It did not run in the combined run because the JVM exited after the abort |
| Wall time, core (warm) | about 4.3–4.5 s | 4.6 s; 2.6 s with the configuration cache reused (`testAndroidHostTest`: 9.6 s) |
| Wall time, `:mutation` | 20.5 s clean | 20.4 s warm (aborted run); 29 s for the first run including compilation |

#### Publication check (step 5)

- `publishToMavenLocal` without `-Pmutflow` and with the toolkit installed produced the same 32 POM and
  `.module` files as the pre-install baseline. After normalizing checksum and size fields, all 32 are
  identical, and none contains `mutflow`.
- All 60 JAR, AAR and klib artifacts have the same entry lists. The iOS `meshlink-core` klib string tables
  differed only because the baseline klib came from the build cache with absolute source paths from another
  checkout. An A/B compile of `:meshlink-core:compileKotlinIosArm64` in the same worktree, with
  `--no-build-cache --rerun-tasks`, produced byte-identical klibs with and without the install.
- `:mutation` was not configured in the ungated build.

#### Deviations from the ticket steps

- Step 2 as written cannot work. `--jvm-actuals :meshlink-crypto-sodium:androidMain` requires
  `:meshlink-crypto-sodium` in `--modules`, and `:meshlink` needs sources from crypto-sodium and testing. The
  command used was:

  ```
  bootstrap.sh aggregate <worktree> --modules :meshlink-core,:meshlink-crypto-sodium,:meshlink,:meshlink-testing \
    --jvm-actuals :meshlink-crypto-sodium:androidMain \
    --generated-sources :meshlink:generateBuildInfo=build/generated/buildInfo/commonMain/kotlin \
    --native-lib-path meshlink-crypto-sodium/build/libsodium/jni/macos-arm64 \
    --main-dependency libs.kotlinx.coroutines.core,libs.kotlinx.coroutines.test \
    --test-dependency libs.cucumber.kmp.core
  ```
- Step 3 used `-PmutationTest.includes=*MutationTest` to run only the wrapped tests, matching the prototype.

#### Toolkit gaps found (tickets 21–26)

1. **Aggregate test-source selection.** (ticket 21) `aggregate` merges every listed module's `commonTest`. The generated
   spec vectors in crypto-sodium and testing both declare `vectorFiles`, which causes a redeclaration error.
   The workaround was a customization below the end marker that keeps only `meshlink/src/commonTest/kotlin`.
   Proposal: add `--test-modules` to separate test sources from production modules.
2. **`--native-lib-path` has no producer dependency.** (ticket 22) The run worked only because an earlier build had
   produced the JNI library (`:meshlink-crypto-sodium:buildSodiumJniMacosArm64`). Proposal: accept an optional
   producer task, as `--generated-sources` does.
3. **Gated "run directly" hint omits `-Pmutflow`.** (ticket 23) `bootstrap-mutation-testing.sh:867` printed
   `gradle :meshlink-core:mutationResults`, which does nothing useful in gated mode.
4. **`buildSrc` in ordinary builds.** (ticket 24) The installer adds root `buildSrc/` (Kotlin JVM and serialization) to
   every build. Publication is unaffected, but ungated builds pay its compile and configuration cost. Consider
   documenting this, or moving the results task into an included build applied only under the gate.
5. **`qualityBand` with no score.** (ticket 25) An aborted run reports `"qualityBand": "Poor"` with `mutationScore: null`.
   The Markdown correctly shows "Unavailable". Changing the JSON would need an additive schema decision.
6. **Abort stops later test classes** (ticket 26) in the same JVM. This needs upstream resume support (U3). The
   workaround is to run spinning wrappers in a separate `mutationTest.includes` invocation.

Upstream status is unchanged: U2 (`suspend` in `underTest`) and U5 (Android KMP target) are the ADR's revisit
triggers.

The owner deferred adding a MeshLink ticket note. The MeshLink worktree on `prototype/mutflow-toolkit` is
kept locally, unpushed.
