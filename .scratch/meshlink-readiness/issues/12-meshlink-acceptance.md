---
Type: research
Status: ready-for-human
Blocked by: 03, 04, 05, 07
---

## Goal

Repeat MeshLink ticket 67's prototype with the improved toolkit, and report against MeshLink ADR 0022's revisit
triggers. Needs owner approval in MeshLink (a throwaway `prototype/*` branch there, per MeshLink's `AGENTS.md`).

## Steps

1. In a MeshLink worktree on `prototype/mutflow-toolkit`:
   `./bootstrap.sh install <worktree> --kmp --gated --module :meshlink-core` (no hand edits).
2. `./bootstrap.sh aggregate <worktree> --modules :meshlink-core,:meshlink --jvm-actuals :crypto-sodium:androidMain`.
3. Run with the configuration cache on: `./gradlew -Pmutflow :meshlink-core:mutationResults :mutation:mutationResults`.
4. Compare with `prototype-67/README.md`. Without `// mutflow:ignore`:
   - kills and survivors;
   - wall time;
   - does the `MeshLink.kt:364` spin produce an `aborted` gap instead of a lost run (ticket 05);
   - is `Reassembly.kt:94` marked equivalent (ticket 06).
5. Check that `./gradlew build publishToMavenLocal` without `-Pmutflow` matches `main`. The POM and `.module` contain no `mutflow`.

## Output

A comment here and in MeshLink ticket notes: per-trigger pass/fail table, numbers, and a recommendation
(revisit ADR 0022 or not). No MeshLink merge without the owner's decision.

## Comments
