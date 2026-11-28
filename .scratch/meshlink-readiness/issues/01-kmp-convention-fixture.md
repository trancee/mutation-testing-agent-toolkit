---
Type: task
Status: ready-for-agent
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

- [ ] `scripts/test-kmp-convention-fixture.py` runs `./gradlew -p fixtures/kmp-convention build`
      and exits 0 on the untouched fixture.
- [ ] The same script records today's failures as named expected results (each ticket switches its own to "must pass"):
  - the installer error in `bootstrap-mutation-testing.sh:231` (ticket 02);
  - the configuration-cache problem from `mutationResults` (ticket 04).
- [ ] Find out whether the Android KMP library target resolves `mutflow-annotations` `jvm` variant
      when the plugin is applied. Record the exact Gradle output in the ticket Comments; it decides
      the U5 question in `map.md`.
- [ ] CI job added; Android SDK requirement documented (or the Android target is behind a property if CI lacks the SDK).

## Comments
