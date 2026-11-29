---
Type: task
Status: ready-for-agent
Blocked by: 03
---

## Problem

The 2026-11-29 audit of ticket 03 found:

- **Any value enables the gate.** It checks `providers.gradleProperty("mutflow").isPresent`, so `-Pmutflow=false`, or a stray user or CI property, applies mutflow even to `publish`. `mutationTest.enabled=TRUE` fails configuration because of `toBooleanStrict`.
- **Both saboteur profiles still say "apply the mutflow plugin" without a gated exception.** These are `.omp/agents/test-saboteur.md` and `.github/agents/mutation-testing-saboteur.agent.md`. Following them undoes the gate.
- **The iOS and Android probes cannot fail.** Their results are printed but never asserted.
- **The publication check is only a grep.** It runs without the Android variant and never compares the output with the pre-install publication.
- **Mutation runs accept any failure.** They pass on any nonzero exit, and the repeated run does not delete the previous report.

## Behaviour

- The gate is on only when `mutflow` is empty or `true` (case-insensitive), or when `mutationTest.enabled` is `true` (case-insensitive). Any other value leaves it off.
  This applies to the installer block, the aggregate settings block (ticket 07) and the docs.
- Both saboteur profiles say: "in gated mode, do not add or apply the plugin; edit only the gated `MutflowExtension`". The contract checker enforces this in both adapters.
- The fixture test:
  - compares normalized POM and `.module` files before and after install, using the same Android property both times;
  - asserts the Android probe outcome on CI;
  - asserts the iOS outcome on Darwin;
  - deletes the report before every run;
  - checks the expected failure reason.

## Acceptance

- [ ] With `-Pmutflow=false`, `projects` and the publication contain no mutflow references. A test asserts this.
- [ ] The publication diff against the pre-install output is empty.
- [ ] The contract checker fails when either saboteur loses the gated exception.

## Comments
