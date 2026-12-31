---
Type: task
Status: resolved
Blocked by:
---

## Problem

The gated KMP mode (tickets 03 and 14) predates MutFlow `1.9.0`'s
`commonDependencies = false`. The generated `mutation-testing: gated-kmp`
block never sets it, so a gated run still adds `mutflow-annotations` to
`commonMain` and `mutflow-runtime` to `commonTest`, and the iOS and Android
Native variants fail to resolve. `docs/how-to/manual-setup.md` ("Configure
gated KMP projects") documents that as a limit: "platform tasks may fail. Do
not treat the JVM run as platform validation."

With `commonDependencies = false`, MutFlow `1.10.0` adds the runtime only to
`jvmTest` and to published native test source sets. On MeshLink
(ticket 31) the platform builds then pass in the gated run, once U10 is
worked around: MutFlow's explicit `dependsOn` edges stop Kotlin applying the
default hierarchy template, so `iosMain`, `iosTest`, `appleMain` and
`nativeMain` drop out. An explicit `applyDefaultHierarchyTemplate()` in the
gated block restores them.

## Scope

- Bootstrap: emit `commonDependencies.set(false)` in the gated KMP block, and
  `applyDefaultHierarchyTemplate()` beside the gated `jvm()` call. Update the
  unedited-predicate replacement so reinstalls upgrade existing blocks.
- Aggregate module: check whether it needs the same settings.
- Docs: replace the stale limit in `manual-setup.md`, and review
  `docs/reference/capabilities.md`, both `AGENT-USAGE.md` files and the
  troubleshooting guide.
- Fixture proof: give `fixtures/kmp-convention` an intermediate source set
  with an `actual` (for example `nativeMain` or `iosMain`), and assert that a
  gated run compiles it. Without the workaround that test must fail.
- Remove the workaround once U10 is fixed in a released MutFlow; the upstream
  monitor should flag that release.

## Comments

- 2026-12-31: opened from ticket 31.
- 2026-12-31: claimed on `feat/gated-kmp-common-dependencies`. Variant check on the
  U10 reproduction: the template call is needed with the implicit default
  hierarchy, harmless when applied twice, and only adds KGP warnings with a
  custom `applyHierarchyTemplate` or explicit `dependsOn` edges.
- 2026-12-31: resolved on `feat/gated-kmp-common-dependencies`. The generated
  gated block sets `commonDependencies.set(false)` and calls
  `applyDefaultHierarchyTemplate()`; `install` upgrades earlier blocks and
  stops without writing when the gated anchors were edited. The KMP fixture
  gained an `iosMain` actual; its test proves both settings on macOS and the
  hierarchy warning on every host. Ticket 33 is unblocked.
