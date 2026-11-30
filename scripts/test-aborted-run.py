#!/usr/bin/env python3
"""Reproduce a MutFlow worker abort in the gated KMP fixture."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/kmp-convention"


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="mutflow-abort-") as temporary:
        project = Path(temporary) / "fixture"
        shutil.copytree(FIXTURE, project, ignore=shutil.ignore_patterns(".gradle", ".kotlin", "build"))
        subprocess.run(
            [str(ROOT / "bootstrap.sh"), "install", str(project), "--kmp", "--module", ":core"],
            cwd=ROOT, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120,
        )
        build = project / "core/build.gradle.kts"
        build.write_text(build.read_text().replace(
            "// Add fully qualified production targets here.",
            'targets.add("fixture.HangTarget")',
        ))
        environment = {key: value for key, value in os.environ.items() if not key.startswith("MUTFLOW_")}
        workflow_summary = project / "workflow-summary.md"
        workflow_summary.write_text("")
        environment.update({
            "KOTLIN_NATIVE_IGNORE_DISABLED_TARGETS": "true",
            "MUTFLOW_TEST_BUDGET_FACTOR": "1",
            "MUTFLOW_TEST_BUDGET_SLACK_MS": "1000",
            "MUTFLOW_TEST_BUDGET_GRACE_MS": "1000",
            "GITHUB_ACTIONS": "true",
            "GITHUB_STEP_SUMMARY": str(workflow_summary),
        })
        command = [
            str(project / "gradlew"), "-p", str(project), "-Pfixture.android=false",
            "-Pfixture.hang=true", "-Pmutflow", "--configuration-cache",
            "--configuration-cache-problems=fail", ":core:mutationResults", "--console=plain",
        ]
        for attempt in range(2):
            result = subprocess.run(
                command, cwd=ROOT, env=environment, text=True, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, timeout=300,
            )
            assert result.returncode != 0, result.stdout
            # MutFlow prints ABORT and exits at once; Gradle can drop that final output event, so the
            # report must then infer the abort from the unfinished session instead.
            abort_captured = "[mutflow] ABORT:" in result.stdout
            if attempt:
                assert "Reusing configuration cache." in result.stdout, result.stdout
            report_file = project / "core/build/reports/mutation-results.json"
            assert report_file.is_file(), f"Missing abort report.\n{result.stdout}"
            report = json.loads(report_file.read_text())
            assert report["schemaVersion"] == 3 and report["equivalentCount"] == 0, report
            assert report["mutationScore"] is None, report
            aborted = [gap for gap in report["executionGaps"] if gap["type"] == "ABORTED"]
            assert len(aborted) == 1, report
            if not abort_captured:
                assert "not captured" in aborted[0]["reason"], report
                print(f"Attempt {attempt + 1}: ABORT line lost; the report inferred the abort.")
            stale = [gap["mutation"] for gap in report["executionGaps"] if gap["type"] == "STALE_EQUIVALENT"]
            if attempt:
                # Recovery applies module-scoped review entries: a timed-out match is stale,
                # another module's entry is ignored, and an unobserved file is only listed.
                assert stale == [aborted[0]["mutation"]], report
                assert report["unmatchedEquivalents"] == [unobserved], report
            else:
                assert stale == [] and "unmatchedEquivalents" not in report, report
            assert aborted[0]["mutation"], report
            assert bool(aborted[0]["test"]) == abort_captured, report
            assert aborted[0]["testClass"] == "fixture.HangTest", report
            assert aborted[0]["remainingUntested"] == 0, report
            # HangTest finished these runs before the hang; MutFlow never printed their summary.
            recovered = sorted(
                (mutation["originalOperator"], mutation["variantOperator"], mutation["result"])
                for mutation in report["mutations"]
                if mutation["testClass"] == "fixture.HangTest" and not mutation.get("abortedRun")
            )
            assert recovered == [
                ("0", "-1", "Survived"), ("0", "1", "Killed"), (">", "<", "Killed"), (">", ">=", "Survived"),
            ], report
            assert report["killed"] == 3 and report["survived"] == 2, report
            assert any(
                mutation["result"] == "Killed" and mutation["testClass"] == "fixture.BeforeAbortTest"
                and mutation["killedByTests"] == ["fixture.BeforeAbortTest::nonempty()"]
                for mutation in report["mutations"]
            ), report
            assert any(
                mutation.get("abortedRun") and mutation["result"] == "TimedOut"
                and mutation["sourceLocation"].startswith("HangTarget.kt:")
                for mutation in report["mutations"]
            ), report
            log = project / "core/build/test-results/mutation-output/mutflowJvmTest.log"
            assert ("[mutflow] ABORT:" in log.read_text()) == abort_captured, log
            if attempt == 0:
                with log.open("a") as stream:
                    stream.write("stale-output-sentinel\n")
                unobserved = "(Missing.kt:1) > → >="
                review = {"reason": "reviewed", "reviewedBy": "fixture owner", "date": "2026-11-29"}
                equivalents = project / ".mutation-testing/equivalents.json"
                equivalents.parent.mkdir(exist_ok=True)
                equivalents.write_text(json.dumps([
                    {"mutation": aborted[0]["mutation"], "module": ":core", **review},
                    {"mutation": aborted[0]["mutation"].replace(":", ":9", 1), "module": ":other", **review},
                    {"mutation": unobserved, **review},
                ]), encoding="utf-8")
            else:
                assert "stale-output-sentinel" not in log.read_text()
        assert workflow_summary.read_text().count("## Mutation testing results") == 2
        print("Aborted KMP mutation run produced a current incomplete report.")


if __name__ == "__main__":
    main()
