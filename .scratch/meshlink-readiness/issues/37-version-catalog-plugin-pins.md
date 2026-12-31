---
Type: task
Status: resolved
Blocked by:
---

## Problem

When the Kotlin plugin version comes from `gradle/libs.versions.toml`, the
installer still writes `kotlin("multiplatform") version "2.5.0" apply false`
and `id("io.github.anschnapp.mutflow") version "1.10.0" apply false` into the
root `build.gradle.kts`. The versions then live outside the catalog, and
catalog-based dependency updates miss them.

## Scope

- When the root catalog exists, add `mutflow` version and plugin entries,
  reuse the existing Kotlin plugin alias, and write `alias(libs.plugins.…)`
  in the root build instead of literal versions.
- Keep literal pins for projects without a catalog, keep `bootstrap.sh update`
  idempotent, and cover both cases in the installer tests.
- Update `manual-setup.md`, both adapters where they mention the pins, and the
  bootstrap output.

## Comments

- 2026-12-31: opened from ticket 35.
- 2026-12-31: claimed on `feat/catalog-plugin-pins`. Decisions: use the
  root `gradle/libs.versions.toml` automatically when it exists and settings
  declare no custom `versionCatalogs`; add `mutflow` version, plugin and
  `mutflow-junit4` library entries; reuse an existing Kotlin Multiplatform
  plugin alias or add `kotlin-multiplatform` on the existing `kotlin` version;
  accept an existing catalog mutflow entry only at `1.10.0`; apply the same
  rules to non-gated module and JUnit 4 pins; leave pins from earlier installs
  unchanged.
- 2026-12-31: resolved. New `.mutation-testing/edit-version-catalog.py`
  edits the catalog textually and reuses existing entries in any notation.
  The installer writes `alias(libs.plugins.…)` in the gated root, the
  non-gated module and the JUnit 4 dependency, and stops without writing on
  version conflicts, versionless entries or alias collisions. A versionless
  Kotlin Multiplatform catalog entry now stops the catalog install instead of
  adding a literal pin. `check-upstream.py` checks the new
  `REQUIRED_MUTFLOW_VERSION` pin. Covered by unit, bootstrap and real Gradle
  integration tests; custom `versionCatalogs` keep literal pins.
