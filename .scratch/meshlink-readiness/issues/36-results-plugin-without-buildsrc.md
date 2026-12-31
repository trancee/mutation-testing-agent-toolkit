---
Type: task
Status: needs-triage
Blocked by:
---

## Problem

The installer always generates `buildSrc/` (2,717 lines in MeshLink) for the
typed results plugin. Projects that already keep build logic in an included
convention build, such as MeshLink's `build-logic`, then carry a second build
logic location. Ticket 35 measured no lasting `help` slowdown, so the cost is
the extra tree and its ownership, not build time.

## Scope

- Decide where the results plugin goes when the project already has an
  included build: that build, a toolkit-owned included build, or `buildSrc`
  as today.
- Keep `bootstrap.sh update` and manifest ownership working for the chosen
  location, and prove it with a fixture that has a `build-logic` included build.
- Update both adapters, the bootstrap output, the sample project and the docs.

## Comments

- 2026-12-31: opened from ticket 35.
