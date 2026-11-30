---
Type: grilling
Status: resolved
Blocked by: 01
---

## Question

Which install model should replace bootstrap's anchored text edits (`^plugins {$`, `^dependencies {`, first
top-level `^}`)? Ticket 01 showed that a Gradle init script can wire mutflow without file edits. This ticket
asks whether it *should*.

### Options

1. **Persistent init script.** Every mutation run passes `--init-script .mutation-testing/mutflow.init.gradle.kts`.
   Build files stay untouched.
   - Results need a binary plugin in `buildSrc`, because an init script cannot `apply(from)` the results script.
   - KMP convention builds need mutflow injected into the nested plugin build that owns KGP.
2. **Parser-based edits.** Keep the build-file footprint, but locate `plugins {}`, `dependencies {}` and the
   top level with a real Kotlin parser instead of regex anchors.
3. **Keep anchored edits.** Document the supported layouts and reject the others with the existing
   "use manual setup" message.
4. **Hybrid.** Use 1 for gated KMP (replacing or complementing the ADR 0005 property gate) and keep today's
   edits for plain JVM modules.

### Decisions needed

- **IDE:** is it acceptable that IDE sync without the init script cannot resolve `MutFlow` in
  `src/mutflowTest/kotlin`? Or must the IDE be configured too, and if so, how?
- **ADR 0005 gate:** does the init script replace the `-Pmutflow` property gate (no build-file footprint) or
  sit alongside it?
- **Results script:** should `mutation-results.gradle.kts` become a binary `buildSrc` plugin? Its
  `mutation-results.json` schema 3 contract stays unchanged either way.
- **KGP placement:** does nested-build injection (mode b) become the only supported placement, with no root
  KGP pin?
- **Toggle cost:** switching between runs with and without the init script cost about 9 s per switch on the
  KMP fixture. Is that acceptable?
- **Consumers:** which consumers must learn `--init-script`? Candidates are the test executor (both
  adapters), the bootstrap hint, `AGENT-USAGE.md`, the aggregate generator, CI tests and the docs.

## Answer

2026-11-30, grilling with the owner. **Keep anchored edits and harden them (option 3+). Reject options 1, 2 and 4.**
Recorded as [ADR 0008](../../../docs/adr/0008-harden-anchored-bootstrap-edits.md).

- **IDE:** must resolve `MutFlow` in `src/mutflowTest/kotlin` without extra setup. That rules out the init-script
  models (1 and 4).
- **Toggle cost:** the ~9 s switch matches the ADR 0005 gate, so it decides nothing.
- **Goal narrowed:** "arbitrary `build.gradle.kts` structures" is dropped. Supported layouts install, and the rest
  still fail safely with "use manual setup".
- **Parser:** no full Kotlin parser. A Python helper, `.mutation-testing/edit-build-file.py`, ignores braces in comments,
  strings, character literals and string templates, and anchors only on top-level `plugins {}` and
  `dependencies {}` blocks.
- **Layouts:** one-line `plugins {}` (expanded), `plugins{` and comment variants, and imports or `buildscript {}` before
  `plugins {}` are supported. A `plugins` block nested only inside another block stays rejected.
- **Results apply:** goes directly after the `plugins {}` block. This fixes the latent `buildscript`-first ordering bug.
- **ADR 0005 gate:** unchanged. Root edits use the same helper.
- **Detection:** Kotlin plugin and version detection reads only the comment-free `plugins {}` body.
- **Groovy:** out of scope.
- **Results script:** stays a script plugin. No binary plugin and no KGP placement change are needed.
- **Consumers:** only the bootstrap changes. No `--init-script` flag reaches executors, adapters or CI.
