#!/usr/bin/env python3
"""Verify Robolectric mutation reporting in a Kotlin/JVM companion."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/robolectric-jvm"
RUNNER = "src/test/kotlin/ch/trancee/mutation/robolectric/MutFlowRobolectricTestRunner.kt"


def run(command: list[str], *, success: bool = True) -> subprocess.CompletedProcess:
    environment = {key: value for key, value in os.environ.items() if not key.startswith("MUTFLOW_")}
    result = subprocess.run(
        command, cwd=ROOT, env=environment, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, timeout=300,
    )
    if (result.returncode == 0) != success:
        raise AssertionError(f"Unexpected exit {result.returncode}: {command}\n{result.stdout}")
    return result


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="mutflow-robolectric-") as temporary:
        project = Path(temporary) / "fixture"
        shutil.copytree(FIXTURE, project, ignore=shutil.ignore_patterns(".gradle", ".kotlin", "build"))
        install = [str(ROOT / "bootstrap.sh"), "install", str(project), "--junit4", "--robolectric"]
        run(install)
        assert (project / RUNNER).read_bytes() == (
            ROOT / ".mutation-testing/templates/MutFlowRobolectricTestRunner.kt"
        ).read_bytes()
        manifest = json.loads((project / ".mutation-testing/manifest.json").read_text())
        assert RUNNER in manifest["managedFiles"], manifest
        run(install)

        gradle = ["gradle", "-p", str(project), "--console=plain"]
        run(gradle + ["test", "--tests", "fixture.RegularDecisionTest"])
        xml = ET.parse(project / "build/test-results/test/TEST-fixture.RegularDecisionTest.xml").getroot()
        assert xml.attrib["tests"] == "1" and xml.attrib["failures"] == "0", xml.attrib

        result = run(
            gradle + ["-PmutationTest.includes=fixture.MutationDecisionTest", "mutationResults"],
            success=False,
        )
        report = json.loads((project / "build/reports/mutation-results.json").read_text())
        assert report["schemaVersion"] == 3 and report["equivalentCount"] == 0, report
        assert report["killed"] > 0 and report["survived"] > 0 and report["gaps"] == 0, report
        assert any(
            mutation["result"] == "Killed" and
            mutation["killedByTest"] == "fixture.MutationDecisionTest::allowedPort"
            for mutation in report["mutations"]
        ), report
        assert "Mutation run failed or was incomplete" in result.stdout, result.stdout

        run(gradle + ["test", "--tests", "fixture.MissingSettingsTest"], success=False)
        xml = (project / "build/test-results/test/TEST-fixture.MissingSettingsTest.xml").read_text()
        assert "requires @MutFlowTest(wrapTestMethods = true)" in xml, xml

        run(gradle + ["test", "--tests", "fixture.MultipleSdkTest"], success=False)
        xml = (project / "build/test-results/test/TEST-fixture.MultipleSdkTest.xml").read_text()
        assert "supports one Robolectric SDK variant per test method" in xml, xml

        run(
            gradle + ["-PmutationTest.includes=fixture.BudgetDecisionTest", "mutationResults"],
            success=False,
        )
        budget = json.loads((project / "build/reports/mutation-results.json").read_text())
        assert budget["timedOut"] > 0 and budget["gaps"] == 0, budget
        print("Robolectric JVM companion: regular test, mutation outcomes, runner guard, and budget passed.")


if __name__ == "__main__":
    main()
