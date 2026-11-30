# ADR 0008: Harden anchored bootstrap edits

## Status

Accepted

## Context

The installer edits a module's `build.gradle.kts` to add MutFlow, the results
script, and test dependencies. It previews every edit as a diff and refuses
unknown layouts, but it found its anchors with line regexes: `^plugins {$`,
`^dependencies {`, and the first column-0 `}`. One-line `plugins` blocks were
refused. A `buildscript {}` block before `plugins {}` received the results
`apply` between the two blocks, which Gradle rejects.

A Gradle init script can wire MutFlow without editing build files. With
Gradle `9.9.3`, init scripts ran mutations on JVM and KMP fixtures. That model
needs `--init-script` on every invocation, so IDE sync without it cannot
resolve the MutFlow API or `src/mutflowTest/kotlin`. It also needs a binary
results plugin in `buildSrc`, and injection into the nested build that owns the
Kotlin Gradle plugin. A full Kotlin parser would add a heavy dependency to the
installer.

## Decision

Keep the edit model. Edits are rendered by `.mutation-testing/edit-build-file.py`,
which ignores braces in comments, strings, character literals, and string
templates. It anchors only on top-level `plugins {}` and `dependencies {}`
blocks:

- one-line and spacing or comment variants of `plugins {}` are supported;
  one-line blocks are expanded;
- the results script is applied directly after the `plugins {}` block;
- Kotlin plugin and version detection reads only the comment-free `plugins {}`
  body;
- a build without a top-level `plugins {}` block still needs manual setup.

The ADR 0005 property gate stays unchanged and uses the same editor for root
edits. Groovy build files remain out of scope.

## Consequences

IDE sync and ordinary builds behave as before: the install remains visible in
the build files. More layouts install without manual setup, and an edit that
cannot be placed fails before any write. The init-script research remains
available if a future MutFlow or IDE change removes its trade-offs.
