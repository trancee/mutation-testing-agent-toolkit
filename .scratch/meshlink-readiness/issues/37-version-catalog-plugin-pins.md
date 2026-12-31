---
Type: task
Status: needs-triage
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
