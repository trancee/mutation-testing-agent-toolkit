---
Type: task
Status: resolved
Blocked by: 01
---

## Problem

`.mutation-testing/mutation-results.gradle.kts` is not compatible with the Gradle configuration cache:

- `prepareMutationResults` calls `mutationResults.get()` and `delete(...)` from `doLast`, which captures
  the script and project state (lines 27-34).
- `afterEvaluate` reads `findProperty`/`plugins` and configures `Test` tasks by name (lines 40+).

Projects with `org.gradle.configuration-cache=true` and `problems=fail` (MeshLink) either fail the run,
or need `--no-configuration-cache`, which their owners refuse.

## Behaviour

- `prepareMutationResults` becomes a typed task (`Delete` or a `DefaultTask` with `@get:Destroys`/`@OutputFiles`
  set from providers). It must not reference `project` or other tasks at execution time.
- Read Gradle properties through `providers.gradleProperty(...)` only. Wire the JUnit XML locations as
  `Provider<Directory>` inputs from `Test.reports.junitXml.outputLocation`.
- Replace `afterEvaluate` with `plugins.withId("org.jetbrains.kotlin.multiplatform")` plus
  `tasks.withType<Test>().matching { … }.configureEach`. Fail at execution time if nothing matches.
- Move `MutationResultsTask` inputs to `@InputFiles` providers only; no `Project` field.

## Acceptance

- [x] Fixture with `--configuration-cache --configuration-cache-problems=fail`: run
      `./gradlew -Pmutflow :core:mutationResults` twice. The second run prints
      `Reusing configuration cache.` and both runs write identical JSON (except `generatedAt`).
- [x] `sample/` and `.mutation-testing/mutation-results-src` unit tests stay green.
- [x] Remove the configuration-cache caveat from `README.md` "Known limitations" (if listed), or add
      "supported since <version>".

## Comments

Audit 2026-11-29: acceptance verified against main (`scripts/test-kmp-convention-fixture.py`, `scripts/test-mutflow-integration.py`).
