---
Type: task
Status: resolved
Blocked by: 01
---

## Problem

`bootstrap-mutation-testing.sh` looks for a Kotlin plugin version pin in the module build file or in
`gradle/libs.versions.toml`. If it finds none, it stops at line 231 with:
`could not resolve a Kotlin JVM or Multiplatform plugin pin`. Projects that apply Kotlin through
`build-logic`/`buildSrc` convention plugins never have that pin (MeshLink, and most larger KMP builds).

## Behaviour

1. Resolve the Kotlin version in this order and print which source was used:
   1. `--kotlin-version X` flag (new);
   2. module build file (as today);
   3. root `gradle/libs.versions.toml` (as today);
   4. a catalog in an included build: `build-logic/gradle/libs.versions.toml`, `buildSrc/gradle/libs.versions.toml`,
      or any `includeBuild(...)` path named in `settings.gradle.kts`, plus `dependencyResolutionManagement.versionCatalogs { from(files(...)) }`;
   5. ask Gradle for it: `./gradlew -q :<module>:dependencyInsight --configuration kotlinCompilerClasspath --dependency kotlin-compiler-embeddable`.
2. Detect "Kotlin applied by convention plugin" (the module has a `plugins {}` block with an id that is not
   `org.jetbrains.kotlin.*`, but the project has the `kotlin` extension after evaluation). For that case,
   do not edit the module `plugins {}` block; edit only the files ticket 03 says to edit.
3. New `--print-snippet` mode: write nothing; print the exact Gradle and settings edits plus the
   files that would be copied. This is for owners who review every build change (MeshLink does).
4. The error text, when all sources fail, names every place it looked and suggests `--kotlin-version`.

## Acceptance

- [x] `./bootstrap.sh install fixtures/kmp-convention --kmp --module :core` succeeds (fixture from 01).
- [x] `--print-snippet` leaves `git status` of the fixture clean and prints a non-empty diff.
- [x] Existing installs (`sample/`, `scripts/test-bootstrap-copilot.sh`, `scripts/test-update-installation.py`) stay green.
- [x] `README.md` install section, `docs/how-to/manual-setup.md` and `AGENT-USAGE.md` document the new flag and order.

## Comments

- Implemented catalog and Gradle pin resolution, `--kotlin-version`, convention-plugin detection, and `--print-snippet`.
- Verified the convention fixture in a temporary copy: install succeeds and preserves `:core/build.gradle.kts` plugin declarations.

Audit 2026-11-29: the `--print-snippet` item is not met. The preview prints a summary, not the edits, and the test only compares the module build file. Follow-up: ticket 13, which also covers JVM convention-plugin installs that silently skip mutflow.

Resolved by ticket 13: `--print-snippet` now prints a unified diff of the exact edits; `scripts/test-bootstrap-copilot.sh` proves the tree is unchanged and that applying the diff matches a real install.
