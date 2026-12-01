#!/usr/bin/env python3
"""Clean up old gate output under tmp/ [new]. Optional helper, not a gate step; run it by hand.

Template from the Gatekeeper Playbook (docs/08 "Local gate output and caches"). Python 3.12+ (unlike check.py,
which runs on 3.8+: junction detection and shutil.rmtree(onexc=...) need 3.12), standard library only.
Copy it to scripts/ of the project: the repository root is the parent of the script's directory.

What it deletes (only direct children of the tmp dir; out dirs follow the convention tmp/gate-<role>):
  - each heavy sub-directory named with --heavy (per-run build output, e.g. --heavy maven; the stack's tooling
    doc names it) of a tmp/gate-* directory whose newest file is older than --heavy-days (the logs stay);
  - a whole tmp/gate-* directory, or a loose tmp/gate-* file, older than --dir-days.
  Without --heavy only whole directories and loose files older than --dir-days are deleted.
What it never touches:
  - anything under tmp/ not named gate-* (downloaded inputs, release archives, ...);
  - tmp/gate (the default out dir of check.py), a run with a file newer than --fresh-minutes (it may be active)
    or with a future mtime, a run with a marker file .keep at its top level, a run with an unreadable subtree
    (fail closed);
  - symlinks and junctions (never followed or deleted, only reported; a directory containing one is not deleted
    as a whole), any path that does not resolve inside the tmp dir;
  - dependency caches and container volumes: this script never calls a container runtime.
Every item is checked again right before it is removed; one that no longer qualifies is skipped and reported.
A concurrent process that swaps a run for a link between that re-check and the deletion is not prevented (narrow
window; do not run it while another process rewrites tmp/). After a heavy sub-directory is removed, an --only run that reads another gate's build output from that out dir
is red until the next full run.

Usage:
    python scripts/clean_tmp.py --heavy maven            # dry run: list what would be deleted, delete nothing
    python scripts/clean_tmp.py --heavy maven --apply    # delete; exit 1 if any deletion failed
    python scripts/clean_tmp.py --tmp-dir tmp --heavy-days 1 --dir-days 7 --fresh-minutes 30
Exit codes: 0 ok, 1 a deletion failed, 2 Python older than 3.12, bad thresholds, a --heavy value that is not a
plain directory name, or the tmp dir is missing, unreadable or not tmp/ (or below it) inside the repository.
"""
from __future__ import annotations  # keeps the module importable on old Python, so main() can report the version

import argparse
import math
import os
import shutil
import stat
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

MIN_PYTHON = (3, 12)
PROTECTED_DIR = "gate"
PREFIX = "gate-"
KEEP_MARKER = ".keep"
LIST_LIMIT = 25
DAY = 86400.0
RETRY_READ_ONLY = os.name == "nt"  # Windows: clear the read-only attribute and retry; POSIX: the parent dir decides
FUTURE_SLACK = 60.0  # seconds; a newer mtime is a clock problem, the item is kept
REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
CACHE_NOTE = "Dependency caches and container volumes are not touched (no container runtime is called)."


@dataclass
class TreeStats:
    newest: float | None = None  # None: no file seen
    size: int = 0
    links: int = 0
    errors: int = 0  # unreadable or vanished entries; > 0 keeps the item (fail closed)


@dataclass
class Plan:
    deletions: list = field(default_factory=list)  # [(path, size, reason)]
    kept: list = field(default_factory=list)  # [(path, reason)]


def norm(path):
    return os.path.normcase(os.path.realpath(path))


def is_inside(path, root):
    """True if path resolves to root or below it (both resolved and normcased)."""
    real, base = norm(path), norm(root)
    try:
        return os.path.commonpath([real, base]) == base
    except ValueError:  # different drives on Windows
        return False


def is_link_like(path, entry=None):
    """Symlink, junction or other reparse point: never followed, never deleted. Raises OSError if unreadable."""
    if entry is not None:
        if entry.is_symlink() or entry.is_junction():
            return True
        info = entry.stat(follow_symlinks=False)
    else:
        if os.path.islink(path) or os.path.isjunction(path):
            return True
        info = os.lstat(path)
    return bool(getattr(info, "st_file_attributes", 0) & REPARSE_POINT)


def link_or_unreadable(path):
    """True for a link-like or uninspectable path: such a path is skipped, never followed or deleted."""
    try:
        return is_link_like(path)
    except OSError:
        return True


def scan_tree(path):
    """Newest file mtime and total file size below path; links are counted, not followed; errors are counted."""
    stats = TreeStats()
    pending = [path]
    while pending:
        try:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    scan_entry(entry, stats, pending)
        except OSError:
            stats.errors += 1
    return stats


def scan_entry(entry, stats, pending):
    try:
        if is_link_like(entry.path, entry):
            stats.links += 1
        elif entry.is_dir(follow_symlinks=False):
            pending.append(entry.path)
        else:
            info = os.lstat(entry.path)  # not DirEntry.stat(): its mtime can be stale for open files on Windows
            stats.newest = info.st_mtime if stats.newest is None else max(stats.newest, info.st_mtime)
            stats.size += info.st_size
    except OSError:
        stats.errors += 1


def newest_of(path, stats):
    """Newest file mtime; an empty directory counts with its own mtime, an unreadable one as now."""
    if stats.newest is not None:
        return stats.newest
    try:
        return os.lstat(path).st_mtime
    except OSError:
        return time.time()


def guard_reason(newest, args):
    """Reason to keep an item whatever its age (future or fresh mtime), or None."""
    now = time.time()
    if newest > now + FUTURE_SLACK:
        return "future mtime, kept"
    if now - newest < args.fresh_minutes * 60:
        return f"fresh file (< {args.fresh_minutes:g} min), run may be active"
    return None


def run_guard(path, stats, args):
    """Reason to keep a whole run directory whatever its age, or None."""
    if os.path.isfile(os.path.join(path, KEEP_MARKER)):
        return f"marker {KEEP_MARKER}"
    if stats.errors:
        return "unreadable subtree, kept"
    return guard_reason(newest_of(path, stats), args)


def plan_directory(path, args, tmp_dir, plan):
    stats = scan_tree(path)
    reason = run_guard(path, stats, args)
    age = time.time() - newest_of(path, stats)
    if reason:
        plan.kept.append((path, reason))
    elif age > args.dir_days * DAY and stats.links == 0:
        plan.deletions.append((path, stats.size, f"whole dir, {age / DAY:.1f} d old"))
    elif age > args.heavy_days * DAY:
        if age > args.dir_days * DAY:
            plan.kept.append((path, f"skipped as a whole: contains {stats.links} link/junction(s)"))
        plan_heavy(path, age, args.heavy, tmp_dir, plan)


def plan_heavy(path, age, heavy_names, tmp_dir, plan):
    """Plan the heavy sub-directories of one run; one containing a link, a junction or an error is kept."""
    for name in heavy_names:
        heavy = os.path.join(path, name)
        if not os.path.lexists(heavy):
            continue
        if link_or_unreadable(heavy) or not is_inside(heavy, tmp_dir):
            plan.kept.append((heavy, "skipped: link/junction or outside tmp"))
            continue
        if not os.path.isdir(heavy):
            continue
        stats = scan_tree(heavy)
        if stats.links or stats.errors:
            plan.kept.append((heavy, f"skipped: contains {stats.links} link/junction(s), {stats.errors} error(s)"))
        else:
            plan.deletions.append((heavy, stats.size, f"heavy sub-dir, run {age / DAY:.1f} d old"))


def plan_file(path, args, plan):
    try:
        info = os.lstat(path)
    except OSError:
        plan.kept.append((path, "unreadable, kept"))
        return
    reason = guard_reason(info.st_mtime, args)
    age = time.time() - info.st_mtime
    if reason:
        plan.kept.append((path, reason))
    elif age > args.dir_days * DAY:
        plan.deletions.append((path, info.st_size, f"loose file, {age / DAY:.1f} d old"))


def plan_child(path, args, tmp_dir, plan):
    """Plan one direct child of the tmp dir (a gate-* entry or gate)."""
    if link_or_unreadable(path) or not is_inside(path, tmp_dir):
        plan.kept.append((path, "skipped: link/junction or outside tmp, not followed"))
    elif os.path.basename(path) == PROTECTED_DIR:
        plan.kept.append((path, "default out dir, always kept"))
    elif os.path.isdir(path):
        plan_directory(path, args, tmp_dir, plan)
    elif os.path.isfile(path):
        plan_file(path, args, plan)


def build_plan(tmp_dir, args):
    """Plan every gate-* child of tmp_dir and gate; os.listdir errors propagate (main exits 2)."""
    plan = Plan()
    for name in sorted(os.listdir(tmp_dir)):
        if name != PROTECTED_DIR and not name.startswith(PREFIX):
            continue
        if name.endswith((".", " ")):  # Windows strips these, the path would name another entry
            plan.kept.append((os.path.join(tmp_dir, name), "name not addressable"))
        else:
            plan_child(os.path.join(tmp_dir, name), args, tmp_dir, plan)
    return plan


def recheck(path, tmp_dir, args):
    """Right before removal: None if path still qualifies (same rules, planned again), else the reason to skip."""
    if not os.path.lexists(path):
        return "already gone"
    first = os.path.relpath(path, tmp_dir).split(os.sep)[0]  # lexical: a swapped junction cannot move it
    if first in ("", ".", ".."):
        return "no longer below the tmp dir"
    if not first.startswith(PREFIX):
        return f"not a {PREFIX}* entry"
    child = os.path.join(tmp_dir, first)
    again = Plan()
    plan_child(child, args, tmp_dir, again)
    planned = [item[0] for item in again.deletions]
    if path in planned:
        return None
    if child != path and child in planned:
        return "run now qualifies as a whole dir, left for the next run"
    reasons = [reason for kept, reason in again.kept if kept in (path, child)]
    return reasons[0] if reasons else "no longer old enough"


def human(size):
    """Size with a binary unit, e.g. 1.5 GB; bytes below 1 KB as an integer."""
    if size < 1024:
        return f"{size} B"
    value = size / 1024
    for unit in ("KB", "MB"):
        if value < 1024:
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def rel_path(path, root):
    return os.path.relpath(path, root).replace(os.sep, "/")


def remove(path):
    """Delete a file or directory tree; return the list of failure messages (never raises)."""
    failures = []
    retried = set()

    def on_exc(func, failed_path, exc):
        if isinstance(exc, FileNotFoundError):
            return  # already gone: neither a failure nor freed space
        if RETRY_READ_ONLY and failed_path not in retried and isinstance(exc, PermissionError):
            retried.add(failed_path)
            try:
                os.chmod(failed_path, stat.S_IWRITE)
                func(failed_path)
                return
            except OSError as again:
                exc = again
        failures.append(f"{failed_path}: {type(exc).__name__}: {getattr(exc, 'strerror', None) or exc}")

    if os.path.isdir(path):
        shutil.rmtree(path, onexc=on_exc)
    else:
        try:
            os.remove(path)
        except OSError as exc:
            on_exc(os.remove, path, exc)
    return failures


def print_items(lines):
    for line in lines[:LIST_LIMIT]:
        print(f"  {line}")
    if len(lines) > LIST_LIMIT:
        print(f"  ... and {len(lines) - LIST_LIMIT} more")


def print_plan(plan, repo_root, apply):
    items = sorted(plan.deletions, key=lambda d: d[1], reverse=True)
    print(f"{'Deleting' if apply else 'Would delete (dry run)'}: {len(items)} item(s), largest first")
    for path, size, reason in items[:LIST_LIMIT]:
        print(f"  {human(size):>10}  ({size} B)  {rel_path(path, repo_root)}  [{reason}]")
    if len(items) > LIST_LIMIT:
        rest = items[LIST_LIMIT:]
        print(f"  ... and {len(rest)} more ({human(sum(d[1] for d in rest))})")
    total = sum(d[1] for d in items)
    print(f"Total: {human(total)} ({total} B) in {len(items)} item(s)")
    print(f"Kept: {len(plan.kept)} item(s)")
    print_items([f"{rel_path(path, repo_root)}  [{reason}]" for path, reason in plan.kept])


def apply_plan(plan, tmp_dir, args):
    """Re-check and delete every planned item; return (freed bytes, failure messages, [(path, skip reason)])."""
    freed, failures, skipped = 0, [], []
    for path, size, _reason in plan.deletions:
        reason = recheck(path, tmp_dir, args)
        if reason:
            skipped.append((path, reason))
            continue
        failures.extend(remove(path))
        try:
            left = 0 if is_link_like(path) else scan_tree(path).size if os.path.isdir(path) else os.lstat(path).st_size
        except OSError:  # vanished in the meantime
            left = 0
        freed += max(size - left, 0)
    return freed, failures, skipped


def resolve_tmp_dir(value, repo_root):
    """Return the resolved tmp dir, or None with a message if it is missing or not tmp/ (or below) in the repo."""
    candidate = Path(value) if Path(value).is_absolute() else Path(repo_root) / value
    if not candidate.is_dir():
        return None, f"tmp dir does not exist: {value}"
    real, root = norm(candidate), norm(repo_root)
    if not is_inside(real, root) or real == root:
        return None, f"tmp dir must be inside the repository: {value}"
    parts = os.path.relpath(real, root).split(os.sep)
    if parts[0] != os.path.normcase("tmp"):
        return None, f"tmp dir must be <repo>/tmp or below it: {value}"
    if any(part == PROTECTED_DIR or part.startswith(PREFIX) for part in parts[1:]):
        return None, f"tmp dir must not be an out dir or lie inside one: {value}"
    return os.path.realpath(candidate), None


def heavy_error(names):
    """One-line message for a --heavy value that is not a plain directory name, or None.

    Only a single path component may name a heavy sub-directory: ".", "..", separators, drive letters or a
    trailing dot or space (stripped by Windows) would make the path name the run itself or another entry.
    """
    for name in names:
        bad = (
            name in ("", ".", "..")
            or any(sep and sep in name for sep in ("/", "\\", os.sep, os.altsep, ":"))
            or name.endswith((".", " "))
            or name != name.strip()
        )
        if bad:
            return f"--heavy must be a plain directory name (no path, '.', '..' or trailing dot/space), got {name!r}"
    return None


def threshold_error(args):
    """One-line message for an invalid threshold, or None."""
    values = {"--heavy-days": args.heavy_days, "--dir-days": args.dir_days, "--fresh-minutes": args.fresh_minutes}
    for name, value in values.items():
        if not math.isfinite(value) or value < 0:
            return f"{name} must be a finite number >= 0, got {value}"
    if args.heavy_days <= 0:
        return "--heavy-days must be > 0"
    if args.fresh_minutes < 1:
        return "--fresh-minutes must be >= 1"
    if args.dir_days < args.heavy_days:
        return "--dir-days must be >= --heavy-days"
    return None


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Delete old gate output under tmp/ (dry run by default).")
    parser.add_argument("--apply", action="store_true", help="really delete (default: dry run)")
    parser.add_argument("--tmp-dir", default="tmp", help="tmp dir, relative to the repository root (default: tmp)")
    parser.add_argument("--heavy", action="append", default=None, metavar="NAME",
                        help="heavy sub-directory of a run to delete after --heavy-days (repeatable, e.g. maven)")
    parser.add_argument("--heavy-days", type=float, default=1.0, help="age for deleting --heavy sub-dirs (> 0)")
    parser.add_argument("--dir-days", type=float, default=7.0, help="age for whole gate-* dirs and files (>= heavy)")
    parser.add_argument("--fresh-minutes", type=float, default=30.0, help="a run with a newer file is kept (>= 1)")
    args = parser.parse_args(argv)
    # no default list: append would extend it, not replace it; normcase: Maven and maven are one dir on Windows
    names, seen = [], set()
    for name in args.heavy or []:
        if os.path.normcase(name) not in seen:
            seen.add(os.path.normcase(name))
            names.append(name)
    args.heavy = names
    return args


def report_apply(freed, failures, skipped, repo_root):
    print(f"Freed: {human(freed)} ({freed} B)")
    print(f"Skipped at apply (changed since planning): {len(skipped)}")
    print_items([f"{rel_path(path, repo_root)}  [{reason}]" for path, reason in skipped])
    print_items([f"failed: {message}" for message in failures])
    print(f"Failures: {len(failures)}")


def main(argv=None, repo_root=None):
    if sys.version_info < MIN_PYTHON:
        found = ".".join(map(str, sys.version_info[:3]))
        print(f"clean_tmp: Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ required, found {found}", file=sys.stderr)
        return 2
    args = parse_args(argv)
    repo_root = repo_root or Path(__file__).resolve().parent.parent
    error = threshold_error(args) or heavy_error(args.heavy)
    tmp_dir = None
    if not error:
        tmp_dir, error = resolve_tmp_dir(args.tmp_dir, repo_root)
    if error:
        print(f"clean_tmp: {error}", file=sys.stderr)
        return 2
    try:
        plan = build_plan(tmp_dir, args)
    except OSError as exc:
        print(f"clean_tmp: tmp dir not readable: {args.tmp_dir} ({exc.strerror or exc})", file=sys.stderr)
        return 2
    shown_root = os.path.realpath(repo_root)
    print_plan(plan, shown_root, args.apply)
    print(CACHE_NOTE)
    if not args.apply:
        print("Dry run: nothing deleted. Run with --apply to delete.")
        return 0
    freed, failures, skipped = apply_plan(plan, tmp_dir, args)
    report_apply(freed, failures, skipped, shown_root)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
