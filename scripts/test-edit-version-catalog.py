#!/usr/bin/env python3
"""Deterministic tests for the bootstrap version-catalog editor."""

import subprocess
import sys
from pathlib import Path
import unittest

EDITOR = Path(__file__).resolve().parents[1] / ".mutation-testing" / "edit-version-catalog.py"
MUTFLOW_PLUGIN = ("ensure-plugin", "mutflow", "io.github.anschnapp.mutflow", "mutflow", "1.10.0")
KOTLIN_PLUGIN = ("ensure-plugin", "kotlin-multiplatform", "org.jetbrains.kotlin.multiplatform", "kotlin", "2.5.0")
JUNIT4_LIBRARY = ("ensure-library", "mutflow-junit4", "io.github.anschnapp.mutflow:mutflow-junit4", "mutflow", "1.10.0")


def run(text: str, *arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(EDITOR), *arguments], input=text, capture_output=True, text=True, check=False,
    )


class EditVersionCatalogTest(unittest.TestCase):
    def assertEdited(self, text: str, arguments: tuple[str, ...], expected: str) -> None:
        result = run(text, *arguments)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(expected, result.stdout)

    def assertUnsupported(self, text: str, arguments: tuple[str, ...], reason: str) -> None:
        result = run(text, *arguments)
        self.assertEqual(2, result.returncode, result.stdout)
        self.assertIn(reason, result.stderr)

    def test_missing_sections_are_appended(self):
        self.assertEdited("", MUTFLOW_PLUGIN,
                          '[versions]\nmutflow = "1.10.0"\n\n'
                          '[plugins]\nmutflow = { id = "io.github.anschnapp.mutflow", version.ref = "mutflow" }\n')

    def test_entries_go_after_the_last_entry_and_keep_comments(self):
        text = ('# shared\n[versions]\nkotlin = "2.5.0" # compiler\n\n'
                '[plugins]\n# tools\nother = { id = "x.y", version = "1" }\n\n[bundles]\n')
        self.assertEdited(text, KOTLIN_PLUGIN,
                          '# shared\n[versions]\nkotlin = "2.5.0" # compiler\n\n'
                          '[plugins]\n# tools\nother = { id = "x.y", version = "1" }\n'
                          'kotlin-multiplatform = { id = "org.jetbrains.kotlin.multiplatform", version.ref = "kotlin" }\n'
                          '\n[bundles]\n')

    def test_matching_entries_are_reused_unchanged(self):
        text = ('[versions]\nmf = "1.10.0"\n\n[libraries]\n'
                'runner = { group = "io.github.anschnapp.mutflow", name = "mutflow-junit4", version.ref = "mf" }\n\n'
                '[plugins]\nmutation = {\n    id = "io.github.anschnapp.mutflow",\n    version = "1.10.0",\n}\n'
                'kmp = "org.jetbrains.kotlin.multiplatform:2.5.0"\n')
        for arguments in (MUTFLOW_PLUGIN, KOTLIN_PLUGIN, JUNIT4_LIBRARY):
            self.assertEdited(text, arguments, text)
        self.assertEdited(text, ("accessor", "plugin", "io.github.anschnapp.mutflow"), "libs.plugins.mutation\n")
        self.assertEdited(text, ("accessor", "plugin", "org.jetbrains.kotlin.multiplatform"), "libs.plugins.kmp\n")
        self.assertEdited(text, ("accessor", "library", "io.github.anschnapp.mutflow:mutflow-junit4"),
                          "libs.runner\n")

    def test_library_reuses_the_mutflow_version_key(self):
        text = '[versions]\nmutflow = "1.10.0"\n'
        self.assertEdited(text, JUNIT4_LIBRARY,
                          '[versions]\nmutflow = "1.10.0"\n\n[libraries]\n'
                          'mutflow-junit4 = { module = "io.github.anschnapp.mutflow:mutflow-junit4", '
                          'version.ref = "mutflow" }\n')
        self.assertEdited('[libraries]\nmutflow-junit4 = { module = "a:b", version = "1" }\n',
                          ("accessor", "library", "a:b"), "libs.mutflow.junit4\n")

    def test_conflicts_are_refused(self):
        self.assertUnsupported('[plugins]\nmf = { id = "io.github.anschnapp.mutflow", version = "1.9.0" }\n',
                               MUTFLOW_PLUGIN, "catalog plugin 'mf' for io.github.anschnapp.mutflow has 1.9.0")
        self.assertUnsupported('[plugins]\nkmp = { id = "org.jetbrains.kotlin.multiplatform" }\n',
                               KOTLIN_PLUGIN, "has no resolvable version")
        self.assertUnsupported('[plugins]\nmutflow = { id = "other.plugin", version = "1" }\n',
                               MUTFLOW_PLUGIN, "alias 'mutflow' already names another plugin")
        self.assertUnsupported('[versions]\nkotlin = "2.4.21"\n', KOTLIN_PLUGIN,
                               "catalog version 'kotlin' is 2.4.21; expected 2.5.0")
        self.assertUnsupported('[versions]\nkotlin = { strictly = "2.5.0" }\n', KOTLIN_PLUGIN,
                               "catalog version 'kotlin' is not a plain string")
        self.assertUnsupported("", ("accessor", "plugin", "io.github.anschnapp.mutflow"), "no catalog plugin entry")


if __name__ == "__main__":
    unittest.main()
