---
Type: upstream-proposal
Status: resolved
Blocked by:
---

## Target

`anschnapp/mutflow`, discussion issue (behaviour change, so `CONTRIBUTING.md` requires discussion first).
Owner approval needed before filing.

## Base

Reuse the draft in `../mutflow-kmp-upstream-review/research/01-kmp-dependency-variant-resolution.md` §4
(title "Discussion: KMP `commonMain`/`commonTest` dependency wiring ignores `mutflow.enabled` and fails hard on unsupported targets").
Add the MeshLink evidence below, and present the docs part as a separate direct PR.

## Extra evidence from MeshLink (add to the draft)

- Library with `jvm`-less targets: Android KMP library target + `iosArm64`/`iosSimulatorArm64`/`macosArm64`.
- Applying the plugin (even with `enabled=false`) adds `mutflow-annotations` to `commonMain` `implementation`
  (`MutflowKmpSupport.kt:54-56`). That also puts it in the **published** POM/`.module` as a runtime dependency of the
  library, which is a consumer-visible change, not only a build failure.
- The supported workaround (`apply false` + conditional apply + FQN `targets` + JVM-only test source set) works, but the README
  doesn't present it as the way to do this.

## Proposal, ranked

1. Docs PR (direct): README "Disabling Mutation Testing" + KMP "Current limitations" state the above and show the gated pattern.
2. Fail fast (b-minimal from research 01): a MutFlow-specific `GradleException` naming the unsupported target and the workaround.
3. Optional: `mutflow { kmp { wireCommonDependencies = false } }`. When false, the plugin adds `mutflow-runtime` and
   `mutflow-annotations` only to `jvmTest`/`<native>Test` of supported targets. Users who need `@MutationTarget` in common code must
   use FQN `targets`.

## Acceptance tests to propose

- KMP `jvm()` + `iosArm64()` project with option 3 set: `iosArm64` resolves. POM/`.module` contain no mutflow.
  `mutflowJvmTest` still mutates FQN targets.
- Default behaviour unchanged for existing JVM+Linux projects.

## Comments

- Toolkit fixture probe: `-Pmutflow :core:compileKotlinIosSimulatorArm64` fails
  because `mutflow-annotations:1.7.1` has no `ios_simulator_arm64` variant.
  The gated JVM mutation run still produced killed and surviving mutants with
  zero reporting gaps; ordinary ungated publication metadata contained no
  MutFlow dependency. Reproduce with `python3 scripts/test-kmp-convention-fixture.py`.
- 2026-11-30: filed as [anschnapp/mutflow#43](https://github.com/anschnapp/mutflow/issues/43). The final body is self-contained and checked against `v1.7.1`.
- 2026-12-31: resolved upstream in MutFlow `1.9.0` by `mutflow { commonDependencies = false }`; the issue is closed. The toolkit pins `1.10.0` (toolkit #68).
