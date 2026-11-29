#!/usr/bin/env python3
"""Verify adapter parity checks reject missing supported options and fields."""

from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CHECKER = runpy.run_path(str(ROOT / "scripts/check-mutation-agent-contracts.py"))


class AdapterParityTest(unittest.TestCase):
    def test_missing_option_or_field_is_reported_for_each_surface(self):
        surfaces = CHECKER["PARITY_SURFACES"]
        validate = CHECKER["validate_parity"]
        contents = {path: (ROOT / path).read_text(encoding="utf-8") for path in surfaces}
        self.assertEqual(validate(contents), [])

        for path, tokens in surfaces.items():
            for token in tokens:
                with self.subTest(path=path, token=token):
                    changed = dict(contents)
                    changed[path] = changed[path].replace(token, "")
                    errors = validate(changed)
                    self.assertTrue(any(path in error and token in error for error in errors), errors)
                    self.assertEqual(validate(contents), [])

    def test_installer_scope_is_required(self):
        surfaces = CHECKER["PARITY_SURFACES"]
        contents = {path: (ROOT / path).read_text(encoding="utf-8") for path in surfaces}
        for path in surfaces:
            with self.subTest(path=path):
                changed = dict(contents)
                scope = re.search(CHECKER["INSTALLER_SCOPE"], contents[path], re.IGNORECASE)
                self.assertIsNotNone(scope)
                changed[path] = (
                    contents[path][:scope.start()]
                    + scope.group().replace("installer", "other", 1)
                    + contents[path][scope.end():]
                )
                self.assertIn(f"{path}: missing installer-only option scope", CHECKER["validate_parity"](changed))

    def test_android_scope_is_required_in_both_skills(self):
        surfaces = CHECKER["PARITY_SURFACES"]
        contents = {path: (ROOT / path).read_text(encoding="utf-8") for path in surfaces}
        for path in CHECKER["ANDROID_SCOPE_SURFACES"]:
            with self.subTest(path=path):
                changed = dict(contents, **{path: contents[path].replace("remains unsupported", "is supported")})
                self.assertIn(f"{path}: missing Android host-test scope", CHECKER["validate_parity"](changed))

    def test_checker_exits_nonzero_for_removed_copilot_flag_and_recovers(self):
        with tempfile.TemporaryDirectory(prefix="adapter-parity-") as directory:
            root = Path(directory)
            paths = set(CHECKER["PARITY_SURFACES"]) | set(CHECKER["COROUTINE_GUIDANCE_SURFACES"])
            for role in CHECKER["ROLES"].values():
                paths.update((role.omp_file, role.copilot_file))
            paths.add("scripts/check-mutation-agent-contracts.py")
            for relative in paths:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)

            command = [sys.executable, str(root / "scripts/check-mutation-agent-contracts.py")]
            skill = root / ".github/skills/mutation-testing/SKILL.md"
            original = skill.read_text(encoding="utf-8")
            skill.write_text(original.replace("--gated", ""), encoding="utf-8")
            failed = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("missing --gated", failed.stderr)
            skill.write_text(original, encoding="utf-8")
            restored = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(restored.returncode, 0, restored.stderr)

    def test_gated_handoff_is_required_in_both_roles_and_adapters(self):
        cases = (
            ("reviewer", "hands gated execution to the executor"),
            ("executor", "uses the gated property in the aggregate invocation"),
        )
        for role_name, name in cases:
            role = CHECKER["ROLES"][role_name]
            contract = next(item for item in role.contracts if item.name == name)
            for path, pattern in ((role.omp_file, contract.omp_pattern), (role.copilot_file, contract.copilot_pattern)):
                with self.subTest(role=role_name, path=path):
                    content = (ROOT / path).read_text(encoding="utf-8")
                    self.assertIsNotNone(re.search(pattern, content, re.IGNORECASE | re.DOTALL))
                    self.assertIsNone(re.search(pattern, content.replace("-Pmutflow", ""), re.IGNORECASE | re.DOTALL))


if __name__ == "__main__":
    unittest.main()
