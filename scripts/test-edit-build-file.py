#!/usr/bin/env python3
"""Deterministic tests for the bootstrap build-file editor."""

import subprocess
import sys
from pathlib import Path
import unittest

EDITOR = Path(__file__).resolve().parents[1] / ".mutation-testing" / "edit-build-file.py"
MUTFLOW = 'id("io.github.anschnapp.mutflow") version "1.7.1"'
RESULTS = 'apply(from = rootProject.file(".mutation-testing/mutation-results.gradle.kts"))'


def edit(text: str, *arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(EDITOR), *arguments], input=text, capture_output=True, text=True, check=False,
    )


class EditBuildFileTest(unittest.TestCase):
    def assertEdited(self, text: str, arguments: tuple[str, ...], expected: str) -> None:
        result = edit(text, *arguments)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(expected, result.stdout)

    def assertUnsupported(self, text: str, arguments: tuple[str, ...], reason: str) -> None:
        result = edit(text, *arguments)
        self.assertEqual(2, result.returncode, result.stdout)
        self.assertIn(reason, result.stderr)

    def test_conventional_layout_gets_the_established_edits(self):
        text = 'plugins {\n    kotlin("jvm") version "2.4.21"\n}\n\ndependencies {\n    implementation(kotlin("stdlib"))\n}\n'

        self.assertEdited(text, ("add-to-plugins", MUTFLOW),
                          'plugins {\n    ' + MUTFLOW + '\n    kotlin("jvm") version "2.4.21"\n}\n\n'
                          'dependencies {\n    implementation(kotlin("stdlib"))\n}\n')
        self.assertEdited(text, ("apply-after-plugins", RESULTS),
                          'plugins {\n    kotlin("jvm") version "2.4.21"\n}\n\n' + RESULTS + '\n\n'
                          'dependencies {\n    implementation(kotlin("stdlib"))\n}\n')
        self.assertEdited(text, ("add-to-dependencies", "testImplementation(a)", "testImplementation(b)"),
                          'plugins {\n    kotlin("jvm") version "2.4.21"\n}\n\ndependencies {\n'
                          '    testImplementation(a)\n    testImplementation(b)\n'
                          '    implementation(kotlin("stdlib"))\n}\n')

    def test_one_line_plugins_block_is_expanded(self):
        self.assertEdited('plugins { kotlin("jvm") version "2.4.21" }\n', ("add-to-plugins", MUTFLOW),
                          'plugins {\n    ' + MUTFLOW + '\n    kotlin("jvm") version "2.4.21"\n}\n')
        self.assertEdited("plugins {}\n", ("add-to-plugins", MUTFLOW), "plugins {\n    " + MUTFLOW + "\n}\n")

    def test_spacing_comments_and_code_after_the_opening_brace_are_kept(self):
        self.assertEdited('plugins{ // build plugins\n    kotlin("jvm")\n}\n', ("add-to-plugins", MUTFLOW),
                          'plugins{ // build plugins\n    ' + MUTFLOW + '\n    kotlin("jvm")\n}\n')
        self.assertEdited('plugins { kotlin("jvm")\n    application\n}\n', ("add-to-plugins", MUTFLOW),
                          'plugins {\n    ' + MUTFLOW + '\n    kotlin("jvm")\n    application\n}\n')

    def test_results_apply_follows_plugins_when_buildscript_comes_first(self):
        text = 'import a.B\n\nbuildscript {\n    repositories { mavenCentral() }\n}\n\nplugins {\n    kotlin("jvm")\n}\n'

        self.assertEdited(text, ("apply-after-plugins", RESULTS), text + "\n" + RESULTS + "\n")

    def test_braces_in_comments_strings_and_templates_are_ignored(self):
        text = (
            '/* } { */\nval marker = "}"\nval nested = "${listOf("}").first()}"\nval c = \'{\'\n'
            'val raw = """\n}\n"""\n'
            'plugins {\n    // }\n    kotlin("jvm") /* { */\n}\n'
        )

        self.assertEdited(text, ("apply-after-plugins", RESULTS), text + "\n" + RESULTS + "\n")

    def test_plugins_command_prints_the_block_without_comments(self):
        result = edit('// kotlin("multiplatform")\nplugins {\n    kotlin("jvm") // kotlin("multiplatform")\n}\n'
                      'val name = "kotlin(\\"multiplatform\\")"\n', "plugins")

        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn('kotlin("jvm")', result.stdout)
        self.assertNotIn("multiplatform", result.stdout)

    def test_missing_dependencies_block_is_appended(self):
        self.assertEdited("plugins {\n}\n", ("add-to-dependencies", "testImplementation(a)"),
                          "plugins {\n}\n\ndependencies {\n    testImplementation(a)\n}\n")

    def test_nested_dependencies_block_is_not_used(self):
        text = "plugins {\n}\n\nsubprojects {\n    dependencies {\n    }\n}\n"

        self.assertEdited(text, ("add-to-dependencies", "testImplementation(a)"),
                          text + "\ndependencies {\n    testImplementation(a)\n}\n")

    def test_layouts_without_a_top_level_plugins_block_are_rejected(self):
        self.assertUnsupported("allprojects {\n    plugins {\n    }\n}\n", ("plugins",), "no top-level plugins block")
        self.assertUnsupported("apply(plugin = \"java\")\n", ("add-to-plugins", MUTFLOW), "no top-level plugins block")
        self.assertUnsupported("plugins {\n", ("plugins",), "unbalanced braces")
        self.assertUnsupported('plugins {\n}\nval s = "open\n', ("plugins",), "unterminated string literal")


if __name__ == "__main__":
    unittest.main()
