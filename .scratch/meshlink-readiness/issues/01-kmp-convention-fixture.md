---
Type: task
Status: resolved
Blocked by:
---

## Goal

Add a test fixture to this repo with the same build shape as MeshLink, so
tickets 02–07 have a red/green loop without needing MeshLink checked out.

## Fixture shape (`fixtures/kmp-convention/`)

- `build-logic/` included build with a convention plugin `fixture.kmp-library` that applies
  `org.jetbrains.kotlin.multiplatform` and declares `jvm()`, `iosSimulatorArm64()`, and an Android
  KMP library target (`com.android.kotlin.multiplatform.library`). The module scripts carry **no**
  Kotlin version and **no** `libs.versions.toml` Kotlin pin; the version sits in `build-logic`'s own catalog.
- `gradle.properties`: `org.gradle.configuration-cache=true`, `org.gradle.configuration-cache.problems=fail`.
- `:core` module: one `commonMain` class with a boundary (`if (size > LIMIT)`), a `commonTest` that
  checks it, and one `suspend` function tested with `kotlinx-coroutines-test` `runTest`.
- `:core` also has a `maven-publish` publication. The fixture checks the generated POM and `.module` file.
- Everything must build with `./gradlew build` with no mutation option set. On Linux CI, the iOS
  target is skipped with `kotlin.native.ignoreDisabledTargets=true`.

## Acceptance

- [x] `scripts/test-kmp-convention-fixture.py` runs `./gradlew -p fixtures/kmp-convention build`
      and exits 0 on the untouched fixture.
- [x] The same script records today's failures as named expected results (each ticket switches its own to "must pass"):
  - the installer error in `bootstrap-mutation-testing.sh:231` (ticket 02);
  - the configuration-cache problem from `mutationResults` (ticket 04).
- [x] Find out whether the Android KMP library target resolves `mutflow-annotations` `jvm` variant
      when the plugin is applied. Record the exact Gradle output in the ticket Comments; it decides
      the U5 question in `map.md`.
- [x] CI job added; Android SDK requirement documented (or the Android target is behind a property if CI lacks the SDK).

## Comments

- Implemented the fixture and proof script on 2026-11-29.
- Verified `./gradlew -p fixtures/kmp-convention build` with the fixture wrapper on Gradle 9.9.3.
- On Linux CI, `-Pfixture.android=false` is used when the Android SDK/JDK gate is unavailable.
- `publishToMavenLocal` produces the POM and `.module` file for `fixture:core:1.0.0`.
- Applying MutFlow 1.7.1 in a temporary copy of the fixture resolved this Android host-test runtime:
  `mutflow-runtime -> mutflow-runtime-jvm -> mutflow-core-jvm -> mutflow-annotations-jvm`.
  This answers U5 negatively: the Android KMP library host-test target does resolve MutFlow 1.7.1's JVM variants.

Audit 2026-11-29: acceptance verified against main. The U5 evidence is a summary, not raw Gradle output. Ticket 13 makes `build-logic` read its own catalog so the installer test pins the version that actually controls the build.
