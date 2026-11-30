# A wayfinder map: Replace sed-based bootstrap with structured Gradle init script

## Destination

Replace the fragile `sed`-based modifications in `bootstrap-mutation-testing.sh` (Step 3: lines 102–187) with a structured Gradle init script that programmatically adds the mutflow plugin, mutation-results apply, JUnit dependencies, and mutflow configuration to the target project. The init script must be idempotent, cross-platform (BSD sed → Gradle API), and handle arbitrary `build.gradle.kts` structures.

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

## Not yet specified

- How the IDE should see init-script wiring (the mutflow API and `src/mutflowTest/kotlin`) — ticket 02.
- Whether the init script replaces or complements the ADR 0005 `-Pmutflow` gate — ticket 02.
- How the init script reliably finds the nested plugin build that owns KGP, beyond the spike's `kotlin-dsl` signal.

## Open tickets (frontier)

- `issues/02-grill-structured-bootstrap.md` — **Grilling** (frontier, `ready-for-human`): choose between a persistent `--init-script`, parser-based build-file edits, or keeping anchored edits, using ticket 01's evidence
- `issues/03-task-rewrite-bootstrap.md` — **Task** (blocked by 02): implement the chosen approach

## Out of scope

- Changing the mutflow plugin API or Gradle task structure
- Replacing the buildSrc generation (that's already structured — it copies typed Kotlin sources)
- Changing the results *contract* (`mutation-results.json` schema 3); converting the script to a binary plugin is in scope only if ticket 02 picks it

## Status: frontier 🚧
