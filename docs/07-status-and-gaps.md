# 07 – Status, Gaps, Maintenance

## What is proven and what is new

**[proven]** (used by an agent team through several milestones, reviews and releases of a real
project): lead/agent separation; read-only, independent reviewers;
"agent reports are claims"; "proposal/open" instead of inventing; numbered, dated
decision log; handover only with current state plus archive; lessons file (≤ 80 lines) with
model choice; briefs with file names instead of backstory; continue agents instead of restarting; review on the
diff; one document per agent; separate build directories for parallel agents; one
entry command for everything; budgets as a number with a script (size); test that blocks forbidden terms;
offline first, outbox with backoff, "timeout counts as offline", gradual loss of functionality; update test;
approval gate after every milestone.

**[new]** (added on request, no long-term experience yet): host-independent planning before features and
project setup; architecture reviewer and module boundaries as a
gate; interface contracts and contract tests as a standard; naming/glossary rules; refactoring as a
standard with ratchet and resolved contradiction with "no refactoring in passing"; formal error classes
and fallback table per dependency; performance budgets for runtime (not just size);
adoption path for existing projects with baseline.

## Known gaps and open points

- **Concrete tools:** a first mapping exists for Node/TypeScript, Python, Java/Kotlin and Go ([08](08-tooling-by-stack.md)): verified against sample projects in Docker, never in a real project, all **[new]**. Exception: Maven (Java) was verified in a real project on a dirty tree and twice in a row, still **[new]** (no milestone yet). Missing: other stacks (Rust, C#/.NET, PHP, mobile), a verified OWASP dependency-check, JVM licence check, Kotlin on Maven, Maven ratchet metrics, the Linux/macOS branch of the Maven Docker helper, golangci-lint v1, macOS (never run on a Mac), terminating the child processes of a timed-out command on Windows (works on Linux and macOS, best effort on Windows), and a run inside GitHub Actions.
- **Scripts:** all three are available as templates, each tested only with synthetic data (never yet in a real project): gate command `templates/scripts/check.py`, baseline/ratchet `templates/scripts/ratchet.py`, docs gate `templates/scripts/check_docs.py` (placeholders, links, quoted paths, lessons length, backlog expiry). Flag expiry is not checked separately; flags need a backlog entry.
- **CI:** a GitHub Actions template exists (`templates/ci/github-actions-check.yml`, runs the gate command; YAML syntax checked, never run on GitHub). Other CI systems (GitLab CI, etc.) have no template; they only need to call the same gate command. Not covered: deploy/release pipelines.
- **Guideline values** (400 lines, 60-line function, complexity 10) are starting values, not law; adapt per project via ADR.
- **Costs/tokens:** The model choice table is experience, not a measurement. Check with real numbers after a few projects.
- **Several humans on the team** (instead of one decision-maker) are not worked out: approvals, rights, commit rules.
- **Security and legal review by AI** replaces neither a pen test nor legal advice.
- The templates are deliberately lean; whoever creates more documents must also maintain them.

### Open proposals from field reports (not decided)

Proposals only; implementation after the maintainer decides, via the normal process. Each comes from one
project and needs a verification method before it is adopted ([CONTRIBUTING](../CONTRIBUTING.md)). Sources
(2026-11): FR-1 to FR-12 a field report of an operations project; FR-13 to FR-19 a field report of a service
project with a web plugin.

| Id | Proposal | Size | Status |
|---|---|---|---|
| FR-1 | Server-facing changes: fixed apply order review, owner dry run, apply, record SHA-256 of each installed file with the reviewed commit; handover line "deployed = reviewed commit" (docs/02, skill, handover template; optional hash helper) | M | open |
| FR-2 | Per target host: co-tenant workloads, resource limits, missing platform tools (architecture template section, architecture-reviewer item); small first run before the full run for server jobs | M | open |
| FR-3 | Placeholder check: per-line allow marker for literal `{{` in real commands (`check_docs.py`, test, docs/03 §11); skipping code spans is rejected because templates keep placeholders in code spans | M | open |
| FR-4 | Optional pre-commit hook template running a fast gate subset (docs gate at least) | M | open |
| FR-5 | Live state of long operations in an ignored working file referenced from "In progress"; the handover changes when a step finishes, not per intermediate state (docs/02, handover template, skill) | M | open |
| FR-6 | Adoption: a document that starts above its default budget gets a consolidation as the first step after adoption (docs/05, docs/11) | S | open |
| FR-7 | Operational parameters (limits, priorities, exclude lists) recorded with decider and date in the runbook or config instead of an ADR; ADRs for structural, security, tooling and playbook-deviation decisions (docs/03 §11, decisions template) | M | open |
| FR-8 | Host permission template (deny-list) for projects that touch servers, opt-out by ADR; separately a docs gate warning for ADRs in status "proposal" older than N days | L / M | open |
| FR-9 | Fixed question in Phase 8 and the milestone report: "did a mistake repeat? -> lesson or none" (skill, docs/02, report template) | S | open |
| FR-10 | Backlog expiry: a cell without a valid date currently passes; require at least one date, condition text allowed in addition (`check_docs.py`, test) | M | open |
| FR-11 | Adversarial reviewer: status and error messages describe what the code or tool really does next (role item 4) | S | open |
| FR-12 | Operations/infrastructure as a project type in docs/06 (home for FR-1, FR-2, FR-8) | M | open |
| FR-13 | One owner for the full gate run per diff: the lead or QA runs it once on the final diff; reviewers get the log path; never two full runs in one working tree at once (skill Phase 4/5, docs/02, reviewer and implementer roles, brief templates) | M | open |
| FR-14 | Named quick profile in `check.py` (cheap gates plus unit tests, reported as a partial run); implementers report and reviews start after it is green; the full gate stays mandatory before commit (reorders Phases 4 to 6) | M | open |
| FR-15 | `check.py` writes its output to a log file under the out dir and prints the path, so every gate claim names a log the lead can open | M | open |
| FR-16 | Wording first for changes whose substance is text (prompts, user-facing strings, rules): draft, short review of the text, user decisions, then implementation (skill Phase 2/3, docs/02) | S | open |
| FR-17 | Single source for rules: role files, glossary and concept docs link to the rule instead of restating it; consolidation step (3) names them; a restated rule is a review finding (docs/02, adversarial reviewer) | M | open |
| FR-18 | Reviews: the brief names evidence the lead already produced (script and log) for spot checks, without a verdict; re-review covers changed areas only, without a gate run, with a short answer; user decisions surfaced by reviews are asked in one round before the fix round (skill Phase 5/6, brief templates) | S | open |
| FR-19 | Path-based gate selection while iterating, by project ADR only; the full run before commit stays mandatory (docs/08 note) | S | open |

## Maintenance of the playbook

1. Lesson first in the project (`docs/lessons.md`). If it recurs in **two projects** or was expensive, it is generalized here.
2. A new rule only with a **verification method** ([03](03-engineering-standards.md)); otherwise do not include it.
3. Mark as **[new]**, after a successful milestone in a project set to **[proven]**.
4. Project-specific content does not belong here. Before every commit: search for product names, customer data, paths, servers.
5. Update the version and add a changelog entry below.
6. Language: everything here is English (see `CONTRIBUTING.md`); only templates that explicitly require multi-language content may differ. Gate: `scripts/check_language.py` (weak gate: detects non-ASCII letters only).

## Relationship to skills

The skill `gate-run` ships in this repository (`skills/gate-run/`) and is the executable short form
of the flow ([02](02-working-method.md)). The playbook provides the rationale, the standards and the
templates. In case of contradiction, the applicable project instructions and shared rules take precedence
within the host's instruction hierarchy. The repository
provides Claude Code metadata (`.claude-plugin/`) and a portable plugin manifest (`plugin.json`). A
self-contained Codex skill export is also available; see [09](09-host-adapters.md). Shared rules and
roles have host-specific entry points. End-to-end Codex installation is not yet verified.

## Acknowledgements and prior art

Ideas that are common practice and referenced here, not copied: architecture decision records (ADR, Michael Nygard), metrics ratchets,
OWASP guidance. Third-party tools are only named and invoked, never bundled: gitleaks, jscpd, osv-scanner,
ArchUnit, CycloneDX; each stays under its own licence. Further sources are to be added here if they are identified.

## Changelog

- 0.6.0: first public release. Working method, engineering standards, templates, the `gate-run`
  skill, Claude Code and Codex adapters, OpenSpec integration, adoption and upgrade workflows.
  Status of each practice as marked ([proven] / [new]) in the documents.
