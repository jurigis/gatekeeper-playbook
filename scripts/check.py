#!/usr/bin/env python3
"""Run the repository checks from any working directory. No dependencies are installed.

Requires Python 3.12+, Git and Claude Code CLI (CI uses 2.1.330).
Exit 0: all checks passed; exit 1: a check failed, timed out or could not start.
This checks this playbook; templates/scripts/check.py is the configurable target-project template.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ("language", [sys.executable, "-B", "scripts/check_language.py"]),
    ("repository", [sys.executable, "-B", "scripts/check_repository.py"]),
    ("regressions", [sys.executable, "-B", "-m", "unittest", "discover", "-s", "scripts", "-p", "test_*.py"]),
    ("plugin", ["claude", "plugin", "validate", "."]),
    ("diff", ["git", "diff", "--check"]),
    ("staged-diff", ["git", "diff", "--cached", "--check"]),
]


def main():
    failed = []
    for name, command in STEPS:
        print(f"\ncheck: {name}", flush=True)
        try:
            executable = shutil.which(command[0])
            if executable is None:
                raise FileNotFoundError(f"required executable not found: {command[0]}")
            result = subprocess.run([executable] + command[1:], cwd=ROOT, timeout=300, check=False)
            passed = result.returncode == 0
        except (OSError, subprocess.TimeoutExpired) as error:
            print(f"check: {name}: {error}", file=sys.stderr)
            passed = False
        print(f"check: {name}: {'passed' if passed else 'FAILED'}", flush=True)
        if not passed:
            failed.append(name)
    if failed:
        print(f"check: FAILED: {', '.join(failed)}")
        return 1
    print("check: all repository checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
