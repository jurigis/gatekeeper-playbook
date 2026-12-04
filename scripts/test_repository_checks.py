"""Fixtures for repository validation and command failure handling. No network or installations."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import check
import check_repository


class RepositoryTests(unittest.TestCase):
    def test_links_detect_missing_targets_but_ignore_examples_and_urls(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            (root / "docs/exists.md").write_text("# Exists\n", encoding="utf-8")
            (root / "README.md").write_text(
                '[valid](docs/exists.md#heading)\n[broken](docs/missing.md)\n'
                '[web](https://example.com/missing)\n`[inline](missing.md)`\n'
                '```md\n[example](missing.md)\n```\n'
                '~~~md\n[example](missing.md)\n~~~\n', encoding="utf-8",
            )
            findings, count = check_repository.check_links(root)
            self.assertEqual(count, 2)
            self.assertEqual(len(findings), 1)
            self.assertIn("docs/missing.md", findings[0])

    def test_no_documents_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            findings, count = check_repository.check_links(Path(directory))
            self.assertEqual(count, 0)
            self.assertTrue(findings)

    def test_metadata_mismatch_and_missing_skill_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".claude-plugin").mkdir()
            plugin = {"name": "example", "version": "1.0.0", "license": "MIT"}
            entry = dict(plugin, source="./")
            (root / ".claude-plugin/plugin.json").write_text(json.dumps(plugin), encoding="utf-8")
            (root / "plugin.json").write_text(json.dumps(plugin), encoding="utf-8")
            marketplace = root / ".claude-plugin/marketplace.json"
            marketplace.write_text(json.dumps({"plugins": [entry]}), encoding="utf-8")
            (root / "LICENSE").touch()
            skill = root / "skills/gate-run/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.touch()
            self.assertEqual(check_repository.check_metadata(root), [])
            entry["version"] = "2.0.0"
            marketplace.write_text(json.dumps({"plugins": [entry]}), encoding="utf-8")
            skill.unlink()
            findings = check_repository.check_metadata(root)
            self.assertEqual(len(findings), 2)
            self.assertTrue(any("version differ" in item for item in findings))
            self.assertTrue(any("skill entry point" in item for item in findings))

    def test_reviewer_briefs_need_evidence_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fields = "Gate logs: <a>\nEvidence already produced: <b>\nAssigned check: <c>\n"
            good = ("# Briefs\n\n## Implementation brief\n\n```\nGoal: <x>\n```\n\n"
                    "## Reviewer brief (read-only)\n\n```\nReview <diff>.\n" + fields + "```\n")
            for name in check_repository.BRIEF_FILES:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(good, encoding="utf-8")
            self.assertEqual(check_repository.check_briefs(root), [])
            broken = good.replace("Assigned check: <c>\n", "")
            (root / check_repository.BRIEF_FILES[0]).write_text(broken, encoding="utf-8")
            findings = check_repository.check_briefs(root)
            self.assertEqual(len(findings), 1)
            self.assertIn("Assigned check:", findings[0])
            (root / check_repository.BRIEF_FILES[1]).write_text("# Briefs\n", encoding="utf-8")
            self.assertTrue(any("no reviewer brief" in item for item in check_repository.check_briefs(root)))

    def test_malformed_metadata_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".claude-plugin").mkdir()
            (root / ".claude-plugin/plugin.json").write_text("{", encoding="utf-8")
            self.assertTrue(check_repository.check_metadata(root))

    def test_language_inventory_includes_untracked_files(self):
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run(["git", "init", "--quiet", directory], check=True)
            path = Path(directory) / "new.md"
            path.write_text("New content " + chr(0x00E4) + "\n", encoding="utf-8")
            # Run the real language gate in an isolated repository without staging its files.
            script = Path(__file__).resolve().with_name("check_language.py")
            result = subprocess.run(
                [sys.executable, "-B", str(script)], cwd=directory,
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("new.md:1:", result.stdout)


class RunnerTests(unittest.TestCase):
    def test_failure_does_not_hide_later_checks(self):
        steps = [("first", ["tool"]), ("second", ["tool"])]
        results = [subprocess.CompletedProcess([], 1), subprocess.CompletedProcess([], 0)]
        output = io.StringIO()
        with patch.object(check, "STEPS", steps), patch.object(check.shutil, "which", return_value="tool"):
            with patch.object(check.subprocess, "run", side_effect=results) as runner:
                with contextlib.redirect_stdout(output):
                    self.assertEqual(check.main(), 1)
                self.assertEqual(runner.call_count, 2)
        self.assertNotIn("all repository checks passed", output.getvalue())

    def test_missing_executable_is_not_green(self):
        with patch.object(check, "STEPS", [("missing", ["missing"])]):
            with patch.object(check.shutil, "which", return_value=None):
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(check.main(), 1)


if __name__ == "__main__":
    unittest.main()
