#!/usr/bin/env python3
"""Verify guidance checks reject missing rules in each native profile."""

from pathlib import Path
import re
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
CHECKER = runpy.run_path(str(ROOT / "scripts/check-mutation-agent-contracts.py"))
ROLES = CHECKER["ROLES"]


class GuidanceContractTest(unittest.TestCase):
    def test_removed_rule_is_detected_in_each_adapter(self):
        cases = (
            ("saboteur", "handles coroutine scheduling and cooperative cancellation", "StandardTestDispatcher"),
            ("saboteur", "handles coroutine scheduling and cooperative cancellation", "thread"),
            ("saboteur", "handles coroutine scheduling and cooperative cancellation", "outlives"),
            ("saboteur", "handles coroutine scheduling and cooperative cancellation", "switch"),
            ("saboteur", "handles coroutine scheduling and cooperative cancellation", "suspending action"),
            ("saboteur", "uses whole-method wrapping only for compatible JUnit 4 suites", "wrapTestMethods = true"),
            ("refactor specialist", "preserves coroutine scheduling and uses cooperative timeouts", "StandardTestDispatcher"),
            ("refactor specialist", "preserves coroutine scheduling and uses cooperative timeouts", "test thread"),
            ("refactor specialist", "preserves coroutine scheduling and uses cooperative timeouts", "outlives"),
            ("refactor specialist", "preserves coroutine scheduling and uses cooperative timeouts", "switch"),
            ("refactor specialist", "preserves coroutine scheduling and uses cooperative timeouts", "migrate"),
            ("refactor specialist", "avoids nested JUnit 4 whole-method wrappers", "wrapTestMethods = true"),
            ("saboteur", "keeps the plugin gated and edits only the gated extension", "do not add or apply"),
            ("saboteur", "keeps the plugin gated and edits only the gated extension", "edit only the gated"),
            ("refactor specialist", "skips reviewed equivalent survivors", "Skip survivors classified as `equivalent`"),
            ("auditor", "distinguishes generated-test instrumentation from assertion gaps", "independent evidence"),
            ("saboteur", "shares gated KMP tests through the MutationScope shim", "never put a"),
            ("saboteur", "shares gated KMP tests through the MutationScope shim", "-Xexpect-actual-classes"),
            ("saboteur", "shares gated KMP tests through the MutationScope shim", "placeholder"),
            ("saboteur", "shares gated KMP tests through the MutationScope shim", "`@MutFlowTest` from"),
            ("saboteur", "leaves the aggregate MutationScope typealias to the generator", "do not write the"),
            ("reviewer", "compiles ordinary test compilations after shim changes", "unverified"),
            ("refactor specialist", "edits gated shared tests in place through MutationScope", "never import MutFlow"),
        )
        for role_name, contract_name, missing in cases:
            role = ROLES[role_name]
            contract = next(item for item in role.contracts if item.name == contract_name)
            for path, pattern in (
                (role.omp_file, contract.omp_pattern),
                (role.copilot_file, contract.copilot_pattern),
            ):
                with self.subTest(role=role_name, contract=contract_name, path=path):
                    content = (ROOT / path).read_text(encoding="utf-8")
                    self.assertIsNotNone(re.search(pattern, content, re.IGNORECASE | re.DOTALL))
                    self.assertIn(missing, content)
                    modified = content.replace(missing, "")
                    self.assertIsNone(re.search(pattern, modified, re.IGNORECASE | re.DOTALL))

    def test_coroutine_guidance_surfaces_reject_missing_or_stale_rules(self):
        surfaces = CHECKER["COROUTINE_GUIDANCE_SURFACES"]
        validate = CHECKER["validate_coroutine_guidance"]
        contents = {path: (ROOT / path).read_text(encoding="utf-8") for path in surfaces}
        self.assertEqual(validate(contents), [])
        for path, requires_rule in surfaces.items():
            if requires_rule:
                with self.subTest(path=path, change="missing rule"):
                    changed = dict(contents, **{path: contents[path].replace("outlives", "")})
                    self.assertIn(f"{path}: missing coroutine session rule", validate(changed))
            with self.subTest(path=path, change="stale rule"):
                changed = dict(contents, **{path: contents[path] + "\nDispatcher hops can lose the session.\n"})
                self.assertIn(f"{path}: repeats stale coroutine session guidance", validate(changed))

    def test_mutation_scope_passthrough_name_is_pinned(self):
        surfaces = CHECKER["MUTATION_SCOPE_SURFACES"]
        validate = CHECKER["validate_mutation_scope"]
        contents = {path: (ROOT / path).read_text(encoding="utf-8") for path in surfaces}
        self.assertEqual(validate(contents), [])
        for path in surfaces:
            with self.subTest(path=path):
                changed = dict(contents, **{path: contents[path].replace("MutationScope.jvm.kt", "MutationScope.kt")})
                self.assertEqual(validate(changed), [f"{path}: missing MutationScope.jvm.kt shim name"])

    def test_stale_coroutine_guidance_is_rejected_in_profiles(self):
        stale = CHECKER["STALE_COROUTINE_GUIDANCE"]
        for role_name in ("saboteur", "refactor specialist"):
            role = ROLES[role_name]
            for path in (role.omp_file, role.copilot_file):
                with self.subTest(path=path):
                    content = (ROOT / path).read_text(encoding="utf-8")
                    self.assertIsNone(re.search(stale, content, re.IGNORECASE))
                    self.assertIsNotNone(re.search(stale, content + "\nKeep scheduler work on the session thread.", re.IGNORECASE))
                    self.assertIsNotNone(re.search(
                        stale, content + "\nWhere compatible, wrap the whole `runTest` in `MutFlow.underTest`.",
                        re.IGNORECASE,
                    ))


if __name__ == "__main__":
    unittest.main()
