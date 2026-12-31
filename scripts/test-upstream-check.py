#!/usr/bin/env python3
"""Deterministic tests for release filtering and upstream drift detection."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location("upstream", Path(__file__).with_name("check-upstream.py"))
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


class UpstreamCheckTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="upstream-check-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.write("sample/build.gradle.kts", """
plugins {
    kotlin("jvm") version "2.4.21"
    id("io.github.anschnapp.mutflow") version "1.7.1"
}
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter-api:6.1.3")
    testImplementation("io.github.anschnapp.mutflow:mutflow-junit4:1.7.1")
    testImplementation("junit:junit:4.13.2")
}
""")
        self.write(".mutation-testing/mutation-results-src/build.gradle.kts", """
plugins { kotlin("plugin.serialization") version "2.4.21" }
dependencies { implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.13.0") }
""")
        self.write("sample/buildSrc/build.gradle.kts",
                   (self.root / ".mutation-testing/mutation-results-src/build.gradle.kts").read_text())
        self.write("fixtures/robolectric-jvm/build.gradle.kts",
                   'testImplementation("org.robolectric:robolectric:4.18.1")\n')
        self.write(".mutation-testing/bootstrap-mutation-testing.sh",
                   'REQUIRED_KOTLIN_VERSION="2.4.21"\nREQUIRED_MUTFLOW_VERSION="1.7.1"\n'
                   '# mutflow preflight pin: 1\\.7\\.1\n')
        for path in [".github/workflows/ci.yml", "scripts/test-bootstrap-copilot.sh",
                     "scripts/test-mutflow-integration.py"]:
            self.write(path, "")
        (self.root / "docs").mkdir()
        self.compiler = "2.4.21"
        self.status = "identical"
        self.changed_files = []
        self.review_status = "identical"
        self.review_files = []
        self.latest_mutflow = "1.7.1"
        self.other_mutflow_versions = []
        self.latest_mutflow_junit4 = "1.7.1"
        self.latest_junit4 = "4.13.2"
        self.latest_serialization = "1.13.0"
        self.latest_robolectric = "4.18.1"
        self.runner_source = """class MutFlowRun(private val testClass: Class<*>) {
    val wrapTestMethods: Boolean = true
    fun wrap(inner: Statement): Statement = inner
    fun budget(testId: String, inner: Statement): Statement = inner
    fun run(notifier: RunNotifier, runOnce: (RunNotifier) -> Unit) {}
}"""
        self.changelog = "## [1.8.0]\n### Added\n- An unrelated improvement.\n"

    def write(self, path, text):
        destination = self.root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text)

    def fetch(self, url):
        if url.endswith("maven-metadata.xml"):
            versions = {
                "mutflow-gradle-plugin": [self.latest_mutflow, *self.other_mutflow_versions, "1.7.1-RC1"],
                "mutflow-junit4": [self.latest_mutflow_junit4, "1.7.1-RC1"],
                "kotlin-gradle-plugin": ["2.4.21", "2.5.0-Beta1"],
                "junit-jupiter-api": ["6.1.3", "6.2.0-M1"],
                "junit/junit": [self.latest_junit4, "4.14-Beta1"],
                "kotlinx-serialization-json": [self.latest_serialization, "1.13.0-RC"],
                "robolectric": [self.latest_robolectric, "4.19-beta-1"],
            }
            values = next(values for key, values in versions.items() if key in url)
            return "<metadata><versioning><versions>" + "".join(
                f"<version>{value}</version>" for value in values
            ) + "</versions></versioning></metadata>"
        if url.endswith("gradle.properties"):
            return f"kotlinVersion={self.compiler}\n"
        if url.endswith("/CHANGELOG.md"):
            return self.changelog
        if url.endswith("/MutFlowRun.kt"):
            return self.runner_source
        if "/compare/reviewed-sha..." in url:
            return json.dumps({
                "status": self.review_status,
                "html_url": "https://example.test/compare-since-review",
                "files": self.review_files,
            })
        return json.dumps({
            "status": self.status,
            "html_url": "https://example.test/compare",
            "base_commit": {"sha": "release-sha"},
            "files": self.changed_files,
        })

    def check(self):
        output = io.StringIO()
        with patch.object(CHECKER, "ROOT", self.root), patch.object(CHECKER, "fetch", self.fetch), \
                patch("sys.argv", ["check-upstream.py"]), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            CHECKER.main()
        return output.getvalue()

    def test_prereleases_are_ignored(self):
        self.check()

    def test_validated_mutflow_kotlin_patch_mismatch_passes(self):
        self.compiler = "2.4.20"
        self.latest_mutflow = "1.7.0"
        self.latest_mutflow_junit4 = "1.7.0"
        sample = (self.root / "sample/build.gradle.kts").read_text()
        self.write("sample/build.gradle.kts", sample.replace("1.7.1", "1.7.0"))
        bootstrap = (self.root / ".mutation-testing/bootstrap-mutation-testing.sh").read_text()
        self.write(
            ".mutation-testing/bootstrap-mutation-testing.sh",
            bootstrap.replace(r"1\.7\.1", r"1\.7\.0").replace('"1.7.1"', '"1.7.0"'),
        )
        self.check()

    def test_new_stable_junit4_release_requires_review(self):
        self.latest_junit4 = "4.14"
        with self.assertRaises(SystemExit):
            self.check()

    def test_new_stable_mutflow_junit4_release_requires_review(self):
        self.latest_mutflow_junit4 = "1.8.0"
        with self.assertRaises(SystemExit):
            self.check()

    def test_new_stable_serialization_release_requires_review(self):
        self.latest_serialization = "1.14.0"
        with self.assertRaises(SystemExit):
            self.check()

    def test_new_stable_robolectric_release_requires_review(self):
        self.latest_robolectric = "4.19"
        with self.assertRaises(SystemExit):
            self.check()

    def test_changed_mutflow_runner_signature_requires_review(self):
        self.runner_source = self.runner_source.replace(
            "fun budget(testId: String, inner: Statement)",
            "fun budget(inner: Statement)",
        )
        errors = io.StringIO()
        with patch.object(CHECKER, "ROOT", self.root), patch.object(CHECKER, "fetch", self.fetch), \
                patch("sys.argv", ["check-upstream.py"]), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
            with self.assertRaises(SystemExit):
                CHECKER.main()
        self.assertIn("MutFlowRun budget signature changed", errors.getvalue())

    def test_new_stable_release_requires_review(self):
        self.latest_mutflow = "1.8.0"
        with self.assertRaises(SystemExit) as failure:
            self.check()
        self.assertEqual(1, failure.exception.code)

    def test_new_release_surfaces_capability_changes_in_monitor_output(self):
        self.latest_mutflow = "1.9.0"
        self.other_mutflow_versions = ["1.8.0"]
        self.changelog = """# Changelog
## [1.9.0]
### Added
- Support suspend functions. (#22)
## [1.8.0]
- Improve iOS variants and wrapTestMethods. (#23)
## [1.7.1]
- Old Android change.
"""
        output = io.StringIO()
        with patch.object(CHECKER, "ROOT", self.root), patch.object(CHECKER, "fetch", self.fetch), \
                patch("sys.argv", ["check-upstream.py"]), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                CHECKER.main()
        text = output.getvalue()
        self.assertIn("Capability changes to review", text)
        self.assertIn("v1.9.0 [suspend, #22]", text)
        self.assertIn("v1.8.0 [ios, wrapTestMethods, #23]", text)
        self.assertNotIn("Old Android change", text)
        self.assertIn("/v1.9.0/CHANGELOG.md", text)

    def test_missing_release_section_and_other_drift_are_reported_together(self):
        self.latest_mutflow = "1.8.0"
        self.changelog = "## [1.7.1]\n- Old suspend change.\n"
        self.compiler = "2.4.22"
        errors = io.StringIO()
        with patch.object(CHECKER, "ROOT", self.root), patch.object(CHECKER, "fetch", self.fetch), \
                patch("sys.argv", ["check-upstream.py"]), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
            with self.assertRaises(SystemExit) as failure:
                CHECKER.main()
        self.assertEqual(1, failure.exception.code)
        self.assertIn("lacks release sections for: 1.8.0", errors.getvalue())
        self.assertIn("built against Kotlin 2.4.22", errors.getvalue())

    def test_every_tracked_capability_is_watched(self):
        # One line per readiness proposal (U1-U7) plus the probe lines a reviewer found missed.
        expected = {
            "- Opt out of commonMain dependency wiring for unsupported KMP targets.": ["kmp"],
            "- Add underTest support for coroutine tests via runTest.": ["runTest", "coroutine"],
            "- Resume remaining mutants after a hung test aborts.": ["resume", "abort", "hang"],
            "- Configure per-mutation exclusions in the Gradle DSL.": ["exclude"],
            "- Instrument androidTarget() and androidUnitTest compilations.": ["android"],
            "- Include Cucumber and KSP generated tests via wrapTestMethods.":
                ["cucumber", "generated", "ksp", "wrapTestMethods"],
            "- Publish Apple tvosArm64 and watchosArm64 artifacts.": ["tvos", "watchos", "apple"],
            "- Report a per-test timeout instead of terminating the worker.": ["timeout"],
            "- Support the Gradle configuration cache.": ["configuration cache"],
            "- Verify Robolectric sandbox runners.": ["robolectric"],
            "- Mutate suspending functions.": ["suspend"],
            "- Keep the default Kotlin hierarchy template applied.": ["hierarchy"],
        }
        changes = CHECKER.capability_changes("## [1.8.0]\n" + "\n".join(expected) + "\n", ["1.8.0"])
        self.assertEqual(expected, {excerpt: matches for _, matches, excerpt in changes})

    def test_watched_keywords_ignore_embedded_words(self):
        changes = CHECKER.capability_changes(
            "## [1.8.0]\n- Update changelog for the change in kspanel, overhang and biosphere.\n",
            ["1.8.0"],
        )
        self.assertEqual([], changes)

    def test_capability_matching_uses_words_and_accepts_issue_urls(self):
        changes = CHECKER.capability_changes(
            "## [1.8.0]\n- Serious documentation only.\n"
            "- See https://github.com/anschnapp/mutflow/issues/23 and exclusions.\n",
            ["1.8.0"],
        )
        self.assertEqual(1, len(changes))
        self.assertEqual(["exclude", "#23"], changes[0][1])

    def test_platform_names_in_kotlin_target_identifiers_are_watched(self):
        changes = CHECKER.capability_changes(
            "## [1.8.0]\n- Support iosSimulatorArm64, macosArm64 and androidHostTest.\n",
            ["1.8.0"],
        )
        self.assertEqual(["android", "macos", "ios"], changes[0][1])

    def test_new_release_without_watched_changes_says_so(self):
        self.latest_mutflow = "1.8.0"
        output = io.StringIO()
        with patch.object(CHECKER, "ROOT", self.root), patch.object(CHECKER, "fetch", self.fetch), \
                patch("sys.argv", ["check-upstream.py"]), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                CHECKER.main()
        self.assertIn("No watched keywords or issue references", output.getvalue())

    def test_unavailable_new_release_changelog_fails(self):
        self.latest_mutflow = "1.8.0"

        def fetch(url):
            if url.endswith("/CHANGELOG.md"):
                raise ConnectionError("changelog unavailable")
            return self.fetch(url)

        with patch.object(CHECKER, "ROOT", self.root), patch.object(CHECKER, "fetch", side_effect=fetch), \
                patch("sys.argv", ["check-upstream.py"]), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ConnectionError, "changelog unavailable"):
                CHECKER.main()

    def test_unchanged_release_does_not_fetch_changelog(self):
        with patch.object(CHECKER, "ROOT", self.root), patch.object(CHECKER, "fetch", wraps=self.fetch) as fetch, \
                patch("sys.argv", ["check-upstream.py"]), contextlib.redirect_stdout(io.StringIO()):
            CHECKER.main()
        self.assertFalse(any(call.args[0].endswith("/CHANGELOG.md") for call in fetch.call_args_list))

    def test_compiler_mismatch_requires_review(self):
        self.compiler = "2.4.22"
        with self.assertRaises(SystemExit):
            self.check()

    def test_stale_bootstrap_compiler_pin_is_rejected(self):
        self.write(".mutation-testing/bootstrap-mutation-testing.sh",
                   'REQUIRED_KOTLIN_VERSION="2.3.0"\n# mutflow preflight pin: 1\\.6\\.1\n')
        with self.assertRaises(SystemExit):
            self.check()

    def test_stale_bootstrap_catalog_mutflow_pin_is_rejected(self):
        bootstrap = (self.root / ".mutation-testing/bootstrap-mutation-testing.sh").read_text()
        self.write(".mutation-testing/bootstrap-mutation-testing.sh",
                   bootstrap.replace('REQUIRED_MUTFLOW_VERSION="1.7.1"', 'REQUIRED_MUTFLOW_VERSION="1.6.1"'))
        with self.assertRaises(SystemExit):
            self.check()

    def test_unreleased_upstream_changes_require_review(self):
        self.status = "ahead"
        self.changed_files = [
            {"filename": "README.md"},
            {"filename": "mutflow-core/src/MutFlow.kt"},
        ]
        with self.assertRaises(SystemExit):
            self.check()

    def test_documentation_only_upstream_changes_do_not_require_review(self):
        self.status = "ahead"
        self.changed_files = [{"filename": "DESIGN.md"}, {"filename": "README.md"}]

        output = self.check()

        self.assertIn("only in documentation", output)

    def test_reviewed_unreleased_upstream_changes_do_not_require_review(self):
        self.status = "ahead"
        self.changed_files = [{"filename": "mutflow-core/src/MutFlow.kt"}]

        with patch.dict(CHECKER.REVIEWED_UNRELEASED_MASTER, {"1.7.1": "reviewed-sha"}):
            output = self.check()

        self.assertIn("only by reviewed commits up to reviewe", output)

    def test_documentation_after_the_reviewed_commit_does_not_require_review(self):
        self.status = "ahead"
        self.changed_files = [{"filename": "mutflow-core/src/MutFlow.kt"}]
        self.review_status = "ahead"
        self.review_files = [{"filename": "README.md"}]

        with patch.dict(CHECKER.REVIEWED_UNRELEASED_MASTER, {"1.7.1": "reviewed-sha"}):
            output = self.check()

        self.assertIn("and later documentation", output)

    def test_upstream_changes_after_the_reviewed_commit_require_review(self):
        self.status = "ahead"
        self.changed_files = [{"filename": "mutflow-core/src/MutFlow.kt"}]
        self.review_status = "ahead"
        self.review_files = [{"filename": "mutflow-core/src/MutationRegistry.kt"}]
        errors = io.StringIO()
        with patch.dict(CHECKER.REVIEWED_UNRELEASED_MASTER, {"1.7.1": "reviewed-sha"}), \
                patch.object(CHECKER, "ROOT", self.root), patch.object(CHECKER, "fetch", self.fetch), \
                patch("sys.argv", ["check-upstream.py"]), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
            with self.assertRaises(SystemExit):
                CHECKER.main()
        self.assertIn("changed since the reviewed commit reviewe", errors.getvalue())
        self.assertIn("compare-since-review", errors.getvalue())

    def test_a_review_of_another_release_does_not_hide_drift(self):
        self.status = "ahead"
        self.changed_files = [{"filename": "mutflow-core/src/MutFlow.kt"}]
        with patch.dict(CHECKER.REVIEWED_UNRELEASED_MASTER, {"1.7.0": "reviewed-sha"}, clear=True):
            with self.assertRaises(SystemExit):
                self.check()

    def test_upstream_drift_without_file_details_requires_review(self):
        self.status = "ahead"
        with self.assertRaises(SystemExit):
            self.check()

    def test_documentation_changes_do_not_hide_a_diverged_release(self):
        self.status = "diverged"
        self.changed_files = [{"filename": "README.md"}]
        with self.assertRaises(SystemExit):
            self.check()

    def test_truncated_documentation_file_list_requires_review(self):
        self.status = "ahead"
        self.changed_files = [{"filename": f"docs/{index}.md"} for index in range(300)]
        with self.assertRaises(SystemExit):
            self.check()

    def test_stale_ci_pin_is_rejected(self):
        self.write(".github/workflows/ci.yml", 'kotlin("jvm") version "2.3.0"')
        with self.assertRaises(SystemExit):
            self.check()

    def test_stale_sample_source_is_rejected(self):
        self.write(".mutation-testing/mutation-results-src/main/kotlin/ch/trancee/mutation/Example.kt", "source")
        self.write("sample/buildSrc/src/main/kotlin/ch/trancee/mutation/Example.kt", "stale")
        with self.assertRaises(SystemExit):
            self.check()

    def test_extra_legacy_sample_source_is_rejected(self):
        self.write("sample/buildSrc/src/main/kotlin/io/omp/mutation/Legacy.kt", "legacy")
        with self.assertRaises(SystemExit):
            self.check()

    def test_missing_sample_source_is_rejected(self):
        self.write(".mutation-testing/mutation-results-src/main/kotlin/ch/trancee/mutation/Example.kt", "source")

        with self.assertRaises(SystemExit) as failure:
            self.check()

        self.assertEqual(1, failure.exception.code)

    def test_changed_sample_build_configuration_is_rejected(self):
        self.write("sample/buildSrc/build.gradle.kts", "// changed configuration")

        with self.assertRaises(SystemExit) as failure:
            self.check()

        self.assertEqual(1, failure.exception.code)

    def test_offline_check_never_requests_network(self):
        with patch.object(CHECKER, "ROOT", self.root), \
                patch.object(CHECKER, "fetch", side_effect=AssertionError("network forbidden")) as fetch, \
                patch("sys.argv", ["check-upstream.py", "--offline"]), \
                contextlib.redirect_stdout(io.StringIO()):
            CHECKER.main()

        fetch.assert_not_called()

    def test_network_failure_is_not_silently_accepted(self):
        with patch.object(CHECKER, "fetch", side_effect=ConnectionError("offline")):
            # A request failure propagates as a failing check, not a successful fallback.
            with patch.object(CHECKER, "ROOT", self.root), patch("sys.argv", ["check-upstream.py"]):
                with self.assertRaises(ConnectionError):
                    CHECKER.main()

    def test_fetch_sends_workflow_token_only_to_github_api(self):
        requests = []

        def open_request(request, timeout):
            requests.append(request)
            return io.BytesIO(b"{}")

        urls = [
            "https://api.github.com/repos/anschnapp/mutflow/compare/v1.7.1...master",
            "https://raw.githubusercontent.com/anschnapp/mutflow/v1.7.1/gradle.properties",
            "https://repo.maven.apache.org/maven2/org/jetbrains/kotlin/kotlin-gradle-plugin/maven-metadata.xml",
            "http://api.github.com/repos/anschnapp/mutflow/compare/v1.7.1...master",
            "https://api.github.com.attacker.example/repos/anschnapp/mutflow/compare",
        ]
        with patch.dict(os.environ, {"GH_TOKEN": "github-test-token"}), \
                patch.object(CHECKER.urllib.request, "urlopen", side_effect=open_request):
            for url in urls:
                CHECKER.fetch(url)

        self.assertEqual("Bearer github-test-token", requests[0].get_header("Authorization"))
        for request in requests[1:]:
            self.assertIsNone(request.get_header("Authorization"))

    def open_responses(self, *outcomes):
        """Patches urlopen to raise or return each outcome in turn, and records the retry delays."""
        remaining = list(outcomes)
        delays = []

        def open_request(request, timeout):
            outcome = remaining.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return io.BytesIO(outcome)

        stack = contextlib.ExitStack()
        stack.enter_context(patch.object(CHECKER.urllib.request, "urlopen", side_effect=open_request))
        stack.enter_context(patch.object(CHECKER.time, "sleep", side_effect=delays.append))
        stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        return stack, delays

    @staticmethod
    def http_error(code):
        return CHECKER.urllib.error.HTTPError("https://example.test", code, "error", {}, None)

    def test_fetch_retries_transient_failures(self):
        stack, delays = self.open_responses(
            self.http_error(503), CHECKER.urllib.error.URLError("reset"), b"recovered"
        )
        with stack:
            self.assertEqual("recovered", CHECKER.fetch("https://raw.githubusercontent.com/example"))
        self.assertEqual(list(CHECKER.FETCH_RETRY_DELAYS), delays)

    def test_fetch_fails_once_every_attempt_failed(self):
        stack, delays = self.open_responses(*[self.http_error(429)] * (len(CHECKER.FETCH_RETRY_DELAYS) + 1))
        with stack, self.assertRaises(CHECKER.urllib.error.HTTPError) as failure:
            CHECKER.fetch("https://raw.githubusercontent.com/example")
        self.assertEqual(429, failure.exception.code)
        self.assertEqual(len(CHECKER.FETCH_RETRY_DELAYS), len(delays))

    def test_fetch_does_not_retry_client_errors(self):
        stack, delays = self.open_responses(self.http_error(404))
        with stack, self.assertRaises(CHECKER.urllib.error.HTTPError):
            CHECKER.fetch("https://raw.githubusercontent.com/example")
        self.assertEqual([], delays)

    def test_upstream_workflow_closes_the_review_issue_when_the_check_passes(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/upstream-sync.yml").read_text()
        close_step = workflow.split("      - name: Close upstream review issue", maxsplit=1)[1]
        self.assertIn("if: success()", close_step.split("      - name:", maxsplit=1)[0])
        self.assertIn("gh issue close", close_step)

    def test_upstream_workflow_passes_token_to_checker(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/upstream-sync.yml").read_text()
        check_step = workflow.split("      - name: Publish upstream status", maxsplit=1)[0]
        self.assertIn("      - name: Verify latest stable versions and upstream API drift", check_step)
        self.assertIn("          GH_TOKEN: ${{ github.token }}", check_step)
        self.assertIn("python3 scripts/check-upstream.py > upstream-status.txt 2>&1", check_step)
        self.assertIn("--body-file upstream-status.txt", workflow)


if __name__ == "__main__":
    unittest.main()
