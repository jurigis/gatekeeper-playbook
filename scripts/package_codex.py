#!/usr/bin/env python3
"""Export a self-contained gate-run skill. Refuses existing destinations; installs nothing.

Usage: python -B scripts/package_codex.py --out-dir tmp/codex/gate-run
Copy the resulting gate-run directory into the target repo's .agents/skills/ directory.
"""
import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def export_skill(destination):
    destination = Path(destination).resolve()
    if destination == ROOT or any(
        destination.is_relative_to(ROOT / folder) for folder in ("skills", "docs", "templates", "scripts")
    ):
        raise ValueError("output must not overlap the repository's source directories")
    if destination.exists():
        raise ValueError("output already exists; choose a fresh directory")
    source = ROOT / "skills/gate-run"
    destination.mkdir(parents=True)
    shutil.copy2(source / "SKILL.md", destination / "SKILL.md")
    shutil.copytree(source / "references", destination / "references")
    playbook = destination / "playbook"
    playbook.mkdir()
    for filename in ("README.md", "CONTRIBUTING.md", "LICENSE"):
        shutil.copy2(ROOT / filename, playbook / filename)
    for folder in ("docs", "templates"):
        shutil.copytree(ROOT / folder, playbook / folder, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (playbook / "scripts").mkdir()
    shutil.copy2(ROOT / "scripts/playbook_upgrade.py", playbook / "scripts/playbook_upgrade.py")
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    try:
        destination = export_skill(args.out_dir)
    except (OSError, ValueError) as error:
        print(f"package_codex: {error}", file=sys.stderr)
        return 1
    print(f"package_codex: exported to {destination}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
