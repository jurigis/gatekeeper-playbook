"""Regression tests for the clean_tmp.py template, on a fake repository (never the real tmp/).

Standard library only. Run from the repository root: python -B scripts/test_clean_tmp.py
Ported from a project's reference implementation; --heavy and the Python version guard are template additions.
"""
import ast
import contextlib
import importlib.util
import io
import os
import shutil
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

if sys.platform == "win32":
    import _winapi  # CreateJunction needs no privilege

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "scripts" / "clean_tmp.py"
_spec = importlib.util.spec_from_file_location("clean_tmp", TEMPLATE)
clean_tmp = importlib.util.module_from_spec(_spec)
sys.modules["clean_tmp"] = clean_tmp  # dataclasses resolve string annotations through sys.modules
_spec.loader.exec_module(clean_tmp)

DAY = 86400
HEAVY = ("--heavy", "maven")


class TreeCase(unittest.TestCase):
    """Fake repository with tmp/ in a temporary directory; helpers shared by the test classes."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.base = Path(holder.name)
        self.repo = self.base / "repo"
        self.tmp = self.repo / "tmp"
        self.tmp.mkdir(parents=True)

    def make(self, relative, size=10, age_days=0.0):
        """Write a file of size bytes under the fake tmp/ (or base if absolute) and set its mtime age_days back."""
        path = Path(relative) if Path(relative).is_absolute() else self.tmp / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * size)
        stamp = time.time() - age_days * DAY
        os.utime(path, (stamp, stamp))
        return path

    def run_main(self, *args, heavy=HEAVY):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = clean_tmp.main(["--tmp-dir", "tmp", *heavy, *args], repo_root=self.repo)
        return code, out.getvalue() + err.getvalue()

    def args(self, *extra):
        return clean_tmp.parse_args(["--apply", *HEAVY, *extra])

    def patch_os(self, name, replacement):
        original = getattr(os, name)
        setattr(os, name, replacement)
        self.addCleanup(setattr, os, name, original)  # registered after the dir cleanup, so it runs first
        return original


class CleanTmpTest(TreeCase):
    def test_dry_run_lists_candidates_and_deletes_nothing(self):
        heavy = self.make("gate-a/maven/classes/A.class", 300, age_days=2)
        whole = self.make("gate-b/check.log", 50, age_days=10)
        code, out = self.run_main()
        self.assertEqual(code, 0)
        self.assertTrue(heavy.exists() and whole.exists())
        self.assertIn("tmp/gate-a/maven", out)
        self.assertIn("tmp/gate-b", out)
        self.assertIn("Dry run: nothing deleted", out)
        self.assertIn(clean_tmp.CACHE_NOTE, out)

    def test_apply_removes_old_maven_but_keeps_logs_of_a_young_dir(self):
        self.make("gate-a/maven/target/app.jar", 300, age_days=2)
        log = self.make("gate-a/check-quick.log", 20, age_days=2)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertFalse((self.tmp / "gate-a" / "maven").exists())
        self.assertTrue(log.exists())
        self.assertIn("Freed: 300 B (300 B)", out)

    def test_apply_removes_old_whole_dir_and_old_loose_log(self):
        self.make("gate-old/maven/x.bin", 100, age_days=10)
        self.make("gate-old/check.log", 5, age_days=10)
        loose = self.make("gate-impl-check.log", 7, age_days=10)
        young = self.make("gate-young.console", 7, age_days=2)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertFalse((self.tmp / "gate-old").exists())
        self.assertFalse(loose.exists())
        self.assertTrue(young.exists())
        self.assertIn("Freed: 112 B (112 B)", out)

    def test_default_out_dir_gate_is_kept_at_any_age(self):
        old = self.make("gate/maven/x.bin", 100, age_days=400)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0)
        self.assertTrue(old.exists())
        self.assertIn("default out dir, always kept", out)

    def test_dir_with_a_fresh_file_is_kept(self):
        old = self.make("gate-run/maven/x.bin", 100, age_days=30)
        self.make("gate-run/check.log", 1, age_days=0)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0)
        self.assertTrue(old.exists())
        self.assertIn("run may be active", out)

    def test_dir_with_keep_marker_is_kept(self):
        old = self.make("gate-pinned/maven/x.bin", 100, age_days=30)
        self.make("gate-pinned/.keep", 0, age_days=30)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0)
        self.assertTrue(old.exists())
        self.assertIn("marker .keep", out)

    def test_symlink_pointing_outside_tmp_is_skipped(self):
        target = self.make(self.base / "outside" / "precious.txt", 5, age_days=30)
        os.utime(target.parent, (time.time() - 30 * DAY,) * 2)
        try:
            os.symlink(target.parent, self.tmp / "gate-link", target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"platform denies os.symlink ({exc}); junction test covers Windows")
        self.assert_link_skipped("gate-link", target)

    @unittest.skipUnless(sys.platform == "win32", "junctions exist only on Windows")
    def test_junction_pointing_outside_tmp_is_skipped(self):
        target = self.make(self.base / "outside" / "precious.txt", 5, age_days=30)
        _winapi.CreateJunction(str(target.parent), str(self.tmp / "gate-junction"))
        self.assert_link_skipped("gate-junction", target)

    @unittest.skipUnless(sys.platform == "win32", "junctions exist only on Windows")
    def test_junction_pointing_inside_tmp_is_skipped(self):
        target = self.make("models/e5.onnx", 5, age_days=30)
        os.utime(target.parent, (time.time() - 30 * DAY,) * 2)
        _winapi.CreateJunction(str(target.parent), str(self.tmp / "gate-models"))
        self.assert_link_skipped("gate-models", target)

    @unittest.skipUnless(sys.platform == "win32", "junctions exist only on Windows")
    def test_nested_junction_keeps_its_directory(self):
        target = self.make(self.base / "outside" / "precious.txt", 5, age_days=30)
        self.make("gate-n/check.log", 5, age_days=10)
        self.make("gate-n/sub/a.bin", 5, age_days=10)
        _winapi.CreateJunction(str(target.parent), str(self.tmp / "gate-n" / "sub" / "j"))
        self.make("gate-h/maven/a.bin", 5, age_days=2)
        _winapi.CreateJunction(str(target.parent), str(self.tmp / "gate-h" / "maven" / "j"))
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(target.exists())
        self.assertTrue(os.path.lexists(self.tmp / "gate-n" / "sub" / "j"))
        self.assertTrue(os.path.lexists(self.tmp / "gate-h" / "maven" / "j"))
        self.assertIn("tmp/gate-n  [skipped as a whole: contains 1 link/junction(s)]", out)
        self.assertIn("tmp/gate-h/maven  [skipped: contains 1 link/junction(s), 0 error(s)]", out)

    def test_read_only_file_is_deleted_after_clearing_the_bit(self):
        locked = self.make("gate-ro/f.bin", 5, age_days=10)
        os.chmod(locked, stat.S_IREAD)  # on POSIX the directory permission decides, so this passes trivially there
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertFalse((self.tmp / "gate-ro").exists())

    def assert_link_skipped(self, name, target):
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(target.exists())
        self.assertTrue(os.path.lexists(self.tmp / name))
        self.assertIn(f"tmp/{name}  [skipped: link/junction", out)

    def test_entries_not_named_gate_dash_are_ignored(self):
        kept = [self.make("models/e5.onnx", 100, age_days=90), self.make("deploy/old.tar", 100, age_days=90),
                self.make("gatex/old.log", 1, age_days=90), self.make("notes.log", 1, age_days=90)]
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0)
        self.assertTrue(all(path.exists() for path in kept))
        self.assertIn("Total: 0 B (0 B) in 0 item(s)", out)

    def test_tmp_dir_outside_repo_or_missing_exits_2(self):
        outside = self.base / "tmp"  # named tmp, but next to the repository
        outside.mkdir()
        self.make(outside / "gate-x.log", 1, age_days=90)
        code, out = self.run_main_with_dir(str(outside))
        self.assertEqual(code, 2)
        self.assertIn("inside the repository", out)
        self.assertTrue((outside / "gate-x.log").exists())
        self.assertEqual(self.run_main_with_dir("tmp/missing")[0], 2)
        (self.repo / "other").mkdir()
        self.assertEqual(self.run_main_with_dir("other")[0], 2)

    def run_main_with_dir(self, tmp_dir):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = clean_tmp.main(["--tmp-dir", tmp_dir, "--apply"], repo_root=self.repo)
        return code, out.getvalue()

    def test_failing_deletion_exits_1_and_run_continues(self):
        self.make("gate-bad/locked.bin", 10, age_days=10)
        self.make("gate-bad/free.bin", 10, age_days=10)
        other = self.make("gate-good/x.bin", 10, age_days=10)

        def failing_unlink(path, *args, **kwargs):
            if os.path.basename(os.fsdecode(path)) == "locked.bin":
                raise PermissionError(13, "Access is denied", os.fsdecode(path))
            return real_unlink(path, *args, **kwargs)

        real_unlink = self.patch_os("unlink", failing_unlink)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 1, out)
        self.assertIn("locked.bin: PermissionError", out)
        self.assertFalse(other.exists())
        self.assertFalse((self.tmp / "gate-bad" / "free.bin").exists())
        self.assertIn("Freed: 20 B (20 B)", out)

    def test_report_sizes_match_files_largest_first(self):
        self.make("gate-small/a.bin", 1000, age_days=10)
        self.make("gate-big/a.bin", 3000, age_days=10)
        self.make("gate-big/sub/b.bin", 2000, age_days=10)
        code, out = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn("4.9 KB  (5000 B)  tmp/gate-big  [whole dir", out)
        self.assertIn("1000 B  (1000 B)  tmp/gate-small", out)
        self.assertLess(out.index("tmp/gate-big"), out.index("tmp/gate-small"))
        self.assertIn("Total: 5.9 KB (6000 B) in 2 item(s)", out)


class FailClosedTest(TreeCase):
    """Fail-closed guards, re-check before removal and threshold validation."""

    def test_unreadable_subtree_keeps_the_run(self):
        self.make("gate-u/check.log", 5, age_days=10)
        hidden = self.make("gate-u/locked/x.bin", 5, age_days=10)
        self.make("gate-v/check.log", 5, age_days=2)
        heavy_hidden = self.make("gate-v/maven/locked/x.bin", 5, age_days=2)

        def scandir(path=".", *rest):
            if os.path.basename(os.fsdecode(path)) == "locked":
                raise PermissionError(13, "Access is denied", os.fsdecode(path))
            return real_scandir(path, *rest)

        real_scandir = self.patch_os("scandir", scandir)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(hidden.exists() and heavy_hidden.exists())
        self.assertTrue((self.tmp / "gate-u" / "check.log").exists())
        self.assertIn("tmp/gate-u  [unreadable subtree, kept]", out)
        self.assertIn("tmp/gate-v  [unreadable subtree, kept]", out)

    def test_fresh_file_after_planning_is_skipped_at_apply(self):
        self.make("gate-a/maven/x.bin", 5, age_days=2)
        self.make("gate-b/check.log", 5, age_days=10)
        plan = clean_tmp.build_plan(str(self.tmp), self.args())
        self.assertEqual(len(plan.deletions), 2)
        self.make("gate-a/check-quick.log", 1, age_days=0)
        self.make("gate-b/check.log", 1, age_days=0)
        freed, failures, skipped = clean_tmp.apply_plan(plan, str(self.tmp), self.args())
        self.assertEqual((freed, failures), (0, []))
        self.assertEqual(len(skipped), 2)
        self.assertTrue((self.tmp / "gate-a" / "maven" / "x.bin").exists())
        self.assertTrue(all("run may be active" in reason for _path, reason in skipped), skipped)

    @unittest.skipUnless(sys.platform == "win32", "junctions exist only on Windows")
    def test_junction_created_after_planning_is_skipped_at_apply(self):
        target = self.make(self.base / "outside" / "precious.txt", 5, age_days=30)
        self.make("gate-b/check.log", 5, age_days=10)
        plan = clean_tmp.build_plan(str(self.tmp), self.args())
        _winapi.CreateJunction(str(target.parent), str(self.tmp / "gate-b" / "j"))
        freed, failures, skipped = clean_tmp.apply_plan(plan, str(self.tmp), self.args())
        self.assertEqual((freed, failures, len(skipped)), (0, [], 1))
        self.assertTrue(target.exists() and os.path.lexists(self.tmp / "gate-b" / "j"))

    @unittest.skipUnless(sys.platform == "win32", "junctions exist only on Windows")
    def test_maven_junction_to_outside_is_kept(self):
        target = self.make(self.base / "outside" / "precious.txt", 5, age_days=30)
        self.make("gate-m/check.log", 5, age_days=2)
        _winapi.CreateJunction(str(target.parent), str(self.tmp / "gate-m" / "maven"))
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(target.exists() and os.path.lexists(self.tmp / "gate-m" / "maven"))
        self.assertIn("tmp/gate-m/maven  [skipped: link/junction", out)

    def test_bad_thresholds_exit_2(self):
        for bad in (["--heavy-days", "nan"], ["--dir-days", "inf"], ["--fresh-minutes", "-5"],
                    ["--heavy-days", "0"], ["--fresh-minutes", "0.5"], ["--heavy-days", "3", "--dir-days", "2"]):
            with self.subTest(bad=bad):
                code, out = self.run_main(*bad)
                self.assertEqual(code, 2, out)
                self.assertEqual(len(out.strip().splitlines()), 1, out)

    def test_fresh_and_future_entries_are_kept(self):
        loose = self.make("gate-now.log", 5, age_days=0)
        future = self.make("gate-f/maven/x.bin", 5, age_days=-1)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(loose.exists() and future.exists())
        self.assertIn("tmp/gate-now.log  [fresh file", out)
        self.assertIn("tmp/gate-f  [future mtime, kept]", out)

    def test_file_already_gone_is_no_failure(self):
        self.make("gate-g/x.bin", 5, age_days=10)
        self.make("gate-g/y.bin", 5, age_days=10)

        def vanishing_unlink(path, *args, **kwargs):
            if os.path.basename(os.fsdecode(path)) == "x.bin":
                real_unlink(path, *args, **kwargs)
                raise FileNotFoundError(2, "No such file", os.fsdecode(path))
            return real_unlink(path, *args, **kwargs)

        real_unlink = self.patch_os("unlink", vanishing_unlink)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertFalse((self.tmp / "gate-g").exists())
        self.assertIn("Failures: 0", out)

    def test_failure_lines_are_capped(self):
        for number in range(clean_tmp.LIST_LIMIT + 3):
            self.make(f"gate-c{number:02d}.log", 1, age_days=10)

        def failing_remove(path, *args, **kwargs):
            raise OSError(5, "I/O error", os.fsdecode(path))

        real_remove = self.patch_os("remove", failing_remove)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 1, out)
        self.assertEqual(out.count("  failed: "), clean_tmp.LIST_LIMIT)
        self.assertIn(f"Failures: {clean_tmp.LIST_LIMIT + 3}", out)


class RecheckTest(TreeCase):
    """Lexical re-check, error counting, empty dirs and listing."""

    @unittest.skipUnless(sys.platform == "win32", "junctions exist only on Windows")
    def test_run_swapped_for_junction_to_tmp_does_not_delete_tmp_maven(self):
        self.make("gate-x/maven/a.bin", 5, age_days=2)
        precious = self.make("maven/precious.bin", 5, age_days=30)
        os.utime(precious.parent, (time.time() - 30 * DAY,) * 2)
        plan = clean_tmp.build_plan(str(self.tmp), self.args())
        self.assertEqual([os.path.basename(p) for p, _s, _r in plan.deletions], ["maven"])
        shutil.rmtree(self.tmp / "gate-x")
        _winapi.CreateJunction(str(self.tmp), str(self.tmp / "gate-x"))
        freed, failures, skipped = clean_tmp.apply_plan(plan, str(self.tmp), self.args())
        self.assertEqual((freed, failures, len(skipped)), (0, [], 1))
        self.assertTrue(precious.exists())

    def test_unreadable_file_keeps_the_run(self):
        kept = self.make("gate-e/bad.bin", 5, age_days=10)
        self.make("gate-e/good.bin", 5, age_days=10)

        def lstat(path, *rest, **kwargs):
            if os.path.basename(os.fsdecode(path)) == "bad.bin":
                raise PermissionError(13, "Access is denied", os.fsdecode(path))
            return real_lstat(path, *rest, **kwargs)

        real_lstat = self.patch_os("lstat", lstat)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(kept.exists())
        self.assertIn("tmp/gate-e  [unreadable subtree, kept]", out)

    def test_empty_dirs_fresh_kept_old_deleted(self):
        fresh, old = self.tmp / "gate-new", self.tmp / "gate-old"
        fresh.mkdir()
        old.mkdir()
        os.utime(old, (time.time() - 10 * DAY,) * 2)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(fresh.exists())
        self.assertFalse(old.exists())

    def test_heavy_item_whose_run_became_old_is_left_for_next_run(self):
        files = [self.make("gate-a/maven/x.bin", 5, age_days=2), self.make("gate-a/check.log", 5, age_days=2)]
        plan = clean_tmp.build_plan(str(self.tmp), self.args())
        for path in files:
            os.utime(path, (time.time() - 10 * DAY,) * 2)
        freed, failures, skipped = clean_tmp.apply_plan(plan, str(self.tmp), self.args())
        self.assertEqual((freed, failures), (0, []))
        self.assertEqual([r for _p, r in skipped], ["run now qualifies as a whole dir, left for the next run"])
        self.assertTrue(files[0].exists())

    def test_unaddressable_names_are_kept(self):
        real_listdir = self.patch_os("listdir", lambda path=".": ["gate-dot.", "gate-space "])
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("[name not addressable]"), 2, out)

    def test_unlistable_tmp_dir_exits_2(self):
        def listdir(path="."):
            raise PermissionError(13, "Access is denied", os.fsdecode(path))

        real_listdir = self.patch_os("listdir", listdir)
        code, out = self.run_main("--apply")
        self.assertEqual(code, 2, out)
        self.assertEqual(len(out.strip().splitlines()), 1, out)


class TemplateOptionsTest(TreeCase):
    """--heavy (configuration instead of a constant) and the Python version guard."""

    def test_without_heavy_only_old_whole_dirs_are_deleted(self):
        heavy = self.make("gate-a/maven/x.bin", 300, age_days=2)
        self.make("gate-old/maven/x.bin", 100, age_days=10)
        code, out = self.run_main("--apply", heavy=())
        self.assertEqual(code, 0, out)
        self.assertTrue(heavy.exists())
        self.assertFalse((self.tmp / "gate-old").exists())

    def test_several_heavy_names_and_duplicates(self):
        maven = self.make("gate-a/maven/x.bin", 10, age_days=2)
        node = self.make("gate-a/node_modules/y.js", 20, age_days=2)
        other = self.make("gate-a/reports/r.txt", 5, age_days=2)
        code, out = self.run_main("--apply", heavy=("--heavy", "maven", "--heavy", "node_modules", "--heavy", "maven"))
        self.assertEqual(code, 0, out)
        self.assertFalse(maven.exists() or node.exists())
        self.assertTrue(other.exists())
        self.assertIn("Deleting: 2 item(s)", out)
        self.assertIn("Freed: 30 B (30 B)", out)

    def test_heavy_value_that_is_not_a_plain_name_exits_2_and_deletes_nothing(self):
        young = self.make("gate-a/check.log", 5, age_days=2)
        outside = self.make(self.base / "outside" / "precious.txt", 5, age_days=30)
        bad_values = ["", ".", "..", "a/b", "a\\b", "C:", "C:\\x", "maven.", "maven ", " maven", str(outside.parent)]
        for value in bad_values:
            with self.subTest(value=value):
                code, out = self.run_main("--apply", heavy=("--heavy", value))
                self.assertEqual(code, 2, out)
                self.assertIn("--heavy must be a plain directory name", out)
                self.assertEqual(len(out.strip().splitlines()), 1, out)
        self.assertTrue(young.exists() and outside.exists())

    def test_old_python_exits_2_before_touching_anything(self):
        old = self.make("gate-old/x.bin", 5, age_days=10)
        with patch.object(clean_tmp.sys, "version_info", (3, 11, 9, "final", 0)):
            code, out = self.run_main("--apply")
        self.assertEqual(code, 2, out)
        self.assertIn("Python 3.12+ required, found 3.11.9", out)
        self.assertTrue(old.exists())

    def test_template_parses_as_python_3_8_so_the_guard_can_report(self):
        # syntax of 3.8, and annotations stay strings (a "float | None" evaluated on 3.8 to 3.9 raises at import)
        ast.parse(TEMPLATE.read_text(encoding="utf-8"), feature_version=(3, 8))
        self.assertIsInstance(clean_tmp.TreeStats.__annotations__["newest"], str)

    def test_heavy_dir_of_a_run_younger_than_heavy_days_is_kept(self):
        heavy = self.make("gate-a/maven/x.bin", 5, age_days=0.5)  # past --fresh-minutes, under --heavy-days
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(heavy.exists())
        self.assertIn("Total: 0 B (0 B) in 0 item(s)", out)

    def test_tmp_dir_that_is_or_lies_in_an_out_dir_exits_2(self):
        inner = [self.make("gate/gate-z/x.bin", 5, age_days=10), self.make("gate-x/gate-y/x.bin", 5, age_days=10)]
        for value in ("tmp/gate", "tmp/gate-x", "tmp/gate-x/gate-y"):
            with self.subTest(value=value):
                code, out = self.run_main_with_dir(value)
                self.assertEqual(code, 2, out)
                self.assertIn("must not be an out dir", out)
        self.assertTrue(all(path.exists() for path in inner))

    def run_main_with_dir(self, tmp_dir):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = clean_tmp.main(["--tmp-dir", tmp_dir, *HEAVY, "--apply"], repo_root=self.repo)
        return code, out.getvalue()

    def test_posix_failure_does_not_chmod_the_remaining_file(self):
        self.make("gate-p/locked.bin", 5, age_days=10)
        chmods = []

        def failing_unlink(path, *args, **kwargs):
            raise PermissionError(13, "Permission denied", os.fsdecode(path))

        self.patch_os("unlink", failing_unlink)
        self.patch_os("chmod", lambda path, mode, *a, **k: chmods.append(path))
        with patch.object(clean_tmp, "RETRY_READ_ONLY", False):
            code, out = self.run_main("--apply")
        self.assertEqual(code, 1, out)
        self.assertIn("locked.bin: PermissionError", out)
        self.assertEqual(chmods, [])
        self.assertEqual(clean_tmp.RETRY_READ_ONLY, os.name == "nt")

    def test_entry_whose_link_check_fails_keeps_the_whole_run(self):
        heavy = self.make("gate-a/maven/x.bin", 5, age_days=2)
        self.make("gate-a/check.log", 5, age_days=2)
        self.make("gate-a/active.log", 5, age_days=0)  # fresh, but its type cannot be read

        class Entry:
            def __init__(self, entry):
                self._entry = entry

            def __getattr__(self, name):
                return getattr(self._entry, name)

            def is_symlink(self):
                if self._entry.name == "active.log":
                    raise PermissionError(13, "Access is denied", self._entry.path)
                return self._entry.is_symlink()

        @contextlib.contextmanager
        def scandir(path="."):
            with real_scandir(path) as entries:
                yield [Entry(entry) for entry in entries]

        real_scandir = self.patch_os("scandir", scandir)
        plan = clean_tmp.build_plan(str(self.tmp), self.args())  # the plan, so a regression fails before rmtree
        self.assertEqual(plan.deletions, [])
        self.assertIn((str(self.tmp / "gate-a"), "unreadable subtree, kept"), plan.kept)
        self.assertTrue(heavy.exists())

    @unittest.skipUnless(os.path.normcase("A") == os.path.normcase("a"), "case-sensitive file system")
    def test_heavy_case_variants_are_one_dir(self):
        self.make("gate-a/maven/x.bin", 10, age_days=2)
        code, out = self.run_main(heavy=("--heavy", "maven", "--heavy", "Maven"))
        self.assertEqual(code, 0, out)
        self.assertIn("Total: 10 B (10 B) in 1 item(s)", out)


class SymlinkTest(TreeCase):
    """Symlink cases that also run on Linux and macOS (junction tests run on Windows only)."""

    def symlink_or_skip(self, target, link):
        try:
            os.symlink(target, link, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"platform denies os.symlink ({exc})")

    def outside(self):
        target = self.make(self.base / "outside" / "precious.txt", 5, age_days=30)
        os.utime(target.parent, (time.time() - 30 * DAY,) * 2)
        return target

    def test_nested_symlink_keeps_its_run(self):
        target = self.outside()
        self.make("gate-n/check.log", 5, age_days=10)
        self.symlink_or_skip(target.parent, self.tmp / "gate-n" / "link")
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(target.exists() and os.path.lexists(self.tmp / "gate-n" / "link"))
        self.assertIn("tmp/gate-n  [skipped as a whole: contains 1 link/junction(s)]", out)

    def test_heavy_dir_that_is_a_symlink_is_kept(self):
        target = self.outside()
        self.make("gate-m/check.log", 5, age_days=2)
        self.symlink_or_skip(target.parent, self.tmp / "gate-m" / "maven")
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(target.exists() and os.path.lexists(self.tmp / "gate-m" / "maven"))
        self.assertIn("tmp/gate-m/maven  [skipped: link/junction", out)

    def test_symlink_in_heavy_dir_keeps_it(self):
        target = self.outside()
        self.make("gate-h/maven/a.bin", 5, age_days=2)
        self.symlink_or_skip(target.parent, self.tmp / "gate-h" / "maven" / "link")
        code, out = self.run_main("--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(target.exists() and os.path.lexists(self.tmp / "gate-h" / "maven" / "link"))
        self.assertIn("tmp/gate-h/maven  [skipped: contains 1 link/junction(s), 0 error(s)]", out)


if __name__ == "__main__":
    unittest.main()
