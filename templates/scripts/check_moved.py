#!/usr/bin/env python3
"""Consolidation helper [new]: lists removed document lines that were not moved verbatim to an archive.

Template from the Gatekeeper Playbook (docs/02 "Consolidation"). Python 3.8+, standard library only (plus
the sibling check_docs.py, whose ARCHIVE_GLOBS and glob matching it reuses). Its scope is MOVE_GLOBS below
(default: DOC_GLOBS of check_docs.py) plus ARCHIVE_GLOBS; widen MOVE_GLOBS when DOC_GLOBS is kept narrow.
Run it on a consolidation diff before the review; it is evidence for the review, not a
step of the gate command (its result depends on the diff, not on the tree).

Compares the working tree (staged and unstaged changes, plus untracked documents) with BASE:
  - every line removed from an active document (MOVE_GLOBS, not ARCHIVE_GLOBS) is looked up among the lines
    added to archive documents, then among the lines added to active documents (text moved within them);
  - a match is exact after removing trailing whitespace and CR; each added line accounts for one removed line;
  - lines without a letter or digit (blank lines, table separators, fences) are ignored.
Run it from anywhere inside the project (it changes to the repository root, like the paths in check_docs.py).
Every removed line that is found nowhere is listed with its old line number. The consolidation report names
each of them as condensed, covered by a rule (clause by clause) or deleted on purpose.
Changed documents outside that scope that lost lines (same suffix as a MOVE_GLOBS pattern, or .md) are listed as
not checked; code and config files are ignored. "ok" is printed only when at least one removed line was checked
and no document was skipped. A file renamed out of the scope shows as its old path, not checked.

Usage:
    python scripts/check_moved.py              # against HEAD
    python scripts/check_moved.py --base main  # against another commit

Exit codes: 0 every removed line was found verbatim, 1 lines or files are listed or no removed line was checked,
2 Git missing or failed, invalid base, invalid MOVE_GLOBS.
"""
import argparse
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import PurePosixPath

import check_docs  # scripts/check_docs.py: DOC_GLOBS, ARCHIVE_GLOBS and glob matching

# ---------------------------------------------------------------------------------------------
# CONFIGURE (the only part to edit)
# Documents whose removed lines are checked. None = DOC_GLOBS of check_docs.py. A project that keeps DOC_GLOBS
# narrow sets a wider list here, e.g. ["CLAUDE.md", "AGENTS.md", "PROJECT_RULES.md", "README.md", "docs/**/*.md"].
# Documents matching ARCHIVE_GLOBS of check_docs.py always count as archives, listed here or not.
MOVE_GLOBS = None
# ---------------------------------------------------------------------------------------------

HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@")
WORD = re.compile(r"\w")


def git(*args):
    command = ["git", "-c", "core.quotePath=false", "--literal-pathspecs", *args]
    try:
        result = subprocess.run(command, capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"check_moved: git {args[0]} could not run: {error}", file=sys.stderr)
        sys.exit(2)
    if result.returncode:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        print(f"check_moved: git {args[0]} failed: {message}", file=sys.stderr)
        sys.exit(2)
    return result.stdout.decode("utf-8", errors="replace")


def is_archive(path):
    return check_docs.is_archive(PurePosixPath(path))


def scope_globs():
    globs = check_docs.DOC_GLOBS if MOVE_GLOBS is None else MOVE_GLOBS
    if not isinstance(globs, list) or not all(isinstance(g, str) and g for g in globs):
        print(f"check_moved: configuration error: MOVE_GLOBS must be None or a list of glob strings: {globs!r}",
              file=sys.stderr)
        sys.exit(2)
    return globs


def is_document(path):
    return is_archive(path) or any(check_docs.glob_match(path, pattern) for pattern in scope_globs())


def looks_like_document(path):
    """A file outside the scope counts as a skipped document when its suffix is one the scope uses (or .md);
    code and config files changed alongside (e.g. a lowered budget in check_docs.py) are not listed."""
    suffixes = {PurePosixPath(pattern).suffix.lower() for pattern in scope_globs()} | {".md"}
    suffix = PurePosixPath(path).suffix.lower()
    return bool(suffix) and "*" not in suffix and suffix in suffixes


def changed_files(base):
    """All changed paths and those whose diff against BASE removes lines (or is binary), from one --numstat call."""
    changed, losing = [], []
    for entry in filter(None, git("diff", "--numstat", "-z", "--no-renames", base, "--").split("\0")):
        _added, removed, path = entry.split("\t", 2)
        changed.append(path)
        if removed != "0":
            losing.append(path)
    return changed, losing


def normalized(line):
    return line.rstrip("\r").rstrip()


def file_changes(base, path):
    """Return (removed, added) lines of one file: removed as (old line number, text), added as text.

    One diff per file, so no path is parsed from diff headers (prefixes, quoting and tabs vary with the
    user's git configuration)."""
    text = git("diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "--unified=0",
               base, "--", path)
    removed, added = [], []
    old_line, in_hunk = 0, False
    for line in text.split("\n"):
        if line.startswith("diff --git "):
            in_hunk = False
        elif line.startswith("@@"):
            match = HUNK.match(line)
            in_hunk, old_line = match is not None, int(match[1]) if match else 0
        elif in_hunk and line.startswith("-"):
            removed.append((old_line, normalized(line[1:])))
            old_line += 1
        elif in_hunk and line.startswith("+"):
            added.append(normalized(line[1:]))
    return removed, added


def untracked_document_lines():
    lines = []
    for path in filter(None, git("ls-files", "--others", "--exclude-standard", "-z").split("\0")):
        if is_document(path):
            with open(path, encoding="utf-8-sig", errors="replace") as handle:
                lines.extend((path, normalized(line)) for line in handle.read().split("\n"))
    return lines


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--base", default="HEAD", help="commit to compare the working tree with (default HEAD)")
    args = parser.parse_args()

    os.chdir(git("rev-parse", "--show-toplevel").strip())  # diff and ls-files paths relative to the root
    base = git("rev-parse", "--verify", "--end-of-options", args.base + "^{commit}").strip()
    removed, added = [], []
    changed, losing = changed_files(base)
    skipped = [path for path in losing if not is_document(path) and looks_like_document(path)]
    for path in filter(is_document, changed):
        lines_removed, lines_added = file_changes(base, path)
        removed += [(path, number, text) for number, text in lines_removed]
        added += [(path, text) for text in lines_added]
    added += untracked_document_lines()

    in_archive = Counter(text for path, text in added if path and is_document(path) and is_archive(path))
    in_active = Counter(text for path, text in added if path and is_document(path) and not is_archive(path))
    archived = moved = checked = 0
    missing = []
    for path, number, text in removed:
        if not path or not is_document(path) or is_archive(path) or not WORD.search(text):
            continue
        checked += 1
        if in_archive[text]:
            in_archive[text] -= 1
            archived += 1
        elif in_active[text]:
            in_active[text] -= 1
            moved += 1
        else:
            missing.append(f"  {path}:{number}: {text}")

    print(f"check_moved: base {args.base} ({base[:12]})")
    print(f"moved verbatim to an archive: {archived} line(s)")
    print(f"moved within active documents: {moved} line(s)")
    if missing:
        print("not found verbatim (name each in the report as condensed, covered or deleted):")
        print("\n".join(missing))
    if skipped:
        print("not checked (outside MOVE_GLOBS and ARCHIVE_GLOBS):")
        print("\n".join(f"  {path}" for path in skipped))
    if missing or skipped:
        print(f"check_moved: {len(missing)} removed line(s) not archived, "
              f"{len(skipped)} changed document(s) not checked")
        sys.exit(1)
    if not checked:
        print("check_moved: no removed line was checked (no line with text removed from documents in MOVE_GLOBS)")
        sys.exit(1)
    print(f"check_moved: ok (all {checked} removed line(s) found verbatim)")


if __name__ == "__main__":
    main()
