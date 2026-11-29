#!/usr/bin/env python3
"""Build the KMP convention-plugin fixture and record known red states."""

import json
import os
import platform
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/kmp-convention"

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
        if "Resolved Kotlin plugin pin: 2.4.21" not in installer.stdout:
            raise AssertionError(installer.stdout)
        if "module plugins block will be preserved" not in installer.stdout:
            raise AssertionError(installer.stdout)
        core_build = (installed_fixture / "core/build.gradle.kts").read_text()
        if 'id("io.github.anschnapp.mutflow")' in core_build:
            raise AssertionError("Convention module plugins block was edited:\n" + core_build)

        assert "mutation-testing: gated-kmp" in core_build, core_build
        assert 'id("io.github.anschnapp.mutflow") version "1.7.1" apply false' in (
            installed_fixture / "build.gradle.kts"
        ).read_text()
        (installed_fixture / "core/build.gradle.kts").write_text(
            core_build.replace(
                "// Add fully qualified production targets here.",
                'targets.add("fixture.Core")',
            )
        )
        wrapper = installed_fixture / "core/src/mutflowTest/kotlin/fixture/MutationWrapper.kt"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text("""
package fixture

import io.github.anschnapp.mutflow.MutFlow
import kotlin.test.Test
import kotlin.test.assertEquals

class MutationWrapper {
    @Test fun upper() {
        assertEquals("large", MutFlow.underTest { Core().classify(11) })
    }
}
""")
        gradle = [
            str(installed_fixture / "gradlew"), "-p", str(installed_fixture),
            "-Pfixture.android=false", "--configuration-cache",
            "--configuration-cache-problems=fail", "--console=plain",
        ]
        gated_repository = Path(temporary) / "gated-maven"
        run(gradle + [f"-Dmaven.repo.local={gated_repository}", "build", "publishToMavenLocal"])
        publication_files = list((gated_repository / "fixture").glob("core*/**/*.pom"))
        publication_files += list((gated_repository / "fixture").glob("core*/**/*.module"))
        assert publication_files, "No gated-model publication metadata found"
        for metadata in publication_files:
            assert "mutflow" not in metadata.read_text().lower(), metadata
        mutation_command = gradle + ["-Pmutflow", ":core:mutationResults"]
        first_run = run(mutation_command, expect_success=False)
        report_file = installed_fixture / "core/build/reports/mutation-results.json"
        first_report = json.loads(report_file.read_text())
        assert first_report["schemaVersion"] == 3 and first_report["equivalentCount"] == 0
        assert first_report["killed"] > 0 and first_report["survived"] > 0 and first_report["gaps"] == 0
        assert any(
            mutation["originalOperator"] == ">" and mutation["variantOperator"] == ">="
            and mutation["result"] == "Survived"
            for mutation in first_report["mutations"]
        )
        repeated = run(mutation_command, expect_success=False)
        assert "Reusing configuration cache." in repeated.stdout, repeated.stdout
        second_report = json.loads(report_file.read_text())
        first_report.pop("generatedAt")
        second_report.pop("generatedAt")
        assert first_report == second_report
        if "KMP Dependencies Resolution Failure" in first_run.stdout:
            print("Gated probe reported unresolved MutFlow iOS variants; JVM results were produced.")
        report_file.unlink()
        run(gradle + ["-PmutationTest.enabled=true", ":core:mutationResults"], expect_success=False)
        enabled_report = json.loads(report_file.read_text())
        assert enabled_report["killed"] > 0 and enabled_report["survived"] > 0
        assert enabled_report["gaps"] == 0

        platform_tasks = []
        if platform.system() == "Darwin":
            platform_tasks.append(("-Pfixture.android=false", ":core:compileKotlinIosSimulatorArm64"))
        if android_enabled:
            platform_tasks.append(("-Pfixture.android=true", ":core:compileAndroidMain"))
        for android_setting, task in platform_tasks:
            probe = run([
                str(installed_fixture / "gradlew"), "-p", str(installed_fixture),
                android_setting, "-Pmutflow", task, "--console=plain",
            ], expect_success=None)
            print(f"Gated platform probe {task}: exit {probe.returncode}")
            if probe.returncode:
                details = [
                    line for line in probe.stdout.splitlines()
                    if "failed" in line.lower() or "could not" in line.lower()
                    or "unresolved" in line.lower() or "no matching variant" in line.lower()
                ]
                print("\n".join(details[:8]) or probe.stdout[-2000:])

        convention = installed_fixture / "build-logic/src/main/kotlin/fixture.kmp-library.gradle.kts"
        convention.write_text(convention.read_text().replace("    jvm()\n", ""))
        report_file.unlink()
        run(mutation_command, expect_success=False)
        added_jvm_report = json.loads(report_file.read_text())
        assert added_jvm_report["killed"] > 0 and added_jvm_report["survived"] > 0
        assert added_jvm_report["gaps"] == 0

    print("KMP convention fixture build passed.")
    print("Installer convention-plugin state passed: Kotlin catalog resolved and module plugins preserved.")
    print("Installer-gated fixture: killed and surviving mutants reported; configuration cache reused.")


if __name__ == "__main__":
    main()
