---
Type: grilling
Status: ready-for-human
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
