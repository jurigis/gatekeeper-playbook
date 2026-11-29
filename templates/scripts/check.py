#!/usr/bin/env python3
"""The one gate command: runs every gate of the project and fails if any of them fails.

Template from the Gatekeeper Playbook (docs/03 section 12 "One gate command", docs/04 step "Gate command first").
Python 3.8+, standard library only (plus the sibling gate_shell.py). Same command locally and in CI,
on Linux, macOS and Windows.

Usage:
    python scripts/check.py                    # run all steps, print a summary, exit 1 if any failed
    python scripts/check.py --fail-fast        # stop at the first failing step
    python scripts/check.py --only lint --only test
    python scripts/check.py --list             # show the steps and exit
    python scripts/check.py --out-dir tmp/gate-reviewer1   # own output dir (parallel agents must not share one)

Exit codes: 0 all selected steps passed, 1 failed, timed out or incomplete (skipped steps),
2 configuration error. A successful --only run is a partial check, not a full gate.

Rules this script enforces:
  - Output of every step is streamed unfiltered: the lead must see real command output (principle: agent reports are claims).
  - A step is never silently dropped: a step you cannot run yet is marked with "skip": "<reason>" and shows up
    as SKIPPED in the summary and makes the run INCOMPLETE (exit 1). An empty STEPS list is an error,
    not a green run. Gates that do not apply must be removed from STEPS, not marked as skipped.
  - Steps run from the project root, in order, in a POSIX shell (see gate_shell.py: /bin/sh on Linux and macOS, Git for
    Windows sh on Windows, override with GATE_SHELL). They get the env var GATE_OUT_DIR for build output.
"""
import argparse
import os
import sys
import time
from pathlib import Path

import gate_shell  # scripts/gate_shell.py: same POSIX shell on Linux, macOS and Windows

# ---------------------------------------------------------------------------------------------
# CONFIGURE (the only part to edit)
# ---------------------------------------------------------------------------------------------
# One entry per gate, in the order they should run (cheap and fast first).
#   name     short unique key (used by --only)
#   command  shell command; non-zero exit = failed
#   skip     optional: reason why this gate is not wired up yet. Shown as SKIPPED. Remove it when it is.
#   timeout  optional: seconds, default DEFAULT_TIMEOUT
#
# Ready-made, verified blocks for Node/TypeScript, Python, Java/Kotlin and Go: docs/08-tooling-by-stack.md.
# The entries below are placeholders; replace them with your stack's tools and delete what does not apply.
# Keep the order from docs/04: format, lint, types, tests, build, budgets, scans, audit.
STEPS = [
    # {"name": "format",   "command": "npx prettier --check ."},
    # {"name": "lint",     "command": "{{LINT_COMMAND}}"},
    # {"name": "types",    "command": "npx tsc --noEmit"},
    # {"name": "arch",     "command": "{{IMPORT_RULES_TOOL}}"},
    # {"name": "test",     "command": "npm test"},
    # Enabled OpenSpec projects: copy check_openspec.py and uncomment the entry below.
    # For a root npm installation, omit --tool-dir tooling/openspec.
    # {"name": "openspec", "command": "python scripts/check_openspec.py --tool-dir tooling/openspec"},
    # {"name": "build",    "command": "npm run build"},
    # {"name": "ratchet",  "command": "python scripts/ratchet.py check"},
    # {"name": "budget",   "command": "{{BUDGET_COMMAND}}"},
    # {"name": "secrets",  "command": "gitleaks detect --no-banner"},
    # {"name": "audit",    "command": "npm audit --audit-level=high"},
    # {"name": "docs",     "command": "python scripts/check_docs.py"},
]
DEFAULT_TIMEOUT = 900
DEFAULT_OUT_DIR = "tmp/gate"
# ---------------------------------------------------------------------------------------------


def config_error(message):
    print(f"check: configuration error: {message}", file=sys.stderr)
    sys.exit(2)


def validate():
    if not STEPS:
        config_error("STEPS is empty: a gate command without gates would be green by accident")
    names = [s["name"] for s in STEPS]
    if len(set(names)) != len(names):
        config_error("duplicate step names in STEPS")
    for step in STEPS:
        if "command" not in step or not step["command"].strip():
            config_error(f"step '{step['name']}' has no command")
        if "{{" in step["command"]:
            config_error(f"step '{step['name']}' still contains an unreplaced placeholder: {step['command']}")


def run_step(step, env):
    print(f"\n=== {step['name']}: {step['command']}", flush=True)
    started = time.monotonic()
    timeout = step.get("timeout", DEFAULT_TIMEOUT)
    code, _, _ = gate_shell.run(step["command"], timeout, env=env)
    if code is None:
        status = f"FAILED (timeout after {timeout}s)"
    else:
        status = "passed" if code == 0 else f"FAILED (exit {code})"
    return status, time.monotonic() - started


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--fail-fast", action="store_true", help="stop at the first failing step")
    parser.add_argument("--only", action="append", default=[], metavar="NAME", help="run only this step (repeatable)")
    parser.add_argument("--list", action="store_true", help="list the steps and exit")
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="build output dir, exported as GATE_OUT_DIR")
    args = parser.parse_args()

    validate()
    known = [s["name"] for s in STEPS]
    unknown = [n for n in args.only if n not in known]
    if unknown:
        config_error(f"unknown step(s): {', '.join(unknown)}; known: {', '.join(known)}")
    steps = [s for s in STEPS if not args.only or s["name"] in args.only]

    if args.list:
        for s in steps:
            print(f"{s['name']:<12} {'[SKIPPED: ' + s['skip'] + ']' if 'skip' in s else s['command']}")
        return

    Path(args.out_dir).mkdir(parents=True, exist_ok=True)
    print(f"check: shell: {gate_shell.describe()}")
    env = dict(os.environ, GATE_OUT_DIR=args.out_dir)

    results = []
    for step in steps:
        if "skip" in step:
            print(f"\n=== {step['name']}: SKIPPED ({step['skip']})")
            results.append((step["name"], "SKIPPED: " + step["skip"], 0.0))
            continue
        status, seconds = run_step(step, env)
        results.append((step["name"], status, seconds))
        if args.fail_fast and status != "passed":
            break

    print("\n--- gate summary ---")
    for name, status, seconds in results:
        print(f"{name:<12} {status:<28} {seconds:6.1f}s")
    not_run = [s["name"] for s in steps if s["name"] not in {r[0] for r in results}]
    if not_run:
        print(f"not run (fail-fast): {', '.join(not_run)}")
    failed = [r[0] for r in results if r[1].startswith("FAILED")]
    skipped = [r[0] for r in results if r[1].startswith("SKIPPED")]
    if skipped:
        print(f"note: {len(skipped)} gate(s) skipped, not secured: {', '.join(skipped)}")
    if failed or not_run:
        print(f"check: FAILED: {', '.join(failed)}")
        sys.exit(1)
    if skipped:
        print(f"check: INCOMPLETE: skipped gates: {', '.join(skipped)}")
        sys.exit(1)
    if args.only:
        print("check: selected gates passed (partial run with --only; not a full gate)")
    else:
        print("check: all gates passed")


if __name__ == "__main__":
    main()
