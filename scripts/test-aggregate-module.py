#!/usr/bin/env python3
"""Test bootstrap.sh aggregate: preflight, ownership, and the gated Gradle module."""

import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/kmp-convention"
BOOTSTRAP = ROOT / "bootstrap.sh"
COROUTINES = "org.jetbrains.kotlinx:kotlinx-coroutines-{}:1.11.0"
BASE_ARGUMENTS = [
    "--modules", ":core",
    "--main-dependency", COROUTINES.format("core"),
    "--test-dependency", COROUTINES.format("test"),
]
LEGACY_GATE = """    providers.gradleProperty("mutflow").isPresent ||
        providers.gradleProperty("mutationTest.enabled").map(String::toBooleanStrict).getOrElse(false)
"""
CURRENT_SETTINGS_GATE = """    providers.gradleProperty("mutflow").map { it.isEmpty() || it.equals("true", ignoreCase = true) }
        .getOrElse(false) ||
        providers.gradleProperty("mutationTest.enabled").map { it.equals("true", ignoreCase = true) }
            .getOrElse(false)
"""
CURRENT_MODULE_GATE = "val mutationTestingEnabled =\n" + CURRENT_SETTINGS_GATE
LEGACY_MODULE_GATE = "val mutationTestingEnabled =\n" + LEGACY_GATE
MUTATION_SCOPE_PASSTHROUGH = """package fixture

internal actual object MutationScope {
    actual fun <T> underTest(block: () -> T): T = block()

    actual suspend fun <T> coUnderTest(block: suspend () -> T): T = block()
}
"""
# The library side of the shim from .mutation-testing/AGENT-USAGE.md; :core has no gated block here.
MUTATION_SCOPE_FILES = {
    "commonTest/kotlin/fixture/MutationScope.kt": """package fixture

internal expect object MutationScope {
    fun <T> underTest(block: () -> T): T

    suspend fun <T> coUnderTest(block: suspend () -> T): T
}
""",
    "jvmTest/kotlin/fixture/MutationScope.jvm.kt": MUTATION_SCOPE_PASSTHROUGH,
    "iosTest/kotlin/fixture/MutationScope.iosTest.kt": MUTATION_SCOPE_PASSTHROUGH,
    # Wrapping only LIMIT + 1 leaves the > to >= boundary mutant surviving.
    "commonTest/kotlin/fixture/CoreTest.kt": """package fixture

import kotlin.test.Test
import kotlin.test.assertEquals

class CoreTest {
    @Test
    fun boundary() {
        assertEquals("small", Core().classify(LIMIT))
        assertEquals("large", MutationScope.underTest { Core().classify(LIMIT + 1) })
    }
}
""",
}
GENERATED_SCOPE = "mutation/build/generated/mutationScope/kotlin/fixture/MutationScope.mutflow.kt"


def tutorial_wrapper() -> str:
    """Use the documented wrapper so the tutorial's aggregate step stays executable."""
    tutorial = (ROOT / "docs/tutorials/kmp-jvm-mutation-test.md").read_text()
    blocks = re.findall(r"```kotlin\n(.*?)```", tutorial, re.DOTALL)
    wrapper = blocks[6]
    assert "class MutationWrapper" in wrapper, wrapper
    return wrapper


def run(command: list[str], *, expect_success: bool | None = True) -> subprocess.CompletedProcess:
    environment = {key: value for key, value in os.environ.items() if not key.startswith("MUTFLOW_")}
    environment["KOTLIN_NATIVE_IGNORE_DISABLED_TARGETS"] = "true"
    result = subprocess.run(
        command, cwd=ROOT, env=environment, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900,
    )
    if expect_success is not None and (result.returncode == 0) != expect_success:
        raise AssertionError(f"Unexpected exit status {result.returncode}: {' '.join(command)}\n{result.stdout}")
    return result


def copy_fixture(parent: Path, name: str) -> Path:
    target = parent / name
    shutil.copytree(FIXTURE, target, ignore=shutil.ignore_patterns(".gradle", ".kotlin", "build"))
    return target


def aggregate(project: Path, *arguments: str, expect_success: bool | None = True) -> subprocess.CompletedProcess:
    return run([str(BOOTSTRAP), "aggregate", str(project), *arguments], expect_success=expect_success)


def snapshot(project: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(project)): path.read_bytes()
        for path in sorted(project.rglob("*")) if path.is_file()
    }


def test_preflight(parent: Path) -> None:
    project = copy_fixture(parent, "preflight")
    before = snapshot(project)
    rejected = {
        "bad path": ["--modules", "core"],
        "reserved": ["--modules", ":core,:mutation"],
        "duplicate": ["--modules", ":core,:core"],
        "missing module": ["--modules", ":absent"],
        "foreign actual owner": ["--modules", ":core", "--jvm-actuals", ":other:androidMain"],
        "common actual": ["--modules", ":core", "--jvm-actuals", ":core:commonMain"],
        "missing actual": ["--modules", ":core", "--jvm-actuals", ":core:linuxX64Main"],
        "generated escape": ["--modules", ":core", "--generated-sources", ":core:gen=../outside"],
        "generated missing dir": ["--modules", ":core", "--generated-sources", ":core:gen"],
        "native literal": ["--modules", ":core", "--native-lib-path", 'lib"; evil()'],
        "native producer without dir": ["--modules", ":core", "--native-lib-path", ":core:buildNative"],
        "native producer without task": ["--modules", ":core", "--native-lib-path", ":core=lib"],
        "native producer bad task": ["--modules", ":core", "--native-lib-path", ":core:build-$x=lib"],
        "test module outside modules": ["--modules", ":core", "--test-modules", ":other"],
        "test module duplicate": ["--modules", ":core", "--test-modules", ":core,:core"],
        "dependency expression": ["--modules", ":core", "--main-dependency", "project(\":core\")"],
        "kotlin version": ["--modules", ":core", "--kotlin-version", "2.5.0\"x"],
    }
    for label, arguments in rejected.items():
        result = aggregate(project, *arguments, expect_success=False)
        assert result.stdout.startswith("Error:") or "error:" in result.stdout, (label, result.stdout)
    preview = aggregate(project, *BASE_ARGUMENTS, "--jvm-actuals", ":core:androidMain", "--print-snippet")
    assert "Print-only aggregate preview" in preview.stdout and 'include(":mutation")' in preview.stdout
    assert 'rootDir.resolve("core/src/androidMain/kotlin")' in preview.stdout
    assert 'rootDir.resolve("core/src/commonTest/kotlin")' in preview.stdout and "dependsOn(\":" not in preview.stdout
    selected = aggregate(
        project, *BASE_ARGUMENTS, "--print-snippet",
        "--native-lib-path", ":core:buildNative=core/build/native,/opt/lib",
    )
    assert 'dependsOn(":core:buildNative")' in selected.stdout, selected.stdout
    assert 'rootDir.resolve("core/build/native").path, "/opt/lib"' in selected.stdout, selected.stdout
    assert snapshot(project) == before, "validation or preview changed files"

    settings = project / "settings.gradle.kts"
    settings.write_text(settings.read_text() + 'include(":mutation")\n')
    result = aggregate(project, *BASE_ARGUMENTS, expect_success=False)
    assert "outside the managed block" in result.stdout, result.stdout
    settings.write_text(before["settings.gradle.kts"].decode())

    foreign = project / "mutation/build.gradle.kts"
    foreign.parent.mkdir()
    foreign.write_text("plugins {\n}\n")
    result = aggregate(project, *BASE_ARGUMENTS, expect_success=False)
    assert "was not generated by bootstrap.sh aggregate" in result.stdout, result.stdout
    shutil.rmtree(foreign.parent)

    (project / "build.gradle.kts").rename(project / "build.gradle")
    result = aggregate(project, *BASE_ARGUMENTS, expect_success=False)
    assert "preflight failed" in result.stdout, result.stdout
    assert not (project / "mutation").exists(), "failed preflight left the module behind"
    assert settings.read_bytes() == before["settings.gradle.kts"]


def test_catalog_alias(parent: Path) -> None:
    """The installer adds the Kotlin catalog alias after rendering; the first run must already use it."""
    project = copy_fixture(parent, "catalog-alias")
    settings = project / "settings.gradle.kts"
    catalogs = """    versionCatalogs {
        create("libs") {
            from(files("build-logic/gradle/libs.versions.toml"))
        }
    }
"""
    assert catalogs in settings.read_text()
    # Like MeshLink: the root catalog is the only catalog source and has no Kotlin plugin alias yet.
    settings.write_text(settings.read_text().replace(catalogs, ""))
    (project / "gradle/libs.versions.toml").write_text('[versions]\nkotlin = "2.5.0"\n\n[plugins]\n')
    aggregate(project, *BASE_ARGUMENTS)
    catalog = (project / "gradle/libs.versions.toml").read_text()
    assert 'id = "org.jetbrains.kotlin.multiplatform"' in catalog, catalog
    module_build = project / "mutation/build.gradle.kts"
    first = module_build.read_text()
    assert "alias(libs.plugins.kotlin.multiplatform)" in first, first
    assert 'id("org.jetbrains.kotlin.multiplatform")' not in first, first
    aggregate(project, *BASE_ARGUMENTS)
    assert module_build.read_text() == first, "a rerun changed the module rendered by the first run"


def test_gradle(parent: Path) -> None:
    project = copy_fixture(parent, "aggregate")
    actual = project / "core/src/androidMain/kotlin/fixture/Platform.android.kt"
    actual.write_text("package fixture\n\nimport android.os.Build\n\nactual fun platformName(): String = Build.MODEL\n")
    for relative, content in MUTATION_SCOPE_FILES.items():
        target = project / "core/src" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    core_build = project / "core/build.gradle.kts"
    core_build.write_text(core_build.read_text() + """
val generateBuildConfig by tasks.registering {
    val output = layout.buildDirectory.dir("generated/buildConfig")
    outputs.dir(output)
    doLast {
        val file = output.get().file("fixture/BuildConfig.kt").asFile
        file.parentFile.mkdirs()
        file.writeText("package fixture\\n\\nobject BuildConfig { const val VERSION = \\"1.0.0\\" }\\n")
    }
}

val buildNativeStub by tasks.registering {
    val output = layout.buildDirectory.dir("native-stub")
    outputs.dir(output)
    doLast { output.get().file("README").asFile.writeText("native stub") }
}
""")
    extra = project / "extra"
    (extra / "src/commonMain/kotlin/extra").mkdir(parents=True)
    (extra / "src/commonTest/kotlin/fixture").mkdir(parents=True)
    (extra / "build.gradle.kts").write_text((project / "core/build.gradle.kts").read_text().split("val generateBuildConfig")[0])
    (extra / "src/commonMain/kotlin/extra/Extra.kt").write_text("package extra\n\nobject Extra { const val NAME = \"extra\" }\n")
    # Redeclares :core's test class, as MeshLink's generated spec vectors did, so merging both commonTest dirs fails.
    (extra / "src/commonTest/kotlin/fixture/CoreTest.kt").write_text(
        "package fixture\n\nimport extra.Extra\nimport kotlin.test.Test\nimport kotlin.test.assertEquals\n\n"
        "class CoreTest {\n    @Test fun extra() = assertEquals(\"extra\", Extra.NAME)\n}\n"
    )
    settings = project / "settings.gradle.kts"
    settings.write_text(settings.read_text() + 'include(":extra")\n')
    arguments = [
        "--modules", ":core,:extra", *BASE_ARGUMENTS[2:],
        "--test-modules", ":core",
        "--jvm-actuals", ":core:androidMain",
        "--generated-sources", ":core:generateBuildConfig=build/generated/buildConfig",
        "--native-lib-path", ":core:buildNativeStub=core/build/native-stub",
    ]
    aggregate(project, *arguments)
    module_build = project / "mutation/build.gradle.kts"
    module_build.write_text(module_build.read_text().replace(
        "// Add fully qualified production targets here.", 'targets.add("fixture.Core")'
    ))
    tests = project / "mutation/src/mutflowTest/kotlin/fixture"
    tests.mkdir(parents=True)
    (tests / "MutationWrapper.kt").write_text(tutorial_wrapper())
    (tests / "GeneratedSourceTest.kt").write_text("""package fixture

import kotlin.test.Test
import kotlin.test.assertEquals

class GeneratedSourceTest {
    @Test fun generated() = assertEquals("1.0.0", BuildConfig.VERSION)
}
""")
    customized = module_build.read_text()
    assert '"extra/src/commonMain/kotlin"' in customized and "extra/src/commonTest" not in customized, customized
    aggregate(project, *arguments)
    assert module_build.read_text() == customized, "regeneration changed the managed or user-owned content"
    assert (project / "settings.gradle.kts").read_text().count("aggregate-include begin") == 1

    settings = project / "settings.gradle.kts"
    current_settings = settings.read_text()
    legacy_settings = current_settings.replace(CURRENT_SETTINGS_GATE, LEGACY_GATE)
    legacy_module = customized.replace(CURRENT_MODULE_GATE, LEGACY_MODULE_GATE)
    assert legacy_settings != current_settings and legacy_module != customized
    settings.write_text(legacy_settings)
    module_build.write_text(legacy_module)
    migrated = aggregate(project, *arguments)
    assert "Updated the gated KMP predicate" in migrated.stdout, migrated.stdout
    assert settings.read_text() == current_settings and module_build.read_text() == customized

    edited = customized.replace("    jvm()\n", "    jvm() // edited\n", 1)
    module_build.write_text(edited)
    result = aggregate(project, *arguments, expect_success=False)
    assert "managed region" in result.stdout and module_build.read_text() == edited, result.stdout
    module_build.write_text(customized)

    gradle = [
        str(project / "gradlew"), "-p", str(project), "-Pfixture.android=false",
        "--configuration-cache", "--configuration-cache-problems=fail", "--console=plain",
    ]
    ordinary = run(gradle + ["-q", "projects"])
    assert "':core'" in ordinary.stdout and "Project ':mutation'" not in ordinary.stdout, ordinary.stdout
    disabled = run(gradle + ["-Pmutflow=false", "-PmutationTest.enabled=no", "-q", "projects"])
    assert "Project ':mutation'" not in disabled.stdout, disabled.stdout
    enabled = run(gradle + ["-PmutationTest.enabled=TRUE", "-q", "projects"])
    assert "Project ':mutation'" in enabled.stdout, enabled.stdout
    repository = parent / "maven"
    run(gradle + [f"-Dmaven.repo.local={repository}", "build", "publishToMavenLocal"])
    published = sorted(path.relative_to(repository).as_posix() for path in repository.rglob("*.pom"))
    assert published and not any("mutation" in path for path in published), published
    assert all("mutflow" not in path.read_text().lower() for path in repository.rglob("*.pom"))

    mutation_command = gradle + ["-Pmutflow", ":mutation:mutationResults"]
    incompatible = run(mutation_command, expect_success=False)
    assert "--jvm-actuals :core:androidMain" in incompatible.stdout, incompatible.stdout
    assert "imports android.os.Build" in incompatible.stdout, incompatible.stdout

    actual.write_text('package fixture\n\nactual fun platformName(): String = System.getProperty("java.vm.name")\n')
    results = project / "mutation/build/test-results/mutflowJvmTest"
    module_relative = [
        value.replace("=core/build/native-stub", "=build/native-stub") for value in arguments
    ]
    aggregate(project, *module_relative)
    missing_native = run(mutation_command, expect_success=False)
    root_directory = project.resolve()
    assert f"--native-lib-path directory not found: {root_directory / 'build/native-stub'}" in missing_native.stdout, \
        missing_native.stdout
    assert f"root directory {root_directory}" in missing_native.stdout, missing_native.stdout
    assert "> Task :core:buildNativeStub" in missing_native.stdout, missing_native.stdout
    assert not list(results.glob("TEST-*.xml")), "tests ran although the native library directory was missing"
    aggregate(project, *arguments)
    assert module_build.read_text() == customized, "restoring the native library path changed the module"

    first = run(mutation_command, expect_success=False)
    report_file = project / "mutation/build/reports/mutation-results.json"
    report = json.loads(report_file.read_text())
    assert report["schemaVersion"] == 3 and report["gaps"] == 0, report
    assert report["mutationsEvaluated"] > 0 and report["killed"] > 0 and report["survived"] > 0, report
    assert (results / "TEST-fixture.CoreTest.xml").is_file(), "commonTest sources were not aggregated"
    assert "> Task :core:buildNativeStub" in first.stdout, "the --native-lib-path producer did not run"
    assert (results / "TEST-fixture.GeneratedSourceTest.xml").is_file(), first.stdout
    assert 'name="upper()"' in (results / "TEST-fixture.MutationWrapper.xml").read_text(), first.stdout
    assert "No active MutFlow session" not in first.stdout, first.stdout
    assert any(
        mutation["originalOperator"] == ">" and mutation["variantOperator"] == ">="
        and mutation["result"] == "Survived"
        for mutation in report["mutations"]
    ), report
    generated_scope = project / GENERATED_SCOPE
    assert generated_scope.read_text().endswith(
        "package fixture\n\ninternal actual typealias MutationScope = io.github.anschnapp.mutflow.MutFlow\n"
    ), generated_scope.read_text()
    repeated = run(mutation_command, expect_success=False)
    assert "Reusing configuration cache." in repeated.stdout, repeated.stdout

    generate_scope = gradle + ["-Pmutflow", ":mutation:generateAggregateMutationScope"]
    duplicate = project / "core/src/commonTest/kotlin/fixture/MutationScopeCopy.kt"
    duplicate.write_text(MUTATION_SCOPE_FILES["commonTest/kotlin/fixture/MutationScope.kt"])
    rejected = run(generate_scope, expect_success=False)
    assert "declare MutationScope more than once" in rejected.stdout and "--test-modules" in rejected.stdout, rejected.stdout
    assert "MutationScopeCopy.kt" in rejected.stdout, rejected.stdout
    duplicate.unlink()
    user_scope = tests / "MutationScope.user.kt"
    user_scope.write_text("package fixture\n\ninternal actual typealias MutationScope = io.github.anschnapp.mutflow.MutFlow\n")
    run(gradle + ["-Pmutflow", ":mutation:compileTestKotlinJvm"])
    assert not generated_scope.exists(), "the generated typealias duplicates the user's actual"


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="aggregate-module-") as temporary:
        parent = Path(temporary)
        test_preflight(parent)
        test_catalog_alias(parent)
        print("Aggregate preflight, preview, ownership, rollback, and catalog alias checks passed.")
        if "--skip-gradle" in sys.argv[1:]:
            return
        test_gradle(parent)
    print("Aggregate Gradle module passed: gated include, unpublished, JVM diagnostics, generated sources, report.")


if __name__ == "__main__":
    main()
