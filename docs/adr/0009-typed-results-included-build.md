# ADR 0009: Build the typed results module as an included build

## Status

Accepted

## Context

The results script `.mutation-testing/mutation-results.gradle.kts` delegates
parsing and scoring to typed `ch.trancee.mutation` classes. The installer
copied their canonical sources from `.mutation-testing/mutation-results-src/`
into a generated `buildSrc/`. Gradle compiles `buildSrc` for every build, even
when the ADR 0005 gate keeps MutFlow out. Any change to `buildSrc` invalidates
every build script. A user-owned `buildSrc` also blocked installation, and the
repository kept a byte-identical copy under `sample/buildSrc`.

A probe on Gradle 9.9.4 showed that a plugin from an included build, applied
with `plugins {}` at the root or in the module, is not visible to scripts
applied with `apply(from = …)`. A script's own `buildscript` classpath on the
included build's coordinate does resolve through dependency substitution.

## Decision

- `.mutation-testing/mutation-results-src/` is a standalone Gradle build named
  `mutation-testing-results` with group `ch.trancee.mutation`.
- The installer adds `includeBuild(".mutation-testing/mutation-results-src")`
  to the root settings, unconditionally and for every mode. Groovy
  `settings.gradle` receives only this line.
- The results script declares
  `buildscript { dependencies { classpath("ch.trancee.mutation:mutation-testing-results") } }`.
  No version or publication is needed.
- The toolkit no longer creates or edits `buildSrc/`. `update` appends the
  missing settings include, removes generated `buildSrc` copies that still
  match their manifest hashes, reports edited copies as conflicts that a
  per-path `--force` removes, and deletes `buildSrc/` when only Gradle outputs
  remain. Unowned files are never removed.
- The sample includes the canonical build directly, and CI tests it in place.

## Consequences

- Ordinary builds configure but do not compile the results build; it compiles
  only when an opted-in run applies the results script.
- Projects with their own `buildSrc` can be installed by the setup command.
- Existing installations must run `update` to migrate. Until the stale
  `buildSrc` copies are removed, their classes shadow the included build.
- Edits to the settings file now happen in update mode as well as install mode.
