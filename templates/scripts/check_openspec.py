#!/usr/bin/env python3
"""Validate this project's specs with its locked npm installation. Run from any directory."""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def check(root, tool_directory):
    if not (root / "openspec").is_dir():
        print("OpenSpec: missing openspec/ in the project root.", file=sys.stderr)
        return 1
    cli = root / tool_directory / "node_modules/@fission-ai/openspec/bin/openspec.js"
    if not cli.is_file():
        print(f"OpenSpec: locked CLI missing at {cli}. Restore the project's dependencies.", file=sys.stderr)
        return 1
    try:
        result = subprocess.run(
            ["node", str(cli), "validate", "--all", "--strict", "--no-interactive", "--json"],
            cwd=root, stdout=subprocess.PIPE, encoding="utf-8", check=False,
        )
    except OSError as error:
        print(f"OpenSpec: could not start Node.js: {error}", file=sys.stderr)
        return 1
    if result.returncode:
        print(result.stdout, end="")
        return 1
    try:
        items = json.loads(result.stdout)["items"]
    except (ValueError, TypeError, KeyError):
        print("OpenSpec: validator returned an unreadable item report.", file=sys.stderr)
        return 1
    if not isinstance(items, list) or not items:
        print("OpenSpec: no changes or specifications were validated.", file=sys.stderr)
        return 1
    if any(not isinstance(item, dict) or item.get("valid") is not True for item in items):
        print(result.stdout, end="")
        print("OpenSpec: validation did not pass for every reported item.", file=sys.stderr)
        return 1
    print(f"OpenSpec: {len(items)} item(s) validated.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool-dir", default=".", help="Directory containing the project's npm installation")
    args = parser.parse_args()
    sys.exit(check(Path(__file__).resolve().parents[1], args.tool_dir))
