#!/usr/bin/env python3
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "install_manager", ROOT / ".mutation-testing/manage-installation.py"
)
MANAGER = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MANAGER
SPEC.loader.exec_module(MANAGER)

class InstallManagerTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="mutation-update-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "toolkit"
        self.target = self.root / "target"
        self.target.mkdir()
        self.settings = self.write(self.target, "settings.gradle.kts",
                                   'rootProject.name = "target"\n\n' + MANAGER.RESULTS_INCLUDE + "\n")
        self.write_source("1")

    def write(self, base, relative, content):
        path = base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def write_source(self, version):
        self.write(self.source, ".mutation-testing/AGENT-USAGE.md", "guide-" + version + "\n")
        self.write(self.source, ".mutation-testing/mutation-results.gradle.kts", "// task-" + version + "\n")
        self.write(self.source, MANAGER.ROBOLECTRIC_TEMPLATE, "// runner-" + version + "\n")
        self.write(self.source, ".mutation-testing/mutation-results-src/build.gradle.kts", "// build-" + version + "\n")
        self.write(self.source, ".mutation-testing/mutation-results-src/main/kotlin/ch/trancee/mutation/Results.kt", "// source-" + version + "\n")
        self.write(self.source, MANAGER.RESULTS_MODEL, "val schemaVersion: Int = 2\n")
        self.write(self.source, ".mutation-testing/mutation-results-src/test/kotlin/ch/trancee/mutation/ResultsTest.kt", "// test-" + version + "\n")
        self.write(self.source, ".omp/agents/test-quality-reviewer.md", "omp-agent-" + version + "\n")
        self.write(self.source, ".omp/skills/mutation-testing/SKILL.md", "omp-skill-" + version + "\n")
        self.write(self.source, ".github/skills/mutation-testing/SKILL.md", "copilot-skill-" + version + "\n")
        names = [
            "reviewer", "saboteur", "executor", "auditor", "refactor-specialist",
        ]
        for name in names:
            self.write(
                self.source,
                ".github/agents/mutation-testing-" + name + ".agent.md",
                "copilot-agent-" + name + "-" + version + "\n",
            )

    def run_manager(self, dry_run=False, force_paths=None, target=None, bootstrap=False, robolectric_module=None):
        manager = MANAGER.InstallManager(
            target or self.target,
            repo_root=self.source,
            dry_run=dry_run,
            force_paths=force_paths,
            bootstrap=bootstrap,
            robolectric_module=robolectric_module,
        )
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = manager.run()
        return status, output.getvalue()

    def install_initial(self):
        status, output = self.run_manager(bootstrap=True)
        self.assertEqual(0, status, output)
        return output

    def install_legacy_build_src(self):
        self.install_initial()
        legacy = {
            "buildSrc/build.gradle.kts": "// build-1\n",
            "buildSrc/src/main/kotlin/ch/trancee/mutation/Results.kt": "// source-1\n",
            "buildSrc/src/test/kotlin/ch/trancee/mutation/ResultsTest.kt": "// test-1\n",
        }
        manifest_path = self.target / MANAGER.MANIFEST_PATH
        manifest = json.loads(manifest_path.read_text())
        for relative, content in legacy.items():
            self.write(self.target, relative, content)
            manifest["managedFiles"][relative] = MANAGER.InstallManager.digest(content.encode())
        self.write(self.target, "buildSrc/build/classes/Results.class", "compiled\n")
        self.write(self.target, "buildSrc/.gradle/9.9.4/fileHashes.bin", "cache\n")
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        return legacy

    def managed_files(self):
        return json.loads((self.target / MANAGER.MANIFEST_PATH).read_text())["managedFiles"]

    def test_clean_update_syncs_canonical_sources_without_build_src(self):
        self.install_initial()
        self.write_source("2")
        status, output = self.run_manager()
        self.assertEqual(0, status, output)
        self.assertEqual("guide-2\n", (self.target / ".mutation-testing/AGENT-USAGE.md").read_text())
        self.assertEqual("// source-2\n", (self.target / ".mutation-testing/mutation-results-src/main/kotlin/ch/trancee/mutation/Results.kt").read_text())
        self.assertFalse((self.target / "buildSrc").exists())
        manifest = json.loads((self.target / ".mutation-testing/manifest.json").read_text())
        self.assertFalse(any(relative.startswith("buildSrc/") for relative in manifest["managedFiles"]))
        self.assertEqual(64, len(manifest["managedFiles"][".mutation-testing/AGENT-USAGE.md"]))
        self.assertIn("UPDATE .mutation-testing/AGENT-USAGE.md", output)

    def test_dry_run_previews_diffs_without_writing(self):
        self.install_initial()
        self.write_source("2")
        guide = self.target / ".mutation-testing/AGENT-USAGE.md"
        manifest = self.target / ".mutation-testing/manifest.json"
        guide_before = guide.read_bytes()
        manifest_before = manifest.read_bytes()
        status, output = self.run_manager(dry_run=True)
        self.assertEqual(0, status, output)
        self.assertIn("UPDATE .mutation-testing/AGENT-USAGE.md", output)
        self.assertIn("DRY RUN: no target files were changed", output)
        self.assertEqual(guide_before, guide.read_bytes())
        self.assertEqual(manifest_before, manifest.read_bytes())

    def test_update_removes_unmodified_legacy_build_src_with_gradle_outputs(self):
        legacy = self.install_legacy_build_src()
        status, output = self.run_manager()
        self.assertEqual(0, status, output)
        for relative in legacy:
            self.assertIn("REMOVE {} (retired)".format(relative), output)
            self.assertNotIn(relative, self.managed_files())
        self.assertIn("REMOVE buildSrc/ (no files remain besides Gradle outputs)", output)
        self.assertFalse((self.target / "buildSrc").exists())
        status, output = self.run_manager()
        self.assertEqual(0, status, output)
        self.assertNotIn("REMOVE", output)

    def test_dry_run_reports_legacy_build_src_removal_without_writing(self):
        legacy = self.install_legacy_build_src()
        manifest_before = (self.target / MANAGER.MANIFEST_PATH).read_bytes()
        status, output = self.run_manager(dry_run=True)
        self.assertEqual(0, status, output)
        self.assertIn("REMOVE buildSrc/build.gradle.kts (retired)", output)
        for relative in legacy:
            self.assertTrue((self.target / relative).exists())
        self.assertEqual(manifest_before, (self.target / MANAGER.MANIFEST_PATH).read_bytes())

    def test_modified_legacy_build_src_file_is_preserved_until_forced(self):
        legacy = self.install_legacy_build_src()
        modified = "buildSrc/src/main/kotlin/ch/trancee/mutation/Results.kt"
        (self.target / modified).write_text("local edit\n")
        status, output = self.run_manager()
        self.assertEqual(2, status, output)
        self.assertIn("CONFLICT {}: retired file diverged".format(modified), output)
        self.assertEqual("local edit\n", (self.target / modified).read_text())
        self.assertIn(modified, self.managed_files())
        self.assertFalse((self.target / "buildSrc/build.gradle.kts").exists())
        self.assertTrue((self.target / "buildSrc/build/classes/Results.class").exists())

        status, output = self.run_manager(force_paths=[modified])
        self.assertEqual(0, status, output)
        self.assertIn("FORCE REMOVE {} (retired)".format(modified), output)
        self.assertFalse((self.target / "buildSrc").exists())
        self.assertFalse(any(relative in self.managed_files() for relative in legacy))

    def test_user_owned_build_src_files_are_kept(self):
        legacy = self.install_legacy_build_src()
        user_file = self.write(self.target, "buildSrc/src/main/kotlin/Conventions.kt", "// user\n")
        status, output = self.run_manager()
        self.assertEqual(0, status, output)
        for relative in legacy:
            self.assertFalse((self.target / relative).exists())
        self.assertEqual("// user\n", user_file.read_text())
        self.assertTrue((self.target / "buildSrc/build/classes/Results.class").exists())
        self.assertFalse((self.target / "buildSrc/src/test").exists())
        self.assertNotIn("REMOVE buildSrc/ ", output)

    def test_legacy_build_src_is_kept_while_results_script_conflicts(self):
        legacy = self.install_legacy_build_src()
        (self.target / MANAGER.RESULTS_SCRIPT).write_text("// local script edit\n")
        self.write_source("2")
        status, output = self.run_manager()
        self.assertEqual(2, status, output)
        self.assertIn("retired file was kept because {} was not updated".format(MANAGER.RESULTS_SCRIPT), output)
        for relative in legacy:
            self.assertTrue((self.target / relative).exists())
            self.assertIn(relative, self.managed_files())

    def test_update_adds_results_include_to_older_settings(self):
        self.install_initial()
        self.settings.write_text('rootProject.name = "target"')
        status, output = self.run_manager(dry_run=True)
        self.assertEqual(0, status, output)
        self.assertIn("UPDATE settings.gradle.kts (include the typed results build)", output)
        self.assertIn("+" + MANAGER.RESULTS_INCLUDE, output)
        self.assertEqual('rootProject.name = "target"', self.settings.read_text())

        status, output = self.run_manager()
        self.assertEqual(0, status, output)
        self.assertEqual('rootProject.name = "target"\n\n' + MANAGER.RESULTS_INCLUDE + "\n", self.settings.read_text())
        self.assertNotIn("settings.gradle.kts", self.managed_files())
        status, output = self.run_manager()
        self.assertEqual(0, status, output)
        self.assertNotIn("UPDATE settings.gradle.kts", output)

    def test_update_adds_results_include_to_groovy_settings(self):
        self.install_initial()
        self.settings.unlink()
        groovy = self.write(self.target, "settings.gradle", "rootProject.name = 'target'\n")
        status, output = self.run_manager()
        self.assertEqual(0, status, output)
        self.assertEqual("rootProject.name = 'target'\n\n" + MANAGER.RESULTS_INCLUDE + "\n", groovy.read_text())
        self.assertFalse(self.settings.exists())

    def test_missing_settings_is_reported_without_creating_one(self):
        self.install_initial()
        self.settings.unlink()
        status, output = self.run_manager()
        self.assertEqual(2, status, output)
        self.assertIn("CONFLICT settings.gradle.kts: no root settings file", output)
        self.assertFalse(self.settings.exists())

    def test_install_leaves_settings_to_the_bootstrap_script(self):
        self.settings.write_text('rootProject.name = "target"\n')
        self.install_initial()
        self.assertEqual('rootProject.name = "target"\n', self.settings.read_text())

    def test_force_rejects_build_src_paths_the_manifest_never_owned(self):
        self.install_initial()
        with self.assertRaises(MANAGER.ManagerError):
            self.run_manager(force_paths=["buildSrc/build.gradle.kts"])

    def test_absent_manifest_is_rejected_without_writing(self):
        marker = self.write(self.target, "keep.txt", "user data\n")
        original = marker.read_bytes()
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            status = MANAGER.main([str(self.target), "--dry-run"])
        self.assertEqual(1, status)
        self.assertIn("Missing .mutation-testing/manifest.json", errors.getvalue())
        self.assertIn("No files were changed", errors.getvalue())
        self.assertEqual(original, marker.read_bytes())
        self.assertEqual([marker, self.settings], sorted(self.target.iterdir()))
        self.assertFalse((self.target / ".mutation-testing").exists())
        public_update = subprocess.run(
            [str(ROOT / "bootstrap.sh"), "update", str(self.target), "--dry-run"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
        )
        self.assertEqual(1, public_update.returncode, public_update.stdout + public_update.stderr)
        self.assertIn("Missing .mutation-testing/manifest.json", public_update.stderr)
        self.assertIn("No files were changed", public_update.stderr)
        self.assertEqual(original, marker.read_bytes())
        self.assertEqual([marker, self.settings], sorted(self.target.iterdir()))

    def test_managed_local_edit_is_preserved_and_force_is_per_file(self):
        self.install_initial()
        relative = ".github/agents/mutation-testing-reviewer.agent.md"
        target_file = self.target / relative
        target_file.write_text("target customization\n")
        self.write_source("2")
        status, output = self.run_manager()
        self.assertEqual(2, status, output)
        self.assertIn("diverged from its last installed hash", output)
        self.assertEqual("target customization\n", target_file.read_text())
        status, output = self.run_manager(force_paths=[relative])
        self.assertEqual(0, status, output)
        self.assertEqual("copilot-agent-reviewer-2\n", target_file.read_text())

    def test_symlinked_destinations_and_target_roots_are_not_followed(self):
        self.install_initial()
        shutil.rmtree(self.target / ".github")
        external = self.root / "external"
        external.mkdir()
        self.write(external, "mutation-testing-reviewer.agent.md", "outside\n")
        (self.target / ".github").symlink_to(external, target_is_directory=True)
        status, output = self.run_manager()
        self.assertEqual(2, status, output)
        self.assertIn("symlinked parent directory", output)
        self.assertEqual("outside\n", (external / "mutation-testing-reviewer.agent.md").read_text())
        root_link = self.root / "target-link"
        root_link.symlink_to(self.target, target_is_directory=True)
        with self.assertRaises(MANAGER.ManagerError):
            MANAGER.InstallManager(root_link, repo_root=self.source)

    def test_symlinked_neutral_root_stops_before_writing_outside(self):
        external = self.root / "external-neutral"
        external.mkdir()
        (self.target / ".mutation-testing").symlink_to(external, target_is_directory=True)
        with self.assertRaises(MANAGER.ManagerError):
            MANAGER.InstallManager(self.target, repo_root=self.source)
        self.assertEqual([], list(external.iterdir()))

    def test_repeat_update_is_idempotent(self):
        first = self.install_initial()
        self.assertIn("UPDATED", first)
        manifest = self.target / ".mutation-testing/manifest.json"
        original = manifest.read_bytes()
        timestamp = manifest.stat().st_mtime_ns
        status, output = self.run_manager()
        self.assertEqual(0, status, output)
        self.assertIn("CURRENT .mutation-testing/manifest.json", output)
        self.assertIn("Update complete: 0 file(s) changed", output)
        self.assertEqual(original, manifest.read_bytes())
        self.assertEqual(timestamp, manifest.stat().st_mtime_ns)

    def test_user_equivalents_file_is_never_managed_or_overwritten(self):
        reviewed = self.write(self.target, ".mutation-testing/equivalents.json", '[{"user": "review"}]\n')
        self.install_initial()
        self.write_source("2")
        status, output = self.run_manager()
        self.assertEqual(0, status, output)
        self.assertEqual('[{"user": "review"}]\n', reviewed.read_text())
        manifest = json.loads((self.target / MANAGER.MANIFEST_PATH).read_text())
        self.assertNotIn(".mutation-testing/equivalents.json", manifest["managedFiles"])

    def test_schema_migration_conflict_stops_all_writes(self):
        self.install_initial()
        guide = self.target / ".mutation-testing/AGENT-USAGE.md"
        manifest = self.target / MANAGER.MANIFEST_PATH
        original_guide = guide.read_bytes()
        original_manifest = manifest.read_bytes()
        conflict = self.target / ".github/agents/mutation-testing-auditor.agent.md"
        conflict.write_text("custom auditor\n")
        self.write_source("2")
        self.write(self.source, MANAGER.RESULTS_MODEL, "val schemaVersion: Int = 3\n")

        status, output = self.run_manager()
        self.assertEqual(2, status, output)
        self.assertIn("Schema migration blocked by conflicts; no files were changed", output)
        self.assertEqual(original_guide, guide.read_bytes())
        self.assertEqual(original_manifest, manifest.read_bytes())
        self.assertEqual("custom auditor\n", conflict.read_text())
        self.assertEqual("val schemaVersion: Int = 2\n", (self.target / MANAGER.RESULTS_MODEL).read_text())

        status, output = self.run_manager(force_paths=[".github/agents/mutation-testing-auditor.agent.md"])
        self.assertEqual(0, status, output)
        self.assertEqual("val schemaVersion: Int = 3\n", (self.target / MANAGER.RESULTS_MODEL).read_text())

    def test_robolectric_runner_is_opt_in_and_updates_the_selected_module(self):
        self.install_initial()
        self.assertFalse((self.target / MANAGER.ROBOLECTRIC_RUNNER).exists())
        status, output = self.run_manager(bootstrap=True, robolectric_module="service")
        self.assertEqual(0, status, output)
        runner = self.target / "service" / MANAGER.ROBOLECTRIC_RUNNER
        self.assertEqual("// runner-1\n", runner.read_text())
        manifest = json.loads((self.target / MANAGER.MANIFEST_PATH).read_text())
        self.assertIn("service/" + MANAGER.ROBOLECTRIC_RUNNER, manifest["managedFiles"])
        self.write_source("2")
        status, output = self.run_manager()
        self.assertEqual(0, status, output)
        self.assertEqual("// runner-2\n", runner.read_text())

    def test_robolectric_runner_conflict_is_preserved(self):
        runner = self.write(self.target, MANAGER.ROBOLECTRIC_RUNNER, "// user runner\n")
        status, output = self.run_manager(dry_run=True, bootstrap=True, robolectric_module=".")
        self.assertEqual(2, status, output)
        self.assertIn("untracked file differs", output)
        self.assertEqual("// user runner\n", runner.read_text())
        self.assertFalse((self.target / MANAGER.MANIFEST_PATH).exists())

    def test_robolectric_runner_symlink_is_preserved(self):
        outside = self.write(self.root, "outside.kt", "// outside\n")
        runner = self.target / MANAGER.ROBOLECTRIC_RUNNER
        runner.parent.mkdir(parents=True)
        runner.symlink_to(outside)
        status, output = self.run_manager(dry_run=True, bootstrap=True, robolectric_module=".")
        self.assertEqual(2, status, output)
        self.assertIn("symlinked file", output)
        self.assertEqual("// outside\n", outside.read_text())
        self.assertFalse((self.target / MANAGER.MANIFEST_PATH).exists())

    def test_multiple_robolectric_modules_remain_managed_on_update(self):
        for module in ("service", "other"):
            status, output = self.run_manager(bootstrap=True, robolectric_module=module)
            self.assertEqual(0, status, output)
        self.write_source("2")
        status, output = self.run_manager()
        self.assertEqual(0, status, output)
        for module in ("service", "other"):
            self.assertEqual("// runner-2\n", (self.target / module / MANAGER.ROBOLECTRIC_RUNNER).read_text())
        self.assertFalse((self.target / MANAGER.ROBOLECTRIC_RUNNER).exists())

    def test_robolectric_canonical_conflict_blocks_generated_runner(self):
        status, output = self.run_manager(bootstrap=True, robolectric_module=".")
        self.assertEqual(0, status, output)
        template = self.target / MANAGER.ROBOLECTRIC_TEMPLATE
        runner = self.target / MANAGER.ROBOLECTRIC_RUNNER
        template.write_text("// local template\n")
        self.write_source("2")
        status, output = self.run_manager()
        self.assertEqual(2, status, output)
        self.assertIn("canonical source " + MANAGER.ROBOLECTRIC_TEMPLATE, output)
        self.assertEqual("// runner-1\n", runner.read_text())

    def test_robolectric_module_path_traversal_is_rejected(self):
        with self.assertRaises(MANAGER.UnsafePath):
            MANAGER.InstallManager(
                self.target, repo_root=self.source, bootstrap=True, robolectric_module="../outside",
            )

    def test_manifest_records_exact_git_source_revision(self):
        subprocess.run(["git", "-C", str(self.source), "init"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "-C", str(self.source), "add", "."], check=True)
        subprocess.run([
            "git", "-C", str(self.source), "-c", "user.name=Fixture",
            "-c", "user.email=fixture@example.invalid", "commit", "-m", "toolkit source fixture",
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        expected = subprocess.run(
            ["git", "-C", str(self.source), "rev-parse", "HEAD"],
            check=True, text=True, stdout=subprocess.PIPE,
        ).stdout.strip()
        status, output = self.run_manager(bootstrap=True)
        self.assertEqual(0, status, output)
        manifest = json.loads((self.target / ".mutation-testing/manifest.json").read_text())
        self.assertEqual(expected, manifest["sourceRevision"])
        self.assertFalse(manifest["sourceWorkingTreeDirty"])

    def test_force_path_traversal_is_rejected(self):
        with self.assertRaises(MANAGER.UnsafePath):
            MANAGER.InstallManager(
                self.target,
                repo_root=self.source,
                force_paths=["../../outside"],
            )

if __name__ == "__main__":
    unittest.main(verbosity=2)
