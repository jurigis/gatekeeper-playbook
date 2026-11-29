# 01 – Principles

**[proven]** means the practice was used through a successful milestone in a real project.
**[new]** marks practices still awaiting that evidence. See the [status and gaps](07-status-and-gaps.md).

For each principle: why it applies and how you can tell it is being followed.

## A. Working with AI

**P1 The lead plans; agents build and review. [proven]**
The main session (the lead) plans, writes briefs, integrates, commits and talks to the
human. Role agents implement and review M/L changes. For a small, low-risk change the lead may edit
directly, inspect the diff and run the project checks [new]. See [02](02-working-method.md) for review triggers.
*Why:* The lead's context stays small, and reviewers are independent of the builder.
*How to verify:* The report states who built and reviewed what; if the lead does something itself, it says why.

**P2 Reviewers are independent and read-only. [proven]**
Whoever reviews has built nothing and changes no files. The reviewer receives the diff and documents, not the lead's conclusion.
*Why:* A reviewer who already knows the answer only confirms it.
*How to verify:* Inspect the role instructions, actual tool access and environment permissions; findings
include the location and a concrete failure scenario. Read-only instructions alone are a weak gate:
shell access can write, and inherited permissions may allow edits. Use a separately restricted session
when enforcement is required; see [host adapters](09-host-adapters.md).

**P3 Agent reports are claims. [proven]**
"Done" and "green" count only once the lead has seen the diff and the test output itself. An agent message is never an approval from the human.
*How to verify:* The report cites real outputs; anything not checked is explicitly marked "not checked".

**P4 Do not invent what the human must decide. [proven]**
Feature scope, legal matters, money, public names and stack changes are decisions for the human.
Anything open is called "proposal" or "open", even if an agent recommends it. There is a numbered, dated decision log.
*How to verify:* Every statement of "decided" in code or docs can be traced back to a log entry.

**P5 Documents are the memory. [proven]**
A new session must be able to continue from the repo alone: `PROJECT_RULES.md` (rules), handover (current state only, history in the archive), roadmap/decisions, lessons, backlog.
*How to verify:* "Cold start" test: a new session reads only the handover and can name the next step.

**P6 Save tokens without losing quality. [proven]**
Briefs name files and sections, not backstory. Read large files only via search. Resume interrupted agents. Reviewers see the diff, not the whole repo. Choose the model per task ([02](02-working-method.md)).
*Why:* Context and cost are limited.
*How to verify:* Briefs name files/sections instead of backstory.

**P7 Learn from mistakes, in writing. [proven]**
A mistake that happens a second time or was expensive is entered as a lesson (short file, at most about 80 lines, every agent reads it first).
*Why:* Otherwise the same mistakes cost every session anew.
*How to verify:* A script checks the line count; every entry names the mistake and the countermeasure.

## B. Technical quality

**P8 Objective gates before opinions. [proven]**
First tests, type checking, lint, build and measurable budgets, then reviews. A red build is not reviewed but repaired.
*How to verify:* One command runs all gates; the lead has seen the output.

**P9 Architecture is explicit and verifiable. [new]**
Modules, permitted dependency directions and public interfaces are documented **and** machine-checked (import rules, architecture test). New modules and interfaces get a decision entry (ADR).
*How to verify:* Import rules/architecture test in the gate command, architecture reviewer.
*Why:* Without checks, every AI codebase grows into a patchwork, because every brief "works" locally.

**P10 Refactoring is part of every change, not a special project. [new]**
*Why:* Otherwise every locally sensible change adds up to a patchwork.
*How to verify:* Metrics ratchet, separate commits, architecture reviewer.
Whoever touches a module leaves it cleaner, limited to that module, behavior-preserving, committed separately ([03](03-engineering-standards.md) §4). No band-aids, no permanent interim solutions, no copy instead of reuse.

**P11 Failures, outages and boundaries are designed, not discovered. [new, partly proven]**
Every boundary (network, storage, third-party services, user input) has defined error classes, a timeout, a fallback and a test for the failure case.
*Why:* In operation, outages are the normal case.
*How to verify:* Fallback table per dependency and outage tests ([03](03-engineering-standards.md) §5–6). Proven: offline-first, retry with backoff, "timeout counts as offline", gradual loss of functionality instead of an error dialog.

**P12 Measure instead of guess; budgets early. [proven]**
Performance, size and quality budgets are set as numbers from the start and checked by a script. Optimize only after measuring.
*Why:* Late budgets and perceived performance lead to expensive rework.
*How to verify:* Budget script in the gate command, before/after measurement in the report.
