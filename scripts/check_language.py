#!/usr/bin/env python3
"""Language gate for this repository: tracked and new, non-ignored text files are English.

Check: no non-ASCII letters (accents, umlauts, Cyrillic, CJK, ...) in repository text files, except in
files or lines that are explicitly marked as multi-language. Symbols such as arrows, dashes, "<=" or
box-drawing characters are not letters and stay allowed. The check is language independent; it
does not know which language it rejects. It is a weak gate: plain English-looking text in another
language without special letters is not detected (review covers that).

Marking an exception (keep it as small as possible):
  - whole file: list its path or glob in MULTILANG_FILES below
  - single line: put the marker "language-check: allow" anywhere on that line (e.g. in a comment)

Usage:  python scripts/check_language.py        (run from the repository root)
Exit codes: 0 clean, 1 findings, 2 not run inside a git repository.
"""
import fnmatch
import subprocess
import sys
import unicodedata
from pathlib import Path

MULTILANG_FILES = []  # e.g. ["templates/docs/localized-content.md"]
MARKER = "language-check: allow"
TEXT_SUFFIXES = (".md", ".json", ".yml", ".yaml", ".py", ".txt", ".toml", ".cfg", ".sh")


def tracked_files():
    try:
        out = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            capture_output=True, check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        print("check_language: not inside a git repository", file=sys.stderr)
        sys.exit(2)
    return sorted({p for p in out.decode("utf-8").split("\0") if p and Path(p).is_file()})


def is_foreign_letter(ch):
    return ord(ch) > 127 and unicodedata.category(ch).startswith("L")


def main():
    findings = 0
    checked = 0
    for path in tracked_files():
        if not (path.endswith(TEXT_SUFFIXES) or path in ("LICENSE", ".gitattributes")):
            continue
        if any(fnmatch.fnmatch(path, pattern) for pattern in MULTILANG_FILES):
            continue
        checked += 1
        with open(path, encoding="utf-8") as handle:
            for number, line in enumerate(handle, 1):
                if MARKER in line:
                    continue
                letters = sorted({ch for ch in line if is_foreign_letter(ch)})
                if letters:
                    findings += 1
                    print(f"{path}:{number}: non-ASCII letters {''.join(letters)!a}")
    if checked == 0:
        print("check_language: no files checked (a gate that checked nothing fails)", file=sys.stderr)
        return 1
    print(f"check_language: {checked} files checked, {findings} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
