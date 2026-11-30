#!/usr/bin/env python3
"""Consolidation helper [new]: lists removed document lines that were not moved verbatim to an archive.

Template from the Gatekeeper Playbook (docs/02 "Consolidation"). Python 3.8+, standard library only (plus
the sibling check_docs.py, whose DOC_GLOBS and ARCHIVE_GLOBS it reuses; configure those there).
Run it on a consolidation diff before the review; it is evidence for the review, not a
step of the gate command (its result depends on the diff, not on the tree).

Compares the working tree (staged and unstaged changes, plus untracked documents) with BASE:
  - every line removed from an active document (DOC_GLOBS, not ARCHIVE_GLOBS) is looked up among the lines
    added to archive documents, then among the lines added to active documents (text moved within them);
  - a match is exact after removing trailing whitespace and CR; each added line accounts for one removed line;
  - lines without a letter or digit (blank lines, table separators, fences) are ignored.
Run it from anywhere inside the project (it changes to the repository root, like the paths in check_docs.py).
Every removed line that is found nowhere is listed with its old line number. The consolidation report names
each of them as condensed, covered by a rule (clause by clause) or deleted on purpose.

Usage:
    python scripts/check_moved.py              # against HEAD
    python scripts/check_moved.py --base main  # against another commit

Exit codes: 0 every removed line was found verbatim, 1 lines are listed, 2 Git missing or failed, invalid base.
"""
import argparse
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import PurePosixPath

import check_docs  # scripts/check_docs.py: DOC_GLOBS, ARCHIVE_GLOBS and glob matching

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


def is_document(path):
    return any(check_docs.glob_match(path, pattern) for pattern in check_docs.DOC_GLOBS)


def is_archive(path):
    return check_docs.is_archive(PurePosixPath(path))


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
    changed = git("diff", "--name-only", "-z", "--no-renames", base, "--").split("\0")
    for path in filter(is_document, filter(None, changed)):
        lines_removed, lines_added = file_changes(base, path)
        removed += [(path, number, text) for number, text in lines_removed]
        added += [(path, text) for text in lines_added]
    added += untracked_document_lines()

    in_archive = Counter(text for path, text in added if path and is_document(path) and is_archive(path))
    in_active = Counter(text for path, text in added if path and is_document(path) and not is_archive(path))
    archived = moved = 0
    missing = []
    for path, number, text in removed:
        if not path or not is_document(path) or is_archive(path) or not WORD.search(text):
            continue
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
        print(f"check_moved: {len(missing)} removed line(s) not archived")
        sys.exit(1)
    print("check_moved: ok (every removed line was found verbatim)")


if __name__ == "__main__":
    main()
