"""Regression tests for the executable gate templates (standard library only).

Run from the repository root: python -B scripts/test_gate_templates.py
"""
import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

TEMPLATES = Path(__file__).resolve().parents[1] / "templates" / "scripts"


def load_template(name):
    spec = importlib.util.spec_from_file_location(name, TEMPLATES / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    with patch.object(sys, "path", [str(TEMPLATES)] + sys.path):
        spec.loader.exec_module(module)
    return module


check = load_template("check")
gate_shell = load_template("gate_shell")
check_openspec = load_template("check_openspec")
ratchet = load_template("ratchet")


class OpenSpecGateTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / "openspec").mkdir()
        self.tools = Path("tooling/openspec")
        self.cli = self.root / self.tools / "node_modules/@fission-ai/openspec/bin/openspec.js"
        self.cli.parent.mkdir(parents=True)
        self.cli.touch()

    def test_locked_cli_runs_from_project_root(self):
        completed = subprocess.CompletedProcess([], 0, '{"items":[{"valid":true}]}')
        with patch.object(check_openspec.subprocess, "run", return_value=completed) as runner:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_openspec.check(self.root, self.tools), 0)
        self.assertEqual(runner.call_args.args[0], [
            "node", str(self.cli), "validate", "--all", "--strict", "--no-interactive", "--json",
        ])
        self.assertEqual(runner.call_args.kwargs["cwd"], self.root)

    def test_empty_report_and_validator_failure_fail_gate(self):
        cases = [
            (0, '{"items":[]}'), (0, '{}'), (0, '{"items":[null]}'),
            (0, '{"items":[{"valid":false}]}'), (1, '{"items":[{"valid":true}]}'),
        ]
        for exit_code, report in cases:
            with self.subTest(exit_code=exit_code, report=report):
                result = subprocess.CompletedProcess([], exit_code, report)
                with patch.object(check_openspec.subprocess, "run", return_value=result):
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        self.assertEqual(check_openspec.check(self.root, self.tools), 1)

    def test_missing_local_cli_does_not_fall_back_to_global_install(self):
        self.cli.unlink()
        with patch.object(check_openspec.subprocess, "run") as runner:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(check_openspec.check(self.root, self.tools), 1)
        runner.assert_not_called()


class RatchetTests(unittest.TestCase):
    def test_failed_measurement_with_numeric_output_is_rejected(self):
        with patch.object(ratchet.gate_shell, "run", return_value=(1, "0\n", "failed")):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    ratchet.measure({"name": "errors", "command": "measure"})
        self.assertEqual(raised.exception.code, 2)

    def test_successful_measurement_is_accepted(self):
        with patch.object(ratchet.gate_shell, "run", return_value=(0, "errors: 3\n", "")):
            self.assertEqual(ratchet.measure({"name": "errors", "command": "measure"}), 3)

    def test_empty_measurement_is_rejected(self):
        with patch.object(ratchet.gate_shell, "run", return_value=(0, "", "")):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    ratchet.measure({"name": "errors", "command": "measure"})
        self.assertEqual(raised.exception.code, 2)


class GateTests(unittest.TestCase):
    def run_gate(self, steps, arguments=(), result=(0, "", ""), existing_logs=None):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            for log_name, text in (existing_logs or {}).items():
                (Path(directory) / log_name).write_text(text, encoding="utf-8")
            argv = ["check.py", "--out-dir", directory] + list(arguments)
            with patch.object(check, "STEPS", steps), patch.object(sys, "argv", argv):
                with patch.object(check.gate_shell, "describe", return_value="test shell"):
                    with patch.object(check.gate_shell, "run", return_value=result) as runner:
                        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                            code = 0
                            try:
                                check.main()
                            except SystemExit as error:
                                code = error.code
                        name = ("check-quick.log" if "--quick" in arguments
                                else "check-partial.log" if "--only" in arguments else "check.log")
                        log_file = Path(directory) / name
                        self.log_text = log_file.read_text(encoding="utf-8") if log_file.exists() else None
                        self.existing_logs = {n: (Path(directory) / n).read_text(encoding="utf-8")
                                              for n in (existing_logs or {})}
                        self.log_paths = [call.kwargs.get("log_path") for call in runner.call_args_list]
                        self.commands = [call.args[0] for call in runner.call_args_list]
                        self.other_logs = sorted(p.name for p in Path(directory).glob("*.log") if p.name != name)
                        return code, output.getvalue(), runner.call_count

    def test_all_skipped_is_incomplete(self):
        code, output, calls = self.run_gate([
            {"name": "test", "command": "test", "skip": "not configured"},
        ])
        self.assertEqual(code, 1)
        self.assertIn("INCOMPLETE", output)
        self.assertNotIn("all gates passed", output)
        self.assertEqual(calls, 0)

    def test_mixed_passed_and_skipped_is_incomplete(self):
        code, output, calls = self.run_gate([
            {"name": "lint", "command": "lint"},
            {"name": "test", "command": "test", "skip": "not configured"},
        ])
        self.assertEqual(code, 1)
        self.assertIn("INCOMPLETE", output)
        self.assertNotIn("all gates passed", output)
        self.assertEqual(calls, 1)

    def test_full_success_is_green(self):
        code, output, calls = self.run_gate([{"name": "test", "command": "test"}])
        self.assertEqual(code, 0)
        self.assertIn("all gates passed", output)
        self.assertEqual(calls, 1)

    def test_selected_success_is_labelled_partial(self):
        code, output, calls = self.run_gate([
            {"name": "lint", "command": "lint"}, {"name": "test", "command": "test"},
        ], ["--only", "lint"])
        self.assertEqual(code, 0)
        self.assertIn("partial run", output)
        self.assertNotIn("all gates passed", output)
        self.assertEqual(calls, 1)

    def test_log_file_holds_the_run_and_is_named(self):
        code, output, _ = self.run_gate([{"name": "test", "command": "test"}])
        self.assertEqual(code, 0)
        self.assertIn("check: log: ", output)
        self.assertIn("check: full output in ", output)
        for fragment in ("=== test: test", "--- gate summary ---", "check: all gates passed"):
            self.assertIn(fragment, self.log_text)
        self.assertTrue(self.log_paths and all(str(p).endswith("check.log") for p in self.log_paths))

    def test_partial_run_writes_its_own_log(self):
        code, output, _ = self.run_gate([
            {"name": "lint", "command": "lint"}, {"name": "test", "command": "test"},
        ], ["--only", "lint"])
        self.assertEqual(code, 0)
        self.assertIn("check-partial.log", output)
        self.assertIn("partial run", self.log_text)
        self.assertEqual(self.other_logs, [])

    def test_failed_run_is_logged_too(self):
        code, _, _ = self.run_gate([{"name": "test", "command": "test"}], result=(1, "", ""))
        self.assertEqual(code, 1)
        self.assertIn("check: FAILED: test", self.log_text)

    def test_failed_gate_is_red(self):
        code, output, _ = self.run_gate([
            {"name": "test", "command": "test"},
        ], result=(1, "", ""))
        self.assertEqual(code, 1)
        self.assertIn("FAILED", output)
        self.assertNotIn("all gates passed", output)

    QUICK_STEPS = [
        {"name": "lint", "command": "lint", "quick": True},
        {"name": "build", "command": "build"},
        {"name": "test", "command": "test", "quick": True},
        {"name": "audit", "command": "audit", "quick": False},
    ]

    def test_quick_runs_only_quick_steps_into_its_own_log(self):
        code, output, calls = self.run_gate(self.QUICK_STEPS, ["--quick"], existing_logs={
            "check.log": "last full run\n", "check-partial.log": "last partial run\n"})
        self.assertEqual(code, 0)
        self.assertEqual(calls, 2)
        self.assertIn("=== lint: lint", self.log_text)
        self.assertIn("=== test: test", self.log_text)
        self.assertLess(self.log_text.index("=== lint"), self.log_text.index("=== test"))
        for name in ("build", "audit"):
            self.assertNotIn(f"=== {name}", output)
        self.assertIn("check-quick.log", output)
        self.assertTrue(self.log_paths and all(str(p).endswith("check-quick.log") for p in self.log_paths))
        self.assertEqual(self.other_logs, ["check-partial.log", "check.log"])
        self.assertEqual(self.existing_logs["check.log"], "last full run\n")
        self.assertEqual(self.existing_logs["check-partial.log"], "last partial run\n")

    def test_quick_success_is_labelled_partial(self):
        code, output, _ = self.run_gate(self.QUICK_STEPS, ["--quick"])
        self.assertEqual(code, 0)
        self.assertIn("check: quick profile passed (partial run; not a full gate)", output)
        self.assertIn("check: quick profile passed", self.log_text)
        self.assertNotIn("all gates passed", output)

    def test_quick_without_quick_steps_is_config_error(self):
        code, output, calls = self.run_gate([{"name": "test", "command": "test"}], ["--quick"])
        self.assertEqual(code, 2)
        self.assertIn('no step in STEPS is marked "quick": True', output)
        self.assertEqual(calls, 0)
        self.assertIsNone(self.log_text)

    def test_quick_with_only_is_config_error(self):
        code, output, calls = self.run_gate(self.QUICK_STEPS, ["--quick", "--only", "lint"])
        self.assertEqual(code, 2)
        self.assertIn("--quick and --only cannot be combined", output)
        self.assertEqual(calls, 0)

    def test_non_bool_quick_is_config_error(self):
        for value in ("yes", 1, None):
            with self.subTest(value=value):
                code, output, calls = self.run_gate([{"name": "test", "command": "test", "quick": value}])
                self.assertEqual(code, 2)
                self.assertIn('non-boolean "quick" value', output)
                self.assertEqual(calls, 0)

    def test_skipped_quick_step_is_incomplete(self):
        code, output, calls = self.run_gate([
            {"name": "lint", "command": "lint", "quick": True},
            {"name": "test", "command": "test", "quick": True, "skip": "not configured"},
        ], ["--quick"])
        self.assertEqual(code, 1)
        self.assertIn("INCOMPLETE", output)
        self.assertNotIn("quick profile passed", output)
        self.assertEqual(calls, 1)

    def test_failed_quick_step_is_red(self):
        code, output, _ = self.run_gate(self.QUICK_STEPS, ["--quick"], result=(1, "", ""))
        self.assertEqual(code, 1)
        self.assertIn("check: FAILED: lint, test", output)
        self.assertNotIn("quick profile passed", output)

    def test_list_marks_quick_steps(self):
        code, output, calls = self.run_gate(self.QUICK_STEPS, ["--list"])
        self.assertEqual(code, 0)
        self.assertEqual(calls, 0)
        lines = output.splitlines()
        self.assertEqual(len(lines), 4)
        self.assertIn("[quick] lint", lines[0])
        self.assertNotIn("[quick]", lines[1])
        self.assertIn("[quick] test", lines[2])
        self.assertNotIn("[quick]", lines[3])

    def test_list_quick_without_quick_steps_is_config_error(self):
        code, output, calls = self.run_gate([{"name": "test", "command": "test"}], ["--list", "--quick"])
        self.assertEqual(code, 2)
        self.assertIn('no step in STEPS is marked "quick": True', output)
        self.assertEqual(calls, 0)

    DOCKER = [{"name": "docker", "command": "docker info", "hint": "start the Docker daemon"}]
    NEEDS_STEPS = [
        {"name": "lint", "command": "lint", "quick": True},
        {"name": "itest", "command": "itest", "needs": ["docker"]},
    ]

    def test_failed_preflight_runs_no_step(self):
        with patch.object(check, "PREFLIGHT", self.DOCKER):
            code, output, calls = self.run_gate(self.NEEDS_STEPS, result=(1, "", ""))
        self.assertEqual(code, 1)
        self.assertEqual(calls, 1)  # only the preflight command
        self.assertIn("preflight docker failed (exit 1; needed by itest): start the Docker daemon", output)
        self.assertIn("NOT RUN: environment not ready: docker", self.log_text)
        self.assertNotIn("=== lint", output)

    def test_passed_preflight_runs_steps(self):
        with patch.object(check, "PREFLIGHT", self.DOCKER):
            code, output, calls = self.run_gate(self.NEEDS_STEPS)
        self.assertEqual(code, 0)
        self.assertEqual(calls, 3)
        self.assertIn("=== preflight docker: docker info", output)
        self.assertIn("all gates passed", output)

    def test_preflight_runs_only_for_selected_steps(self):
        with patch.object(check, "PREFLIGHT", self.DOCKER):
            code, output, calls = self.run_gate(self.NEEDS_STEPS, ["--quick"], result=(0, "", ""))
            self.assertEqual((code, calls), (0, 1))
            self.assertNotIn("preflight", output)
            skipped = [self.NEEDS_STEPS[0], {**self.NEEDS_STEPS[1], "skip": "not wired"}]
            code, output, calls = self.run_gate(skipped)
            self.assertEqual(calls, 1)
            self.assertNotIn("preflight", output)

    def test_preflight_timeout_and_two_failures_are_reported(self):
        checks = self.DOCKER + [{"name": "db", "command": "pg_isready", "timeout": 5}]
        steps = [{"name": "itest", "command": "itest", "needs": ["docker", "db"]},
                 {"name": "e2e", "command": "e2e", "needs": ["db"], "skip": "not wired"}]
        with patch.object(check, "PREFLIGHT", checks):
            code, output, calls = self.run_gate(steps, ["--only", "itest", "--only", "e2e"], result=(None, "", ""))
        self.assertEqual((code, calls), (1, 2))
        self.assertIn("preflight docker failed (timeout after 60s; needed by itest)", output)
        self.assertIn("preflight db failed (timeout after 5s; needed by itest)", output)
        self.assertIn("environment not ready: docker, db", output)

    def test_invalid_preflight_is_config_error(self):
        for checks in ([{"command": "docker info"}], ["docker"], [{"name": "docker", "command": ["docker"]}],
                       self.DOCKER + self.DOCKER):
            with self.subTest(checks=checks), patch.object(check, "PREFLIGHT", checks):
                code, output, calls = self.run_gate([{"name": "test", "command": "test"}])
                self.assertEqual((code, calls), (2, 0), output)
                self.assertIn("configuration error", output)

    def test_unknown_need_is_config_error(self):
        for needs in (["database"], "docker"):
            with self.subTest(needs=needs), patch.object(check, "PREFLIGHT", self.DOCKER):
                code, output, calls = self.run_gate([{"name": "itest", "command": "itest", "needs": needs}])
                self.assertEqual((code, calls), (2, 0))
                self.assertIn("use a list of PREFLIGHT names", output)

    def test_list_quick_lists_only_quick_steps(self):
        code, output, _ = self.run_gate(self.QUICK_STEPS, ["--list", "--quick"])
        self.assertEqual(code, 0)
        self.assertEqual([line.split()[0] for line in output.splitlines()], ["lint", "test"])

    SCOPED_STEPS = [
        {"name": "be-lint", "command": "be-lint", "quick": True, "paths": ["backend/**", "pom.xml"]},
        {"name": "be-test", "command": "be-test", "quick": True, "paths": ["backend/**", "pom.xml"]},
        {"name": "fe-lint", "command": "fe-lint", "quick": True, "paths": ["plugin/**"]},
        {"name": "docs", "command": "docs", "quick": True, "paths": ["docs/**", "*.md"]},
        {"name": "always", "command": "always", "quick": True},
        {"name": "build", "command": "build", "paths": ["backend/**"]},
    ]

    def run_scoped(self, changed, arguments=("--quick",), result=(0, "", "")):
        with patch.object(check, "changed_files", return_value=changed):
            return self.run_gate(self.SCOPED_STEPS, list(arguments), result=result)

    def test_scoped_quick_skips_steps_without_changed_path(self):
        # the issue's case: a frontend change while the handover holds the "In progress" entry
        code, output, calls = self.run_scoped(["docs/handover.md", "plugin/src/a.php", "plugin/widget.js"])
        self.assertEqual(code, 0)
        self.assertEqual(self.commands, ["fe-lint", "docs", "always"])
        self.assertIn("check: scoped quick profile: 3 changed file(s); not selected (no changed path): "
                      "be-lint, be-test", self.log_text)
        self.assertIn("be-lint      not selected", self.log_text)
        self.assertIn("check: scoped quick profile passed (partial run; not a full gate; not selected: "
                      "be-lint, be-test)", output)

    def test_scoped_quick_runs_a_step_when_one_path_matches(self):
        code, _, _ = self.run_scoped(["plugin/widget.js", "pom.xml"])
        self.assertEqual(code, 0)
        self.assertEqual(self.commands, ["be-lint", "be-test", "fe-lint", "always"])

    def test_glob_star_stays_in_one_directory(self):
        steps = [{"name": "root-md", "command": "root-md", "quick": True, "paths": ["*.md"]},
                 {"name": "any-md", "command": "any-md", "quick": True, "paths": ["**/*.md"]}]
        with patch.object(check, "changed_files", return_value=["docs/a.md"]):
            code, _, _ = self.run_gate(steps, ["--quick"])
        self.assertEqual(code, 0)
        self.assertEqual(self.commands, ["any-md"])

    def test_handover_outside_every_path_turns_scoping_off(self):
        steps = [dict(s) for s in self.SCOPED_STEPS]
        del steps[3]["paths"]  # docs step without its documents: the handover matches no step
        with patch.object(check, "changed_files", return_value=["docs/handover.md", "plugin/widget.js"]):
            code, _, _ = self.run_gate(steps, ["--quick"])
        self.assertEqual((code, self.commands), (0, ["be-lint", "be-test", "fe-lint", "docs", "always"]))
        self.assertIn("outside every step's paths: docs/handover.md", self.log_text)

    def test_unmatched_changed_path_runs_every_quick_step(self):
        code, output, _ = self.run_scoped(["plugin/widget.js", ".github/workflows/ci.yml"])
        self.assertEqual(code, 0)
        self.assertEqual(self.commands, ["be-lint", "be-test", "fe-lint", "docs", "always"])
        self.assertIn("check: quick profile not scoped: changed path(s) outside every step's paths: "
                      ".github/workflows/ci.yml", self.log_text)
        self.assertIn("check: quick profile passed (partial run; not a full gate)", output)

    def test_own_out_dir_does_not_count_as_changed(self):
        quick = [s for s in self.SCOPED_STEPS if s.get("quick")]
        changed = ["plugin/w.js", "tmp/gate-lead/check-quick.log", "tmp/gate-lead-other/x"]
        with patch.object(check, "changed_files", return_value=changed):
            steps, note, _ = check.scope_quick(quick, "tmp/gate-lead")
            self.assertIn("outside every step's paths: tmp/gate-lead-other/x", note)
        with patch.object(check, "changed_files", return_value=changed[:2]):
            steps, note, unselected = check.scope_quick(quick, "./tmp/gate-lead/")
        self.assertEqual([s["name"] for s in steps], ["fe-lint", "always"])
        self.assertIn("1 changed file(s)", note)

    def test_unknown_or_empty_diff_runs_every_quick_step(self):
        for changed, reason in ((None, "changed files unknown (git diff failed)"), ([], "no changed files")):
            with self.subTest(changed=changed):
                code, _, _ = self.run_scoped(changed)
                self.assertEqual(code, 0)
                self.assertEqual(self.commands, ["be-lint", "be-test", "fe-lint", "docs", "always"])
                self.assertIn(f"check: quick profile not scoped: {reason}", self.log_text)

    def test_full_and_only_runs_ignore_paths(self):
        with patch.object(check, "changed_files", side_effect=AssertionError("must not be called")):
            code, output, _ = self.run_gate(self.SCOPED_STEPS)
            self.assertEqual(code, 0)
            self.assertEqual(self.commands, ["be-lint", "be-test", "fe-lint", "docs", "always", "build"])
            self.assertIn("check: all gates passed", output)
            code, _, _ = self.run_gate(self.SCOPED_STEPS, ["--only", "be-test"])
            self.assertEqual((code, self.commands), (0, ["be-test"]))

    def test_quick_without_paths_does_not_ask_git(self):
        with patch.object(check, "changed_files", side_effect=AssertionError("must not be called")):
            code, _, _ = self.run_gate(self.QUICK_STEPS, ["--quick"])
        self.assertEqual((code, self.commands), (0, ["lint", "test"]))

    def test_scoped_failure_is_red(self):
        code, output, _ = self.run_scoped(["plugin/widget.js"], result=(1, "", ""))
        self.assertEqual(code, 1)
        self.assertIn("check: FAILED: fe-lint, always", output)
        self.assertNotIn("passed (partial run", output)

    def test_invalid_paths_is_config_error(self):
        for value in ("plugin/**", [], ["ok", ""], [1]):
            with self.subTest(value=value):
                code, output, calls = self.run_gate([{"name": "t", "command": "t", "quick": True, "paths": value}])
                self.assertEqual((code, calls), (2, 0))
                self.assertIn('"paths"', output)

    def test_list_shows_paths(self):
        code, output, _ = self.run_gate(self.SCOPED_STEPS, ["--list"])
        self.assertEqual(code, 0)
        self.assertIn("[paths: plugin/**]", output.splitlines()[2])

    def test_changed_files_reads_the_working_tree_against_head(self):
        def git(*args, cwd):
            subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            git("init", "-q", cwd=root)
            (root / "sub").mkdir()
            self.assertIsNone(check.changed_files(cwd=root / "sub"))  # no HEAD yet: unknown
            for name in ("keep.txt", "edit.txt", "gone.txt", "old.txt", "sub/staged.txt"):
                (root / name).write_text("x\n", encoding="utf-8")
            git("add", ".", cwd=root)
            git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "base", cwd=root)
            self.assertEqual(check.changed_files(cwd=root), [])
            (root / "edit.txt").write_text("y\n", encoding="utf-8")
            (root / "gone.txt").unlink()
            git("mv", "old.txt", "new.txt", cwd=root)
            (root / "sub/staged.txt").write_text("y\n", encoding="utf-8")
            git("add", "sub/staged.txt", cwd=root)
            (root / "sub/fresh.txt").write_text("x\n", encoding="utf-8")
            self.assertEqual(check.changed_files(cwd=root / "sub"),
                             ["edit.txt", "gone.txt", "new.txt", "old.txt", "sub/fresh.txt", "sub/staged.txt"])


class CheckMovedTests(unittest.TestCase):
    HANDOVER = "# Handover\n\n## State\n\nM1 done.\n\n## History\n\n- 2026-01-02: shipped the importer.\n- 2026-01-03: fixed the export.\n"
    LESSONS = "# Lessons\n\n- Run the quick profile before review, and name its log.\n"

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git("init", "--quiet")
        self.write("docs/handover.md", self.HANDOVER)
        self.write("docs/lessons.md", self.LESSONS)
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                 "-c", "core.hooksPath=.git/no-hooks", "commit", "--quiet", "-m", "base")

    def git(self, *args):
        subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=self.root, check=True,
                       capture_output=True, timeout=60)

    def write(self, path, text):
        destination = self.root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8", newline="\n")

    def run_helper(self, *args):
        result = subprocess.run([sys.executable, "-B", str(TEMPLATES / "check_moved.py"), *args], cwd=self.root,
                                capture_output=True, encoding="utf-8", timeout=60)
        return result.returncode, result.stdout + result.stderr

    def move_history(self):
        self.write("docs/handover.md", "# Handover\n\n## State\n\nM1 done.\n")
        self.write("docs/handover-archive.md", "# Handover archive\n\n## History\n\n"
                                               "- 2026-01-02: shipped the importer.\n- 2026-01-03: fixed the export.\n")

    def test_verbatim_move_to_untracked_archive_passes(self):
        self.move_history()
        code, output = self.run_helper()
        self.assertEqual(code, 0, output)
        self.assertIn("moved verbatim to an archive: 3 line(s)", output)

    def test_lost_and_condensed_lines_are_listed(self):
        self.move_history()
        self.write("docs/handover-archive.md", "# Handover archive\n\n## History\n\n- 2026-01-02: shipped the importer\n")
        self.write("docs/lessons.md", "# Lessons\n")
        self.git("add", "docs/handover-archive.md")  # a staged archive counts like an untracked one
        code, output = self.run_helper()
        self.assertEqual(code, 1, output)
        self.assertIn("docs/handover.md:9: - 2026-01-02: shipped the importer.", output)
        self.assertIn("docs/handover.md:10: - 2026-01-03: fixed the export.", output)
        self.assertIn("docs/lessons.md:3: - Run the quick profile", output)
        self.assertIn("3 removed line(s) not archived", output)

    def test_move_within_active_documents_is_not_listed(self):
        self.write("docs/lessons.md", "# Lessons\n")
        self.write("docs/roadmap.md", "# Roadmap\n\n- Run the quick profile before review, and name its log.\n")
        code, output = self.run_helper()
        self.assertEqual(code, 0, output)
        self.assertIn("moved within active documents: 1 line(s)", output)

    def test_spaces_deleted_files_and_diff_prefix_settings_are_handled(self):
        self.write("docs/my notes.md", "# Notes\n\n- Keep the importer idempotent.\n")
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                 "-c", "core.hooksPath=.git/no-hooks", "commit", "--quiet", "-m", "notes")
        (self.root / "docs/my notes.md").unlink()
        self.write("docs/lessons.md", "# Lessons\r\n")
        for setting in ("diff.noprefix", "diff.mnemonicPrefix"):
            self.git("config", setting, "true")
        code, output = self.run_helper("--base", "HEAD")
        self.assertEqual(code, 1, output)
        self.assertIn("docs/my notes.md:3: - Keep the importer idempotent.", output)
        self.assertIn("docs/lessons.md:3: - Run the quick profile", output)
        self.assertIn("docs/my notes.md:1: # Notes", output)
        self.assertNotIn("docs/lessons.md:1:", output)  # only the line ending changed (CRLF)
        self.assertIn("3 removed line(s) not archived", output)
        code, output = self.run_helper("--base", "HEAD~1")  # the notes file did not exist at the older base
        self.assertNotIn("my notes", output)

    def test_invalid_base_is_an_error(self):
        code, output = self.run_helper("--base", "no-such-ref")
        self.assertEqual(code, 2, output)

    def run_configured(self, doc_globs, move_globs="None"):
        """Run copies of the templates in the fixture with a narrow DOC_GLOBS and the given MOVE_GLOBS."""
        scripts = self.root / "tools"  # outside docs/, so the copies never count as documents
        scripts.mkdir(exist_ok=True)
        docs = (TEMPLATES / "check_docs.py").read_text(encoding="utf-8")
        start = docs.index("DOC_GLOBS = [")
        end = docs.index("]\n", start) + 2
        (scripts / "check_docs.py").write_text(docs[:start] + f"DOC_GLOBS = {doc_globs!r}\n" + docs[end:],
                                               encoding="utf-8")
        moved = (TEMPLATES / "check_moved.py").read_text(encoding="utf-8")
        self.assertIn("MOVE_GLOBS = None\n", moved)
        (scripts / "check_moved.py").write_text(moved.replace("MOVE_GLOBS = None\n", f"MOVE_GLOBS = {move_globs}\n"),
                                                encoding="utf-8")
        result = subprocess.run([sys.executable, "-B", str(scripts / "check_moved.py")], cwd=self.root,
                                capture_output=True, encoding="utf-8", timeout=60)
        return result.returncode, result.stdout + result.stderr

    def test_archive_outside_doc_globs_still_counts(self):
        self.move_history()  # docs/handover-archive.md is in ARCHIVE_GLOBS, not in this DOC_GLOBS
        code, output = self.run_configured(["docs/handover.md", "docs/lessons.md"])
        self.assertEqual(code, 0, output)
        self.assertIn("moved verbatim to an archive: 3 line(s)", output)

    def test_changed_file_outside_scope_is_listed_not_ok(self):
        self.write("docs/roadmap.md", "# Roadmap\n\n- M2: offline sync.\n")
        self.write("docs/old plan.md", "# Old plan\n\n- Drop the importer.\n")
        self.write("src/app.py", "BUDGET = 900\n")
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                 "-c", "core.hooksPath=.git/no-hooks", "commit", "--quiet", "-m", "roadmap")
        self.move_history()
        self.write("docs/roadmap.md", "# Roadmap\n")
        (self.root / "docs/old plan.md").unlink()
        self.write("src/app.py", "BUDGET = 800\n")  # code changed alongside is not a skipped document
        code, output = self.run_configured(["docs/handover.md", "docs/lessons.md"])
        self.assertEqual(code, 1, output)
        self.assertIn("not checked (outside MOVE_GLOBS and ARCHIVE_GLOBS):\n  docs/old plan.md\n  docs/roadmap.md\n",
                      output)
        self.assertIn("0 removed line(s) not archived, 2 changed document(s) not checked", output)
        self.assertNotIn("src/app.py", output)
        self.assertNotIn("check_moved: ok", output)
        code, output = self.run_configured(["docs/handover.md", "docs/lessons.md"], '["docs/**/*.md"]')
        self.assertEqual(code, 1, output)
        self.assertIn("docs/roadmap.md:3: - M2: offline sync.", output)
        self.assertIn("docs/old plan.md:3: - Drop the importer.", output)
        self.assertIn("0 changed document(s) not checked", output)

    def test_invalid_move_globs_is_a_configuration_error(self):
        self.move_history()
        code, output = self.run_configured(["docs/handover.md"], '"docs/**/*.md"')
        self.assertEqual(code, 2, output)
        self.assertIn("MOVE_GLOBS must be None or a list of glob strings", output)

    def test_nothing_removed_is_not_ok(self):
        self.write("docs/lessons.md", self.LESSONS + "- A new lesson.\n")
        code, output = self.run_helper()
        self.assertEqual(code, 1, output)
        self.assertIn("check_moved: no removed line was checked", output)
        self.assertNotIn("check_moved: ok", output)


class GateShellLogTests(unittest.TestCase):
    def run_logged(self, command, timeout=60, before=b""):
        console = io.StringIO()
        # a background process left running may still hold the log open (Windows cannot delete it then)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
            log_path = Path(directory) / "check.log"
            log_path.write_bytes(before)
            started = time.monotonic()
            with contextlib.redirect_stdout(console), contextlib.redirect_stderr(io.StringIO()):
                code, out, err = gate_shell.run(command, timeout, log_path=log_path)
            self.elapsed = time.monotonic() - started
            return code, log_path.read_bytes().decode("utf-8"), console.getvalue(), out, err

    def test_stdout_and_stderr_reach_log_and_console(self):
        code, log, console, out, err = self.run_logged("echo log-out; echo log-err 1>&2; exit 3", before=b"header\n")
        self.assertEqual(code, 3)
        self.assertTrue(log.startswith("header\n"), log)  # appended, not overwritten
        for text in (log, console):
            self.assertIn("log-out", text)
            self.assertIn("log-err", text)
        self.assertNotIn("header", console)
        self.assertEqual((out, err), ("", ""))

    def test_timeout_returns_none_without_waiting_for_the_command(self):
        code, log, _, _, _ = self.run_logged("echo started; sleep 30", timeout=1)
        self.assertIsNone(code)
        self.assertIn("started", log)
        self.assertLess(self.elapsed, 15)

    def test_background_process_does_not_block_the_gate(self):
        code, _, _, _, _ = self.run_logged("echo a; sleep 12 & echo b")
        self.assertEqual(code, 0)
        self.assertLess(self.elapsed, 10)

    def test_capture_and_log_path_exclude_each_other(self):
        with self.assertRaises(ValueError):
            gate_shell.run("echo x", 10, capture=True, log_path="x.log")


class GateEndToEndTests(unittest.TestCase):
    def test_real_run_prints_and_logs_the_same_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "scripts").mkdir()
            source = (TEMPLATES / "check.py").read_text(encoding="utf-8").replace(
                "STEPS = [\n", 'STEPS = [\n    {"name": "hello", "command": "echo e2e-out; echo e2e-err 1>&2"},\n'
                '    {"name": "bad", "command": "echo e2e-bad; exit 4"},\n', 1)
            (root / "scripts" / "check.py").write_text(source, encoding="utf-8")
            (root / "scripts" / "gate_shell.py").write_text(
                (TEMPLATES / "gate_shell.py").read_text(encoding="utf-8"), encoding="utf-8")
            result = subprocess.run([sys.executable, "-B", "scripts/check.py"], cwd=root,
                                    capture_output=True, check=False)
            console = result.stdout.decode("utf-8").replace("\r\n", "\n")
            log = (root / "tmp" / "gate" / "check.log").read_bytes().decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(result.returncode, 1, console)
        for fragment in ("e2e-out", "e2e-err", "e2e-bad", "bad          FAILED (exit 4)", "check: FAILED: bad"):
            self.assertIn(fragment, log)
        self.assertEqual(console, log)


class PreCommitHookTests(unittest.TestCase):
    """Runs templates/scripts/pre-commit in a throw-away git repo (repo-local config only, never the user's)."""

    def setUp(self):
        self.shell = gate_shell.posix_shell()  # same resolution as the gate: /bin/sh, Git for Windows sh, GATE_SHELL
        if not self.shell:
            self.skipTest("no POSIX sh found (install Git for Windows or set GATE_SHELL)")
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        # drop GIT_DIR, GIT_INDEX_FILE etc. of an outer git hook; ignore global and system config
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, PYTHON=sys.executable)
        for command in (["git", "init", "-q"], ["git", "config", "user.name", "Gate Test"],
                        ["git", "config", "user.email", "gate-test@example.invalid"]):
            subprocess.run(command, cwd=self.root, env=self.env, check=True, capture_output=True)
        (self.root / "scripts").mkdir()
        (self.root / "scripts" / "gate_shell.py").write_text(
            (TEMPLATES / "gate_shell.py").read_text(encoding="utf-8"), encoding="utf-8")
        self.hook = TEMPLATES / "pre-commit"

    def run_hook(self, step_command):
        source = (TEMPLATES / "check.py").read_text(encoding="utf-8")
        self.assertIn("STEPS = [\n", source)
        step = '    {"name": "unit", "command": %r, "quick": True},\n' % step_command
        (self.root / "scripts" / "check.py").write_text(source.replace("STEPS = [\n", "STEPS = [\n" + step, 1),
                                                        encoding="utf-8")
        result = subprocess.run([self.shell, str(self.hook)], cwd=self.root, env=self.env,
                                capture_output=True, check=False)
        return result.returncode, (result.stdout + result.stderr).decode("utf-8", errors="replace")

    def test_hook_syntax(self):
        result = subprocess.run([self.shell, "-n", str(self.hook)], capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_green_quick_profile_allows_commit(self):
        code, output = self.run_hook("echo hook-green")
        self.assertEqual(code, 0, output)
        self.assertIn("hook-green", output)
        self.assertIn("quick profile passed", output)
        self.assertTrue((self.root / "tmp" / "gate-hook" / "check-quick.log").is_file())

    def test_red_quick_profile_blocks_commit(self):
        code, output = self.run_hook("echo hook-red; exit 3")
        self.assertNotEqual(code, 0, output)
        self.assertIn("hook-red", output)
        self.assertIn("pre-commit: gate not green", output)
        self.assertIn("tmp/gate-hook/", output)


class DocsGateTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.write("docs/lessons.md", "# Lessons\n")
        self.write("docs/backlog.md", "# Backlog\n")

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")

    def run_docs(self, replacements=()):
        script = TEMPLATES / "check_docs.py"
        if replacements:
            source = script.read_text(encoding="utf-8")
            for old, new in replacements:
                self.assertIn(old, source)
                source = source.replace(old, new, 1)
            script = self.root / "check_docs.py"
            script.write_text(source, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-B", str(script), "--today", "2026-01-01"],
            cwd=self.root, capture_output=True, text=True, check=False,
        )
        return result.returncode, result.stdout + result.stderr

    def decisions(self, *headings):
        self.write("docs/decisions.md", "# Decisions\n\n## Log\n\n" + "".join(h + "\nDecision: x\n\n" for h in headings))

    def assert_finding(self, fragment):
        code, output = self.run_docs()
        self.assertEqual(code, 1, output)
        self.assertIn(fragment, output)

    def test_clean_minimal_project_passes(self):
        self.decisions("## D1: Use briefs   (2026-01-01, status: accepted)",
                       "## D2: Use tests   (2026-01-02, status: proposal)")
        self.write("PROJECT_RULES.md", "# Rules\n\nFollow D1. The open proposal D2 is not binding yet.\n")
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)
        self.assertIn("check_docs: ok", output)
        self.assertNotIn("warning:", output)

    def test_budget_over_fails(self):
        self.write("docs/handover.md", "x" * 8001)
        self.assert_finding("docs/handover.md: 8001 bytes, budget is 8000; run a consolidation")

    def test_budget_at_warning_level_passes_with_warning(self):
        self.write("docs/handover.md", "x" * 6800)
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)
        self.assertIn("warning: docs/handover.md: 6800 bytes, 85% of budget 8000; plan a consolidation", output)

    def test_missing_budget_file_is_skipped(self):
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)
        self.assertNotIn("handover", output)

    def test_invalid_budget_configuration_is_error(self):
        for old, new in (("BUDGET_WARN_RATIO = 0.85", "BUDGET_WARN_RATIO = 1.5"),
                         ('"docs/handover.md": 8000', '"docs/handover.md": 0')):
            with self.subTest(new=new):
                code, output = self.run_docs([(old, new)])
                self.assertEqual(code, 2, output)

    def test_archive_skips_links_but_not_placeholders(self):
        broken = "# Old\n\nSee [gone](removed.md) and `src/removed.py`.\n"
        for path in ("docs/archive/2025/q1/notes.md", "docs/handover-archive.md", "docs/plans/next/brief.md",
                     "openspec/changes/archive/2026-01-01-add-x/proposal.md"):
            self.write(path, broken)
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)
        self.write("docs/archive/2025/left.md", "# Left\n\n{{NAME}}\n")
        self.assert_finding("docs/archive/2025/left.md:3: leftover placeholder")

    def test_placeholder_allow_marker_exempts_only_its_line(self):
        self.write("docs/runbook.md", "# Runbook\n\n"
                   "Restarts: `docker inspect --format '{{.RestartCount}}' app` <!-- placeholder-check: allow -->\n\n"
                   "```sh\ndocker inspect --format '{{.State.Status}}' app  # placeholder-check: allow\n```\n")
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)
        self.write("docs/runbook.md", "# Runbook\n\n<!-- placeholder-check: allow -->\n"
                   "`docker inspect --format '{{.RestartCount}}' app`\n")
        self.assert_finding("docs/runbook.md:4: leftover placeholder")

    def test_backlog_expiry_needs_a_date(self):
        table = ("# Backlog\n\n| Id | Debt | Why | Planned when / expiry | Found by |\n|---|---|---|---|---|\n"
                 "| T1 | no linter | drift | {} | lead |\n")
        self.write("docs/backlog.md", table.format("before the first server script"))
        self.assert_finding("docs/backlog.md:5: expiry has no date (YYYY-MM-DD): T1")
        self.write("docs/backlog.md", table.format("2026-06-30 or before the first server script"))
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)
        self.write("docs/backlog.md", table.format("2025-12-31"))
        self.assert_finding("docs/backlog.md:5: expired on 2025-12-31: T1")

    def test_same_broken_link_outside_archive_fails(self):
        self.write("docs/notes.md", "# Notes\n\nSee [gone](removed.md).\n")
        self.assert_finding("docs/notes.md:3: broken link: removed.md")

    def test_glob_match_spans_nested_directories(self):
        docs = load_template("check_docs")
        self.assertTrue(docs.glob_match("docs/archive/a/b/c.md", "docs/archive/**"))
        self.assertTrue(docs.glob_match("docs/archive/c.md", "docs/archive/**"))
        self.assertFalse(docs.glob_match("docs/archived.md", "docs/archive/**"))
        self.assertFalse(docs.glob_match("docs/a/b.md", "docs/*.md"))
        self.assertTrue(docs.glob_match("docs/a/b.md", "docs/**/*.md"))
        self.assertTrue(docs.glob_match("docs/b.md", "docs/**/*.md"))

    def test_duplicate_number_across_log_and_archive_fails(self):
        self.decisions("## D2: New   (2026-01-02, status: accepted)")
        self.write("docs/archive/decisions.md", "# Archive\n\n## D2: Old   (2025-01-01, status: accepted)\n")
        self.assert_finding("docs/archive/decisions.md:3: duplicate decision D2 (first at docs/decisions.md:5)")

    def test_descending_numbers_fail(self):
        self.decisions("## D2: B   (2026-01-02, status: accepted)", "## D1: A   (2026-01-01, status: accepted)")
        self.assert_finding("D1 follows D2; numbers must ascend")

    def test_missing_and_invalid_status_fail(self):
        self.decisions("## D1: A   (2026-01-01)", "## D2: B   (2026-01-02, status: draft)",
                       "## D3: C   (2026-01-03, status: accepted; amended by D1)")
        code, output = self.run_docs()
        self.assertEqual(code, 1, output)
        self.assertIn('D1 has no "status: ..."', output)
        self.assertIn("D2 has invalid status 'draft'", output)
        self.assertNotIn("D3 has", output)

    def test_superseded_by_missing_decision_fails(self):
        self.decisions("## D1: A   (2026-01-01, status: superseded by D7)")
        self.assert_finding("D1 is superseded by D7, which does not exist")

    def test_superseded_by_archived_decision_passes(self):
        self.write("docs/archive/decisions.md", "# Archive\n\n## D1: Old   (2025-01-01, status: accepted)\n")
        self.decisions("## D2: A   (2026-01-01, status: Superseded by D1)")
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)

    def test_unknown_reference_fails_but_code_and_links_are_ignored(self):
        self.decisions("## D1: A   (2026-01-01, status: accepted)")
        self.write("docs/roadmap.md", "# Roadmap\n\n`D9` and [x](https://example.invalid/D9)\n\n"
                   "See D4, D3.js, D5-style, D6_x, D17a and D1-D1.\n")
        self.write("docs/notes.md", "# Notes\n\nTelekom D8 and appendix D7 are not decisions.\n")
        code, output = self.run_docs()
        self.assertEqual(code, 1, output)
        self.assertIn("docs/roadmap.md:5: unknown decision D4", output)
        self.assertEqual(output.count("unknown decision"), 1, output)

    def test_reference_pattern_skips_library_names(self):
        docs = load_template("check_docs")
        self.assertEqual(docs.decision_refs("D3.js, D3-style, D3_x, D3a, `D4`, [a](x/D5) D1-D15, D2."), [1, 15, 2])

    def test_proposal_cited_in_rule_file_fails_unless_marked(self):
        self.decisions("## D1: A   (2026-01-01, status: proposal)")
        self.write("PROJECT_RULES.md", "# Rules\n\nAlways apply D1.\n")
        self.assert_finding("PROJECT_RULES.md:3: cites proposal D1 as binding")
        self.write("PROJECT_RULES.md", "# Rules\n\nD1 is still OPEN; do not apply it yet.\n")
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)
        self.write("PROJECT_RULES.md", "# Rules\n\nAlways apply D1 (reopened later).\n")
        self.assert_finding("cites proposal D1 as binding")

    def test_template_example_in_fence_is_not_parsed(self):
        template = (TEMPLATES.parent / "docs" / "decisions.md").read_text(encoding="utf-8")
        self.write("docs/decisions.md", template)
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)
        self.decisions("```", "## D1: Example   (2026-01-01, status: draft)", "## D1: Again", "```",
                       "## D1: Real   (2026-01-01, status: accepted)")
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)

    def test_shipped_templates_pass_apart_from_placeholders(self):
        templates = TEMPLATES.parent
        for source in sorted((templates / "docs").glob("*.md")):
            self.write("docs/" + source.name, source.read_text(encoding="utf-8"))
        self.write("PROJECT_RULES.md", (templates / "PROJECT_RULES.md").read_text(encoding="utf-8"))
        self.write("docs/handover-archive.md", "")  # created empty at setup (templates/README.md)
        self.write("docs/playbook-adoption.json", "{}\n")  # adoption manifest, recorded at setup
        code, output = self.run_docs([("PLACEHOLDER_ALLOWED_IN = []", 'PLACEHOLDER_ALLOWED_IN = ["*"]')])
        self.assertEqual(code, 0, output)

    def test_tilde_fence_and_longer_backtick_fence(self):
        self.decisions("~~~", "## D1: Example   (2026-01-01, status: draft)", "```", "## D1: Still fenced", "~~~",
                       "````", "## D2: Example   (status: draft)", "```", "## D2: Still fenced", "````",
                       "## D1: Real   (2026-01-01, status: accepted)")
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)

    def test_heading_after_bom_is_parsed(self):
        (self.root / "docs/decisions.md").write_bytes(
            "\ufeff## D1: A   (2026-01-01, status: draft)\n".encode("utf-8"))
        self.assert_finding("docs/decisions.md:1: D1 has invalid status 'draft'")

    def test_crlf_budget_counts_lf_bytes(self):
        (self.root / "docs/handover.md").write_bytes(b"x\r\n" * 4000)  # 12000 bytes, 8000 with LF
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)
        self.assertIn("warning: docs/handover.md: 8000 bytes, 100% of budget 8000", output)

    def test_nested_parentheses_and_trailing_comment_in_status(self):
        self.decisions("## D1: A   (2026-01-01, status: superseded by D2 (see below)) <!-- moved -->",
                       "## D2: B (with note)   (2026-01-02, status: accepted (by the user))")
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)

    def test_rejected_status_cited_in_rule_file(self):
        self.decisions("## D1: A   (2026-01-01, status: rejected)")
        self.write("PROJECT_RULES.md", "# Rules\n\nApply D1.\n")
        self.assert_finding("PROJECT_RULES.md:3: cites rejected D1 as binding")
        self.write("PROJECT_RULES.md", "# Rules\n\nD1 was rejected; do not apply it.\n")
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)

    def test_self_supersede_and_supersede_by_undecided_fail(self):
        self.decisions("## D1: A   (2026-01-01, status: superseded by D1)",
                       "## D2: B   (2026-01-02, status: superseded by D3)",
                       "## D3: C   (2026-01-03, status: proposal)",
                       "## D4: D   (2026-01-04, status: superseded by D5)",
                       "## D5: E   (2026-01-05, status: rejected)")
        code, output = self.run_docs()
        self.assertEqual(code, 1, output)
        self.assertIn("D1 is superseded by itself", output)
        self.assertIn("D2 is superseded by D3, which is proposal, not accepted", output)
        self.assertIn("D4 is superseded by D5, which is rejected, not accepted", output)

    def test_superseded_cited_in_rule_file_needs_replacement(self):
        self.decisions("## D1: A   (2026-01-01, status: superseded by D2)",
                       "## D2: B   (2026-01-02, status: accepted)")
        self.write("CLAUDE.md", "# Claude\n\nApply D1.\n")
        self.assert_finding("CLAUDE.md:3: cites D1, which is superseded by D2; cite the replacement")
        self.write("CLAUDE.md", "# Claude\n\nApply D2 (replaces D1).\n")
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)
        self.write("docs/roadmap.md", "# Roadmap\n\nD1 was replaced.\n")  # reference file, not binding
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)

    def test_translated_status_words(self):
        german = [('ADR_STATUS_LABEL = "status"', 'ADR_STATUS_LABEL = "Status"'),
                  ('"proposal": "proposal", "accepted": "accepted", "rejected": "rejected"',
                   '"proposal": "Vorschlag", "accepted": "angenommen", "rejected": "abgelehnt"'),
                  ('"superseded": "superseded by"', '"superseded": "ersetzt durch"'),
                  ('PROPOSAL_MARKERS = ["proposal", "open"]', 'PROPOSAL_MARKERS = ["Vorschlag", "offen"]')]
        self.decisions("## D1: A   (2026-01-01, Status: ersetzt durch D2)",
                       "## D2: B   (2026-01-02, Status: angenommen)",
                       "## D3: C   (2026-01-03, Status: Vorschlag)")
        self.write("PROJECT_RULES.md", "# Rules\n\nD2 gilt. D3 ist offen.\n")
        code, output = self.run_docs(german)
        self.assertEqual(code, 0, output)
        self.decisions("## D1: A   (2026-01-01, Status: accepted)")
        code, output = self.run_docs(german)
        self.assertEqual(code, 1, output)
        self.assertIn("D1 has invalid status 'accepted'", output)

    def test_status_without_label_follows_the_date(self):
        unlabelled = [('ADR_STATUS_LABEL = "status"', 'ADR_STATUS_LABEL = ""')]
        self.decisions("## D1: A   (2026-01-01, superseded by D2)",
                       "## D2: B   (2026-01-02, accepted; amended by D3)",
                       "## D3: C   (2026-01-03, proposal)")
        code, output = self.run_docs(unlabelled)
        self.assertEqual(code, 0, output)
        self.decisions("## D1: A   (2026-01-01, accepted as proposal)", "## D2: B   (no date)")
        code, output = self.run_docs(unlabelled)
        self.assertEqual(code, 1, output)
        self.assertIn("D1 has invalid status 'accepted as proposal'", output)
        self.assertIn("D2 has no", output)

    def test_no_decisions_file_skips_adr_checks(self):
        self.write("docs/roadmap.md", "# Roadmap\n\nSee D4.\n")
        code, output = self.run_docs()
        self.assertEqual(code, 0, output)


if __name__ == "__main__":
    unittest.main()
