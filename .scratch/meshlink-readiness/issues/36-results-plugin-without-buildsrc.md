---
Type: task
Status: resolved
Blocked by:
---

## Problem

The installer always generates `buildSrc/` (2,717 lines in MeshLink) for the
typed results plugin. Projects that already keep build logic in an included
convention build, such as MeshLink's `build-logic`, then carry a second build
logic location. Ticket 35 measured no lasting `help` slowdown, so the cost is
the extra tree and its ownership, not build time.

## Scope

- Decide where the results plugin goes when the project already has an
  included build: that build, a toolkit-owned included build, or `buildSrc`
  as today.
- Keep `bootstrap.sh update` and manifest ownership working for the chosen
  location, and prove it with a fixture that has a `build-logic` included build.
- Update both adapters, the bootstrap output, the sample project and the docs.

## Comments

- 2026-12-31: opened from ticket 35.
- 2026-12-31: claimed on `feat/results-included-build`. Decisions: turn the
  installed `.mutation-testing/mutation-results-src/` into an included build
  named `mutation-testing-results` and stop generating `buildSrc/` for every
  project and mode; add an unconditional `includeBuild(...)` to the root
  settings; give `mutation-results.gradle.kts` its own `buildscript` classpath
  on `ch.trancee.mutation:mutation-testing-results` (a probe showed root
  `apply false` and module `plugins {}` do not expose the classes to
  `apply(from = ...)` scripts); on `update`, delete unmodified owned
  `buildSrc/` files, report modified ones as conflicts that `--force`
  deletes, and remove an empty `buildSrc/`; build the sample through the
  included build and drop `sample/buildSrc`; run the canonical tests directly
  in CI; keep shipping the unit tests.
- 2026-12-31: resolved on `feat/results-included-build` (ADR 0009). The
  installer adds `includeBuild(".mutation-testing/mutation-results-src")` to
  the root settings (Groovy `settings.gradle` included) and never touches
  `buildSrc/`; a user-owned `buildSrc` now installs cleanly. `update`
  appends the missing include, retires hash-matching `buildSrc` copies,
  keeps edited ones as `--force`-able conflicts, and removes `buildSrc/` when
  only Gradle outputs remain. The `build-logic` fixture
  (`fixtures/kmp-convention`) installs, runs and keeps its publications;
  ordinary `help` never compiles the results build (fresh checkout 6.5 s
  without vs 7.2 s with the gated install, median of five).
