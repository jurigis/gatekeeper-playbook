#!/usr/bin/env python3
"""Assess adopted playbook files using a local upstream Git checkout. Writes no project files."""

import argparse
import difflib
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

MANIFEST = "docs/playbook-adoption.json"
SCHEMA_VERSION = 1
COMMIT = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")
SHA256 = re.compile(r"[a-f0-9]{64}")


def git(root, *args):
    return subprocess.run(
        ["git", "--no-replace-objects", "--literal-pathspecs", "-C", str(root), *args],
        capture_output=True, timeout=30, check=True,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"},
    ).stdout


def commit(root, ref):
    return git(root, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode().strip()


def relative_path(value):
    if (not isinstance(value, str) or re.search(r'[\\:\x00-\x1f\x7f]', value)
            or any(part.endswith((" ", ".")) or part.casefold() in ("", ".git") for part in value.split("/"))):
        raise ValueError(f"expected a repository-relative path, got {value!r}")
    return value


def template_path(value):
    path = relative_path(value)
    if not path.startswith("templates/"):
        raise ValueError(f"expected a source under templates/, got {path!r}")
    return path


def project_file(root, path):
    candidate = root
    for component in path.split("/"):
        candidate /= component
        if candidate.is_symlink() or candidate.is_junction():
            raise ValueError(f"linked project path {path!r}")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root) or ".git" in map(str.casefold, resolved.relative_to(root).parts):
        raise ValueError(f"path outside project files: {path!r}")
    if candidate.exists() and not stat.S_ISREG(candidate.stat(follow_symlinks=False).st_mode):
        raise ValueError(f"project path is not a regular file: {path!r}")
    return resolved


def normalize(blob):
    return blob.replace(b"\r\n", b"\n")


def sha256(blob):
    return hashlib.sha256(normalize(blob)).hexdigest()


def blob_at(root, revision, path):
    info = git(root, "ls-tree", "--full-tree", "-z", revision, "--", path)
    if not info:
        return None
    mode, _, oid = info.split(b"\t", 1)[0].split()
    if mode not in (b"100644", b"100755"):
        raise ValueError(f"{path!r} is not a regular file at {revision}")
    return normalize(git(root, "cat-file", "blob", oid.decode()))


def entry(path, source, base, blob):
    return {"path": path, "template": source, "base_commit": base, "base_sha256": sha256(blob)}


def load_entries(root):
    path = project_file(root, MANIFEST)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or type(data.get("schema_version")) is not int
            or data["schema_version"] != SCHEMA_VERSION or not isinstance(data.get("files"), list)):
        raise ValueError(f"{MANIFEST}: expected schema_version {SCHEMA_VERSION} and a files array")
    for item in data["files"]:
        if not isinstance(item, dict) or set(item) != {"path", "template", "base_commit", "base_sha256"}:
            raise ValueError(f"{MANIFEST}: invalid file entry {item!r}")
        relative_path(item["path"])
        template_path(item["template"])
        for key, pattern in (("base_commit", COMMIT), ("base_sha256", SHA256)):
            if not isinstance(item[key], str) or not pattern.fullmatch(item[key]):
                raise ValueError(f"{MANIFEST}: invalid {key} for {item['path']!r}")
    return data["files"]


def split_destination(source):
    if source == "templates/CLAUDE.md":
        return "templates/PROJECT_RULES.md"
    if source.startswith("templates/agents/"):
        return source.replace("templates/agents/", "templates/roles/", 1)
    return None


def read_project_file(root, path):
    try:
        return normalize(project_file(root, path).read_bytes())
    except FileNotFoundError:
        return None


def merge_preview(current, base, target):
    with tempfile.TemporaryDirectory(prefix="playbook-upgrade-") as directory:
        inputs = []
        for name, content in (("project", current), ("base", base), ("target", target)):
            path = Path(directory) / name
            path.write_bytes(content)
            inputs.append(str(path))
        result = subprocess.run(
            ["git", "merge-file", "--stdout", "--diff3",
             "-L", "project", "-L", "base", "-L", "target", "--", *inputs],
            capture_output=True, timeout=30,
        )
    if result.returncode and not (1 <= result.returncode <= 127 and result.stdout):
        result.check_returncode()
    return normalize(result.stdout), bool(result.returncode)


def assess_file(upstream, project, target, item):
    path, source, base_commit = (item[key] for key in ("path", "template", "base_commit"))
    base = blob_at(upstream, commit(upstream, base_commit), source)
    if base is None or sha256(base) != item["base_sha256"]:
        raise ValueError(f"{path!r}: recorded base does not match {source} at {base_commit}")
    incoming = blob_at(upstream, target, source)
    split = split_destination(source)

    print(f"\n{path!r} from {source} at {base_commit}")
    try:
        current = read_project_file(project, path)
    except ValueError as error:
        print(f"  manual review: {error}")
        return
    if current is None:
        print("  manual review: project file missing")
    elif incoming is None:
        print("  manual review: upstream template missing")
    elif split and blob_at(upstream, target, split) is not None and blob_at(upstream, base_commit, split) is None:
        print(f"  manual review: template split into {source} and {split}")
        print("  Compare both target templates and preserve project-specific rules.")
    elif current == incoming or base == incoming:
        print("  up to date" if current == incoming else "  no upstream content change")
    else:
        print_change(path, current, base, incoming)
    if current is not None and incoming is not None:
        print("  target entry (after acceptance):", json.dumps(entry(path, source, target, incoming)))


def print_change(path, current, base, incoming):
    if any(b"\x00" in content for content in (current, base, incoming)):
        print("  manual review: binary content")
        return
    try:
        for content in (current, base, incoming):
            content.decode("utf-8")
    except UnicodeDecodeError:
        print("  manual review: expected UTF-8 text")
        return
    if current == base:
        print("  unchanged copy: propose replacement")
        proposed = incoming
    else:
        proposed, conflicted = merge_preview(current, base, incoming)
        if conflicted:
            print("  adapted copy: merge conflict; resolve manually")
            print(proposed.decode("utf-8"), end="\n")
            return
        if proposed == current:
            print("  adapted copy: no file changes needed after three-way comparison")
            return
        print("  adapted copy: review three-way merge")
    lines = difflib.unified_diff(
        io.StringIO(current.decode("utf-8")).readlines(),
        io.StringIO(proposed.decode("utf-8")).readlines(), "project/" + path, "proposed/" + path,
    )
    for line in lines:
        print(line, end="")
        if not line.endswith("\n"):
            print("\n\\ No newline at end of file")


def find_bases(upstream, project, target, path, source):
    evidence = {}
    current = read_project_file(project, path)
    if current is not None:
        evidence["working file"] = sha256(current)
    try:
        head = commit(project, "HEAD")
    except subprocess.CalledProcessError as error:
        if error.returncode != 128:
            raise
        head = None
    additions = []
    if head:
        additions = git(project, "log", "--format=%H", "--diff-filter=A", head, "--", path).decode().splitlines()
    if additions:
        original = blob_at(project, additions[-1], path)
        if original is not None:
            evidence[f"project addition {additions[-1]}"] = sha256(original)
    history = git(upstream, "log", "--full-history", "-m", "--format=%H", target, "--", source)
    candidates = {}
    for revision in dict.fromkeys([target, *history.decode().splitlines()]):
        blob = blob_at(upstream, revision, source)
        if blob is not None and sha256(blob) in evidence.values():
            candidates.setdefault(sha256(blob), []).append(revision)

    print(f"{path!r} against history of {source}")
    if not candidates:
        print("  proposal / open: no exact match; confirm a base from other evidence or compare manually")
    for digest, revisions in candidates.items():
        matches = ", ".join(label for label, fingerprint in evidence.items() if fingerprint == digest)
        print(f"  exact content match to {matches} (SHA-256 {digest})")
        print("  matching snapshots:", ", ".join(revisions))
        print("  proposal / open: confirm the base commit; the same template can occur in other commits")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--target", required=True, help="upstream commit or tag to assess")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--entry", action="append", nargs=3, metavar=("PATH", "TEMPLATE", "BASE"),
                      help="add an assessment entry using a confirmed base (repeatable)")
    mode.add_argument("--find-base", action="append", nargs=2, metavar=("PATH", "TEMPLATE"),
                      help="look for exact matches in upstream history through the target (repeatable)")
    args = parser.parse_args()
    try:
        project = args.project.resolve()
        for root in (project, args.upstream.resolve()):
            top_level = git(root, "rev-parse", "--show-toplevel").decode("utf-8").rstrip("\r\n")
            if Path(top_level).resolve() != root:
                raise ValueError(f"use the Git working-tree root: {root}")
        target = commit(args.upstream, args.target)
        print(f"Target commit: {target}")
        if args.find_base:
            for path, source in args.find_base:
                find_bases(args.upstream, project, target, relative_path(path), template_path(source))
            return 0
        entries = load_entries(project)
        for path, source, ref in args.entry or []:
            path, source, base = relative_path(path), template_path(source), commit(args.upstream, ref)
            blob = blob_at(args.upstream, base, source)
            if blob is None:
                raise ValueError(f"{source!r} is missing at {base}")
            record = entry(path, source, base, blob)
            print("Confirmed base entry:", json.dumps(record))
            entries.append(record)
        paths = [item["path"].casefold() for item in entries]
        if not entries or len(paths) != len(set(paths)):
            raise ValueError("provide at least one file and a unique entry per project path")
        for item in entries:
            assess_file(args.upstream, project, target, item)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"playbook upgrade: {error}", file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr.decode("utf-8", errors="replace").strip(), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
