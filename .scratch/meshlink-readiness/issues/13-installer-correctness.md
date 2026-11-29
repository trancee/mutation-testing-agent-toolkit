---
Type: task
Status: ready-for-agent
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

- [ ] `scripts/test-bootstrap-copilot.sh` (or a new script run in CI) covers:
      - the JVM convention-plugin refusal, with no writes;
      - JVM `--kotlin-version` with an `id(...)` plugin;
      - a commented `includeBuild` is ignored;
      - a `from(files(...))` catalog is resolved;
      - the `--print-snippet` output equals the real edit, and a whole-tree snapshot is unchanged.
- [ ] `scripts/test-kmp-convention-fixture.py` stays green with the catalog-driven `build-logic`.
- [ ] `docs/how-to/manual-setup.md` matches the supported catalog sources.

## Comments
