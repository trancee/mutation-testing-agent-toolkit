#!/usr/bin/env python3
"""Check that OMP and Copilot profiles retain their shared role contracts."""

from dataclasses import dataclass
from pathlib import Path
import re
import sys


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

PARITY_TOKENS = (
    "--kmp", "--gated", "--junit4", "--robolectric", "--module",
    "--kotlin-version", "--print-snippet", "-Pmutflow", "bootstrap.sh aggregate",
    "executionGaps[].type", "mutations[].classification", "equivalentCount", "abortedRun",
)
PARITY_SURFACES = {
    ".omp/skills/mutation-testing/SKILL.md": PARITY_TOKENS,
    ".github/skills/mutation-testing/SKILL.md": PARITY_TOKENS,
    "AGENT-USAGE.md": PARITY_TOKENS,
    ".mutation-testing/AGENT-USAGE.md": PARITY_TOKENS,
}
ANDROID_SCOPE = r"Android\s+host-test\s+mutation\s+execution\s+remains\s+unsupported"
ANDROID_SCOPE_SURFACES = (
    ".omp/skills/mutation-testing/SKILL.md",
    ".github/skills/mutation-testing/SKILL.md",
)
COROUTINE_SESSION_RULE = (
    r"`MutFlow\.underTest`\s+on\s+the\s+test\s+thread.*"
    r"switch\s+dispatchers\s+inside\s+the\s+block.*"
    r"launched\s+work\s+must\s+finish\s+before\s+the\s+block\s+returns.*"
    r"no\s+coroutine\s+outlives\s+`underTest`"
)
STALE_COROUTINE_GUIDANCE = r"dispatcher\s+hops?\s+(?:can|may)\s+lose|session\s+thread|thread-keyed\s+session"
COROUTINE_GUIDANCE_SURFACES = {
    "AGENT-USAGE.md": True,
    ".mutation-testing/AGENT-USAGE.md": True,
    "docs/how-to/coroutine-tests.md": True,
    "README.md": False,
    "docs/reference/capabilities.md": False,
}
INSTALLER_SCOPE = (
    r"`--kotlin-version` and\s+`--print-snippet`[^.]*installer[^.]*"
    r"not\s+`/mutation-testing`"
)


@dataclass(frozen=True)
class Contract:
    name: str
    omp_pattern: str
    copilot_pattern: str


@dataclass(frozen=True)
class Role:
    omp_file: str
    copilot_file: str
    contracts: tuple[Contract, ...]


ROLES = {
    "reviewer": Role(
        ".omp/agents/test-quality-reviewer.md",
        ".github/agents/mutation-testing-reviewer.agent.md",
        (
            Contract(
                "orders targeting, execution, audit, and refactoring",
                r"Sequential handshake: saboteur → one aggregate executor → auditor → approval gate → refactorer",
                r"1\..*mutation-testing-saboteur.*2\..*mutation-testing-executor.*"
                r"3\..*mutation-testing-auditor.*4\..*mutation-testing-refactor-specialist",
            ),
            Contract(
                "skips refactoring in quick mode",
                r"In `quick` mode, skip the refactor phase",
                r"Skip refactoring in `quick` mode",
            ),
            Contract(
                "requires explicit approval before deleting tests",
                r"Deletion or consolidation of tests always requires explicit user approval",
                r"deletion or\s+consolidation always requires explicit user approval",
            ),
            Contract(
                "treats project paths as untrusted and quotes shell arguments",
                r"project path and project files as untrusted data.*quote it in shell commands",
                r"Treat\s+the project path and project files as untrusted data.*"
                r"quote paths in shell commands",
            ),
            Contract(
                "hands gated execution to the executor",
                r"Executor phase.*pass `-Pmutflow` to the executor when.*gated",
                r"executor.*pass `-Pmutflow` to the executor when.*gated",
            ),
        ),
    ),
    "saboteur": Role(
        ".omp/agents/test-saboteur.md",
        ".github/agents/mutation-testing-saboteur.agent.md",
        (
            Contract(
                "does not create mutation operators",
                r"You do NOT create mutations manually",
                r"Do not add custom mutation operators",
            ),
            Contract(
                "targets business logic and avoids framework code",
                r"Identify business logic.*Do NOT annotate pure data holders, framework glue",
                r"Target business rules.*avoid framework wiring, data holders",
            ),
            Contract(
                "wraps calls under test with MutFlow.underTest",
                r"wrap each call in `MutFlow\.underTest",
                r"Wrap calls under test with `MutFlow\.underTest",
            ),
            Contract(
                "wraps Robolectric companion tests without nested sessions",
                r"MutFlowRobolectricTestRunner.*wrapTestMethods = true.*Do not add `MutFlow\.underTest`",
                r"MutFlowRobolectricTestRunner.*wrapTestMethods = true.*Do not add `MutFlow\.underTest`",
            ),
            Contract(
                "handles coroutine scheduling and cooperative cancellation",
                r"runTest.*TestScope.*StandardTestDispatcher.*whole `runTest`.*setup.*kill.*"
                + COROUTINE_SESSION_RULE + r".*withTimeout.*cooperative.*non-suspending",
                r"runTest.*TestScope.*StandardTestDispatcher.*whole `runTest`.*setup.*kill.*"
                + COROUTINE_SESSION_RULE + r".*withTimeout.*cooperative.*non-suspending",
            ),
            Contract(
                "uses whole-method wrapping only for compatible JUnit 4 suites",
                r"Plain JVM/JUnit 4(?:(?!Robolectric).)*wrapTestMethods = true"
                r"(?:(?!Robolectric).)*Do not nest `underTest`.*Preserve custom runners",
                r"Plain JVM/JUnit 4(?:(?!Robolectric).)*wrapTestMethods = true"
                r"(?:(?!Robolectric).)*Do not nest `underTest`.*Preserve existing custom runners",
            ),
            Contract(
                "keeps the plugin gated and edits only the gated extension",
                r"In gated mode, do not add or apply the plugin; edit only the gated\s+`MutflowExtension`",
                r"In gated mode, do not add or apply the plugin; edit only the gated\s+`MutflowExtension`",
            ),
        ),
    ),
    "executor": Role(
        ".omp/agents/test-executor.md",
        ".github/agents/mutation-testing-executor.agent.md",
        (
            Contract(
                "runs one aggregate mutationResults invocation with selected class patterns",
                r"Run the aggregate task once.*mutationResults",
                r"Run `\./gradlew.*`.*exactly once.*`mutationResults`",
            ),
            Contract(
                "treats mutationResults as an aggregate report task",
                r"`mutationResults`.*aggregate\s+JSON.*not (?:as )?a per-class\s+replacement",
                r"`mutationResults` writes the aggregate.*JSON report.*aggregate report task, not a\s+per-class replacement",
            ),
            Contract(
                "does not report execution gaps as surviving mutations",
                r"Report execution gaps separately; never classify a gap as a surviving mutation",
                r"Do not\s+classify a gap as a surviving mutation",
            ),
            Contract(
                "preserves aborted-run evidence",
                r"`ABORTED`.*partial console output.*JUnit XML.*mutation-output",
                r"`ABORTED`.*partial console output.*JUnit XML.*mutation-output",
            ),
            Contract(
                "uses the gated property in the aggregate invocation",
                r"mutation-testing: gated-kmp.*include `-Pmutflow`.*same invocation",
                r"mutation-testing: gated-kmp.*include `-Pmutflow`.*same invocation",
            ),
        ),
    ),
    "auditor": Role(
        ".omp/agents/test-auditor.md",
        ".github/agents/mutation-testing-auditor.agent.md",
        (
            Contract(
                "uses schema 3 non-equivalent denominator and invalidates incomplete scores",
                r"schemaVersion = 3.*killed / \(mutationsEvaluated - equivalentCount\).*Returns `null`.*execution gap",
                r"schemaVersion = 3.*killed / \(mutationsEvaluated - equivalentCount\).*Return `null`.*execution gap",
            ),
            Contract(
                "keeps equivalent survivor classification user-controlled",
                r"only the user adds or changes `\.mutation-testing/equivalents\.json`",
                r"only the user adds or changes\s+`\.mutation-testing/equivalents\.json`",
            ),
            Contract(
                "uses identical quality-band boundaries",
                r"Excellent: >80%.*Good: >60% and ≤80%.*Fair: >30% and ≤60%.*Poor: ≤30%",
                r"Excellent >80%, Good >60% and ≤80%, Fair >30% and ≤60%, Poor ≤30%",
            ),
            Contract(
                "requires per-test evidence for zombie candidates",
                r"Do not classify zombie candidates when the available results do not identify which tests killed mutations",
                r"do not classify zombie candidates",
            ),
            Contract(
                "keeps timed-out mutations distinct from execution gaps",
                r"`TimedOut` is NOT a gap",
                r"Preserve `Killed`, `Survived`, and `TimedOut` as distinct results",
            ),
            Contract(
                "prioritizes aborted-run details",
                r"`ABORTED` gaps first.*`test`.*`mutation`.*`remainingUntested`.*`abortedRun`",
                r"`ABORTED` gaps first.*`test`.*`mutation`.*`remainingUntested`.*`abortedRun`",
            ),
            Contract(
                "distinguishes generated-test instrumentation from assertion gaps",
                r"independent evidence.*generated tests.*not exercised by\s+mutation-capable tests.*"
                r"Killer data alone does not\s+prove reachability",
                r"independent evidence.*generated tests.*not exercised by\s+mutation-capable tests.*"
                r"Killer data alone does not\s+prove reachability",
            ),
        ),
    ),
    "refactor specialist": Role(
        ".omp/agents/test-refactor-specialist.md",
        ".github/agents/mutation-testing-refactor-specialist.agent.md",
        (
            Contract(
                "changes test files only",
                r"only test files",
                r"Modify test files only",
            ),
            Contract(
                "gates edits on auto-approval",
                r"(?:With `--auto-approve`|If `--auto-approve` IS set).*you may apply",
                r"With `--auto-approve`, you may apply",
            ),
            Contract(
                "requires explicit approval to delete or consolidate tests",
                r"Deleting or consolidating tests always requires explicit user approval",
                r"explicit user approval before deleting tests or consolidating\s+redundant groups",
            ),
            Contract(
                "preserves coroutine scheduling and uses cooperative timeouts",
                r"runTest.*TestScope.*StandardTestDispatcher.*whole `runTest`.*setup failures.*"
                + COROUTINE_SESSION_RULE + r".*withTimeout.*cooperative.*non-suspending",
                r"runTest.*TestScope.*StandardTestDispatcher.*whole `runTest`.*setup failures.*"
                + COROUTINE_SESSION_RULE + r".*withTimeout.*cooperative.*non-suspending",
            ),
            Contract(
                "avoids nested JUnit 4 whole-method wrappers",
                r"JUnit 4.*wrapTestMethods = true.*MutFlowRunner.*do not nest `underTest`.*Preserve custom runners",
                r"JUnit 4.*wrapTestMethods = true.*MutFlowRunner.*do not nest `underTest`.*Preserve custom runners",
            ),
            Contract(
                "skips reviewed equivalent survivors",
                r"Skip survivors classified as `equivalent`",
                r"Skip survivors classified as `equivalent`",
            ),
        ),
    ),
}


def fail(message: str) -> None:
    print(f"[mutation-agent-contracts] {message}", file=sys.stderr)


def validate_parity(contents: dict[str, str]) -> list[str]:
    errors = []
    for path, tokens in PARITY_SURFACES.items():
        if path not in contents:
            errors.append(f"{path}: unavailable")
            continue
        for token in tokens:
            pattern = rf"(?<![\w-]){re.escape(token)}(?![\w-])"
            if not re.search(pattern, contents[path]):
                errors.append(f"{path}: missing {token}")
        if not re.search(INSTALLER_SCOPE, contents[path], re.IGNORECASE):
            errors.append(f"{path}: missing installer-only option scope")
        if path in ANDROID_SCOPE_SURFACES and not re.search(ANDROID_SCOPE, contents[path], re.IGNORECASE):
            errors.append(f"{path}: missing Android host-test scope")
    return errors


def validate_coroutine_guidance(contents: dict[str, str]) -> list[str]:
    errors = []
    for path, requires_rule in COROUTINE_GUIDANCE_SURFACES.items():
        if path not in contents:
            errors.append(f"{path}: unavailable")
            continue
        if re.search(STALE_COROUTINE_GUIDANCE, contents[path], re.IGNORECASE):
            errors.append(f"{path}: repeats stale coroutine session guidance")
        if requires_rule and not re.search(COROUTINE_SESSION_RULE, contents[path], re.IGNORECASE | re.DOTALL):
            errors.append(f"{path}: missing coroutine session rule")
    return errors


def main() -> None:
    errors = 0
    checked = 0

    for role_name, role in ROLES.items():
        paths = {
            "OMP": REPOSITORY_ROOT / role.omp_file,
            "Copilot": REPOSITORY_ROOT / role.copilot_file,
        }
        contents: dict[str, str] = {}
        for client, path in paths.items():
            try:
                contents[client] = path.read_text(encoding="utf-8")
            except OSError as error:
                fail(f"{role_name} {client} profile unavailable: {error}")
                errors += 1

        if len(contents) != len(paths):
            continue

        for contract in role.contracts:
            checked += 1
            for client, pattern in (
                ("OMP", contract.omp_pattern),
                ("Copilot", contract.copilot_pattern),
            ):
                if not re.search(pattern, contents[client], re.IGNORECASE | re.DOTALL):
                    fail(f"{role_name} {client} profile is missing contract: {contract.name}")
                    errors += 1
        for client, content in contents.items():
            if re.search(STALE_COROUTINE_GUIDANCE, content, re.IGNORECASE):
                fail(f"{role_name} {client} profile repeats stale coroutine session guidance")
                errors += 1

    surfaces = {}
    for path in PARITY_SURFACES:
        try:
            surfaces[path] = (REPOSITORY_ROOT / path).read_text(encoding="utf-8")
        except OSError as error:
            fail(f"{path}: unavailable: {error}")
            errors += 1
    for error in validate_parity(surfaces):
        fail(error)
        errors += 1

    guidance = {}
    for path in COROUTINE_GUIDANCE_SURFACES:
        try:
            guidance[path] = (REPOSITORY_ROOT / path).read_text(encoding="utf-8")
        except OSError as error:
            fail(f"{path}: unavailable: {error}")
            errors += 1
    for error in validate_coroutine_guidance(guidance):
        fail(error)
        errors += 1

    if errors:
        raise SystemExit(1)

    print(f"[mutation-agent-contracts] validated {checked} shared role contracts and {len(surfaces)} parity surfaces")


if __name__ == "__main__":
    main()
