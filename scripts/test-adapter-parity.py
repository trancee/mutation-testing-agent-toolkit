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
SETUP_SYNOPSIS_LINE = re.compile(r"/mutation-testing setup \[project[ -]path\][^\n`]*")


def option_surfaces():
    paths = (CHECKER["INSTALLER_USAGE"], *CHECKER["SETUP_SYNOPSIS_SURFACES"])
    return {path: (ROOT / path).read_text(encoding="utf-8") for path in paths}


def edit_synopses(content, old, new):
    changed = SETUP_SYNOPSIS_LINE.sub(lambda match: match.group().replace(old, new), content)
    assert changed != content, f"synopsis does not contain {old!r}"
    return changed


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

    def test_setup_synopses_match_installer_and_each_other(self):
        validate = CHECKER["validate_setup_options"]
        contents = option_surfaces()
        self.assertEqual(validate(contents), [])
        required = [path for path, needed in CHECKER["SETUP_SYNOPSIS_SURFACES"].items() if needed]
        for path in required:
            with self.subTest(path=path, change="removed from synopsis, kept in prose"):
                changed = dict(contents, **{path: edit_synopses(contents[path], " [--gated]", "")})
                if "--gated" in SETUP_SYNOPSIS_LINE.sub("", contents[path]):
                    self.assertIn("--gated", changed[path])
                errors = validate(changed)
                self.assertTrue(any(path in e and "differ" in e and "--gated" in e for e in errors), errors)
            with self.subTest(path=path, change="installer-only options added"):
                changed = dict(contents, **{path: edit_synopses(
                    contents[path], " [--module :path]",
                    " [--module :path] [--kotlin-version <v>] [--print-snippet]",
                )})
                errors = validate(changed)
                self.assertIn(
                    f"{path}: setup synopsis lists installer-only --kotlin-version, --print-snippet", errors
                )
            with self.subTest(path=path, change="synopsis removed"):
                changed = dict(contents, **{path: SETUP_SYNOPSIS_LINE.sub("", contents[path])})
                self.assertIn(f"{path}: missing /mutation-testing setup synopsis", validate(changed))

    def test_option_present_in_one_adapter_only_is_reported(self):
        validate = CHECKER["validate_setup_options"]
        contents = option_surfaces()
        for path in (".omp/skills/mutation-testing/SKILL.md", ".github/skills/mutation-testing/SKILL.md"):
            with self.subTest(path=path):
                changed = dict(contents, **{path: edit_synopses(
                    contents[path], " [--module :path]", " [--module :path] [--offline]"
                )})
                errors = validate(changed)
                self.assertTrue(any(path in e and "extra ['--offline']" in e for e in errors), errors)
                self.assertFalse(any(path not in e for e in errors), errors)

    def test_option_constraints_are_required(self):
        validate = CHECKER["validate_setup_options"]
        contents = option_surfaces()
        mutations = (
            ("--gated", "--kmp", r"(`--gated`[^\n]*?)\b[Rr]equires\s+`--kmp`", r"\1does not need `--kmp`"),
            ("--robolectric", "--junit4", r"(`--robolectric`[^\n]*?)\b[Rr]equires(\s+)`--junit4`",
             r"\1no longer requires\2`--junit4`"),
        )
        for path in CHECKER["OPTION_CONSTRAINT_SURFACES"]:
            for option, dependency, pattern, replacement in mutations:
                with self.subTest(path=path, option=option):
                    changed_text, count = re.subn(pattern, replacement, contents[path])
                    self.assertGreater(count, 0)
                    changed = dict(contents, **{path: changed_text})
                    self.assertIn(f"{path}: missing constraint {option} requires {dependency}", validate(changed))

    def test_gated_handoff_must_stay_within_one_statement(self):
        cases = (
            ("reviewer", "hands gated execution to the executor", "the selected module is gated", "the selected module is ready"),
            ("executor", "uses the gated property in the aggregate invocation", "same invocation", "next invocation"),
        )
        for role_name, name, old, new in cases:
            role = CHECKER["ROLES"][role_name]
            contract = next(item for item in role.contracts if item.name == name)
            for path, pattern in ((role.omp_file, contract.omp_pattern), (role.copilot_file, contract.copilot_pattern)):
                with self.subTest(role=role_name, path=path):
                    content = (ROOT / path).read_text(encoding="utf-8")
                    self.assertIsNotNone(re.search(pattern, content, re.IGNORECASE | re.DOTALL))
                    distant, count = re.subn(r"\s+".join(map(re.escape, old.split())), new, content, count=1)
                    self.assertEqual(count, 1)
                    distant += "\n\nUnrelated paragraph: " + old + ".\n"
                    self.assertIsNone(re.search(pattern, distant, re.IGNORECASE | re.DOTALL))

    def test_ambiguous_stale_equivalent_wording_is_rejected_in_both_skills(self):
        surfaces = CHECKER["PARITY_SURFACES"]
        contents = {path: (ROOT / path).read_text(encoding="utf-8") for path in surfaces}
        for path in CHECKER["ANDROID_SCOPE_SURFACES"]:
            with self.subTest(path=path):
                changed = dict(contents, **{path: re.sub(
                    r"matched a killed\s+or", "is ambiguous, matched a killed or", contents[path], count=1
                )})
                self.assertNotEqual(changed[path], contents[path])
                self.assertIn(f"{path}: describes STALE_EQUIVALENT as ambiguous", CHECKER["validate_parity"](changed))
                separate = dict(contents, **{path: contents[path] + "\nDisplay names can be ambiguous.\n"})
                self.assertEqual(CHECKER["validate_parity"](separate), [])

    def test_checker_exits_nonzero_for_removed_copilot_flag_and_recovers(self):
        with tempfile.TemporaryDirectory(prefix="adapter-parity-") as directory:
            root = Path(directory)
            paths = (
                set(CHECKER["PARITY_SURFACES"])
                | set(CHECKER["COROUTINE_GUIDANCE_SURFACES"])
                | set(CHECKER["SETUP_SYNOPSIS_SURFACES"])
                | set(CHECKER["MUTATION_SCOPE_SURFACES"])
                | {CHECKER["INSTALLER_USAGE"]}
            )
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
