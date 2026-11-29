---
Type: task
Status: resolved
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

- [x] With `-Pmutflow=false`, `projects` and the publication contain no mutflow references. A test asserts this.
- [x] The publication diff against the pre-install output is empty.
- [x] The contract checker fails when either saboteur loses the gated exception.

## Comments

Proof 2026-11-29:

- Gate: the installer and the aggregate settings block enable MutFlow only when `mutflow` is empty or `true`, or `mutationTest.enabled` is `true`, ignoring case. The predicate uses providers, and the fixture reuses the configuration cache.
- Migration: `bootstrap.sh update` does not edit build files. Rerunning `install` replaces an unedited legacy `isPresent` predicate in place and stops before writing if the predicate was edited. Rerunning `aggregate` rewrites the managed settings block. `scripts/test-bootstrap-copilot.sh` and `scripts/test-aggregate-module.py` cover this, and `docs/how-to/manual-setup.md` documents it.
- `scripts/test-kmp-convention-fixture.py` compares normalized POM and `.module` files with the pre-install publication for both the ungated build and `-Pmutflow=false`, using the same `fixture.android` value. It asserts no `mutflow` in `projects` or `:core:tasks --all` with `-Pmutflow=false`. It deletes the report before every mutation run and requires a survivor-only failure.
- Probes: with Android SDK available, gated `:core:compileAndroidMain` succeeds. On Darwin, gated `:core:compileKotlinIosSimulatorArm64` fails with `No matching variant of io.github.anschnapp.mutflow:mutflow-…:1.7.1` for `ios_simulator_arm64`; the test asserts this outcome.
- Saboteurs: both profiles say "In gated mode, do not add or apply the plugin; edit only the gated `MutflowExtension`". `scripts/check-mutation-agent-contracts.py` enforces it, and `scripts/test-agent-guidance-contracts.py` checks that removing it fails in each adapter.
