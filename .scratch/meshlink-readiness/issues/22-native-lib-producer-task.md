---
Type: task
Status: resolved
Blocked by: 07
---

## Problem

`--native-lib-path` only sets `java.library.path` on the aggregate test tasks. Nothing builds the library.
In MeshLink (ticket 12), `meshlink-crypto-sodium/build/libsodium/jni/macos-arm64` exists only after
`:meshlink-crypto-sodium:buildSodiumJniMacosArm64` has run. The run passed only because an earlier ordinary
build had produced it, so a clean checkout would fail with `UnsatisfiedLinkError`.

## Behaviour

- Accept an optional producer, consistent with `--generated-sources`. For example:
  `--native-lib-path :meshlink-crypto-sodium:buildSodiumJniMacosArm64=meshlink-crypto-sodium/build/libsodium/jni/macos-arm64`.
- When a producer is given, the aggregate test tasks `dependsOn` that task. A plain path keeps today's
  behaviour.
- Use the same task-path validation and safe generation rules as `--generated-sources`.
- Document the form in `docs/reference/aggregate-module.md` and in both adapters.

## Acceptance

- [x] `scripts/test-aggregate-module.py` covers:
  - the plain form;
  - the producer form (the generated `dependsOn` is present);
  - an invalid task path (rejected).
- [x] With a producer task in the fixture, a clean `:mutation:mutationResults` runs the producer first.
- [x] The configuration cache stays compatible.

## Comments

2026-11-30 (feat/meshlink-acceptance-followups): `--native-lib-path` accepts `:project:task=dir`. The generated `Test` configuration adds
`dependsOn("<task>")` (deduplicated) next to `java.library.path`; plain paths behave as before. Malformed
producers (no directory, no task, invalid task name) are rejected. The producer may be any project, because native
builds often live outside the aggregated modules. The fixture registers `:core:buildNativeStub`; the clean mutation
run executes it, with the configuration cache on. Proof: `python3 scripts/test-aggregate-module.py`.
