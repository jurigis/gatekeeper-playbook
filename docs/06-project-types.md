# 06 – Project Types: What Applies, What Is Dropped

**Mandatory core for every project:** principles P1–P12, phases, lead + QA + adversarial + architecture reviewer,
documents (`PROJECT_RULES.md`, handover, roadmap/decisions, lessons, backlog), one gate command,
reproducible environment, §§ 1–6, 8, 10–12 of the [engineering standards](03-engineering-standards.md); plus §7 performance (at least one budget, if need be "runtime of the gate command") and §9 (at least secret scan and audit). §§ 13–14 as needed, always read §15.

A project can have several types (e.g. app + server). Then the modules of both apply.

**Split implementers by context, not by type of work [new].** A separate implementer (for example
DevOps, mobile release, content curator, or frontend and backend behind a fixed API contract) is
justified when its area has its own files, tools, access rights or domain knowledge. One feature,
including its behaviour tests, stays with one implementer; do not split it into writer, tester and
fixer agents or into layers that change together. Reviewers and QA are the exception: independent
verification needs little shared context, and QA runs the gates and adds tests beyond one feature
(regression, migration, load). Prefer a handful of roles over a large roster. *How to verify:* each
implementer row in `docs/team.md` names in its Task column the files, tools, rights or domain that
justify it, and each feature brief names one implementer or, when split, cites the fixed contract
between the parts (review, weak gate). Sources (checked 2026-11-29):
[Building multi-agent systems](https://www.claude.com/blog/building-multi-agent-systems-when-and-how-to-use-them),
[How and when to use subagents in Claude Code](https://claude.com/blog/how-and-when-to-use-subagents-in-claude-code).

| | UI app (web/mobile/desktop) | API/server/service | Library/SDK | CLI/data/scripts | Content-heavy (texts, courses, media) |
|---|---|---|---|---|---|
| **Additional roles** | UX reviewer; QA with browser/device run | Security/privacy; DevOps once in operation (implementer role, derive from `implementer.md`) | – (architecture reviewer stricter for a public API) | – | Domain reviewer; content curator (implementer role for data, derive from `implementer.md`) |
| **Additional gates** | Size budget, phone/desktop sizes, accessibility (e.g. axe/Lighthouse in the run), offline/slow network, **update/migration test** for locally stored data | Contract tests, load test, migration test, security scan, backup/restore drill | API contracts, compatibility test across versions, examples executable | Runs with broken inputs, idempotency, dry-run mode | Validation script (schema, references, duplicates), license/provenance fields |
| **Special standards** | §6 fallbacks (offline), §7 performance (startup) | §5 error handling, §6 timeouts/retry, §9 security strong | §2 interfaces, semantic versioning | §5 clear exit codes, §2 stable output formats | §3 glossary/term blocklists, data instead of code |
| **Dropped** | – | UX, phone sizes | UX, deploy | UX, phone sizes | – |

## Module details

**UI app:** Mobile first if mobile is a target platform (tap targets, text sizes, contrast, no unwanted jumps, reduced
motion). Clear language before imagery. Every visible number/element explains itself. UX reviewer at every
milestone with a UI, also for **return and motivation incentive** if the product needs habit.
Update test: version A installed, B shipped, B arrives without manual steps, data remains.

**API/server:** Authentication, input validation, rate limits, idempotency, migrations with backup,
regular backups and restore **rehearsed**, logs without personal data,
operation only on the human's brief.

**Library:** public surface minimal and documented, changes additive, deprecation with
a schedule, examples are executed in tests.

**CLI/data:** Dry run, repeatability, clear error messages and exit codes, large data volumes
tested (memory, runtime), outputs machine-readable and stable.

**Content-heavy:** Content is data with a schema; a validation runs as a gate; provenance and license
of every entry recorded; domain questions go to the domain reviewer **and** to humans with domain expertise; the
domain agent does not replace them.

## IT concept (`docs/it-concept.md`) [new, proposal]

Template: [templates/docs/it-concept.md](../templates/docs/it-concept.md). It explains the **why** across decisions, security and privacy,
operations, fallbacks and risks; `decisions.md` and `architecture.md` stay the homes of decision metadata and of numbers and contracts.

| Project | IT concept |
|---|---|
| API/server/service with infrastructure, stored data, or security/privacy relevance (accounts, personal data, third-party processors, cost exposure) | **required**, all chapters |
| UI app with a backend, accounts, stored personal data or sync | **required** (same triggers); size M may use the short form named in the template |
| Small script, CLI or library without operations, stored data or privacy relevance | **optional**: `decisions.md` plus `architecture.md` suffice |
| Content-heavy | optional; required once it has a server, accounts or stored user data |

The required case is a proposal until the playbook owner confirms it. *How to verify:* at project setup the lead records in `docs/decisions.md`
whether the project has an IT concept; the review step checks that it exists when a required trigger applies. Weak gate (review only).

## When no user interface exists

Adopt nothing from the UI column: no UX role, no device sizes. **But:** if the project stores data (database, files, state), the migration/update test and backup remain (03 §2, §8). Quality
then lies in interfaces, error handling, tests, performance and operation.
