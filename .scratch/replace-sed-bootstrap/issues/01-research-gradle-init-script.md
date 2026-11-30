---
Type: research
Status: resolved
Blocked by:
---

## Question

Can a Gradle init script programmatically modify an existing project's `build.gradle.kts` — specifically, add a plugin to the `plugins {}` block, add dependencies, and add `apply(from = ...)` directives — without resorting to text-based `sed` manipulation?

### Background

The current `bootstrap-mutation-testing.sh` (lines 102–187) uses `sed -i.bak` and `grep` to inject mutflow configuration into the target project's `build.gradle.kts`. This approach has several fragilities:

1. **macOS vs Linux `sed -i`**: macOS `sed` requires a backup suffix (`sed -i.bak`), GNU `sed` doesn't
2. **Column-0 assumptions**: `grep -q '^plugins {'` and `grep -q '^}$'` fail when the file is indented or the closing brace is nested
3. **No programmatic API**: There's no way to tell if the plugin was actually added correctly — the script just checks if the string exists
4. **KMP complexity**: Appending dependencies at EOF for KMP but inserting after `dependencies {` for JVM is inconsistent

### Specific questions

1. **Plugin injection**: Gradle's `PluginManager` API can apply plugins at runtime, but does it work for plugins declared in `pluginManagement`? Can an init script use `project.pluginManager.apply("io.github.anschnapp.mutflow")` to add the mutflow plugin without modifying the `plugins {}` block text?

2. **Dependency injection**: Can an init script use `project.dependencies.add("testImplementation", "group:artifact:version")` programmatically? Does this work for `jvmTestImplementation` in KMP projects?

3. **Apply directive**: Can an init script apply a Gradle script from `.omp/mutation-results.gradle.kts` programmatically, or does it need to be injected into the build file text?

4. **Idempotency**: If the init script is applied on every build (not just bootstrap), will the programmatic additions be idempotent? Or do we need to check state?

5. **Init script delivery**: What are the cross-platform options for delivering an init script?
   - `gradle init.d/` directory (auto-loaded by Gradle)
   - `.gradle/init.gradle.kts` in the project root
   - `--init-script` flag on `gradle` command (requires modifying the test-executor's `gradle` invocation)

6. **Tradeoff**: Is there value in an init script that runs on every build (persistent) vs. one that runs once during bootstrap (ephemeral) vs. a one-time build file rewrite?

## Answer

2026-11-30 (`docs/research-gradle-init-script`). **Short answer: yes.** An init script can wire mutflow into
JVM and KMP projects without editing any build file. Gradle 9.9.3 spikes ran mutations on both. The open
question is product design, not API capability (see ticket 02). The spike lived in `/tmp/spike-init`, outside
the repo.

### The background has moved on

Bootstrap no longer runs `sed -i`. It now renders edits in memory, previews them as a unified diff, and writes
them with `printf` (`render_module_build`, `.mutation-testing/bootstrap-mutation-testing.sh`). Shared files now
live in `.mutation-testing/`, not `.omp/`. What is still text-based is the anchor matching:

- `^plugins {$` is required for the module and the gated root build (lines 140 and 482). Indented or one-line
  blocks are rejected with "use manual setup".
- `^dependencies {` and the first top-level `^}` are used as insertion points.
- `grep` probes for `kotlin("multiplatform")` and the plugin version.

### Answers

1. **Plugin injection: yes, but which classloader matters.** In `beforeProject`, add the plugin marker
   `io.github.anschnapp.mutflow:io.github.anschnapp.mutflow.gradle.plugin:1.7.1` to the classpath and call
   `pluginManager.apply("io.github.anschnapp.mutflow")` inside
   `pluginManager.withPlugin("org.jetbrains.kotlin.<jvm|multiplatform>")`. Mutflow is a Kotlin compiler plugin
   (it depends on the Kotlin Gradle plugin, KGP), so it must load in the same classloader as the project's KGP
   or in a child of it:
   - **KGP from the module's own `plugins {}`** (the `sample` JVM layout): adding mutflow to that project's
     `buildscript` classpath works. On `sample`, `mutationResults` gave the same result as the committed
     install: 32/32 killed, 100 %.
   - **KGP from a convention plugin in an included build** (`fixtures/kmp-convention`): adding mutflow to
     `:core`'s `buildscript` classpath fails with
     `NoClassDefFoundError: org/jetbrains/kotlin/gradle/dsl/KotlinMultiplatformExtension`.
     Two fixes work:
     - **(a)** Add both mutflow and `kotlin-gradle-plugin` to the **root** project's `buildscript` classpath.
       This mirrors gated bootstrap's root `apply false` lines. It is a trap, though: the root KGP silently
       replaces the convention plugin's version. Pinning 2.4.0 loaded `kotlin-gradle-plugin-2.4.0` in place of
       the project's 2.4.21, with no warning.
     - **(b)** Inject mutflow as an `implementation` dependency of the nested plugin build
       (`pluginManager.withPlugin("org.gradle.kotlin.kotlin-dsl")` when `gradle.parent != null`), so it sits
       beside the convention plugin's own KGP. The project's KGP 2.4.21 was kept, `mutflowJvmTest` ran the
       `MutFlow.underTest` wrapper five times, and mutflow reported survivors as `MutantSurvivedException`.
       This matches `scripts/test-kmp-convention-fixture.py`.
   - Both modes also need the mutflow extension settings (`targets`) and the KMP `src/mutflowTest/kotlin`
     source directory. The init script's compile classpath has no KGP types, and adding them would load a
     second, incompatible KGP. So the spike used untyped access (`withGroovyBuilder`, a `NamedDomainObjectContainer`
     cast). Two traps:
     - `withPlugin` fires before the convention plugin declares `jvm()`, so `sourceSets.named("jvmTest")`
       fails. Use `configureEach` instead.
     - Inside an untyped `configureEach`, a bare `name` resolves to the outer `Project`. Cast to `Named`.
2. **Dependency injection: yes.** `dependencies.add("testImplementation", "io.github.anschnapp.mutflow:mutflow-junit4:1.7.1")`
   and `extensions.extraProperties["mutationTest.junitFramework"]` worked on the JVM `sample`. For KMP, use the
   source-set configuration names (for example `jvmTestImplementation`), configured lazily as above.
3. **`apply(from = ...)`: no, not for the current results script.** A script plugin applied from an init
   script (`project.apply(from = …)`, including inside `afterEvaluate`) is compiled without `buildSrc` on its
   classpath. It then fails with 30 `Unresolved reference 'ch'` errors. The same file works when it is applied
   from the build file. A **binary plugin** in `buildSrc` (with a `META-INF/gradle-plugins/<id>.properties`
   descriptor), applied by id with `pluginManager.apply` from the init script, *can* see
   `ch.trancee.mutation.*`. A probe plugin printed `ch.trancee.mutation.MutationResultsSummary`. So an
   edit-free results task means converting `mutation-results.gradle.kts` into a binary plugin class.
4. **Idempotency: yes.** Nothing is persisted. The init script is evaluated fresh in every build, and
   `withPlugin` hooks fire once per project. It must guard against nested builds: init scripts also run for
   `buildSrc` and included builds such as `build-logic`. Without `if (gradle.parent != null)`, the spike
   applied mutflow to `buildSrc`, and a plugin id from `buildSrc` failed while `buildSrc` itself was being
   configured.
5. **Delivery:**
   - `--init-script <path>` (or `-I`) works with both `gradle` and `./gradlew`, on macOS and Linux alike. The
     test executor, the results command, the bootstrap hint and the aggregate generator would all have to
     pass it.
   - `$GRADLE_USER_HOME/init.d/` is user-global: it would affect every build on the machine. Reject it.
   - Gradle has no project-local auto-loaded init directory. `.gradle/init.gradle.kts` is not read.
6. **Trade-offs (from measurements on `fixtures/kmp-convention`, warm daemon, `:core:help`):**
   - **Ordinary builds are untouched by construction.** No file changes, so publication and IDE sync without
     the flag are identical to a project with no install. That is a stronger guarantee than the current
     ADR 0005 property gate.
   - **Toggling has a cost.** Switching between runs with and without the init script cost 8.8–9.2 s each
     way: the configuration cache missed, and the `build-logic` classpath changed. Repeated runs with the
     same setting reused the configuration cache (1.6 s). This is similar to the `buildSrc` cost in ticket 24.
   - **The IDE does not see the wiring.** Without the flag, the IDE does not know `src/mutflowTest/kotlin` or
     the mutflow API. Wrapper tests would show as unresolved unless the IDE's Gradle settings pass the init
     script.
   - **Discoverability is lower.** The wiring no longer lives in the user's build files, so reviewers cannot
     see it in a diff. Bootstrap previews currently show exactly what changes.
   - **Version detection is still needed.** Mode (a) must know the project's KGP version, or it silently
     overrides it. Mode (b) avoids this, but it must find the plugin build that owns KGP. The spike used the
     `kotlin-dsl` plugin as the signal, which `buildSrc` and `build-logic` both apply.
   - **One-time bootstrap rewrite.** A build-file rewrite through a real parser (for example the Kotlin PSI)
     would remove the anchor fragility but keep the build-file footprint. The Gradle API cannot rewrite build
     files; it only changes the in-memory model.

### Recommendation for ticket 02

Use a persistent init script (applied with `--init-script`) for the *opt-in mutation runs*, built on these
pieces:

- mode (b) classpath placement;
- a binary results plugin in `buildSrc`;
- untyped KMP wiring.

For plain JVM modules, keep build-file edits as the default until the IDE trade-off is decided. Before any
code changes, ticket 02 should settle:

- the IDE story;
- whether the init script replaces the ADR 0005 gate or sits alongside it;
- the scope of the results-script conversion.
