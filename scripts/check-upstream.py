#!/usr/bin/env python3
"""Fail visibly on upstream drift, mismatched pins, or stale generated sources."""

import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import time
from urllib.parse import urlsplit
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = {
    "mutflow": "io/github/anschnapp/mutflow/mutflow-gradle-plugin",
    "mutflow-junit4": "io/github/anschnapp/mutflow/mutflow-junit4",
    "kotlin": "org/jetbrains/kotlin/kotlin-gradle-plugin",
    "junit": "org/junit/jupiter/junit-jupiter-api",
    "junit4": "junit/junit",
    "serialization": "org/jetbrains/kotlinx/kotlinx-serialization-json",
    "robolectric": "org/robolectric/robolectric",
}
PATTERNS = {
    "mutflow": r'id\("io\.github\.anschnapp\.mutflow"\) version "([^"]+)"',
    "mutflow-junit4": r'io\.github\.anschnapp\.mutflow:mutflow-junit4:([^:"]+)',
    "kotlin": r'kotlin\("(?:jvm|multiplatform|plugin\.serialization)"\) version "([^"]+)"',
    "junit": r'org\.junit\.(?:jupiter|platform):[^:"]+:([^"]+)"',
    "junit4": r'junit:junit:([^:"]+)',
    "serialization": r'org\.jetbrains\.kotlinx:kotlinx-serialization-json:([^"]+)"',
    "robolectric": r'org\.robolectric:robolectric:([^"]+)"',
}
MUTFLOW_RUN_API = {
    "constructor": r"(?m)^class MutFlowRun\(private val testClass: Class<\*>\)",
    "wrapTestMethods": r"(?m)^\s{4}val wrapTestMethods: Boolean\b",
    "wrap": r"(?m)^\s{4}fun wrap\(inner: Statement\): Statement\b",
    "budget": r"(?m)^\s{4}fun budget\(testId: String, inner: Statement\): Statement\b",
    "run": r"(?m)^\s{4}fun run\(notifier: RunNotifier, runOnce: \(RunNotifier\) -> Unit\)",
}
TESTED_MUTFLOW_KOTLIN_PAIRS = {
    # Exact (MutFlow, upstream Kotlin, toolkit Kotlin) tuples covered by live integration.
    ("1.7.0", "2.4.20", "2.4.21"),
}
# Upstream master commits already reviewed after the pinned release, keyed by that
# release. Drift up to the commit is informational; a newer upstream commit fails
# again. An entry stops applying once the mutflow pin moves to a newer release.
REVIEWED_UNRELEASED_MASTER: dict[str, str] = {}
# Delays before each retry of a transient request failure; the last failure is raised.
FETCH_RETRY_DELAYS = (2, 5)
DOCUMENTATION_SUFFIXES = {".adoc", ".asciidoc", ".markdown", ".md", ".rst"}
# Compare responses cap file details at 300; don't classify potentially truncated lists.
MAX_COMPARE_FILES = 300
# Keys are reported labels; each pattern is matched case-insensitively per changelog line.
# Prefix patterns cover Kotlin target and source-set identifiers such as androidUnitTest or tvosArm64.
WATCHED_CAPABILITIES = {
    "suspend": r"\bsuspend(?:s|ed|ing)?\b",
    "android": r"\bandroid",
    "macos": r"\bmacos(?:\b|(?=arm64\b|x64\b))",
    "ios": r"\bios(?:\b|(?=arm64\b|x64\b|simulator))",
    "tvos": r"\btvos",
    "watchos": r"\bwatchos",
    "apple": r"\bapple",
    "kmp": r"\b(?:kmp|multiplatform|common(?:main|test))\b",
    "resume": r"\bresum(?:e[ds]?|ing|ption|able)\b",
    "abort": r"\babort\w*",
    "hang": r"\b(?:hang|hangs|hanging|hung)\b",
    "timeout": r"\b(?:time[- ]?outs?|timed[- ]out)\b",
    "runTest": r"\brunTest\b",
    "coroutine": r"\bcoroutines?\b",
    "configuration cache": r"\bconfiguration[-_ ]?cache\b",
    "cucumber": r"\bcucumber",
    "generated": r"\bgenerat(?:ed|ion)\b",
    "ksp": r"\bksp\d*\b",
    "robolectric": r"\brobolectric",
    "exclude": r"\b(?:exclud\w*|exclusion\w*)\b",
    "wrapTestMethods": r"\bwrapTestMethods\b",
    "hierarchy": r"\bhierarch\w*",
}
# Historical discussions relevant to the toolkit; future proposal issues can
# be added here after they are actually filed upstream.
WATCHED_ISSUES = {
    22: "JUnit 4 and Robolectric",
    23: "hung-test budget",
    55: "coUnderTest-only test classes",
    56: "default hierarchy template",
}


def version_key(version: str) -> tuple[int, ...]:
    parts = tuple(map(int, version.split(".")))
    while len(parts) > 1 and parts[-1] == 0:
        parts = parts[:-1]
    return parts


def capability_changes(changelog: str, new_versions: list[str]) -> list[tuple[str, list[str], str]]:
    headers = list(re.finditer(r"^##\s+\[v?(\d+(?:\.\d+)+)\][^\n]*$", changelog, re.MULTILINE))
    sections = {
        version_key(header.group(1)): changelog[header.end():headers[index + 1].start() if index + 1 < len(headers) else len(changelog)]
        for index, header in enumerate(headers)
    }
    missing = [version for version in new_versions if version_key(version) not in sections]
    if missing:
        raise ValueError(f"Upstream changelog lacks release sections for: {', '.join(missing)}")
    changes = []
    for version in sorted(new_versions, key=version_key, reverse=True):
        for line in sections[version_key(version)].splitlines():
            matches = [
                name for name, pattern in WATCHED_CAPABILITIES.items()
                if re.search(pattern, line, re.IGNORECASE)
            ]
            matches.extend(
                f"#{number}" for number in WATCHED_ISSUES
                if re.search(rf"(?<!\w)#{number}(?!\d)|/issues/{number}(?!\d)", line)
            )
            if matches:
                excerpt = line.strip()
                if len(excerpt) > 500:
                    excerpt = excerpt[:497] + "..."
                changes.append((version, matches, excerpt))
    return changes


def fetch(url: str) -> str:
    headers = {"User-Agent": "mutation-testing-agent-toolkit"}
    parsed_url = urlsplit(url)
    token = os.environ.get("GH_TOKEN")
    if parsed_url.scheme == "https" and parsed_url.hostname == "api.github.com" and token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    for delay in (*FETCH_RETRY_DELAYS, None):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if delay is None or not is_transient(error):
                print(f"Request to {url} failed: {error}", file=sys.stderr)
                raise
            print(f"Retrying {url} in {delay}s after: {error}", file=sys.stderr)
            time.sleep(delay)
    raise AssertionError("unreachable")


def is_transient(error: Exception) -> bool:
    if isinstance(error, urllib.error.HTTPError):
        return error.code == 429 or error.code >= 500
    return True


def is_documentation_only_comparison(comparison: dict) -> bool:
    if comparison.get("status") != "ahead":
        return False
    files = comparison.get("files")
    if not isinstance(files, list) or not files or len(files) >= MAX_COMPARE_FILES:
        return False
    return all(
        isinstance(file, dict)
        and isinstance(file.get("filename"), str)
        and PurePosixPath(file["filename"]).suffix.lower() in DOCUMENTATION_SUFFIXES
        for file in files
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Check local consistency without network access")
    args = parser.parse_args()
    errors = []
    sample = (ROOT / "sample/build.gradle.kts").read_text()
    template = (ROOT / ".mutation-testing/mutation-results-src/build.gradle.kts").read_text()
    robolectric_fixture = (ROOT / "fixtures/robolectric-jvm/build.gradle.kts").read_text()
    pins = {}
    for name, pattern in PATTERNS.items():
        matches = re.findall(pattern, sample + template + robolectric_fixture)
        if not matches or len(set(matches)) != 1:
            errors.append(f"Inconsistent or missing canonical {name} pins: {matches}")
        else:
            pins[name] = matches[0]

    paths = [
        ROOT / ".mutation-testing/bootstrap-mutation-testing.sh",
        ROOT / ".github/workflows/ci.yml",
        ROOT / "scripts/test-bootstrap-copilot.sh",
        ROOT / "scripts/test-mutflow-integration.py",
        ROOT / "fixtures/robolectric-jvm/build.gradle.kts",
    ]
    paths += list((ROOT / "docs").rglob("*.md"))
    for path in paths:
        text = path.read_text()
        for name, pattern in PATTERNS.items():
            for value in re.findall(pattern, text):
                # The negative integration fixture intentionally uses an incompatible compiler.
                if path.name == "test-mutflow-integration.py" and name == "kotlin" and value == "2.3.0":
                    continue
                if value != pins.get(name):
                    errors.append(f"{path.relative_to(ROOT)}: {name} {value} != {pins.get(name)}")
    bootstrap = (ROOT / ".mutation-testing/bootstrap-mutation-testing.sh").read_text()
    escaped_mutflow_pin = pins["mutflow"].replace(".", r"\.")
    if escaped_mutflow_pin not in bootstrap:
        errors.append("Bootstrap mutflow compatibility preflight does not match canonical pin")
    compiler_pin = re.search(r'^REQUIRED_KOTLIN_VERSION="([^"]+)"$', bootstrap, re.MULTILINE)
    if not compiler_pin or compiler_pin.group(1) != pins.get("kotlin"):
        errors.append("Bootstrap buildSrc compiler pin differs from canonical Kotlin")
    catalog_mutflow_pin = re.search(r'^REQUIRED_MUTFLOW_VERSION="([^"]+)"$', bootstrap, re.MULTILINE)
    if not catalog_mutflow_pin or catalog_mutflow_pin.group(1) != pins.get("mutflow"):
        errors.append("Bootstrap catalog mutflow pin differs from canonical MutFlow")

    canonical = ROOT / ".mutation-testing/mutation-results-src"
    for source, destination in [("main/kotlin", "main/kotlin"), ("test/kotlin", "test/kotlin")]:
        source_root = canonical / source
        copy_root = ROOT / "sample/buildSrc/src" / destination
        source_paths = {file.relative_to(source_root) for file in source_root.rglob("*.kt")}
        copy_paths = {file.relative_to(copy_root) for file in copy_root.rglob("*.kt")}
        for extra in sorted(copy_paths - source_paths):
            errors.append(f"Extra stale sample source: {(copy_root / extra).relative_to(ROOT)}")
        for file in (canonical / source).rglob("*.kt"):
            copied = ROOT / "sample/buildSrc/src" / destination / file.relative_to(canonical / source)
            if not copied.exists() or copied.read_bytes() != file.read_bytes():
                errors.append(f"Sample copy differs from canonical source: {copied.relative_to(ROOT)}")
    if (ROOT / "sample/buildSrc/build.gradle.kts").read_bytes() != (canonical / "build.gradle.kts").read_bytes():
        errors.append("Sample buildSrc build differs from its bootstrap template")

    if not args.offline:
        new_mutflow_versions = []
        for name, artifact in ARTIFACTS.items():
            metadata = ET.fromstring(fetch(f"https://repo.maven.apache.org/maven2/{artifact}/maven-metadata.xml"))
            stable = [
                node.text for node in metadata.findall("./versioning/versions/version")
                if re.fullmatch(r"\d+(?:\.\d+)+", node.text or "")
            ]
            latest = max(stable, key=version_key)
            if name == "mutflow":
                new_mutflow_versions = [
                    value for value in stable if version_key(value) > version_key(pins[name])
                ]
            if latest != pins.get(name):
                errors.append(f"Upstream {name} stable is {latest}; toolkit pins {pins.get(name)}. Review compatibility before updating.")
        if new_mutflow_versions:
            latest_mutflow = max(new_mutflow_versions, key=version_key)
            changelog_url = f"https://raw.githubusercontent.com/anschnapp/mutflow/v{latest_mutflow}/CHANGELOG.md"
            try:
                changes = capability_changes(fetch(changelog_url), new_mutflow_versions)
            except ValueError as error:
                # Keep checking so the review issue lists every drift, not only the changelog gap.
                errors.append(f"{error} ({changelog_url}); capability changes were not reviewed")
            else:
                print(f"Capability changes to review (released changelog: {changelog_url}):")
                if changes:
                    for release, matches, excerpt in changes:
                        print(f"- v{release} [{', '.join(matches)}]: {excerpt}")
                else:
                    print("- No watched keywords or issue references in newer release sections.")
        version = pins["mutflow"]
        runner_source = fetch(
            f"https://raw.githubusercontent.com/anschnapp/mutflow/v{version}/"
            "mutflow-junit4/src/main/kotlin/io/github/anschnapp/mutflow/junit4/MutFlowRun.kt"
        )
        for name, pattern in MUTFLOW_RUN_API.items():
            if not re.search(pattern, runner_source):
                errors.append(f"mutflow {version} MutFlowRun {name} signature changed; review the Robolectric runner")
        upstream = fetch(f"https://raw.githubusercontent.com/anschnapp/mutflow/v{version}/gradle.properties")
        compiler = re.search(r"^kotlinVersion=(.+)$", upstream, re.MULTILINE)
        upstream_compiler = compiler.group(1).strip() if compiler else None
        compiler_pair = (version, upstream_compiler, pins["kotlin"])
        if upstream_compiler != pins["kotlin"] and compiler_pair not in TESTED_MUTFLOW_KOTLIN_PAIRS:
            errors.append(
                f"mutflow {version} is built against Kotlin {upstream_compiler or 'unknown'}; "
                f"toolkit pins {pins['kotlin']} and the pair is not validated"
            )
        comparison = json.loads(fetch(f"https://api.github.com/repos/anschnapp/mutflow/compare/v{version}...master"))
        if comparison["status"] != "identical":
            reviewed = REVIEWED_UNRELEASED_MASTER.get(version)
            if is_documentation_only_comparison(comparison):
                print(
                    f"Upstream master differs from v{version} only in documentation; "
                    f"no unreleased API changes need review: {comparison['html_url']}"
                )
            elif reviewed:
                since_review = json.loads(
                    fetch(f"https://api.github.com/repos/anschnapp/mutflow/compare/{reviewed}...master")
                )
                if since_review["status"] == "identical" or is_documentation_only_comparison(since_review):
                    print(
                        f"Upstream master differs from v{version} only by reviewed commits up to {reviewed[:7]}"
                        f"{' and later documentation' if since_review['status'] != 'identical' else ''}: "
                        f"{comparison['html_url']}"
                    )
                else:
                    errors.append(
                        f"Upstream master changed since the reviewed commit {reviewed[:7]} after v{version}: "
                        f"{since_review['html_url']}. Review the new unreleased changes; do not pin snapshots."
                    )
            else:
                errors.append(
                    f"Upstream master differs from v{version}: {comparison['html_url']}. "
                    "Review unreleased changes; do not pin snapshots."
                )
        print(f"Verified upstream mutflow v{version}, release commit {comparison['base_commit']['sha']}")

    if errors:
        for error in errors:
            print(f"[upstream] {error}", file=sys.stderr)
        raise SystemExit(1)
    print(f"Upstream {'local consistency' if args.offline else 'release and compatibility'} checks passed: {pins}")


if __name__ == "__main__":
    try:
        main()
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        print(f"[upstream] Request failed after retries: {error}", file=sys.stderr)
        raise SystemExit(1) from error
