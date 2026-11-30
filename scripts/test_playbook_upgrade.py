"""Exercise mixed bases, recovery, and a reviewed upgrade against a synthetic upstream repository.

The upstream is built from template snapshots in `fixtures/playbook_upgrade_templates.json`, so the
test needs no historical commits of this repository.
"""

import json
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import playbook_upgrade as upgrade

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOTS = Path(__file__).resolve().parent / "fixtures/playbook_upgrade_templates.json"
GATE_BASE = "gate-base"
RULES_BASE = "rules-base"
TARGET = "target"


def fixture_git(root, *args):
    subprocess.run(
        ["git", "-c", "core.autocrlf=false", "-c", "user.name=Fixture",
         "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
         "-c", "tag.gpgsign=false", "-c", "core.hooksPath=.git/no-hooks", *args],
        cwd=root, check=True, capture_output=True, timeout=60,
    )


def build_upstream(root):
    """Create a playbook-like repository: base snapshot, an unrelated commit, then the target."""
    snapshots = json.loads(SNAPSHOTS.read_text(encoding="utf-8"))

    def git(*args):
        fixture_git(root, *args)

    def write(files):
        for path, text in files.items():
            destination = root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(text.encode("utf-8"))

    git("init", "--quiet")
    for tag, files, extra in ((GATE_BASE, snapshots["base"], {"README.md": "# Fixture playbook\n"}),
                              (RULES_BASE, {}, {"docs/notes.md": "# Unrelated change\n"}),
                              (TARGET, snapshots["target"], {})):
        write(files)
        write(extra)
        git("add", "--all")
        git("commit", "--quiet", "-m", tag)
        git("tag", tag)


class PlaybookUpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.upstream = Path(directory.name)
        build_upstream(cls.upstream)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.project = Path(directory.name)
        self.git("init", "--quiet")

    def run_command(self, *args, expected=0):
        result = subprocess.run(args, cwd=self.project, capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def git(self, *args):
        return self.run_command("git", "-c", "core.autocrlf=false", *args)

    def commit_project(self):
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgsign=false", "-c", "core.hooksPath=.git/no-hooks",
                 "commit", "--quiet", "-m", "Adopt templates")

    def report(self, *args, expected=0):
        return self.run_command(
            sys.executable, "-B", str(ROOT / "scripts/playbook_upgrade.py"),
            "--upstream", str(self.upstream), "--target", TARGET, *args, expected=expected,
        )

    def write(self, path, text):
        destination = self.project / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8", newline="\n")

    def read(self, path):
        return (self.project / path).read_text(encoding="utf-8")

    def template(self, path, ref):
        source = "templates/" + path.replace(".claude/agents/", "agents/", 1)
        blob = upgrade.blob_at(self.upstream, upgrade.commit(self.upstream, ref), source)
        self.assertIsNotNone(blob, f"{source} at {ref}")
        return blob.decode()

    def record(self, path, ref):
        source = "templates/" + path.replace(".claude/agents/", "agents/", 1)
        return upgrade.entry(path, source, upgrade.commit(self.upstream, ref), self.template(path, ref).encode())

    def manifest(self, records):
        self.write(upgrade.MANIFEST, json.dumps({"schema_version": 1, "files": records}, indent=2))

    def test_mixed_base_upgrade_keeps_local_settings_and_runs_full_gate(self):
        check = "scripts/check.py"
        docs = "scripts/check_docs.py"
        shell = "scripts/gate_shell.py"
        ratchet = "scripts/ratchet.py"
        claude = "CLAUDE.md"
        role = ".claude/agents/qa-tester.md"
        python = shlex.quote(Path(sys.executable).as_posix()) + " -B"
        data = {
            check: (GATE_BASE, self.template(check, GATE_BASE).replace(
                "STEPS = [\n",
                'STEPS = [\n'
                f'    {{"name": "docs", "command": {python + " scripts/check_docs.py"!r}}},\n'
                f'    {{"name": "ratchet", "command": {python + " scripts/ratchet.py check"!r}}},\n',
            )),
            docs: (GATE_BASE, self.template(docs, GATE_BASE).replace('"README.md"', '"README.md", "notes.md"')),
            shell: (GATE_BASE, self.template(shell, GATE_BASE)),
            ratchet: (GATE_BASE, self.template(ratchet, GATE_BASE).replace(
                "METRICS = [\n",
                f'METRICS = [\n    {{"name": "warnings", "command": {python + " metric.py"!r}}},\n',
            )),
            claude: (RULES_BASE, self.template(claude, RULES_BASE).splitlines()[0].replace(
                "{{PROJECT_NAME}}", "Fixture",
            ) + "\n\nUse the brief and tests workflow.\n"),
            role: (RULES_BASE, self.template(role, RULES_BASE).split("\n---\n", 1)[0]
                   + "\n---\n\nQA also checks the fixture's sample input.\n"),
        }
        for path, (_, text) in data.items():
            self.write(path, text)
        self.write("docs/lessons.md", "# Lessons\n")
        self.write("docs/backlog.md", "# Backlog\n")
        self.write("docs/decisions.md", "# Decisions\n\nD1. Use briefs and tests for specifications.\n")
        self.write("notes.md", "# Local notes\n")
        self.write("metric.py", "print(3)\n")
        self.run_command(sys.executable, "-B", ratchet, "init")
        self.assertIn("all gates passed", self.run_command(sys.executable, "-B", check))
        baseline = (self.project / "quality/baseline.json").read_bytes()
        self.write(".gitignore", "tmp/\n")
        self.commit_project()

        # A staged edit, an untracked file and CRLF in an unchanged copied helper all survive assessment.
        self.write("notes.md", "# Local notes\n\nStaged edit.\n")
        self.git("add", "notes.md")
        self.write("scratch.txt", "Untracked edit.\n")
        helper = self.project / shell
        helper.write_bytes(helper.read_bytes().replace(b"\n", b"\r\n"))
        before = self.git("status", "--porcelain=v1")
        preview = self.report(*(
            part for path, (ref, _) in data.items()
            for part in ("--entry", path, self.record(path, ref)["template"], ref)
        ))
        self.assertEqual(before, self.git("status", "--porcelain=v1"))
        self.assertFalse((self.project / upgrade.MANIFEST).exists())
        self.assertIn(b"\r\n", helper.read_bytes())
        for message in ("unchanged copy: propose replacement", "adapted copy: review three-way merge",
                        "adapted copy: merge conflict", "templates/PROJECT_RULES.md", "templates/roles/qa-tester.md"):
            self.assertIn(message, preview)
        self.assertIn("Staged edit.", self.read("notes.md"))
        self.assertEqual(self.read("scratch.txt"), "Untracked edit.\n")

        # Apply the reviewed previews and the manual resolutions.
        for path in (check, ratchet):
            merged, conflicted = upgrade.merge_preview(
                self.read(path).encode(), self.template(path, GATE_BASE).encode(),
                self.template(path, TARGET).encode(),
            )
            self.assertFalse(conflicted, path)
            self.write(path, merged.decode())
        self.write(shell, self.template(shell, TARGET))
        self.write(docs, self.template(docs, TARGET).replace('"README.md"', '"README.md", "notes.md"'))
        self.write(claude, self.template(claude, TARGET).replace("{{PROJECT_NAME}}", "Fixture"))
        self.write("PROJECT_RULES.md", data[claude][1])
        self.write(role, self.template(role, TARGET))
        self.write("docs/roles/qa-tester.md", data[role][1].split("\n---\n\n", 1)[1])
        results = [json.loads(line) for line in re.findall(r"target entry \(after acceptance\): (.+)", preview)]
        for path, source in (("PROJECT_RULES.md", "templates/PROJECT_RULES.md"),
                             ("docs/roles/qa-tester.md", "templates/roles/qa-tester.md")):
            established = self.report("--entry", path, source, TARGET)
            results.append(json.loads(re.search(r"Confirmed base entry: (.+)", established)[1]))
        self.manifest(results)
        self.assertIn("Use the brief and tests workflow.", self.read("PROJECT_RULES.md"))
        self.assertIn("sample input", self.read("docs/roles/qa-tester.md"))
        self.assertFalse((self.project / "openspec").exists())
        self.assertEqual((self.project / "quality/baseline.json").read_bytes(), baseline)
        self.assertIn("all gates passed", self.run_command(sys.executable, "-B", check))
        self.assertIn("notes.md:1: broken link", self.fail_docs_gate(check))
        self.write("notes.md", "# Local notes\n\nStaged edit.\n")
        self.write("metric.py", "print(3)\nraise SystemExit(1)\n")
        self.assertIn("command failed", self.run_command(sys.executable, "-B", check, expected=1))
        self.write("metric.py", "print(3)\n")
        repeated = self.report()
        for message in ("propose replacement", "review three-way merge", "merge conflict", "template split"):
            self.assertNotIn(message, repeated)

    def fail_docs_gate(self, check):
        self.write("notes.md", "[Broken](missing.md)\n")
        return self.run_command(sys.executable, "-B", check, expected=1)

    def test_recovery_uses_first_copy_and_leaves_uncertain_bases_open(self):
        path = "scripts/check.py"
        self.write(path, self.template(path, GATE_BASE))
        before_first_commit = self.report("--find-base", path, "templates/scripts/check.py")
        self.assertIn("exact content match to working file", before_first_commit)
        self.write("CLAUDE.md", "# Already adapted before first commit\n")
        self.commit_project()
        self.write(path, self.read(path) + "# Adapted since adoption.\n")
        result = self.report("--find-base", path, "templates/scripts/check.py",
                             "--find-base", "CLAUDE.md", "templates/CLAUDE.md")
        self.assertIn("exact content match to project addition", result)
        self.assertIn("proposal / open: confirm the base commit", result)
        self.assertIn("proposal / open: no exact match", result)

    def test_base_from_unrelated_fetched_history_resolves(self):
        """docs/11 "Split provenance": a base from an earlier repository works once its history is fetched."""
        path, source = "scripts/gate_shell.py", "templates/scripts/gate_shell.py"
        legacy_text = "# Earlier repository copy.\n" + self.template(path, GATE_BASE)
        with tempfile.TemporaryDirectory() as directory:
            upstream, earlier = Path(directory) / "upstream", Path(directory) / "earlier"
            upstream.mkdir()
            earlier.mkdir()
            build_upstream(upstream)
            fixture_git(earlier, "init", "--quiet")
            (earlier / "templates/scripts").mkdir(parents=True)
            (earlier / source).write_bytes(legacy_text.encode("utf-8"))
            fixture_git(earlier, "add", "--all")
            fixture_git(earlier, "commit", "--quiet", "-m", "earlier")
            base = upgrade.commit(earlier, "HEAD")
            self.write(path, legacy_text + "# Local edit.\n")

            def report(*args, expected=0):
                return self.run_command(sys.executable, "-B", str(ROOT / "scripts/playbook_upgrade.py"),
                                        "--upstream", str(upstream), "--target", TARGET, *args, expected=expected)

            report("--entry", path, source, base, expected=1)  # base unknown before the fetch
            fixture_git(upstream, "fetch", "--quiet", "--no-tags", str(earlier),  # the refspec docs/11 shows
                        "+refs/heads/*:refs/earlier/heads/*", "+refs/tags/*:refs/earlier/tags/*")
            self.manifest([upgrade.entry(path, source, base, legacy_text.encode("utf-8"))])
            result = report()
            self.assertIn("adapted copy", result)
            target_entry = json.loads(re.search(r"target entry \(after acceptance\): (.+)", result)[1])
            self.assertEqual(target_entry["base_commit"], upgrade.commit(upstream, TARGET))
            self.assertIn("no exact match", report("--find-base", path, source))

    def test_invalid_record_fails_and_missing_project_file_needs_review(self):
        path = "scripts/check.py"
        record = self.record(path, GATE_BASE)
        self.manifest([record])
        self.assertIn("manual review: project file missing", self.report())
        self.manifest([{**record, "base_sha256": "0" * 64}])
        self.assertIn("recorded base does not match", self.report(expected=1))
        for invalid in ("scripts/../check.py", ".git /config"):
            self.manifest([{**record, "path": invalid}])
            self.assertIn("expected a repository-relative path", self.report(expected=1))

    def test_internal_link_is_reported_without_reading_its_target(self):
        path = "scripts/check.py"
        self.manifest([self.record(path, GATE_BASE)])
        self.write("other.py", self.template(path, GATE_BASE))
        link = self.project / path
        link.parent.mkdir()
        try:
            link.symlink_to(self.project / "other.py")
        except OSError as error:
            self.skipTest(f"symbolic links unavailable: {error}")
        report = self.report()
        self.assertIn("manual review: linked project path", report)
        self.assertNotIn("propose replacement", report)
        self.assertNotIn("target entry", report)


if __name__ == "__main__":
    unittest.main()
