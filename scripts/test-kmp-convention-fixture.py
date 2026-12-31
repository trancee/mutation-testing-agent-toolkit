#!/usr/bin/env python3
"""Build the KMP convention-plugin fixture and record known red states."""

import difflib
import json
import os
import platform
import re
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/kmp-convention"
# A mutation run must fail only because mutants survived, not because of execution gaps.
SURVIVOR_FAILURE = (
    re.compile(r"Execution failed for task ':core:mutationResults'"),
    re.compile(r"\| Outcomes \| \d+ killed, [1-9]\d* survived, 0 timed out \|"),
    re.compile(r"\| Execution gaps \| 0 \|"),
    re.compile(r"\| Survived \| <code>Core\.kt:\d+</code> \|"),
)
# Without commonDependencies = false, MutFlow 1.10.0's missing Apple variants break gated iOS compilation.
IOS_GATED_FAILURE = re.compile(
    r"No matching variant of io\.github\.anschnapp\.mutflow:mutflow-[a-z]+:1\.10\.0 was found"
)
# Without the explicit template, MutFlow's dependsOn edges drop iosMain (anschnapp/mutflow#56).
HIERARCHY_WARNING = "Default Kotlin Hierarchy Template Not Applied Correctly"
MISSING_IOS_ACTUAL = re.compile(r"The 'expect' declaration 'fixture\.platformName' .* has no 'actual' declaration")
GATED_COMMON_DEPENDENCIES = "        commonDependencies.set(false)\n"
GATED_HIERARCHY_TEMPLATE = "        applyDefaultHierarchyTemplate()\n"
VOLATILE_FILE_FIELDS = ("size", "sha512", "sha256", "sha1", "md5")
GATED_JVM_TEST_EXCLUDE = 'kotlin.exclude("**/MutationScope.jvm.kt")'
# Without the exclude, the gated jvmTest compiles both the passthrough and the typealias.
MUTATION_SCOPE_REDECLARATION = re.compile(r"Redeclaration:\s+actual (?:typealias|object) MutationScope")
MUTATION_SCOPE_PASSTHROUGH = """package fixture

internal actual object MutationScope {
    actual fun <T> underTest(block: () -> T): T = block()

    actual suspend fun <T> coUnderTest(block: suspend () -> T): T = block()
}
"""
# The shim from .mutation-testing/AGENT-USAGE.md, as the saboteur creates it.
MUTATION_SCOPE_FILES = {
    "commonTest/kotlin/fixture/MutationScope.kt": """package fixture

internal expect object MutationScope {
    fun <T> underTest(block: () -> T): T

    suspend fun <T> coUnderTest(block: suspend () -> T): T
}
""",
    "mutflowTest/kotlin/fixture/MutationScope.mutflow.kt": """package fixture

internal actual typealias MutationScope = io.github.anschnapp.mutflow.MutFlow
""",
    "jvmTest/kotlin/fixture/MutationScope.jvm.kt": MUTATION_SCOPE_PASSTHROUGH,
    "iosTest/kotlin/fixture/MutationScope.iosTest.kt": MUTATION_SCOPE_PASSTHROUGH,
    "androidHostTest/kotlin/fixture/MutationScope.androidHostTest.kt": MUTATION_SCOPE_PASSTHROUGH,
    # Wrapping only LIMIT + 1 leaves the > to >= boundary mutant surviving.
    "commonTest/kotlin/fixture/CoreTest.kt": """package fixture

import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals

class CoreTest {
    @Test
    fun boundary() {
        assertEquals("small", Core().classify(LIMIT))
        assertEquals("large", MutationScope.underTest { Core().classify(LIMIT + 1) })
    }

    @Test
    fun suspendFunction() = runTest {
        assertEquals("large", MutationScope.coUnderTest { Core().delayAndRead(LIMIT + 1) })
    }
}
""",
    # A coroutine-only suite is copied rather than shared: MutFlow 1.10.0 marks a class
    # only when its file calls underTest (anschnapp/mutflow#55).
    "mutflowTest/kotlin/fixture/CoreCoroutineMutation.kt": """package fixture

import io.github.anschnapp.mutflow.MutFlow
import io.github.anschnapp.mutflow.junit.MutFlowTest
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals

@MutFlowTest
class CoreCoroutineMutation {
    @Test
    fun delayedUpper() = runTest {
        assertEquals("large", MutFlow.coUnderTest { Core().delayAndRead(LIMIT + 1) })
    }
}
""",
}

def run(command: list[str], *, expect_success: bool | None = True) -> subprocess.CompletedProcess:
    environment = {key: value for key, value in os.environ.items() if not key.startswith("MUTFLOW_")}
    environment["KOTLIN_NATIVE_IGNORE_DISABLED_TARGETS"] = "true"
    if not environment.get("ANDROID_HOME") and environment.get("ANDROID_SDK_ROOT"):
        environment["ANDROID_HOME"] = environment["ANDROID_SDK_ROOT"]
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=environment,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=600,
    )
    if expect_success is not None and (result.returncode == 0) != expect_success:
        raise AssertionError(
            f"Unexpected exit status {result.returncode}: {' '.join(command)}\n{result.stdout}"
        )
    return result


def publication_metadata(repository: Path) -> dict[str, str]:
    """Return POM and Gradle module metadata without fields that change between builds."""
    metadata = {}
    for path in sorted((repository / "fixture").rglob("*")):
        if path.suffix == ".pom":
            metadata[path.relative_to(repository).as_posix()] = path.read_text()
        elif path.suffix == ".module":
            module = json.loads(path.read_text())
            module.get("createdBy", {}).get("gradle", {}).pop("buildId", None)
            for variant in module.get("variants", []):
                for published_file in variant.get("files", []):
                    for field in VOLATILE_FILE_FIELDS:
                        published_file.pop(field, None)
            metadata[path.relative_to(repository).as_posix()] = json.dumps(module, indent=2, sort_keys=True)
    if not any(name.endswith(".pom") for name in metadata) or not any(name.endswith(".module") for name in metadata):
        raise AssertionError(f"Missing POM or Gradle module metadata under {repository}")
    return metadata


def assert_same_publication(expected: dict[str, str], actual: dict[str, str], label: str) -> None:
    if expected == actual:
        return
    lines = [f"{label}: publication metadata differs from the pre-install publication"]
    for name in sorted(expected.keys() | actual.keys()):
        lines += difflib.unified_diff(
            expected.get(name, "").splitlines(), actual.get(name, "").splitlines(),
            f"pre-install/{name}", f"{label}/{name}", lineterm="",
        )
    raise AssertionError("\n".join(lines))


def mutation_run(command: list[str], report_file: Path) -> tuple[subprocess.CompletedProcess, dict]:
    """Run a mutation task that must fail only because a mutant survives, and return its fresh report."""
    report_file.unlink(missing_ok=True)
    result = run(command, expect_success=False)
    if not all(reason.search(result.stdout) for reason in SURVIVOR_FAILURE):
        raise AssertionError(f"Mutation run failed for an unexpected reason:\n{result.stdout}")
    if not report_file.is_file():
        raise AssertionError(f"Mutation run did not write {report_file}:\n{result.stdout}")
    return result, json.loads(report_file.read_text())


def main() -> None:
    environment = dict(os.environ)
    sdk = environment.get("ANDROID_HOME") or environment.get("ANDROID_SDK_ROOT")
    android_enabled = bool(sdk)
    android_property = f"-Pfixture.android={'true' if android_enabled else 'false'}"
    for enabled in ("false", "true"):
        tasks = run([
            str(FIXTURE / "gradlew"),
            "-p",
            str(FIXTURE),
            f"-Pfixture.android={enabled}",
            ":core:tasks",
            "--all",
            "--console=plain",
        ])
        if "jvmTest - " not in tasks.stdout:
            raise AssertionError(tasks.stdout)
        if ("testAndroidHostTest - " in tasks.stdout) != (enabled == "true"):
            raise AssertionError(tasks.stdout)
    build = run([
        str(FIXTURE / "gradlew"),
        "-p",
        str(FIXTURE),
        android_property,
        "build",
        "--console=plain",
    ])
    if "BUILD SUCCESSFUL" not in build.stdout:
        raise AssertionError(build.stdout)

    with tempfile.TemporaryDirectory(prefix="kmp-convention-install-") as temporary:
        local_repository = Path(temporary) / "maven"
        publish = run([
            str(FIXTURE / "gradlew"),
            "-p",
            str(FIXTURE),
            f"-Dmaven.repo.local={local_repository}",
            android_property,
            "publishToMavenLocal",
            "--console=plain",
        ])
        if "BUILD SUCCESSFUL" not in publish.stdout:
            raise AssertionError(publish.stdout)
        publication = local_repository / "fixture/core/1.0.0"
        pom = publication / "core-1.0.0.pom"
        module = publication / "core-1.0.0.module"
        if not pom.is_file() or not module.is_file():
            raise AssertionError(f"Missing Maven publication files under {publication}")
        module_texts = "\n".join(
            candidate.read_text()
            for candidate in (local_repository / "fixture").glob("core*/**/*.module")
        )
        if "kotlinx-coroutines-core" not in module_texts:
            raise AssertionError("Coroutines dependency missing from published Gradle metadata")
        pre_install_publication = publication_metadata(local_repository)

        installed_fixture = Path(temporary) / "kmp-convention"
        shutil.copytree(FIXTURE, installed_fixture, ignore=shutil.ignore_patterns(".gradle", ".kotlin", "build"))
        installer = run([
            str(ROOT / "bootstrap.sh"),
            "install",
            str(installed_fixture),
            "--kmp",
            "--module",
            ":core",
        ])
        if "Resolved Kotlin plugin pin: 2.5.0" not in installer.stdout:
            raise AssertionError(installer.stdout)
        if "module plugins block will be preserved" not in installer.stdout:
            raise AssertionError(installer.stdout)
        core_build = (installed_fixture / "core/build.gradle.kts").read_text()
        if 'id("io.github.anschnapp.mutflow")' in core_build:
            raise AssertionError("Convention module plugins block was edited:\n" + core_build)

        assert "mutation-testing: gated-kmp" in core_build, core_build
        assert 'id("io.github.anschnapp.mutflow") version "1.10.0" apply false' in (
            installed_fixture / "build.gradle.kts"
        ).read_text()
        (installed_fixture / "core/build.gradle.kts").write_text(
            core_build.replace(
                "// Add fully qualified production targets here.",
                'targets.add("fixture.Core")',
            )
        )
        for relative, content in MUTATION_SCOPE_FILES.items():
            path = installed_fixture / "core/src" / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        gradle_base = [
            str(installed_fixture / "gradlew"), "-p", str(installed_fixture),
            "--configuration-cache", "--configuration-cache-problems=fail", "--console=plain",
        ]
        gradle = gradle_base + ["-Pfixture.android=false"]
        gated_repository = Path(temporary) / "gated-maven"
        run(gradle_base + [android_property, f"-Dmaven.repo.local={gated_repository}", "build", "publishToMavenLocal"])
        assert_same_publication(pre_install_publication, publication_metadata(gated_repository), "gated install")

        ordinary_tests = [":core:jvmTest"]
        if platform.system() == "Darwin":
            ordinary_tests.append(":core:iosSimulatorArm64Test")
        if android_enabled:
            ordinary_tests.append(":core:testAndroidHostTest")
        run(gradle_base + [android_property] + [argument for task in ordinary_tests for argument in (task, "--rerun")])
        print(f"Shared tests passed through the MutationScope passthroughs: {', '.join(ordinary_tests)}.")

        disabled = gradle_base + [android_property, "-Pmutflow=false", "-PmutationTest.enabled=no"]
        for arguments in (["projects"], [":core:tasks", "--all"]):
            output = run(disabled + arguments).stdout
            assert "mutflow" not in output.lower() and "mutationResults" not in output, output
        disabled_repository = Path(temporary) / "disabled-maven"
        run(disabled + [f"-Dmaven.repo.local={disabled_repository}", "publishToMavenLocal"])
        disabled_publication = publication_metadata(disabled_repository)
        assert all("mutflow" not in text.lower() for text in disabled_publication.values()), disabled_publication
        assert_same_publication(pre_install_publication, disabled_publication, "-Pmutflow=false")
        enabled_tasks = run(gradle + ["-Pmutflow=TRUE", ":core:tasks", "--all"]).stdout
        assert "mutationResults" in enabled_tasks, enabled_tasks

        report_file = installed_fixture / "core/build/reports/mutation-results.json"
        # --rerun forces the mutation tests so the repeated run re-executes them from the configuration cache.
        mutation_command = gradle + ["-Pmutflow", ":core:mutflowJvmTest", "--rerun", ":core:mutationResults"]
        first_run, first_report = mutation_run(mutation_command, report_file)
        assert first_report["schemaVersion"] == 3 and first_report["equivalentCount"] == 0
        assert first_report["killed"] > 0 and first_report["survived"] > 0 and first_report["gaps"] == 0
        assert any(
            mutation["originalOperator"] == ">" and mutation["variantOperator"] == ">="
            and mutation["result"] == "Survived"
            for mutation in first_report["mutations"]
        )
        assert "No active MutFlow session" not in first_run.stdout, first_run.stdout
        mutation_results = installed_fixture / "core/build/test-results/mutflowJvmTest"
        for test_class in ("CoreTest", "CoreCoroutineMutation"):
            assert (mutation_results / f"TEST-fixture.{test_class}.xml").is_file(), first_run.stdout
        repeated, second_report = mutation_run(mutation_command, report_file)
        assert "Reusing configuration cache." in repeated.stdout, repeated.stdout
        assert ":core:mutflowJvmTest UP-TO-DATE" not in repeated.stdout, repeated.stdout
        first_report.pop("generatedAt")
        second_report.pop("generatedAt")
        assert first_report == second_report
        for marker in (HIERARCHY_WARNING, "KMP Dependencies Resolution Failure"):
            assert marker not in first_run.stdout, first_run.stdout
        _, enabled_report = mutation_run(gradle + ["-PmutationTest.enabled=TRUE", ":core:mutationResults"], report_file)
        assert enabled_report["killed"] > 0 and enabled_report["survived"] > 0
        assert enabled_report["gaps"] == 0

        probe_command = [str(installed_fixture / "gradlew"), "-p", str(installed_fixture), "--console=plain"]
        ios_probe = probe_command + ["-Pfixture.android=false", "-Pmutflow", ":core:compileKotlinIosSimulatorArm64"]
        if platform.system() == "Darwin":
            run(ios_probe + [":core:compileTestKotlinIosSimulatorArm64"])
            print("Gated iOS probe compiled iosMain and the iosTest MutationScope passthrough.")
        if android_enabled:
            run(probe_command + ["-Pfixture.android=true", "-Pmutflow", ":core:compileAndroidMain", ":core:compileAndroidHostTest"])
            print("Gated Android probe compiled :core:compileAndroidMain and :core:compileAndroidHostTest.")

        # Each generated setting is load-bearing: removing it brings back the failure it prevents.
        core_build_file = installed_fixture / "core/build.gradle.kts"
        installed_core_build = core_build_file.read_text()
        for setting in (GATED_HIERARCHY_TEMPLATE, GATED_COMMON_DEPENDENCIES, GATED_JVM_TEST_EXCLUDE):
            assert installed_core_build.count(setting) == 1, installed_core_build
        core_build_file.write_text(installed_core_build.replace(GATED_HIERARCHY_TEMPLATE, ""))
        without_template = run(probe_command + ["-Pfixture.android=false", "-Pmutflow", ":core:compileKotlinJvm"])
        assert HIERARCHY_WARNING in without_template.stdout, without_template.stdout
        if platform.system() == "Darwin":
            probe = run(ios_probe, expect_success=False)
            if not MISSING_IOS_ACTUAL.search(probe.stdout):
                raise AssertionError(f"Gated iOS probe without the template failed unexpectedly:\n{probe.stdout}")
            core_build_file.write_text(installed_core_build.replace(GATED_COMMON_DEPENDENCIES, ""))
            probe = run(ios_probe, expect_success=False)
            if not IOS_GATED_FAILURE.search(probe.stdout) or "ios_simulator_arm64" not in probe.stdout:
                raise AssertionError(f"Gated iOS probe with common dependencies failed unexpectedly:\n{probe.stdout}")
            print("Gated iOS probe fails without either generated setting, as expected.")
        exclude_line = next(line for line in installed_core_build.splitlines() if GATED_JVM_TEST_EXCLUDE in line)
        core_build_file.write_text(installed_core_build.replace(exclude_line + "\n", ""))
        probe = run(probe_command + ["-Pfixture.android=false", "-Pmutflow", ":core:compileTestKotlinJvm"], expect_success=False)
        if not MUTATION_SCOPE_REDECLARATION.search(probe.stdout):
            raise AssertionError(f"Gated JVM test compile without the exclude failed unexpectedly:\n{probe.stdout}")
        print("Gated JVM test compile fails with a MutationScope redeclaration without the exclude, as expected.")
        core_build_file.write_text(installed_core_build)

        convention = installed_fixture / "build-logic/src/main/kotlin/fixture.kmp-library.gradle.kts"
        convention.write_text(convention.read_text().replace("    jvm()\n", ""))
        _, added_jvm_report = mutation_run(mutation_command, report_file)
        assert added_jvm_report["killed"] > 0 and added_jvm_report["survived"] > 0
        assert added_jvm_report["gaps"] == 0

    print("KMP convention fixture build passed.")
    print("Installer convention-plugin state passed: Kotlin catalog resolved and module plugins preserved.")
    print("Installer-gated fixture: killed and surviving mutants reported; configuration cache reused.")
    print("Shared tests ran through the MutationScope shim; the coroutine-only copy ran under MutFlow.")
    print("Gated publications match the pre-install publication; -Pmutflow=false leaves MutFlow unapplied.")


if __name__ == "__main__":
    main()
