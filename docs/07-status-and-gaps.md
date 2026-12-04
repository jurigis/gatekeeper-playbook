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
- **Scripts:** the three core scripts are available as templates, each tested only with synthetic data (never yet in a real project): gate command `templates/scripts/check.py`, baseline/ratchet `templates/scripts/ratchet.py`, docs gate `templates/scripts/check_docs.py` (placeholders, links, quoted paths, lessons length, backlog expiry). The optional pre-commit hook template `templates/scripts/pre-commit` is tested only in a scratch repository by the playbook test, never in a real project. The consolidation helper `templates/scripts/check_moved.py` the `PREFLIGHT` checks and the scoped quick profile (`"paths"`) of `check.py` [new] are tested only by the playbook tests, never in a real project. The cleanup helper `templates/scripts/clean_tmp.py` [new] was used in one real project before it became a template; its `--heavy` option is tested only by the playbook tests (symlink cases on Linux, junction cases on Windows), the Python version check also once by hand on Python 3.8 in Docker; never run on macOS. Flag expiry is not checked separately; flags need a backlog entry.
- **CI:** a GitHub Actions template exists (`templates/ci/github-actions-check.yml`, runs the gate command; YAML syntax checked, never run on GitHub). Other CI systems (GitLab CI, etc.) have no template; they only need to call the same gate command. Not covered: deploy/release pipelines.
- **Concurrent full gate runs:** "never two full runs in one working tree at once" is secured by review only; `check.py` has no lock (a lock left behind by a killed run would block the gate, notably on Windows). Parallel quick runs in one tree (for example unit tests writing coverage or build output into the tree) are not prevented either. Revisit if the rule is broken in practice.
- **Guideline values** (400 lines, 60-line function, complexity 10) are starting values, not law; adapt per project via ADR.
- **Costs/tokens:** The model choice table is experience, not a measurement. Check with real numbers after a few projects.
- **Several humans on the team** (instead of one decision-maker) are not worked out: approvals, rights, commit rules.
- **Security and legal review by AI** replaces neither a pen test nor legal advice.
- The templates are deliberately lean; whoever creates more documents must also maintain them.

### Open proposals from field reports (not decided)

Proposals only; implementation after the maintainer decides, via the normal process. Each comes from one
project and needs a verification method before it is adopted ([CONTRIBUTING](../CONTRIBUTING.md)). Sources
(2026-11): FR-1 to FR-12 a field report of an operations project; FR-13 to FR-19 a field report of a service
project with a web plugin; FR-20 to FR-27 a field report of a project upgrading from 0.6.0 to 0.7.0.

| Id | Proposal | Size | Status |
|---|---|---|---|
| FR-1 | Server-facing changes: fixed apply order review, owner dry run, apply, record SHA-256 of each installed file with the reviewed commit; handover line "deployed = reviewed commit" (docs/02, skill, handover template; optional hash helper) | M | open |
| FR-2 | Per target host: co-tenant workloads, resource limits, missing platform tools (architecture template section, architecture-reviewer item); small first run before the full run for server jobs | M | open |
| FR-5 | Live state of long operations in an ignored working file referenced from "In progress"; the handover changes when a step finishes, not per intermediate state (docs/02, handover template, skill) | M | open |
| FR-6 | Adoption: a document that starts above its default budget gets a consolidation as the first step after adoption (docs/05, docs/11) | S | open |
| FR-7 | Operational parameters (limits, priorities, exclude lists) recorded with decider and date in the runbook or config instead of an ADR; ADRs for structural, security, tooling and playbook-deviation decisions (docs/03 §11, decisions template) | M | open |
| FR-8 | Host permission template (deny-list) for projects that touch servers, opt-out by ADR; separately a docs gate warning for ADRs in status "proposal" older than N days | L / M | open |
| FR-9 | Fixed question in Phase 8 and the milestone report: "did a mistake repeat? -> lesson or none" (skill, docs/02, report template) | S | open |
| FR-12 | Operations/infrastructure as a project type in docs/06 (home for FR-1, FR-2, FR-8) | M | open |
| FR-16 | Wording first for changes whose substance is text (prompts, user-facing strings, rules): draft, short review of the text, user decisions, then implementation (skill Phase 2/3, docs/02) | S | open |
| FR-17 | Single source for rules: role files, glossary and concept docs link to the rule instead of restating it; consolidation step (3) names them; a restated rule is a review finding (docs/02, adversarial reviewer) | M | open |
| FR-18 | Reviews: re-review covers changed areas only, without a gate run, with a short answer; user decisions surfaced by reviews are asked in one round before the fix round (skill Phase 5/6, brief templates). The evidence part (brief names evidence the lead already produced) was done in 0.10.0 | S | open |
| FR-26 | Stale backlog references: optional `BACKLOG_ID_PATTERN` in `check_docs.py`; warn when an active document cites a backlog ID that exists only in an archive (mirrors "unknown decision"; detecting "still called open" in prose is not checkable). Costs every adopter a merge outside CONFIGURE | M | open |
| FR-27 | Reduced gate for docs-only diffs: opt-in by project ADR, `check.py --docs-only` refuses the mode unless every changed path matches a docs path list, runs the docs steps plus the quick profile; CI keeps the full run. Maintainer decision (2026-11-30): the full gate stays mandatory until a second project asks; FR-19 (scoped quick profile) was done in 0.11.0 and never scopes the full run | M | open |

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

- 0.11.0: scoped quick profile (FR-19, issue 10, finding 3): a quick step in `check.py` may declare `"paths"` (globs
  relative to the repository root); `--quick` runs it only when a file changed against `HEAD` (working tree, index,
  untracked) matches. Steps without `"paths"` always run; every quick step runs when a changed file matches no step's
  paths, when nothing changed or when git cannot tell. The log and summary name the scope and the unselected steps.
  The full run and `--only` ignore `"paths"`. Opt-in by project ADR (docs/08 item 7, docs/02). Measured case from the
  report: about 11 of 12 minutes of quick-profile time went to backend gates on a frontend-only change. FR-27 (reduced
  full gate for docs-only diffs) stays open: this change never scopes the full run. Upgrade notes in
  [11](11-upgrading.md).

- 0.10.0: review evidence, from a field report (issue 10, first part of FR-18): every reviewer brief lists the logs
  of all quick-profile and `--only` runs on the diff ("Gate logs"), the mechanical proofs the lead already ran with
  script and log but without the conclusion ("Evidence already produced", for spot checks) and the one mechanical
  proofs only that reviewer runs ("Assigned check"); each proof (patch equivalence, byte identity, counts) has one
  owner per review round. A gate the diff touches without a result in the named logs is reported as a brief defect
  "log path missing", not as "not checked" (skill Phase 5, docs/02, briefs, adversarial and architecture roles). `check_repository.py` fails a
  reviewer brief template without the three fields. The issue's path-based quick profile stays open under FR-19.
  Upgrade notes in [11](11-upgrading.md).

- Between 0.9.1 and 0.10.0 (repository process only, no version change): field report format, from issue 8: GitHub issue
  form `.github/ISSUE_TEMPLATE/field-report.yml` and a "Field reports" section in CONTRIBUTING (one issue
  per report, numbered findings, required fields, cost evidence as wall time per gate run and run/round
  counts, tokens optional).

- 0.9.1: fixes from a field report (issue 6): `check_moved.py` has its own scope `MOVE_GLOBS` (default `DOC_GLOBS`),
  always counts archive documents, lists changed documents outside its scope that lost lines as "not checked" and prints
  "ok" only when at least one removed line was checked and nothing was skipped (before, a narrow `DOC_GLOBS` gave an
  "ok" for files never examined); the `docker info` preflight example sends stdout to `/dev/null` so host details stay
  out of the log; docs/08 notes `PYTHONUTF8=1` for host Python steps on Windows. Upgrade notes in [11](11-upgrading.md).

- 0.9.0: lifecycle of local gate output, from a field report (issue 4): out dirs are stable per role
  (`tmp/gate-<role>`, never a numbered or per-brief name) in docs/02, briefs and roles; docs/08 separates per-run build
  output, logs, dependency caches and inputs that outlive runs, and rules out a container runtime's global prune as
  cleanup; the optional `clean_tmp.py` template (Python 3.12+, from the project's reference implementation) deletes old
  gate output under `tmp/gate-*` with a dry run by default, heavy sub-directories named by `--heavy`, fail-closed
  guards and a re-check before each deletion; defaults 1 day for heavy sub-directories, 7 days for whole directories
  (the reference's values; the issue proposed 14). Not adopted from the proposal: cleanup levels (`caches`, `all`) and
  container volume handling, until a project needs them. Upgrade notes in [11](11-upgrading.md).

- 0.8.0: upgrades and consolidation from a field report (FR-20 to FR-25): docs/11 starts with "Upgrade in order" (check
  the loaded playbook version, update, fresh session, then assess) and documents split provenance (fetch an earlier
  playbook history into the checkout; covered by a regression test); `check.py` checks the services its selected steps
  `"needs"` (`PREFLIGHT`) before the first step and exits 1 "environment not ready"; quick marks are chosen from measured
  step durations; consolidation reports pair each clause of a removed lesson or rule with its cover, the reviewer brief
  notes that "In progress" never shows in the diff, and the optional `check_moved.py` lists removed lines not moved
  verbatim to an archive. Not adopted: separate `gate-upgrade` / `gate-consolidate` skills (FR-22), because gate-run
  already routes to docs/11 and docs/02 and a new skill would not fix a stale session. Upgrade notes in [11](11-upgrading.md).

- 0.7.0: when the gate runs, from field reports (FR-4, FR-11, FR-13, FR-14): `check.py --quick` runs the steps marked
  `"quick": True` (cheap gates plus unit tests) and writes `check-quick.log`; implementers report and reviews start after
  the quick profile is green; the lead or QA runs the full gate once per final diff, reviewers no longer run it; optional
  pre-commit hook template running the quick profile; adversarial reviewer checks that messages describe what really happens
  next. Phase numbers are unchanged; Phases 3 to 6 change. Upgrade notes in [11](11-upgrading.md).
- 0.6.1: gate evidence from field reports (FR-3, FR-10, FR-15): `check.py` writes the whole run to
  `<out-dir>/check.log` (`check-partial.log` for `--only`); `check_docs.py` fails a backlog expiry without a date and skips a placeholder
  line marked `placeholder-check: allow`. Upgrade notes in [11](11-upgrading.md).
- 0.6.0: first public release. Working method, engineering standards, templates, the `gate-run`
  skill, Claude Code and Codex adapters, OpenSpec integration, adoption and upgrade workflows.
  Status of each practice as marked ([proven] / [new]) in the documents.
