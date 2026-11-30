---
Type: upstream-proposal
Status: deferred
Blocked by:
---

## Target

`anschnapp/mutflow`, comment or discussion issue. Title: "Offer: Apple simulator/macOS test evidence for publishing `macosArm64`/`iosSimulatorArm64`".

## Context

The README (`README.md:694-716`) says Apple targets aren't published because the maintainer has no Mac to run their tests on. The
code isn't the blocker. `-Pmutflow.extraNativeTargets=macosArm64` builds them locally. The owner has a self-hosted macOS
runner (MeshLink CI).

## Proposal

- Offer to run the mutflow test suite for `macosArm64` and `iosSimulatorArm64` and share the logs. Optionally contribute a
  `macos-latest` GitHub-hosted workflow job (free for public repos) so the maintainer owns the evidence.
- Simulator env forwarding (`SIMCTL_CHILD_` prefix) is the known missing piece. Check the current `DESIGN-MULTIPLATFORM.md` before offering code.

## Acceptance

- Upstream publishes Apple artifacts, or records why not. Ticket 10's capability matrix is updated either way.

## Comments
- 2026-11-30: deferred by the owner; not filed with U1–U6 and U8.
