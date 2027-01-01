---
Type: enhancement
Status: resolved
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
- 2027-01-01: claimed on `fix/native-lib-path-check`. Agreed: a `doFirst` on
  each aggregate `Test` task fails before any test runs when a listed path is
  not a directory, for relative and absolute entries; the message names the
  option, the resolved path and the root base. No content check. Extend the
  real-Gradle fixture and note the two bases in the aggregate reference.
- 2027-01-01: resolved on `fix/native-lib-path-check`. The generated test-task
  block keeps the paths in `aggregateNativeLibraryPaths` and adds a `doFirst`
  that throws when any is not a directory. The aggregate fixture now
  regenerates with a module-relative path, expects the failure before any
  test report, and restores the path; disabling the check fails it. On the
  ticket 38 MeshLink clone the module-relative path now fails in about 10 s
  with the message, and the root-relative path still gives 24 killed,
  6 survived, 0 gaps.
