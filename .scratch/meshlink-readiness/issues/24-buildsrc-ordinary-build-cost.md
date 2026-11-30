---
Type: task
Status: ready-for-human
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

- [ ] The owner records the decision here, with measured ungated configuration time with and without the
      install on the KMP fixture.
- [ ] If option 2 or 3 is chosen, write a follow-up implementation ticket.

## Comments
