---
Type: task
Status: ready-for-human
Blocked by: 03, 04, 05
---

## Problem

The mutflow Gradle plugin only handles `KotlinJvmTarget` and `KotlinNativeTarget` (`MutflowKmpSupport.kt:80-86`).
A library whose tests run on Android host tests (Robolectric) or iOS has no JVM target to mutate, and
adding `jvm()` to the published library changes what it publishes. MeshLink prototype shape B solved this with a
separate gated module, which is the reference
(`meshlink-mutation/build.gradle.kts` on MeshLink branch `prototype/mutflow` `4b272182`):

- KMP module with only `jvm()`, included in `settings.gradle.kts` only when `-Pmutflow` is set.
- `commonMain.kotlin.srcDirs` = the `commonMain` dirs of every module under test plus generated sources (BuildConfig-style).
- `jvmMain.kotlin.srcDirs` = JVM-compatible `actual`s from `androidMain` (MeshLink: JNI crypto shim).
- `jvmTest.kotlin.srcDirs` = the `commonTest` dirs of the modules under test plus wrapped JVM-only tests.
- `java.library.path` set to the host native libraries the `actual`s need.
- Never published (no `maven-publish`), so release artifacts stay unchanged.

It does not work with plain `kotlin("jvm")`, which rejects `expect`/`actual`.

## Decision needed (owner)

- A (recommended): `./bootstrap.sh aggregate <root> --modules :a,:b [--jvm-actuals :a:androidMain] [--native-lib-path …]`
  generates the module plus the gated `include`. It is idempotent and `--print-snippet` works.
- B: a how-to recipe only (`docs/how-to/aggregate-kmp-mutation-module.md`).

## Acceptance (A)

- [ ] Fixture: `./bootstrap.sh aggregate fixtures/kmp-convention --modules :core` and then
      `./gradlew -Pmutflow :mutation:mutationResults` writes JSON. Without `-Pmutflow`, `./gradlew projects` does not list `:mutation`.
- [ ] Generated sources and actuals that are not JVM-compatible fail with a message naming the source set to exclude.
- [ ] Docs: tutorial section plus a reference table of options. ADR "aggregate module over per-module jvm() target".

## Comments
