---
Type: upstream-proposal
Status: filed
Blocked by:
---

## Target

`anschnapp/mutflow`, discussion issue. Title: "Discussion: mutation runs for the Android KMP library target's host tests".
Include the variant resolution evidence from the comment below in the issue.

## Problem (draft text)

The KMP path handles `KotlinJvmTarget` and `KotlinNativeTarget` only (`MutflowKmpSupport.kt:80-86`). The plugin only reacts to the
`org.jetbrains.kotlin.jvm` and `.multiplatform` ids (`MutflowGradlePlugin.kt:126,131`). `DESIGN-MULTIPLATFORM.md:229` calls Android
local tests a "separate question". `mutflow-junit4` (from #22) now covers the runner side for JUnit 4/Robolectric. What's missing is a compilation:

- the new `com.android.kotlin.multiplatform.library` target (AGP 9 KMP library plugin) runs host tests on the JVM with Robolectric;
- mutflow creates no mutated compilation for it, so Android-only KMP libraries can't use mutflow without adding a published `jvm()` target.

MeshLink worked around this with a separate gated `jvm()`-only aggregate module (toolkit ticket 07). It works, but every user would have to build it themselves.

## Proposal

- React to the Android KMP target (`KotlinMultiplatformAndroidLibraryTarget`; check the class name against the current AGP).
  Create a `mutflowAndroidHostTest` compilation and task, set up the same way as the JVM one (`mutatedTest`), with the JUnit 4 runner.
- No new publication is needed: the Android target already resolves the `jvm` variants of `mutflow-annotations` and `mutflow-runtime` (see the comment below).

## Acceptance tests to propose

- Sample KMP library with `android {}` host tests + Robolectric: the mutation summary has a killed and a surviving mutation.
  The normal `testAndroidHostTest` is unchanged.

## Comments

- Toolkit fixture probe: `-Pfixture.android=true -Pmutflow :core:compileAndroidMain`
  succeeded with MutFlow `1.7.1` while the iOS compile failed on its missing
  annotations variant. This establishes Android main compilation only, not
  Android host-test mutation support or runtime variant resolution.
  Reproduce with `python3 scripts/test-kmp-convention-fixture.py` and an Android SDK.
- 2026-11-30, variant resolution: in the KMP fixture with the toolkit installed (`-Pfixture.android=true -Pmutflow`,
  AGP `9.5.3`, Kotlin `2.4.21`, MutFlow `1.7.1`), `dependencyInsight` selects `jvmApiElements-published` for
  `androidCompileClasspath` and `jvmRuntimeElements-published` for `androidRuntimeClasspath` and
  `androidHostTestRuntimeClasspath`, for `mutflow-annotations` and `mutflow-runtime`. The Android request
  (`org.jetbrains.kotlin.platform.type=androidJvm`, `org.gradle.jvm.environment=android`) is satisfied by the `jvm`
  variant. MutFlow creates mutated compilations only for `jvm` and `iosSimulatorArm64`
  (`kotlinCompilerPluginClasspathJvmMutatedMain`, `...IosSimulatorArm64MutatedMain`); none exists for `android`, and
  `:core:tasks --all` lists only `mutflowJvmTest` and `mutflowNativeTest`. So the gap is the compilation and task, not
  dependency resolution. Reproduce with `./gradlew -Pfixture.android=true -Pmutflow :core:dependencyInsight
  --configuration androidHostTestRuntimeClasspath --dependency mutflow-runtime` after
  `./bootstrap.sh install <copy> --kmp --module :core`.
- 2026-11-30: filed as [anschnapp/mutflow#46](https://github.com/anschnapp/mutflow/issues/46). The final body is self-contained and checked against `v1.7.1`.
- 2026-12-31: still open upstream. No longer blocks MeshLink's ADR 0022 triggers, which now hold through #43; revisit only if the JVM-only mutation target proves insufficient.
