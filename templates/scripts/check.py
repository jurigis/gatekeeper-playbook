#!/usr/bin/env python3
"""The one gate command: runs every gate of the project and fails if any of them fails.

Template from the Gatekeeper Playbook (docs/03 section 12 "One gate command", docs/04 step "Gate command first").
Python 3.8+, standard library only (plus the sibling gate_shell.py). Same command locally and in CI,
on Linux, macOS and Windows.

Usage:
    python scripts/check.py                    # run all steps, print a summary, exit 1 if any failed
    python scripts/check.py --fail-fast        # stop at the first failing step
    python scripts/check.py --only lint --only test
    python scripts/check.py --quick            # [new] only the quick profile (steps marked "quick": True)
    python scripts/check.py --list             # show the steps (quick ones tagged [quick]) and exit
    python scripts/check.py --out-dir tmp/gate-<role>      # own, stable output dir per role (parallel agents must not share one)

Exit codes: 0 all selected steps passed, 1 failed, timed out or incomplete (skipped steps),
2 configuration error. A successful --only or --quick run is a partial check, not a full gate.

Rules this script enforces:
  - Output of every step is shown unfiltered: the lead must see real command output (principle: agent reports are claims).
  - The whole run (step output with stderr merged into stdout, plus the summary) is also written to
    <out-dir>/check.log (--only runs: check-partial.log, --quick runs: check-quick.log [new], so a partial run
    never replaces the full-run log), overwritten on each run. Its path is printed at the start and before the
    result, so every report can name a log the lead can open. Steps write into that file, not to a terminal:
    some tools then drop colours and progress bars or buffer their output (see gate_shell.run). A background
    process that a step leaves running can still write into the log later (on Windows over later lines):
    redirect its output.
  - A step is never silently dropped: a step you cannot run yet is marked with "skip": "<reason>" and shows up
    as SKIPPED in the summary and makes the run INCOMPLETE (exit 1). An empty STEPS list is an error,
    not a green run. Gates that do not apply must be removed from STEPS, not marked as skipped.
  - Quick profile [new]: --quick runs only the steps marked "quick": True, in STEPS order, for feedback while
    working. It is labelled a partial run; the full gate still runs once on the final diff before commit.
    --quick without any quick step is a configuration error, and --quick cannot be combined with --only.
  - Scoped quick profile [new]: when quick steps declare "paths", --quick runs a step with "paths" only if a
    changed file (working tree, index and untracked files against HEAD) matches one of them; steps without
    "paths" always run. Every quick step runs when the changed files are unknown (git failed), when there are
    none, or when one matches no step's "paths". Unselected steps are named in the log and the summary. The
    full run and --only ignore "paths": the full gate on the final diff is never scoped.
  - Preflight [new]: a service a selected step "needs" (PREFLIGHT, e.g. a Docker daemon) is checked before the
    first step; if it is not available, no step runs and the run exits 1 with "environment not ready" and a hint.
  - Steps run from the project root, in order, in a POSIX shell (see gate_shell.py: /bin/sh on Linux and macOS, Git for
    Windows sh on Windows, override with GATE_SHELL). They get the env var GATE_OUT_DIR for build output.
"""
import argparse
import os
import re
import subprocess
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
#   quick    optional [new]: True puts the step into the quick profile (--quick). Quick = cheap, offline gates
#            plus unit tests (format, lint, types, arch, unit tests, docs; ratchet only if all its metrics are
#            cheap); never build, e2e, audit, scans or steps that download tools at run time. Mark steps from
#            the measured seconds in a full run's summary (cold cache too), not from assumptions (docs/08).
#            Quick = feedback, not a substitute for the full gate.
#   paths    optional [new]: globs of the files this step checks, relative to the git repository root
#            ("**" any depth, "*" and "?" within one directory), e.g. ["backend/**", "pom.xml"]. In --quick the
#            step runs only if a changed file matches; every quick step runs if a changed file matches no
#            step's paths. Steps without paths always run. The full run and --only ignore paths. Opt-in by
#            project ADR; list shared build files (root build config, lock files) under every step they affect,
#            give the docs step the documents (e.g. ["docs/**", "*.md"]: the handover changes in every step),
#            and never use "**" (it matches everything and removes the fail-safe).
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
# Preflight [new]: services or daemons the steps need (a Docker daemon, a database, an emulator). Before any
# step runs, each preflight that a selected step names in its "needs" list is checked; if one fails, no step
# runs, the hint is printed and the run exits 1 ("environment not ready"), instead of failing mid-run.
#   name     key used in a step's "needs", e.g. {"name": "itest", "command": "...", "needs": ["docker"]}
#   command  shell command; non-zero exit = not available. Keep it fast and read-only, and send its stdout to
#            /dev/null when it prints host details (the log is quoted in reports); errors stay on stderr.
#   hint     what to do, printed when the check fails
#   timeout  optional: seconds, default PREFLIGHT_TIMEOUT
PREFLIGHT = [
    # {"name": "docker", "command": "docker info >/dev/null", "hint": "start the Docker daemon (Docker Desktop on Windows/macOS)"},
]
PREFLIGHT_TIMEOUT = 60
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
        if not isinstance(step.get("quick", False), bool):
            config_error(f"step '{step['name']}' has a non-boolean \"quick\" value: {step['quick']!r}")
        paths = step.get("paths", ["-"])
        if not isinstance(paths, list) or not paths or not all(isinstance(p, str) and p.strip() for p in paths):
            config_error(f"step '{step['name']}' has \"paths\" {paths!r}; use a non-empty list of glob strings")
    for check in PREFLIGHT:
        if (not isinstance(check, dict) or not isinstance(check.get("name"), str) or not check["name"]
                or not isinstance(check.get("command"), str) or not check["command"].strip()
                or "{{" in check["command"]):
            config_error(f"invalid PREFLIGHT entry {check!r}: needs a \"name\" and a \"command\" "
                         "(string, no placeholder)")
    checks = [p["name"] for p in PREFLIGHT]
    if len(set(checks)) != len(checks):
        config_error("duplicate names in PREFLIGHT")
    for step in STEPS:
        needs = step.get("needs", [])
        if not isinstance(needs, list) or any(n not in checks for n in needs):
            config_error(f"step '{step['name']}' has \"needs\" {needs!r}; use a list of PREFLIGHT names: "
                         f"{', '.join(checks) or '(none defined)'}")


class Echo:
    """Print a line and append it to the log file, so the log holds the same text as the console."""

    def __init__(self, log_path):
        self.log_path = log_path

    def __call__(self, text=""):
        print(text, flush=True)
        with open(self.log_path, "ab") as log:
            log.write((text + "\n").encode("utf-8", errors="replace"))


def run_step(step, env, say, log_path):
    say(f"\n=== {step['name']}: {step['command']}")
    started = time.monotonic()
    timeout = step.get("timeout", DEFAULT_TIMEOUT)
    code, _, _ = gate_shell.run(step["command"], timeout, env=env, log_path=log_path)
    if code is None:
        status = f"FAILED (timeout after {timeout}s)"
    else:
        status = "passed" if code == 0 else f"FAILED (exit {code})"
    return status, time.monotonic() - started


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--fail-fast", action="store_true", help="stop at the first failing step")
    parser.add_argument("--only", action="append", default=[], metavar="NAME", help="run only this step (repeatable)")
    parser.add_argument("--quick", action="store_true", help="run only the quick profile (partial run)")
    parser.add_argument("--list", action="store_true", help="list the steps and exit")
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="build output dir, exported as GATE_OUT_DIR")
    args = parser.parse_args()

    validate()
    known = [s["name"] for s in STEPS]
    unknown = [n for n in args.only if n not in known]
    if unknown:
        config_error(f"unknown step(s): {', '.join(unknown)}; known: {', '.join(known)}")
    steps = select_steps(args)

    if args.list:
        for s in steps:
            tag = "[quick] " if s.get("quick") else ""
            tag += f"[paths: {', '.join(s['paths'])}] " if "paths" in s else ""
            print(f"{s['name']:<12} {tag}{'[SKIPPED: ' + s['skip'] + ']' if 'skip' in s else s['command']}")
        return

    scope = (None, [])
    if args.quick:
        steps, *scope = scope_quick(steps, args.out_dir)
    Path(args.out_dir).mkdir(parents=True, exist_ok=True)
    # a partial run never overwrites the evidence of the last full run
    log_name = "check-quick.log" if args.quick else "check-partial.log" if args.only else "check.log"
    log_path = Path(args.out_dir) / log_name
    log_path.write_bytes(b"")
    code = run_steps(steps, args, Echo(log_path), log_path, scope)
    if code:
        sys.exit(code)


def select_steps(args):
    """Return the steps selected by --only or --quick (all steps without either)."""
    if args.quick:
        if args.only:
            config_error("--quick and --only cannot be combined")
        steps = [s for s in STEPS if s.get("quick")]
        if not steps:
            config_error('--quick, but no step in STEPS is marked "quick": True '
                         "(a quick profile without gates would be green by accident)")
        return steps
    return [s for s in STEPS if not args.only or s["name"] in args.only]


def glob_match(path, pattern):
    """Match a POSIX path against a glob: "**" spans directories, "*" and "?" stay within one."""
    regex, index = "", 0
    while index < len(pattern):
        if pattern.startswith("**/", index):
            regex, index = regex + "(?:.*/)?", index + 3
        elif pattern.startswith("**", index):
            regex, index = regex + ".*", index + 2
        elif pattern[index] in "*?":
            regex, index = regex + ("[^/]*" if pattern[index] == "*" else "[^/]"), index + 1
        else:
            regex, index = regex + re.escape(pattern[index]), index + 1
    return re.fullmatch(regex, path) is not None


def changed_files(cwd=None):
    """Files that differ from HEAD (staged, unstaged, deleted, both sides of a rename, untracked), relative
    to the repository root and sorted; None if git cannot tell (no repository, no commit yet, git missing)."""
    commands = (["git", "diff", "--name-only", "--no-renames", "-z", "HEAD", "--"],
                ["git", "ls-files", "--others", "--exclude-standard", "--full-name", "-z"])
    files = set()
    for command in commands:
        try:
            result = subprocess.run(command, cwd=cwd, capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return None
        if result.returncode != 0:
            return None
        files.update(name for name in result.stdout.decode("utf-8", "surrogateescape").split("\0") if name)
    return sorted(files)


def scope_quick(steps, out_dir):
    """Narrow quick steps by their "paths" to the changed files. Return (steps, note, unselected names).
    Files under this run's out dir (gate output, e.g. an out dir that is not ignored) never count as changed."""
    if not any("paths" in s for s in steps):
        return steps, None, []
    changed = changed_files()
    if changed is not None:
        own = Path(out_dir).as_posix().strip("/") + "/"
        changed = [f for f in changed if not f.startswith(own)]
    if changed is None:
        reason = "changed files unknown (git diff failed)"
    elif not changed:
        reason = "no changed files"
    else:
        outside = [f for f in changed if not any(glob_match(f, p) for s in steps for p in s.get("paths", []))]
        reason = ("changed path(s) outside every step's paths: " + ", ".join(outside[:5])
                  + (f" (+{len(outside) - 5} more)" if len(outside) > 5 else "")) if outside else None
    if reason:
        return steps, f"check: quick profile not scoped: {reason}; all quick steps run", []
    selected = [s for s in steps if "paths" not in s or any(glob_match(f, p) for f in changed for p in s["paths"])]
    unselected = [s["name"] for s in steps if s not in selected]
    note = (f"check: scoped quick profile: {len(changed)} changed file(s); "
            f"not selected (no changed path): {', '.join(unselected) or 'none'}")
    return selected, note, unselected


def preflight(steps, env, say, log_path):
    """Check the services the selected, non-skipped steps need. Return False if one is not available."""
    active = [s for s in steps if "skip" not in s]
    needed = {n for s in active for n in s.get("needs", [])}
    missing = []
    for check in (p for p in PREFLIGHT if p["name"] in needed):
        say(f"\n=== preflight {check['name']}: {check['command']}")
        timeout = check.get("timeout", PREFLIGHT_TIMEOUT)
        code, _, _ = gate_shell.run(check["command"], timeout, env=env, log_path=log_path)
        if code != 0:
            missing.append((check, f"timeout after {timeout}s" if code is None else f"exit {code}"))
    for check, reason in missing:
        users = ", ".join(s["name"] for s in active if check["name"] in s.get("needs", []))
        say(f"check: preflight {check['name']} failed ({reason}; needed by {users}): "
            f"{check.get('hint', 'see its output above')}")
    if missing:
        say(f"check: NOT RUN: environment not ready: {', '.join(c['name'] for c, _ in missing)}; no step was run")
        say(f"check: full output in {log_path.as_posix()}")
    return not missing


def run_steps(steps, args, say, log_path, scope=(None, [])):
    """Run the steps, write the summary and return the exit code. scope: (note, unselected) of --quick."""
    note, unselected = scope
    say(f"check: log: {log_path.as_posix()}")
    say(f"check: shell: {gate_shell.describe()}")
    if note:
        say(note)
    env = dict(os.environ, GATE_OUT_DIR=args.out_dir)
    if not preflight(steps, env, say, log_path):
        return 1

    results = []
    for step in steps:
        if "skip" in step:
            say(f"\n=== {step['name']}: SKIPPED ({step['skip']})")
            results.append((step["name"], "SKIPPED: " + step["skip"], 0.0))
            continue
        status, seconds = run_step(step, env, say, log_path)
        results.append((step["name"], status, seconds))
        if args.fail_fast and status != "passed":
            break

    say("\n--- gate summary ---")
    for name, status, seconds in results:
        say(f"{name:<12} {status:<28} {seconds:6.1f}s")
    for name in unselected:
        say(f"{name:<12} {'not selected (no changed path)':<28}")
    not_run = [s["name"] for s in steps if s["name"] not in {r[0] for r in results}]
    if not_run:
        say(f"not run (fail-fast): {', '.join(not_run)}")
    failed = [r[0] for r in results if r[1].startswith("FAILED")]
    skipped = [r[0] for r in results if r[1].startswith("SKIPPED")]
    if skipped:
        say(f"note: {len(skipped)} gate(s) skipped, not secured: {', '.join(skipped)}")
    say(f"check: full output in {log_path.as_posix()}")
    if failed or not_run:
        say(f"check: FAILED: {', '.join(failed)}")
        return 1
    if skipped:
        say(f"check: INCOMPLETE: skipped gates: {', '.join(skipped)}")
        return 1
    if args.quick and unselected:
        say(f"check: scoped quick profile passed (partial run; not a full gate; not selected: {', '.join(unselected)})")
    elif args.quick:
        say("check: quick profile passed (partial run; not a full gate)")
    elif args.only:
        say("check: selected gates passed (partial run with --only; not a full gate)")
    else:
        say("check: all gates passed")
    return 0


if __name__ == "__main__":
    main()
