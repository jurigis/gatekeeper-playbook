"""Check exported resources and detect broken host adapter configurations without invoking agents."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import check_repository
import package_codex

ROOT = Path(__file__).resolve().parents[1]


class HostAdapterTests(unittest.TestCase):
    def test_export_contains_workflow_and_all_playbook_resources(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = package_codex.export_skill(Path(directory) / "gate-run")
            self.assertEqual((bundle / "SKILL.md").read_bytes(), (ROOT / "skills/gate-run/SKILL.md").read_bytes())
            for folder in ("docs", "templates"):
                for source in (ROOT / folder).rglob("*"):
                    if source.is_file() and "__pycache__" not in source.parts and source.suffix != ".pyc":
                        target = bundle / "playbook" / source.relative_to(ROOT)
                        self.assertEqual(target.read_bytes(), source.read_bytes(), str(target))
            self.assertTrue((bundle / "references/hosts.md").is_file())
            helper = Path("scripts/playbook_upgrade.py")
            self.assertEqual((bundle / "playbook" / helper).read_bytes(), (ROOT / helper).read_bytes())
            findings, count = check_repository.check_links(bundle / "playbook")
            self.assertGreater(count, 0)
            self.assertEqual(findings, [])
            self.assertEqual(check_repository.check_adapters(bundle / "playbook"), [])

    def test_existing_destination_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "keep.txt"
            path.write_text("existing", encoding="utf-8")
            with self.assertRaises(ValueError):
                package_codex.export_skill(directory)
            self.assertEqual(path.read_text(encoding="utf-8"), "existing")

    def test_source_overlap_is_rejected(self):
        with self.assertRaises(ValueError):
            package_codex.export_skill(ROOT / "skills/gate-run/export")

    def test_broken_adapter_toml_and_missing_shared_role_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for folder in ("roles", "agents", "codex/agents"):
                shutil.copytree(ROOT / "templates" / folder, root / "templates" / folder)
            self.assertEqual(check_repository.check_adapters(root), [])
            (root / "templates/codex/agents/qa-tester.toml").write_text("name = [", encoding="utf-8")
            (root / "templates/roles/architecture-reviewer.md").unlink()
            findings = check_repository.check_adapters(root)
            self.assertTrue(any("invalid TOML" in item for item in findings))
            self.assertTrue(any("role set" in item for item in findings))

    def test_portable_version_drift_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(ROOT / ".claude-plugin", root / ".claude-plugin")
            shutil.copy2(ROOT / "LICENSE", root / "LICENSE")
            (root / "skills/gate-run").mkdir(parents=True)
            (root / "skills/gate-run/SKILL.md").touch()
            portable = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
            portable["version"] = "99.0.0"
            (root / "plugin.json").write_text(json.dumps(portable), encoding="utf-8")
            findings = check_repository.check_metadata(root)
            self.assertTrue(any("portable and Claude version differ" in item for item in findings))


if __name__ == "__main__":
    unittest.main()
