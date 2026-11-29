---
Type: upstream-proposal
Status: ready-for-human
Blocked by: 01
---

## Target

`anschnapp/mutflow`, discussion issue. Title: "Discussion: mutation runs for the Android KMP library target's host tests".
Before filing, ticket 01 must record whether the Android KMP target resolves mutflow's `jvm` variant. Put that output in the issue.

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
- Requires `mutflow-annotations`/`runtime` to resolve for the Android target (the jvm variant may be enough; see ticket 01).

## Acceptance tests to propose

- Sample KMP library with `android {}` host tests + Robolectric: the mutation summary has a killed and a surviving mutation.
  The normal `testAndroidHostTest` is unchanged.

## Comments

- Toolkit fixture probe: `-Pfixture.android=true -Pmutflow :core:compileAndroidMain`
  succeeded with MutFlow `1.7.1` while the iOS compile failed on its missing
  annotations variant. This establishes Android main compilation only, not
  Android host-test mutation support or runtime variant resolution.
  Reproduce with `python3 scripts/test-kmp-convention-fixture.py` and an Android SDK.
