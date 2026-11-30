---
Type: task
Status: resolved
Blocked by: 02
---

## Task

Implement ticket 02's decision ([ADR 0008](../../../docs/adr/0008-harden-anchored-bootstrap-edits.md)):

- add `.mutation-testing/edit-build-file.py` with unit tests (`scripts/test-edit-build-file.py`, run in CI);
- route the bootstrap's plugin, results-apply and dependency edits, its `plugins` preflight, and its Kotlin plugin
  detection through the helper, for module and gated root builds;
- add bootstrap regressions for a one-line `plugins` block after `buildscript`, braces in comments and strings, and a
  nested-only `plugins` block that is refused without writes;
- update the supported-layout wording in `manual-setup.md`, `README.md`, `AGENT-USAGE.md` and the bootstrap tutorial.

Keep the `mutation-results.json` schema 3 contract stable.

## Answer

Done on `feat/harden-bootstrap-edits`. The adapters' `SKILL.md` files do not describe build layouts, so they needed no change.
