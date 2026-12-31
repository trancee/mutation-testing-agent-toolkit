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

Shared tests in `commonTest` call a test-only `MutationScope` shim instead of
copies: a typealias to `MutFlow` in the gated JVM-only directory and a
passthrough everywhere else. The gated block excludes the JVM passthrough from
`jvmTest`. Copies remain for suites that call only `coUnderTest`, which MutFlow
`1.10.0` does not mark
([anschnapp/mutflow#55](https://github.com/anschnapp/mutflow/issues/55)).

## Consequences

Normal builds and publications do not acquire MutFlow dependencies. Gating does
not supply Native, Android, or JS mutation execution or make missing upstream
variants available.

Since MutFlow `1.9.0`, the generated gate sets `commonDependencies = false`, so
gated runs no longer resolve MutFlow for targets without published variants.
It also applies Kotlin's default hierarchy template, which MutFlow `1.10.0`
otherwise turns off
([anschnapp/mutflow#56](https://github.com/anschnapp/mutflow/issues/56)). With
both settings, other targets keep compiling while MutFlow is applied.
