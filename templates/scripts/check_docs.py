#!/usr/bin/env python3
"""Docs gate: keeps the project documents honest and mechanically checkable.

Template from the Gatekeeper Playbook (docs/03 section 11 "Decisions and documentation").
Python 3.8+, standard library only. Run it as a step of the gate command (scripts/check.py).

Checks (each finding is printed as "file:line: message"):
  1. placeholders   no leftover "{{" in the project documents (templates must be fully filled in);
                    a line containing PLACEHOLDER_ALLOW_MARKER is skipped (a real command such as
                    docker inspect --format '{{.State}}': add the marker as a comment on that line)
  2. links          every relative Markdown link [text](path) points to an existing file
  3. paths          every `path/to/file.ext` (or `path/to/file.ext:42`) quoted in backticks exists
  4. lessons        docs/lessons.md has at most LESSONS_MAX_LINES lines (agents read it first)
  5. backlog expiry in tables with an "expiry" column: a date (YYYY-MM-DD) in the past fails,
                    an empty expiry cell fails, a cell without a date fails (every temporary layer
                    needs an expiry date; a trigger condition may stand next to the date)
  6. budgets        each existing file in DOC_BUDGETS stays within its size in bytes, counted with LF
                    line endings (core documents hold the current state only); from BUDGET_WARN_RATIO
                    of the budget on a "warning:" line is printed, which does not fail the run
  7. archive        documents matching ARCHIVE_GLOBS are history or working notes: skipped for links
                    and paths (they may point to removed or future files), still checked for placeholders
  8. ADR log        only if DECISIONS_FILE exists. Headings matching ADR_HEADING_PATTERN (default
                    "## D<n>: <title>   (<date>, status: <s>)") outside fenced code in DECISIONS_FILE
                    and DECISIONS_ARCHIVE are parsed:
                    - a number appears only once across log and archive
                    - numbers in DECISIONS_FILE ascend in file order
                    - every heading in DECISIONS_FILE has "status: <s>"; the part of <s> before an
                      optional ";" is one of the ADR_STATUS_WORDS (case-insensitive) with an optional
                      "(...)" note: proposal, accepted, rejected or "superseded by D<m>";
                      e.g. "accepted; amended by D12" and "superseded by D5 (see below)" are valid,
                      "draft" is not
                    - "superseded by D<m>": D<m> exists, is not the entry itself, and is not a
                      proposal or rejected
                    - every D<n> (ADR_REF_PATTERN) in the prose of ADR_REF_FILES (outside fenced code,
                      inline code and link targets) exists in log or archive
                    - a line in ADR_RULE_FILES (binding) fails if it cites: a proposal, unless it
                      contains one of PROPOSAL_MARKERS; a rejected entry, unless it contains the
                      rejected status word; a superseded entry, unless it also cites the replacement

Usage:
    python scripts/check_docs.py
    python scripts/check_docs.py --today 2026-12-01      # pretend today is this date (expiry check)

Exit codes: 0 no findings (warnings allowed), 1 findings, 2 configuration error (e.g. no document
matched DOC_GLOBS, invalid DOC_BUDGETS or BUDGET_WARN_RATIO).
Fenced code blocks (``` or ~~~) are skipped for links, paths and the ADR checks, not for placeholders
(templates keep placeholders in code; only a line with PLACEHOLDER_ALLOW_MARKER is skipped).
"""
import argparse
import datetime
import fnmatch
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------------------------
# CONFIGURE (the only part to edit)
# ---------------------------------------------------------------------------------------------
DOC_GLOBS = ["CLAUDE.md", "AGENTS.md", "PROJECT_RULES.md", "README.md", "docs/**/*.md",
             ".claude/agents/*.md", ".codex/agents/*.toml"]
LESSONS_FILE = "docs/lessons.md"
LESSONS_MAX_LINES = 80
BACKLOG_FILE = "docs/backlog.md"
# Files that may legitimately contain "{{" (e.g. a playbook copy or template folder). fnmatch patterns.
PLACEHOLDER_ALLOWED_IN = []
# Backticked paths matching one of these patterns are not checked (generated or not yet existing).
# fnmatch patterns: "*" also crosses "/". "docs/archive/*": the decisions template names
# docs/archive/decisions.md, which appears only at the first consolidation.
PATH_IGNORE = ["tmp/*", "node_modules/*", "dist/*", "build/*", "coverage/*", ".venv/*", "quality/baseline.json",
               "docs/archive/*"]
# Size budgets in bytes (LF line endings): core documents hold the current state only, history moves
# to the archive. A missing file is skipped. Adopted projects use the values below where a document is
# smaller and its current size (rounded up) where it is larger, and lower the budget at each
# consolidation. Scripts with multibyte characters (e.g. CJK) need larger values.
DOC_BUDGETS = {"docs/handover.md": 8000, "docs/lessons.md": 8000, "docs/decisions.md": 40000,
               "docs/architecture.md": 40000, "docs/backlog.md": 40000, "docs/roadmap.md": 40000,
               "docs/it-concept.md": 40000}
BUDGET_WARN_RATIO = 0.85  # print a warning (no failure) from this share of a budget on
# Not checked for links and paths. History (searched, never read whole) and active working notes
# (plans may name files that do not exist yet). glob_match patterns: "**" matches any depth, "*"
# stays within one directory (unlike PATH_IGNORE).
ARCHIVE_GLOBS = ["docs/archive/**", "docs/handover-archive.md", "docs/plans/**", "openspec/changes/archive/**"]
DECISIONS_FILE = "docs/decisions.md"
DECISIONS_ARCHIVE = "docs/archive/decisions.md"
# ADR format. Group 1 of ADR_HEADING_PATTERN is the number, group 2 the rest (title, date, status).
# For "### D2: ..." replace r"^##\s+" by r"^###\s+"; for "## ADR-001: ..." set ADR_PREFIX = "ADR-".
ADR_PREFIX = "D"
ADR_HEADING_PATTERN = r"^##\s+" + re.escape(ADR_PREFIX) + r"(\d+)\b(.*)$"
# A reference: prefix + digits, not followed by a word character, "." + letter or "-" + lowercase
# letter, so "D3.js" and "D3-style" do not count while "D1-D15" cites both ends. A sub-letter
# reference such as "D11e" is not a reference and is never validated: cite the number ("D11").
ADR_REF_PATTERN = r"\b" + re.escape(ADR_PREFIX) + r"(\d+)(?!\w|\.[A-Za-z]|-[a-z])"
# Status label and words as written in the log (keys are fixed); translate for non-English docs.
# An empty label means the status follows the date without a label: "## D1: title (2026-01-01, accepted)".
ADR_STATUS_LABEL = "status"
ADR_STATUS_WORDS = {"proposal": "proposal", "accepted": "accepted", "rejected": "rejected",
                    "superseded": "superseded by"}
# Binding files: citing a proposal, rejected or superseded decision fails there (see check 8).
ADR_RULE_FILES = ["PROJECT_RULES.md", "CLAUDE.md", "AGENTS.md", "docs/architecture.md"]
# Files whose decision references must exist. Other documents are not scanned ("D3.js", "appendix D4").
ADR_REF_FILES = ADR_RULE_FILES + ["docs/roadmap.md", "docs/handover.md", "docs/it-concept.md", "docs/backlog.md"]
# Words that mark a line as citing an undecided entry on purpose; translate for non-English docs.
PROPOSAL_MARKERS = ["proposal", "open"]
# ---------------------------------------------------------------------------------------------

# Fixed marker (not configurable, so upgrades merge cleanly), e.g. "<!-- placeholder-check: allow -->"
# in prose or "# placeholder-check: allow" at the end of a shell line in a fenced block.
PLACEHOLDER_ALLOW_MARKER = "placeholder-check: allow"
LINK = re.compile(r'\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
INLINE_CODE = re.compile(r"`([^`\n]+)`")
PATH_LIKE = re.compile(r"^[\w.\-]+(?:/[\w.\-]+)+\.\w{1,6}$")
LINE_SUFFIX = re.compile(r":\d+(?:-\d+)?$")
ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
LINK_TARGET = re.compile(r"\]\([^)]*\)")
ADR_HEADING = re.compile(ADR_HEADING_PATTERN)
ADR_REF = re.compile(ADR_REF_PATTERN)
ADR_STATUS = (re.compile(r"\b" + re.escape(ADR_STATUS_LABEL) + r"\s*:\s*", re.I) if ADR_STATUS_LABEL
              else re.compile(r"\(\s*\d{4}-\d{2}-\d{2}\s*,\s*"))  # no label: "(<date>, <status>)"
STATUS_NOTE = r"\s*(?:\(.*\))?\s*$"  # optional "(...)" note after the status


def word_pattern(text):
    return re.compile(r"(?<!\w)" + re.escape(text) + r"(?!\w)", re.I)


STATUS_KINDS = [(kind, re.compile(r"^" + re.escape(word) + STATUS_NOTE, re.I))
                for kind, word in ADR_STATUS_WORDS.items() if kind != "superseded"]
SUPERSEDED = re.compile(r"^" + re.escape(ADR_STATUS_WORDS["superseded"]) + r"\s+" + re.escape(ADR_PREFIX)
                        + r"(\d+)" + STATUS_NOTE, re.I)
PROPOSAL_WORDS = [word_pattern(marker) for marker in PROPOSAL_MARKERS]
REJECTED_WORD = word_pattern(ADR_STATUS_WORDS["rejected"])


def read_text(path):
    return Path(path).read_text(encoding="utf-8-sig")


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


def is_archive(path):
    return any(glob_match(path.as_posix(), pattern) for pattern in ARCHIVE_GLOBS)


def validate_config():
    errors = []
    ratio = BUDGET_WARN_RATIO
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not 0 < ratio <= 1:
        errors.append(f"BUDGET_WARN_RATIO must be a number in (0, 1], got {ratio!r}")
    for name, budget in DOC_BUDGETS.items():
        if isinstance(budget, bool) or not isinstance(budget, int) or budget <= 0:
            errors.append(f"DOC_BUDGETS[{name!r}] must be a positive integer, got {budget!r}")
    for error in errors:
        print(f"check_docs: configuration error: {error}", file=sys.stderr)
    if errors:
        sys.exit(2)


def collect_files():
    files = []
    for pattern in DOC_GLOBS:
        files.extend(p for p in Path(".").glob(pattern) if p.is_file())
    files = sorted(set(files))
    if not files:
        print(f"check_docs: configuration error: no document matched DOC_GLOBS {DOC_GLOBS}", file=sys.stderr)
        sys.exit(2)
    return files


def prose_lines(text):
    """Yield (line_number, line) for lines outside fenced code blocks (``` or ~~~).

    A fence closes only with the same character, at least as long as the opening, and nothing after it.
    """
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line)
        if fence is None:
            if match:
                fence = match.group(1)
                continue
            yield number, line
        elif match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) \
                and not line[match.end():].strip():
            fence = None


def check_placeholders(path, text, findings):
    if any(fnmatch.fnmatch(path.as_posix(), pattern) for pattern in PLACEHOLDER_ALLOWED_IN):
        return
    for number, line in enumerate(text.splitlines(), 1):
        if "{{" in line and PLACEHOLDER_ALLOW_MARKER not in line:
            findings.append(f"{path.as_posix()}:{number}: leftover placeholder: {line.strip()[:80]}")


def check_links_and_paths(path, text, findings):
    for number, line in prose_lines(text):
        without_code = INLINE_CODE.sub("", line)
        for target in LINK.findall(without_code):
            if re.match(r"^(?:[a-z][a-z0-9+.\-]*:|#|\{\{)", target, re.I):
                continue
            file_part = target.split("#", 1)[0].split("?", 1)[0]
            if not file_part:
                continue
            base = Path(".") if file_part.startswith("/") else path.parent
            if not (base / file_part.lstrip("/")).exists():
                findings.append(f"{path.as_posix()}:{number}: broken link: {target}")
        for code in INLINE_CODE.findall(line):
            candidate = LINE_SUFFIX.sub("", code)
            if not PATH_LIKE.match(candidate) or "://" in candidate:
                continue
            if any(fnmatch.fnmatch(candidate, pattern) for pattern in PATH_IGNORE):
                continue
            if not Path(candidate).exists():
                findings.append(f"{path.as_posix()}:{number}: referenced path does not exist: {code}")


def check_budgets(findings, warnings):
    for name, budget in DOC_BUDGETS.items():
        path = Path(name)
        if not path.is_file():
            continue
        size = len(path.read_bytes().replace(b"\r\n", b"\n"))
        if size > budget:
            findings.append(f"{name}: {size} bytes, budget is {budget}; run a consolidation (playbook docs/02)")
        elif size >= BUDGET_WARN_RATIO * budget:
            warnings.append(f"warning: {name}: {size} bytes, {size * 100 // budget}% of budget {budget}; "
                            "plan a consolidation")


def heading_status(rest):
    """The status text after the last "status:" up to its closing parenthesis (nesting allowed)."""
    labels = list(ADR_STATUS.finditer(rest))
    if not labels:
        return None
    text, depth = rest[labels[-1].end():], 0
    for index, char in enumerate(text):
        if char == "(":
            depth += 1
        elif char == ")":
            if depth == 0:
                return text[:index].strip()
            depth -= 1
    return text.strip()


def parse_adrs(name):
    """Return [(line_number, number, status or None)] for the ADR headings outside fenced code."""
    path = Path(name)
    if not path.is_file():
        return []
    entries = []
    for line_number, line in prose_lines(read_text(path)):
        heading = ADR_HEADING.match(line)
        if heading:
            entries.append((line_number, int(heading.group(1)), heading_status(heading.group(2))))
    return entries


def parse_status(status):
    """Return (kind, superseding number or None); kind is None for an invalid or missing status."""
    first = (status or "").split(";", 1)[0].strip()
    superseded = SUPERSEDED.match(first)
    if superseded:
        return "superseded", int(superseded.group(1))
    for kind, pattern in STATUS_KINDS:
        if pattern.match(first):
            return kind, None
    return None, None


def decision_refs(line):
    """Decision numbers on a prose line, ignoring inline code and link targets, in order, unique."""
    numbers = [int(n) for n in ADR_REF.findall(LINK_TARGET.sub("]", INLINE_CODE.sub("", line)))]
    return sorted(set(numbers), key=numbers.index)


def check_adrs(findings):
    if not Path(DECISIONS_FILE).is_file():
        return
    log = parse_adrs(DECISIONS_FILE)
    statuses, first_seen = {}, {}
    for name, entries in ((DECISIONS_FILE, log), (DECISIONS_ARCHIVE, parse_adrs(DECISIONS_ARCHIVE))):
        for line_number, number, status in entries:
            if number in first_seen:
                findings.append(f"{name}:{line_number}: duplicate decision {ADR_PREFIX}{number} "
                                f"(first at {first_seen[number]})")
                continue
            first_seen[number] = f"{name}:{line_number}"
            statuses[number] = parse_status(status)
    highest = None
    for line_number, number, status in log:
        where, entry = f"{DECISIONS_FILE}:{line_number}", f"{ADR_PREFIX}{number}"
        if highest is not None and number < highest:
            findings.append(f"{where}: {entry} follows {ADR_PREFIX}{highest}; numbers must ascend")
        highest = number if highest is None else max(highest, number)
        kind, target = parse_status(status)
        if status is None:
            expected = f'"{ADR_STATUS_LABEL}: ..."' if ADR_STATUS_LABEL else '"(<date>, <status>)"'
            findings.append(f"{where}: {entry} has no {expected}")
        elif kind is None:
            findings.append(f"{where}: {entry} has invalid status {status!r}; use one of "
                            f"{', '.join(ADR_STATUS_WORDS.values())} ({ADR_PREFIX}<m>)")
        elif kind == "superseded":
            replacement = f"{ADR_PREFIX}{target}"
            if target == number:
                findings.append(f"{where}: {entry} is superseded by itself")
            elif target not in statuses:
                findings.append(f"{where}: {entry} is superseded by {replacement}, which does not exist")
            elif statuses[target][0] in ("proposal", "rejected"):
                findings.append(f"{where}: {entry} is superseded by {replacement}, which is "
                                f"{statuses[target][0]}, not accepted")
    check_references(statuses, findings)


def check_references(statuses, findings):
    rule_files = set(ADR_RULE_FILES)
    for name in dict.fromkeys(ADR_REF_FILES + ADR_RULE_FILES):
        if not Path(name).is_file():
            continue
        for line_number, line in prose_lines(read_text(name)):
            where = f"{name}:{line_number}"
            cited = decision_refs(line)
            for number in cited:
                entry = f"{ADR_PREFIX}{number}"
                if number not in statuses:
                    if name in ADR_REF_FILES:
                        findings.append(f"{where}: unknown decision {entry}")
                    continue
                if name not in rule_files:
                    continue
                kind, target = statuses[number]
                if kind == "proposal" and not any(word.search(line) for word in PROPOSAL_WORDS):
                    findings.append(f"{where}: cites proposal {entry} as binding; accept it first or mark "
                                    f"the line as {' / '.join(PROPOSAL_MARKERS)}")
                elif kind == "rejected" and not REJECTED_WORD.search(line):
                    findings.append(f"{where}: cites rejected {entry} as binding; say it is "
                                    f"{ADR_STATUS_WORDS['rejected']} or remove the reference")
                elif kind == "superseded" and target not in cited:
                    findings.append(f"{where}: cites {entry}, which is superseded by {ADR_PREFIX}{target}; "
                                    "cite the replacement")


def check_lessons(findings):
    path = Path(LESSONS_FILE)
    if not path.exists():
        findings.append(f"{LESSONS_FILE}: missing (agents read it first)")
        return
    count = len(read_text(path).splitlines())
    if count > LESSONS_MAX_LINES:
        findings.append(f"{LESSONS_FILE}: {count} lines, maximum is {LESSONS_MAX_LINES}; condense or move to the project docs")


def check_backlog_expiry(today, findings):
    path = Path(BACKLOG_FILE)
    if not path.exists():
        findings.append(f"{BACKLOG_FILE}: missing")
        return
    expiry_column = None
    for number, line in enumerate(read_text(path).splitlines(), 1):
        if not line.lstrip().startswith("|"):
            expiry_column = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if expiry_column is None:
            for index, cell in enumerate(cells):
                if "expiry" in cell.lower():
                    expiry_column = index
            continue
        if set("".join(cells)) <= set("-: "):
            continue  # separator row
        if expiry_column >= len(cells) or not cells[expiry_column]:
            findings.append(f"{BACKLOG_FILE}:{number}: entry has no expiry")
            continue
        dates = ISO_DATE.findall(cells[expiry_column])
        if not dates:
            findings.append(f"{BACKLOG_FILE}:{number}: expiry has no date (YYYY-MM-DD): {cells[0]}")
            continue
        for year, month, day in dates:
            try:
                due = datetime.date(int(year), int(month), int(day))
            except ValueError:
                findings.append(f"{BACKLOG_FILE}:{number}: invalid date {year}-{month}-{day}")
                continue
            if due < today:
                findings.append(f"{BACKLOG_FILE}:{number}: expired on {due}: {cells[0]}")


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")  # non-ASCII document text on a cp1252 console
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--today", help="YYYY-MM-DD, default: today")
    args = parser.parse_args()
    try:
        today = datetime.date.fromisoformat(args.today) if args.today else datetime.date.today()
    except ValueError:
        print("check_docs: configuration error: --today must be YYYY-MM-DD", file=sys.stderr)
        sys.exit(2)

    validate_config()
    findings, warnings = [], []
    files = collect_files()
    for path in files:
        text = read_text(path)
        check_placeholders(path, text, findings)
        if not is_archive(path):
            check_links_and_paths(path, text, findings)
    check_lessons(findings)
    check_backlog_expiry(today, findings)
    check_budgets(findings, warnings)
    check_adrs(findings)

    for warning in warnings:
        print(warning)
    for finding in findings:
        print(finding)
    if findings:
        print(f"check_docs: FAILED: {len(findings)} finding(s) in {len(files)} document(s)")
        sys.exit(1)
    print(f"check_docs: ok ({len(files)} document(s) checked)")


if __name__ == "__main__":
    main()
