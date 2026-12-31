---
Type: research
Status: resolved
Blocked by:
---

## Problem

The handoff still lists U9 and U10 as MeshLink blockers, although tickets 32
and 33 work around both. Its install costs (about 7,400 added lines, `help` at
15.6 s against 3.9 s, version pins outside the catalog) were measured before
those tickets and never re-measured.

## Scope

- Install the current toolkit into a throwaway, detached worktree of MeshLink
  `main` without committing, and measure added lines, `./gradlew help` time,
  and where version pins land.
- Answer the handoff's three questions: how mutation tests avoid copying
  suites, how to avoid `buildSrc`, and how mutflow fits the version catalog.
- Update the handoff status note and open follow-up tickets for any cost the
  toolkit can reduce.

## Comments

- 2026-12-31: opened and claimed on `docs/meshlink-handoff-refresh`.
- 2026-12-31: resolved. Measured on MeshLink `main` `ea9e61ee` with Kotlin
  `2.5.0`: 39 tracked lines in 3 files, about 7,000 added lines (`buildSrc`
  2,717), and no lasting `help` slowdown (about 3.4–3.8 s cold, 0.7 s warm,
  against 3.3–4.0 s and 0.7 s). Copying suites is answered by ticket 33.
  `buildSrc` and the catalog pins become tickets 36 and 37. Fixed the
  `Recognises` spelling that fails MeshLink's `typos` gate, and replaced the
  stale "JVM-only wrapper" wording in the installer output, README and
  command reference.
