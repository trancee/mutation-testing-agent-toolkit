# ADR 0005: Gate mutation testing for mixed KMP targets

## Context

MutFlow `1.10.0` adds dependencies to KMP common source sets when its plugin
is applied, even when mutation execution is disabled. Its published artifacts
lack iOS and Android Native variants. Direct application can therefore affect
ordinary builds and published metadata.

## Decision

For mixed or unknown KMP target sets, the installer declares MutFlow without
applying it. An explicit Gradle property enables the plugin for a mutation
run. Production targets are selected by fully qualified name, and wrapper
tests live in a JVM-only source directory.

## Consequences

Normal builds and publications do not acquire MutFlow dependencies. Gated JVM
mutation runs can still emit unresolved-platform diagnostics, and other target
tasks may fail while MutFlow is applied. Gating does not supply Native, Android,
or JS mutation execution or make missing upstream variants available.
