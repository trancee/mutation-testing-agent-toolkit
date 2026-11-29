#!/usr/bin/env python3
"""Build the KMP convention-plugin fixture and record known red states."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/kmp-convention"

EXPECTED_RESULTS = {
    "installer-convention-plugin-pin": "passes ticket 02",
    "configuration-cache-mutation-results": "blocked by ticket 04",
}


def run(command: list[str], *, expect_success: bool = True) -> subprocess.CompletedProcess:
    environment = dict(os.environ)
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
    if (result.returncode == 0) != expect_success:
        raise AssertionError(
            f"Unexpected exit status {result.returncode}: {' '.join(command)}\n{result.stdout}"
        )
    return result


def main() -> None:
    environment = dict(os.environ)
    sdk = environment.get("ANDROID_HOME") or environment.get("ANDROID_SDK_ROOT")
    android_enabled = bool(sdk)
    android_property = f"-Pfixture.android={'true' if android_enabled else 'false'}"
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

    publish = run([
        str(FIXTURE / "gradlew"),
        "-p",
        str(FIXTURE),
        android_property,
        "publishToMavenLocal",
        "--console=plain",
    ])
    if "BUILD SUCCESSFUL" not in publish.stdout:
        raise AssertionError(publish.stdout)
    local_repository = Path(
        environment.get("MAVEN_LOCAL_REPOSITORY",
                        Path.home() / ".m2/repository")
    )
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

    with tempfile.TemporaryDirectory(prefix="kmp-convention-install-") as temporary:
        installed_fixture = Path(temporary) / "kmp-convention"
        shutil.copytree(FIXTURE, installed_fixture)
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

    print("KMP convention fixture build passed.")
    print("Named expected results:")
    for name, status in EXPECTED_RESULTS.items():
        print(f"- {name}: {status}")
    print("Installer convention-plugin state passed: Kotlin catalog resolved and module plugins preserved.")


if __name__ == "__main__":
    main()
