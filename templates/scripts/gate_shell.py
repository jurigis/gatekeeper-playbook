"""Shared helper for check.py and ratchet.py: run one shell command the same way on Linux, macOS and Windows.

Template from the Gatekeeper Playbook (docs/08 "Rules for every stack"). Python 3.8+, standard library only.
Copy it next to check.py and ratchet.py (all three live in scripts/).

Why this exists: the gate and metric commands in docs/08 are POSIX shell (pipes, `$(...)`, `grep`, `;`, `/dev/null`).
Python's `shell=True` would run them with cmd.exe on Windows, where they break. So:

  Linux, macOS   /bin/sh
  Windows        a POSIX sh, searched in this order:
                   1. env var GATE_SHELL (path to a sh/bash executable)
                   2. Git for Windows: sh.exe next to the installed git (Git\\bin, Git\\usr\\bin)
                   3. `sh` on PATH (MSYS2, Cygwin, ...)
                 none found -> falls back to cmd.exe and prints a warning; commands that use POSIX syntax then fail.
  GATE_SHELL=cmd forces the native Windows shell (cmd.exe) for projects whose commands are cmd-compatible.

A timed-out command is killed together with its child processes: reliably on Linux and macOS (own process group); on
Windows best effort (`taskkill /T`), because processes started by MSYS tools can escape it and keep running after the
timeout. Either way the gate returns and reports the timeout, it never waits for them.
"""
import os
import shutil
import signal
import subprocess
import sys
import time

_WINDOWS = os.name == "nt"
_warned = False


def _git_for_windows_sh():
    roots = []
    git = shutil.which("git")
    if git:
        # ...\Git\cmd\git.exe or ...\Git\bin\git.exe -> ...\Git
        roots.append(os.path.dirname(os.path.dirname(os.path.abspath(git))))
    for variable in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        if os.environ.get(variable):
            roots.append(os.path.join(os.environ[variable], "Git"))
    if os.environ.get("LOCALAPPDATA"):
        roots.append(os.path.join(os.environ["LOCALAPPDATA"], "Programs", "Git"))
    for root in roots:
        for relative in (("bin", "sh.exe"), ("usr", "bin", "sh.exe")):
            candidate = os.path.join(root, *relative)
            if os.path.isfile(candidate):
                return candidate
    return None


def _forced_native():
    return os.environ.get("GATE_SHELL", "").strip().lower() == "cmd"


def posix_shell():
    """Return the path of the POSIX shell to use, or None to use the native shell (cmd.exe on Windows)."""
    override = os.environ.get("GATE_SHELL", "").strip()
    if override.lower() == "cmd":
        return None
    if override:
        found = shutil.which(override)
        if not found:
            print(f"gate_shell: GATE_SHELL={override} was not found", file=sys.stderr)
            sys.exit(2)
        return found
    if not _WINDOWS:
        return "/bin/sh"
    return _git_for_windows_sh() or shutil.which("sh")


def describe():
    """One line for the log: which shell runs the commands."""
    shell = posix_shell()
    if shell:
        return shell
    if not _WINDOWS:
        return "native shell"
    return "cmd.exe (GATE_SHELL=cmd)" if _forced_native() else "cmd.exe (no POSIX shell found)"


def _kill_tree(process):
    try:
        if _WINDOWS:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
        else:
            os.killpg(process.pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass
    process.kill()


def _warn(message, log_path=None):
    print(f"gate_shell: warning: {message}", file=sys.stderr)
    if log_path is not None:
        with open(log_path, "ab") as log:
            log.write(f"gate_shell: warning: {message}\n".encode("utf-8"))


def _echo(data):
    """Write the child's raw bytes to the console unchanged, as if the child had written them itself."""
    try:
        descriptor = sys.stdout.fileno()
    except (AttributeError, OSError):  # a text-only stdout, e.g. redirected in tests
        sys.stdout.write(data.decode("utf-8", errors="replace"))
        sys.stdout.flush()
        return
    try:
        while data:
            data = data[os.write(descriptor, data):]
    except BrokenPipeError:  # console closed early (e.g. "| head"): keep waiting, the log stays complete
        pass


def _kill(process):
    _kill_tree(process)
    if _WINDOWS:  # a second sweep catches processes that appeared during the first
        time.sleep(0.5)
        _kill_tree(process)


def _follow(process, log_path, start, timeout):
    """Copy what the child appends to the log to the console until it exits.

    Returns False on timeout, after killing the process tree; never waits for escaped processes.
    """
    deadline = time.monotonic() + timeout
    finished = True
    with open(log_path, "rb") as reader:
        reader.seek(start)
        while process.poll() is None:
            if time.monotonic() >= deadline:
                _kill(process)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
                finished = False
                break
            _echo(reader.read())
            time.sleep(0.1)
        _echo(reader.read())
    return finished


def run(command, timeout, capture=False, env=None, log_path=None):
    """Run `command` in the shell. Returns (returncode, stdout, stderr); returncode is None on timeout.

    capture=False streams the output to the console (stdout and stderr come back as ""); capture=True returns it.
    log_path (only with capture=False): the child writes stdout and stderr, merged, directly into this file
    (appended) and the new bytes are copied unchanged to the console. There is no pipe, so a background
    process left running cannot block the gate. The child does not see a terminal: tools may drop colours
    and progress bars and buffer their output (e.g. set PYTHONUNBUFFERED=1 in the step where that matters).
    """
    global _warned
    if capture and log_path is not None:
        raise ValueError("gate_shell.run: capture and log_path exclude each other")
    shell = posix_shell()
    if shell:
        argv, use_native = [shell, "-c", command], False
    else:
        argv, use_native = command, True
        if _WINDOWS and not _warned and not _forced_native():
            _warn("no POSIX shell found (install Git for Windows or set GATE_SHELL); "
                  "using cmd.exe, POSIX commands will fail", log_path)
            _warned = True
    options = {"env": env, "shell": use_native}
    if capture:
        options.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    if not _WINDOWS:
        options["start_new_session"] = True
    sys.stdout.flush()
    if log_path is None:
        process = subprocess.Popen(argv, **options)
        try:
            out, err = process.communicate(timeout=timeout)
            return process.returncode, out or "", err or ""
        except subprocess.TimeoutExpired:
            _kill(process)
            try:
                out, err = process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                out, err = "", ""
            return None, out or "", err or ""
    with open(log_path, "ab") as sink:
        sink.seek(0, os.SEEK_END)  # Windows emulates append in the C runtime only; the child writes at this position
        start = sink.tell()
        process = subprocess.Popen(argv, stdout=sink, stderr=subprocess.STDOUT, **options)
    finished = _follow(process, log_path, start, timeout)
    return (process.returncode if finished else None), "", ""
