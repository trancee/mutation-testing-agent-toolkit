# A wayfinder map: Harden the bootstrap's build-file edits

## Destination

Make the bootstrap's `build.gradle.kts` edits robust without changing the install model. The original destination, a
Gradle init script that handles arbitrary build structures, was researched (ticket 01) and rejected (ticket 02,
[ADR 0008](../../docs/adr/0008-harden-anchored-bootstrap-edits.md)), because it breaks IDE resolution of the mutflow
API without extra setup.

## Notes

- **Current approach (refreshed 2026-11-30)**: `bootstrap-mutation-testing.sh` no longer runs `sed -i`. It renders
  edits in memory with `perl`/`awk`, previews a unified diff, and writes with `printf`. The remaining fragility is
  anchor matching:
  - `^plugins {$` must be a column-0 multiline block, or bootstrap rejects the layout.
  - `^dependencies {` and the first top-level `^}` are used as insertion points.
  - `grep`-based Kotlin plugin and version detection.
- **Gradle init script mechanism**: `gradle init.d/` or `--init-script` runs an init script in a Gradle build session. Init scripts can use `settingsEvaluated` / `projectsLoaded` / `beforeProject` hooks to programmatically modify project build files.
- **Constraint**: The init script must be delivered via the bootstrap script (no separate JAR dependency). It would live in `.mutation-testing/` (the old `.omp/gradle-init/` path predates the shared install directory) and is applied via `gradle --init-script` or copied to `gradle/init.d/`.
- **Target projects**: JVM and KMP Kotlin projects with `build.gradle.kts`

## Decisions so far

- **01 (resolved)**: init scripts *can* wire mutflow without file edits. Mutflow must load in the classloader that owns
  the project's KGP: the module's `buildscript` for direct `plugins {}`, or the nested plugin build (`build-logic`,
  `buildSrc`) for convention plugins. A root-classpath KGP pin silently overrides the project's version.
  `apply(from)` of the results script cannot see `buildSrc` from an init script, so an edit-free install needs a
  binary results plugin. Delivery has to be `--init-script` on every invocation, and toggling costs about 9 s of
  configuration on the KMP fixture. See [`issues/01-research-gradle-init-script.md`](issues/01-research-gradle-init-script.md#answer).

- **02 (resolved)**: keep anchored edits, hardened by a brace-aware Python helper that anchors on top-level blocks only.
  One-line and comment variants of `plugins {}` are supported, the results apply follows the `plugins` block, and the
  ADR 0005 gate is unchanged. Init-script, parser and hybrid installs are rejected. See
  [`issues/02-grill-structured-bootstrap.md`](issues/02-grill-structured-bootstrap.md#answer).
- **03 (resolved)**: implemented on `feat/harden-bootstrap-edits`.

## Not yet specified

Nothing. The init-script questions closed with ticket 02's rejection of that model.

## Open tickets (frontier)

None. Tickets 01–03 are resolved.

## Out of scope

- Changing the mutflow plugin API or Gradle task structure
- Replacing the buildSrc generation (that's already structured — it copies typed Kotlin sources)
- Changing the results *contract* (`mutation-results.json` schema 3); ticket 02 kept the script plugin

## Status: done ✅
