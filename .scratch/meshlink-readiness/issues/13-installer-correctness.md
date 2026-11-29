---
Type: task
Status: resolved
Blocked by: 02
---

## Problem

The 2026-11-29 audit of ticket 02 found the following:

- **JVM convention plugin: silent success (high).** A JVM module whose Kotlin is applied by a convention plugin gets the results script and JUnit dependencies but no mutflow plugin and no `mutflow {}` block. The installer reports success. Code: `.mutation-testing/bootstrap-mutation-testing.sh`, the plugin, results-script and `mutflow {}` steps.
- **JVM modules misread as multiplatform.** With `--kotlin-version` or the Gradle fallback, a JVM module that applies Kotlin through `id("org.jetbrains.kotlin.jvm")`, an alias or a convention plugin is treated as `multiplatform`. The installer then tells the user to retry with `--kmp`.
- **Catalog discovery is narrower than documented.** `versionCatalogs { from(files("…")) }` paths are ignored, and commented-out `includeBuild` lines still match. The error text still claims these entries were searched.
- **Gradle fallback hides failures.** The `dependencyInsight` call discards stderr and has no test.
- **`--print-snippet` is not the real edit.** It prints a summary instead of the edits it would make, and skips the manager conflict dry-run.
- **Duplicated parsing code.** The catalog parsers are duplicated, and `resolve_kotlin_catalog_value` is dead code.
- **The fixture's catalog is decorative.** `fixtures/kmp-convention/build-logic` hardcodes the Kotlin, AGP and coroutines versions instead of reading its catalog. The installer test therefore pins a value that does not control the build.

## Behaviour

- A JVM module with convention-plugin Kotlin stops with a clear error and makes no writes. The error names manual setup, or applying mutflow in the convention plugin.
- The kind (`jvm` or `multiplatform`) comes from `--kmp`, never from the literal `kotlin("jvm")` text.
- Settings and `build-logic` files are read without comments. `from(files("…"))` catalog paths count as catalog sources, alongside `includeBuild`.
- The Gradle fallback shows Gradle's stderr when it fails.
- `--print-snippet` prints exactly the content a real run would write, rendered by the same function. It runs the manager dry-run first and makes no writes.
- There is one catalog parser and no dead helpers.
- The fixture's `build-logic` reads Kotlin, AGP and coroutines versions from its own catalog.

## Acceptance

- [x] `scripts/test-bootstrap-copilot.sh` (or a new script run in CI) covers:
      - the JVM convention-plugin refusal, with no writes;
      - JVM `--kotlin-version` with an `id(...)` plugin;
      - a commented `includeBuild` is ignored;
      - a `from(files(...))` catalog is resolved;
      - the `--print-snippet` output equals the real edit, and a whole-tree snapshot is unchanged.
- [x] `scripts/test-kmp-convention-fixture.py` stays green with the catalog-driven `build-logic`.
- [x] `docs/how-to/manual-setup.md` matches the supported catalog sources.

## Comments

- 2026-11-29 proof: `bootstrap-mutation-testing.sh` refuses a plain JVM module with convention-plugin Kotlin before any write and names the convention-plugin and manual-setup paths. The kind now comes from `--kmp` unless the module declares Kotlin explicitly. Settings files are read without comments, and `from(files(...))` catalogs resolve relative to their settings file. The Gradle fallback prints Gradle's output on failure. `--print-snippet` runs the manager `--dry-run`, then prints a unified diff of the content rendered by the same functions the install writes with. One catalog parser remains; the dead helper is removed. The fixture's `build-logic` and convention plugin read Kotlin, AGP and coroutines from `build-logic/gradle/libs.versions.toml`; all three pins were confirmed as the latest stable releases on Maven Central and Google Maven.
- Tests in `scripts/test-bootstrap-copilot.sh`: JVM convention refusal with an unchanged tree snapshot (with and without `--kotlin-version`); `id("org.jetbrains.kotlin.jvm")` with `--kotlin-version`; a commented `includeBuild` that points at a 2.3.0 catalog is ignored; `from(files("../catalogs/kotlin.toml"))` in `build-logic/settings.gradle.kts` is resolved; a stub `gradle` covers fallback failure (stderr shown) and success. For seven layouts, the preview leaves a hashed whole-tree snapshot unchanged, and applying the previewed diff to a copy of the original reproduces the installed non-payload tree exactly.
- Gates: `bash scripts/test-bootstrap-copilot.sh`, `python3 scripts/test-update-installation.py`, `python3 scripts/test-kmp-convention-fixture.py`, `python3 scripts/test-aggregate-module.py`, `python3 scripts/test-mutation-testing-command.py`, `./scripts/check-markdown.sh --offline` and `shellcheck` on the changed scripts pass.
