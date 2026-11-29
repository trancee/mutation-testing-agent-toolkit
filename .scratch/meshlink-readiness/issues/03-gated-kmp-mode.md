---
Type: task
Status: resolved
Blocked by: 02
---

## Problem

When the mutflow plugin is applied to a KMP module, `MutflowKmpSupport.configure()` adds
`mutflow-annotations` to `commonMain` and `mutflow-runtime` to `commonTest` before it checks `enabled`
(upstream `MutflowKmpSupport.kt:54-73`). For a library with iOS or Android targets this has three effects:

- iOS dependency resolution fails, because no Apple variant is published.
- The library's published POM and `.module` file list `mutflow-annotations`.
- Every normal build pays for the extra compilation and test tasks.

The Kompact workaround (`../mutflow-kmp-upstream-review/research/01-…md` §3) works. The toolkit
does not generate it.

## Behaviour

`./bootstrap.sh install … --kmp --gated` (default for `--kmp` when the module declares any target
other than `jvm`, `linuxX64` or `mingwX64`) produces:

- Root `plugins { id("io.github.anschnapp.mutflow") version "<pin>" apply false }`.
- In the module, only when `-Pmutflow` (or `mutationTest.enabled=true`) is set:
  - `pluginManager.apply("io.github.anschnapp.mutflow")`;
  - a `jvm()` target if none exists;
  - `mutflow { targets = listOf(<FQN patterns>) }` instead of `@MutationTarget` in common sources.
- Wrapper tests in a JVM-only source set (`src/mutflowTest/kotlin`, added to `jvmTest` only when gated on).
- No edits to `commonMain`/`commonTest` sources, and no `@MutationTarget` in production code.
- The `test-saboteur` agent profiles (both adapters) switch to FQN targets in gated mode.

## Acceptance

- [x] Fixture: `./gradlew build publishToMavenLocal` without `-Pmutflow` matches pre-install output.
      The generated POM and `.module` files contain no `mutflow` string (script asserts with grep).
- [x] Fixture: `./gradlew -Pmutflow :core:mutationResults` runs and writes `mutation-results.json`
      with at least one killed mutation and the boundary survivor.
- [x] iOS and Android tasks in the fixture still resolve with `-Pmutflow`. If that fails, record the
      error as evidence for U1/U5 and keep the gate JVM-only.
- [x] `docs/tutorials/kmp-jvm-mutation-test.md` and `docs/how-to/manual-setup.md` describe gated mode
      as the default for mixed-target libraries. A new ADR in `docs/adr/` explains why gated beats direct apply.

## Comments

Audit 2026-11-29: the publication item is not met. Output is grepped for `mutflow`, but it is never compared with the pre-install publication and the Android variant is skipped. The iOS/Android probes record evidence (see U1, U5) but assert nothing. Follow-up: ticket 14.

Resolved by ticket 14 (2026-11-29): `scripts/test-kmp-convention-fixture.py` publishes before install and after the gated install with the same `fixture.android` value, normalizes POM and `.module` files, and asserts that they are equal and free of `mutflow`.
