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
    "STALE_EQUIVALENT", ".mutation-testing/equivalents.json", "--modules", "--module :mutation",
)
PARITY_SURFACES = {
    ".omp/skills/mutation-testing/SKILL.md": PARITY_TOKENS,
    ".github/skills/mutation-testing/SKILL.md": PARITY_TOKENS,
    "AGENT-USAGE.md": PARITY_TOKENS,
    ".mutation-testing/AGENT-USAGE.md": PARITY_TOKENS,
}
INSTALLER_USAGE = "bootstrap.sh"
INSTALLER_ONLY_OPTIONS = frozenset({"--kotlin-version", "--print-snippet"})
SETUP_SYNOPSIS_SURFACES = {
    ".omp/skills/mutation-testing/SKILL.md": True,
    ".github/skills/mutation-testing/SKILL.md": True,
    "AGENT-USAGE.md": False,
    ".mutation-testing/AGENT-USAGE.md": False,
    "docs/reference/mutation-testing-command.md": True,
    "docs/how-to/use-with-copilot.md": True,
}
OPTION_CONSTRAINTS = (("--gated", "--kmp"), ("--robolectric", "--junit4"))
OPTION_CONSTRAINT_SURFACES = (
    ".omp/skills/mutation-testing/SKILL.md",
    ".github/skills/mutation-testing/SKILL.md",
    "AGENT-USAGE.md",
    ".mutation-testing/AGENT-USAGE.md",
    "docs/reference/mutation-testing-command.md",
)
SETUP_SYNOPSIS = r"/mutation-testing setup \[project[ -]path\]([^\n`]*)"
INSTALLER_SYNOPSIS = r"\./bootstrap\.sh install \[project-path\]([^\n`]*)"
OPTION = r"(?<![\w-])--[a-z][\w-]*"
ANDROID_SCOPE = r"Android\s+host-test\s+mutation\s+execution\s+remains\s+unsupported"
ANDROID_SCOPE_SURFACES = (
    ".omp/skills/mutation-testing/SKILL.md",
    ".github/skills/mutation-testing/SKILL.md",
)
SENTENCE_TEXT = r"(?:[^.]|\.(?!\s))*?"
STALE_EQUIVALENT_AMBIGUITY = (
    rf"STALE_EQUIVALENT{SENTENCE_TEXT}\bambiguous\b|\bambiguous\b{SENTENCE_TEXT}STALE_EQUIVALENT"
)
COROUTINE_SESSION_RULE = (
    r"`MutFlow\.coUnderTest`\s+from\s+the\s+test\s+body\s+on\s+the\s+test\s+thread.*"
    r"switch\s+dispatchers\s+inside\s+the\s+block.*"
    r"launched\s+work\s+must\s+finish\s+before\s+the\s+block\s+returns.*"
    r"no\s+coroutine\s+outlives\s+`coUnderTest`"
)
# Pre-1.10.0 advice to wrap the whole runTest is stale now that coUnderTest exists.
STALE_COROUTINE_GUIDANCE = (
    r"dispatcher\s+hops?\s+(?:can|may)\s+lose|session\s+thread|thread-keyed\s+session"
    r"|can\s+put\s+the\s+whole\s+`runTest`|where\s+compatible,\s+wrap\s+the\s+whole\s+`runTest`"
    r"|wrap\s+the\s+(?:whole|entire)\s+`runTest`(?:\s+in\s+`MutFlow\.underTest`)?,\s+not\s+a\s+suspend"
)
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
# The gated block excludes the JVM passthrough by file name, so the template must use that name.
MUTATION_SCOPE_JVM_PASSTHROUGH = "MutationScope.jvm.kt"
MUTATION_SCOPE_SURFACES = {
    ".mutation-testing/bootstrap-mutation-testing.sh": rf'kotlin\.exclude\("\*\*/{re.escape(MUTATION_SCOPE_JVM_PASSTHROUGH)}"\)',
    ".mutation-testing/AGENT-USAGE.md": rf"src/jvmTest/kotlin/<package>/{re.escape(MUTATION_SCOPE_JVM_PASSTHROUGH)}",
}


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
                r"Executor phase[^\n]{0,400}?pass `-Pmutflow` to the executor when the selected module is gated",
                r"mutation-testing-executor`[^\n]{0,200}\n(?:[^\n]*\n){0,3}?[^\n]*"
                r"pass `-Pmutflow` to the executor when\s+the selected module\s+is gated",
            ),
            Contract(
                "compiles ordinary test compilations after shim changes",
                r"new\s+`MutationScope`\s+shim\s+files.*without\s+`-Pmutflow`.*ordinary\s+test\s+compilations.*"
                r"without\s+running\s+tests.*unverified.*instead\s+of\s+starting\s+the\s+executor",
                r"new\s+`MutationScope`\s+shim\s+files.*without\s+`-Pmutflow`.*ordinary\s+test\s+compilations.*"
                r"without\s+running\s+tests.*unverified.*instead\s+of\s+starting\s+the\s+executor",
            ),
            Contract(
                "reports diff and rollback instructions for applied refactors",
                r"Diff \+ rollback instructions for applied refactors",
                r"diff and rollback instructions for applied refactors",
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
                r"runTest.*TestScope.*StandardTestDispatcher.*suspending\s+action\s+in\s+`MutFlow\.coUnderTest"
                r".*whole\s+`runTest`.*setup.*kill.*"
                + COROUTINE_SESSION_RULE + r".*withTimeout.*cooperative.*non-suspending",
                r"runTest.*TestScope.*StandardTestDispatcher.*suspending\s+action\s+in\s+`MutFlow\.coUnderTest"
                r".*whole\s+`runTest`.*setup.*kill.*"
                + COROUTINE_SESSION_RULE + r".*withTimeout.*cooperative.*non-suspending",
            ),
            Contract(
                "closes test-created objects that own a coroutine scope",
                r"Close objects the test creates.*own scope.*`finally` inside `runTest`",
                r"Close objects the test creates.*own\s+scope.*`finally` inside `runTest`",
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
            Contract(
                "shares gated KMP tests through the MutationScope shim",
                r"mutation-testing: gated-kmp`.*`MutationScope`\s+shim.*`\.mutation-testing/AGENT-USAGE\.md`.*"
                r"never\s+put\s+a\s+passthrough\s+in\s+`commonTest`.*`MutationScope\.coUnderTest`.*"
                r"`-Xexpect-actual-classes`.*warnings\s+as\s+errors.*`src/mutflowTest/kotlin`.*"
                r"`MutFlow\.coUnderTest`.*`@MutFlowTest`.*placeholder\s+`underTest`.*shim\s+file",
                r"mutation-testing: gated-kmp`.*`MutationScope`\s+shim.*`\.mutation-testing/AGENT-USAGE\.md`.*"
                r"never\s+put\s+a\s+passthrough\s+in\s+`commonTest`.*`MutationScope\.coUnderTest`.*"
                r"`-Xexpect-actual-classes`.*warnings\s+as\s+errors.*`src/mutflowTest/kotlin`.*"
                r"`MutFlow\.coUnderTest`.*`@MutFlowTest`.*placeholder\s+`underTest`.*shim\s+file",
            ),
            Contract(
                "leaves the aggregate MutationScope typealias to the generator",
                r"aggregate\s+`:mutation`\s+module.*`expect`\s+and\s+passthroughs.*aggregated\s+library\s+module.*"
                r"do\s+not\s+write\s+the\s+typealias.*`mutation/src/mutflowTest/kotlin`\s+replaces\s+it",
                r"aggregate\s+`:mutation`\s+module.*`expect`\s+and\s+passthroughs.*aggregated\s+library\s+module.*"
                r"do\s+not\s+write\s+the\s+typealias.*`mutation/src/mutflowTest/kotlin`\s+replaces\s+it",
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
                r"mutation-testing: gated-kmp`,\s+include `-Pmutflow`\s+in\s+the\s+same invocation",
                r"mutation-testing: gated-kmp`,\s+include `-Pmutflow`\s+in\s+this\s+same invocation",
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
                "reports no quality band without a score",
                r"score is null.*`qualityBand` still reads `Poor`.*quality band as unavailable",
                r"score is null.*`qualityBand` still reads `Poor`.*quality band as unavailable",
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
                "recommends closing scope-owning objects for aborted coroutine tests",
                r"closing\s+test-created\s+objects.*own\s+scope.*`finally`\s+inside\s+`runTest`",
                r"closing\s+test-created\s+objects.*own\s+scope.*`finally`\s+inside\s+`runTest`",
            ),
            Contract(
                "isolates test classes left unrun by an abort",
                r"later test classes.*did not run.*unavailable, not as zero.*separate invocation.*"
                r"`-PmutationTest\.includes=<class>`",
                r"later test classes.*did not run.*unavailable, not as zero.*separate invocation.*"
                r"`-PmutationTest\.includes=<class>`",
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
                r"runTest.*TestScope.*StandardTestDispatcher.*suspending\s+action\s+in\s+`MutFlow\.coUnderTest"
                r".*migrate.*whole\s+`runTest`.*setup\s+failures.*"
                + COROUTINE_SESSION_RULE + r".*withTimeout.*cooperative.*non-suspending",
                r"runTest.*TestScope.*StandardTestDispatcher.*suspending\s+action\s+in\s+`MutFlow\.coUnderTest"
                r".*migrate.*whole\s+`runTest`.*setup\s+failures.*"
                + COROUTINE_SESSION_RULE + r".*withTimeout.*cooperative.*non-suspending",
            ),
            Contract(
                "avoids nested JUnit 4 whole-method wrappers",
                r"JUnit 4.*wrapTestMethods = true.*MutFlowRunner.*do not nest `underTest`.*Preserve custom runners",
                r"JUnit 4.*wrapTestMethods = true.*MutFlowRunner.*do not nest `underTest`.*Preserve custom runners",
            ),
            Contract(
                "edits gated shared tests in place through MutationScope",
                r"gated-kmp`\s+module,\s+edit\s+shared\s+tests\s+in\s+place\s+in\s+`commonTest`.*"
                r"`MutationScope\.underTest`.*`MutationScope\.coUnderTest`.*never\s+import\s+MutFlow.*"
                r"`src/mutflowTest/kotlin`\s+only\s+for\s+suites\s+that\s+already\s+use\s+them",
                r"gated-kmp`\s+module,\s+edit\s+shared\s+tests\s+in\s+place\s+in\s+`commonTest`.*"
                r"`MutationScope\.underTest`.*`MutationScope\.coUnderTest`.*never\s+import\s+MutFlow.*"
                r"`src/mutflowTest/kotlin`\s+only\s+for\s+suites\s+that\s+already\s+use\s+them",
            ),
            Contract(
                "skips reviewed equivalent survivors",
                r"Skip survivors classified as `equivalent`",
                r"Skip survivors classified as `equivalent`",
            ),
            Contract(
                "returns rollback instructions for applied changes",
                r"Rollback instructions with a safe command or backup file path",
                r"rollback instructions with a safe command or backup file path",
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
        if path in ANDROID_SCOPE_SURFACES and re.search(STALE_EQUIVALENT_AMBIGUITY, contents[path], re.IGNORECASE):
            errors.append(f"{path}: describes STALE_EQUIVALENT as ambiguous")
    return errors


def options(text: str) -> frozenset[str]:
    return frozenset(re.findall(OPTION, text))


def requires_pattern(option: str, dependency: str) -> str:
    return (
        rf"`{re.escape(option)}`(?:(?!\b(?:not?|never|optional)\b)[^\n.;]){{0,100}}?"
        rf"\brequires\s+`{re.escape(dependency)}`"
    )


def validate_setup_options(contents: dict[str, str]) -> list[str]:
    """Compare every setup synopsis with the installer's setup options and each other."""
    errors = []
    installer = re.search(INSTALLER_SYNOPSIS, contents.get(INSTALLER_USAGE, ""))
    if installer is None:
        return [f"{INSTALLER_USAGE}: missing install synopsis"]
    expected = options(installer.group(1)) - INSTALLER_ONLY_OPTIONS
    for option, dependency in OPTION_CONSTRAINTS:
        if option not in expected or dependency not in expected:
            errors.append(f"{INSTALLER_USAGE}: install synopsis lacks {option} or {dependency}")

    for path, required in SETUP_SYNOPSIS_SURFACES.items():
        if path not in contents:
            errors.append(f"{path}: unavailable")
            continue
        synopses = [options(match) for match in re.findall(SETUP_SYNOPSIS, contents[path])]
        if required and not synopses:
            errors.append(f"{path}: missing /mutation-testing setup synopsis")
        for found in synopses:
            leaked = sorted(found & INSTALLER_ONLY_OPTIONS)
            if leaked:
                errors.append(f"{path}: setup synopsis lists installer-only {', '.join(leaked)}")
            missing = sorted(expected - found)
            extra = sorted(found - expected - INSTALLER_ONLY_OPTIONS)
            if missing or extra:
                errors.append(
                    f"{path}: setup synopsis options differ: missing {missing or 'none'}, extra {extra or 'none'}"
                )

    for path in OPTION_CONSTRAINT_SURFACES:
        if path not in contents:
            continue
        for option, dependency in OPTION_CONSTRAINTS:
            if not re.search(requires_pattern(option, dependency), contents[path], re.IGNORECASE):
                errors.append(f"{path}: missing constraint {option} requires {dependency}")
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


def validate_mutation_scope(contents: dict[str, str]) -> list[str]:
    errors = []
    for path, pattern in MUTATION_SCOPE_SURFACES.items():
        if path not in contents:
            errors.append(f"{path}: unavailable")
        elif not re.search(pattern, contents[path]):
            errors.append(f"{path}: missing {MUTATION_SCOPE_JVM_PASSTHROUGH} shim name")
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

    option_surfaces = {}
    for path in (INSTALLER_USAGE, *SETUP_SYNOPSIS_SURFACES):
        try:
            option_surfaces[path] = (REPOSITORY_ROOT / path).read_text(encoding="utf-8")
        except OSError as error:
            fail(f"{path}: unavailable: {error}")
            errors += 1
    for error in validate_setup_options(option_surfaces):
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

    shim_surfaces = {}
    for path in MUTATION_SCOPE_SURFACES:
        try:
            shim_surfaces[path] = (REPOSITORY_ROOT / path).read_text(encoding="utf-8")
        except OSError as error:
            fail(f"{path}: unavailable: {error}")
            errors += 1
    for error in validate_mutation_scope(shim_surfaces):
        fail(error)
        errors += 1

    if errors:
        raise SystemExit(1)

    print(f"[mutation-agent-contracts] validated {checked} shared role contracts, {len(surfaces)} parity surfaces, "
          f"and {len(SETUP_SYNOPSIS_SURFACES)} setup synopsis surfaces")


if __name__ == "__main__":
    main()
