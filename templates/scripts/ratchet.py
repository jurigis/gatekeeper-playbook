#!/usr/bin/env python3
"""Quality ratchet: measured metrics may never get worse than the committed baseline.

Template from the Gatekeeper Playbook (docs/05 phase B, docs/03 rule "Ratchet").
Python 3.8+, standard library only (plus the sibling gate_shell.py).
Runs on Linux, macOS and Windows; metric commands run in a POSIX shell (see gate_shell.py).

Usage:
    python scripts/ratchet.py init       # first run: measure and freeze the baseline
    python scripts/ratchet.py check      # gate: fail if any metric is worse than the baseline (default)
    python scripts/ratchet.py tighten    # after an improvement: lower the baseline; never loosens it

Options: --baseline PATH (default: BASELINE_FILE below), --only NAME (repeatable), --force (init only).

Exit codes: 0 ok, 1 a metric got worse, 2 error (measurement failed, missing or broken baseline).
A measurement that fails or prints no number FAILS the gate; it is never treated as 0.

Loosening the baseline is a deliberate, manual act: edit the baseline file in its own commit and
record the reason as an ADR in docs/decisions.md. This script will not do it for you.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import gate_shell  # scripts/gate_shell.py: same POSIX shell on Linux, macOS and Windows

# ---------------------------------------------------------------------------------------------
# CONFIGURE (the only part to edit)
# ---------------------------------------------------------------------------------------------
BASELINE_FILE = "quality/baseline.json"  # {{BASELINE_FILE}}

# Verified metric commands per stack (Node/TypeScript, Python, Java/Kotlin, Go): docs/08-tooling-by-stack.md.
# One entry per metric. "command" is run in a shell from the project root; the LAST number on the
# last non-empty line of its stdout is the value. Keep commands deterministic and fast. They run in a POSIX sh on
# every OS (gate_shell.py), so write POSIX shell and avoid GNU-only flags (macOS has BSD tools).
#   name       unique key in the baseline file
#   command    prints the measurement (the examples below are placeholders: replace or delete)
#              must exit 0 on a valid measurement; normalize documented finding exit codes in
#              a wrapper, but propagate tool/runtime errors instead of printing a fallback number
#   better     "lower" (default; counts of problems, sizes) or "higher" (coverage)
#   tolerance  absolute slack before it counts as worse (default 0). Use only for noisy values
#              (timings); keep 0 for counts and sizes.
METRICS = [
    # {"name": "lint_warnings", "command": "npx eslint . -f json | node scripts/count-warnings.js"},
    # {"name": "import_cycles", "command": "npx madge --circular src | grep -c '>'"},
    # {"name": "duplicate_blocks", "command": "python scripts/count_duplicates.py"},
    # {"name": "bundle_kb", "command": "python scripts/bundle_size_kb.py", "tolerance": 2},
    # {"name": "core_coverage_pct", "command": "python scripts/coverage_pct.py", "better": "higher"},
]
TIMEOUT_SECONDS = 600
# ---------------------------------------------------------------------------------------------

NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def fail(message, code=2):
    print(f"ratchet: {message}", file=sys.stderr)
    sys.exit(code)


def measure(metric):
    name = metric["name"]
    code, out, err = gate_shell.run(metric["command"], TIMEOUT_SECONDS, capture=True)
    if code is None:
        fail(f"{name}: command timed out after {TIMEOUT_SECONDS}s")
    lines = [line for line in out.splitlines() if line.strip()]
    if code != 0:
        fail(f"{name}: command failed (exit {code}): {err.strip()[:300]}")
    numbers = NUMBER.findall(lines[-1]) if lines else []
    if not numbers:
        fail(f"{name}: command printed no number on its last line")
    value = float(numbers[-1])
    return int(value) if value.is_integer() else value


def is_worse(metric, current, baseline_value):
    tolerance = metric.get("tolerance", 0)
    if metric.get("better", "lower") == "higher":
        return current < baseline_value - tolerance
    return current > baseline_value + tolerance


def is_better(metric, current, baseline_value):
    if metric.get("better", "lower") == "higher":
        return current > baseline_value
    return current < baseline_value


def load_baseline(path):
    if not path.exists():
        fail(f"baseline {path} not found; run 'init' first")
    try:
        return json.loads(path.read_text(encoding="utf-8"))["metrics"]
    except (ValueError, KeyError):
        fail(f'baseline {path} is not valid (expected {{"metrics": {{...}}}})')


def save_baseline(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"metrics": dict(sorted(values.items()))}, indent=2) + "\n"
    with open(path, "w", encoding="utf-8", newline="\n") as handle:  # LF on every OS: no CRLF diffs in git
        handle.write(text)


def validate_config():
    if not METRICS:
        fail("METRICS is empty: configure at least one metric in the CONFIGURE section")
    names = [m["name"] for m in METRICS]
    if len(set(names)) != len(names):
        fail("duplicate metric names in METRICS")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("action", nargs="?", default="check", choices=["init", "check", "tighten"])
    parser.add_argument("--baseline", default=BASELINE_FILE)
    parser.add_argument("--only", action="append", default=[], metavar="NAME")
    parser.add_argument("--force", action="store_true", help="init: overwrite an existing baseline")
    args = parser.parse_args()

    validate_config()
    path = Path(args.baseline)
    metrics = [m for m in METRICS if not args.only or m["name"] in args.only]
    if not metrics:
        fail(f"--only matched no metric; known: {', '.join(m['name'] for m in METRICS)}")

    if args.action == "init":
        if path.exists() and not args.force:
            fail(f"{path} exists; use 'tighten' to improve it, or --force to overwrite")
        values = {m["name"]: measure(m) for m in metrics}
        save_baseline(path, values)
        for name, value in values.items():
            print(f"  frozen   {name} = {value}")
        print(f"ratchet: baseline written to {path}; commit it")
        return

    baseline = load_baseline(path)
    current = {m["name"]: measure(m) for m in metrics}
    worse, better, new = [], [], []
    for metric in metrics:
        name, value = metric["name"], current[metric["name"]]
        if name not in baseline:
            new.append(name)
            print(f"  NEW      {name} = {value} (not in baseline)")
        elif is_worse(metric, value, baseline[name]):
            worse.append(name)
            print(f"  WORSE    {name}: {baseline[name]} -> {value}")
        elif is_better(metric, value, baseline[name]):
            better.append(name)
            print(f"  better   {name}: {baseline[name]} -> {value}")
        else:
            print(f"  ok       {name} = {value}")
    configured = {m["name"] for m in METRICS}
    for name in baseline:
        if name not in configured:
            print(f"  note     '{name}' is in the baseline but no longer configured")

    if args.action == "check":
        if worse:
            fail(f"FAILED: worse than baseline: {', '.join(worse)}", code=1)
        if new:
            fail(f"FAILED: metrics without baseline: {', '.join(new)}; run 'tighten' to freeze them", code=1)
        if better:
            print("ratchet: improved; run 'tighten' and commit the new baseline")
        print("ratchet: ok")
        return

    # tighten: refuses while anything is worse, so it can never loosen the baseline
    if worse:
        fail(f"refusing to tighten while worse: {', '.join(worse)}; fix them first", code=1)
    updated = dict(baseline)
    for name in better + new:
        updated[name] = current[name]
    save_baseline(path, updated)
    print(f"ratchet: baseline updated ({len(better)} tightened, {len(new)} added); commit it")


if __name__ == "__main__":
    main()
