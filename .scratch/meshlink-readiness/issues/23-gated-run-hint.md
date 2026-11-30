---
Type: task
Status: ready-for-agent
Blocked by: 03
---

## Problem

After a gated install, `.mutation-testing/bootstrap-mutation-testing.sh:867` prints
`Or run directly: cd <project> && gradle :meshlink-core:mutationResults`. Without `-Pmutflow` the gated
plugin is not applied, so the command does nothing useful. This was observed in ticket 12.

## Behaviour

- In gated mode, the hint includes `-Pmutflow`, or the configured gate property.
- Prefer `./gradlew` when the project has a wrapper.
- Quote the project path safely.

## Acceptance

- [ ] An installer test asserts the gated hint contains the gate property and the ungated hint does not.

## Comments
