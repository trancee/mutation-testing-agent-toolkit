---
Type: task
Status: resolved
Blocked by: 03
---

## Problem

The installer adds a root `buildSrc/` (Kotlin JVM and kotlinx-serialization) that hosts the results task
sources. Every build compiles and configures it, including ordinary ungated builds. In MeshLink (ticket 12),
publication was byte-identical, but ungated builds still pay the `buildSrc` compile and invalidation cost.
`buildSrc` also conflicts with projects that already have their own `buildSrc` or forbid one.

## Decision needed

Choose one:

1. Keep `buildSrc` and document its cost in the gated-install docs.
2. Move the results sources into an included build (for example `.mutation-testing/build-logic`) that is
   applied only when the gate is on.
3. Precompile the results classes into a JAR loaded with a `buildscript` classpath under the gate.

## Acceptance

- [x] The owner records the decision here, with measured ungated configuration time with and without the
      install on the KMP fixture.
- [x] If option 2 or 3 is chosen, write a follow-up implementation ticket.

## Comments

2026-11-30 (feat/meshlink-acceptance-followups): owner decision: keep `buildSrc` and document its cost. Measured on `fixtures/kmp-convention`
(Gradle 9.9.3, macOS arm64, warm daemon, `help`): first build 9.7 s without the install and 12.6 s with it;
configuration-cache-off rebuilds 2.8 s and 3.8–3.9 s; configuration-cache reuse 1.6 s for both. Documented in
`docs/how-to/manual-setup.md` (KMP gated section). No follow-up implementation ticket.
