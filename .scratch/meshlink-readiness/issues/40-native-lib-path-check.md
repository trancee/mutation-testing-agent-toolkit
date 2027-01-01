---
Type: enhancement
Status: needs-triage
Blocked by:
---

## Problem

`bootstrap.sh aggregate --native-lib-path :project:task=DIR` resolves `DIR`
from the root, while `--generated-sources :project:task=DIR` resolves it from
the module. Both use the same syntax. In ticket 38 a module-relative path
compiled, then every baseline test failed with `UnsatisfiedLinkError`, which
surfaced only as a `TEST_FAILURE` gap after a full run.

## Proposal

Keep the documented root-relative meaning. Make the aggregate test tasks fail
before running tests when a `java.library.path` directory is missing after its
producer ran, naming the option, the resolved path and the base. Call out the
different bases in the aggregate reference.

## Comments

- 2027-01-01: found in ticket 38.
