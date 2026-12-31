# ADR 0007: Aggregate module over a per-module `jvm()` target

## Status

Accepted

## Context

MutFlow `1.10.0` mutates only JVM and Native KMP targets. Libraries whose tests
run as Android host tests or on iOS have no JVM target to mutate. Adding
`jvm()` to a published module changes its publications, and a plain
`kotlin("jvm")` module rejects `expect`/`actual` declarations. MeshLink's
prototype solved this with a separate gated KMP module (shape B).

## Decision

`bootstrap.sh aggregate` generates a KMP module named `:mutation` with only a
`jvm()` target. It compiles the `commonMain` and `commonTest` directories of
the selected modules, plus explicitly selected JVM-compatible actual source
sets and generated sources. Settings include it only when `-Pmutflow` or
`-PmutationTest.enabled=true` is set. It never applies `maven-publish`. The
gated installer then configures it like any gated KMP module.

The generator owns a checksummed region at the top of the module build file.
Rerunning it replaces that region and preserves everything after the end
marker, including the gated MutFlow block, targets, and wrapper tests. An edited
region or an existing unmanaged `:mutation` project stops the command.

## Consequences

Published artifacts and ordinary builds stay unchanged. Common sources compile
twice during mutation runs. Dependencies, actuals, generated sources, and
native library paths are not inferred; the owner lists them. A preflight task
names the selected source set when it imports Android, Dalvik, Apple
`platform`, or `cinterop` APIs. Other incompatibilities surface as compiler
errors, which may not name a source set. Modules with a custom `projectDir`
are not supported.

Shared tests that use the ADR 0005 `MutationScope` shim need a MutFlow
typealias per package. The managed region generates it at build time from the
aggregated `commonTest` declarations instead of asking the owner to copy it, so
it follows new shim packages without rerunning the command.
