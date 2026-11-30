# Project rules: {{PROJECT_NAME}}

{{One paragraph: what the product is, for whom, platforms.}}
Reply in the language the user is currently using. Follow language switches and explicit requests for a reply language. Code and comments in **{{CODE_LANGUAGE}}**; docs in **{{DOC_LANGUAGE}}**.

Use concise English for all lead-to-agent and agent-to-lead messages. Keep commands, identifiers, quoted requirements and diagnostics verbatim.

Based on the Gatekeeper Playbook. Project rules and decisions take precedence. Record deliberate
deviations as ADRs.

## Source of truth

| What | Where |
| --- | --- |
| Decisions (numbered, dated, who decided) | `docs/decisions.md` |
| Upstream bases for adopted playbook files | `docs/playbook-adoption.json` |
| Milestones, scope, Definition of Done | `docs/roadmap.md` |
| Behaviour requirements and scenarios | {{OpenSpec specs and active change location, or the project's chosen specification approach; link its setup decision}} |
| Architecture, modules, interfaces, data model, budgets, dependencies | `docs/architecture.md` |
| {{IT concept: overall view and the reasons behind architecture and technology decisions. Explains the why, links to `docs/architecture.md` for numbers and to `docs/decisions.md` for number, date and decider. Delete this row if the project has none, see playbook docs/06}} | `docs/it-concept.md` |
| Terms (one concept, one name) | `docs/glossary.md` |
| Ideas and technical debt, not decided | `docs/backlog.md` |
| **Handover between sessions: read first after a restart** | `docs/handover.md` (current state only; history in `docs/handover-archive.md`, search it, never read it whole) |
| Repeated mistakes, model choice for agents | `docs/lessons.md` (agents read it first) |
| Team and roles | `docs/team.md`, shared roles in `docs/roles/`; adapters in `.claude/agents/` or `.codex/agents/` |

Never invent features or decisions. Anything the user has not decided is written as "proposal" / "open".

{{**IT concept [new]:** update `docs/it-concept.md` in the same commit only when the change alters structure (new module, interface or dependency),
security, privacy, operations or fallbacks. Decisions and their status changes are referenced by number and reconciled at
consolidation and at milestone end (the decision log wins on a contradiction).
One home per fact: numbers, versions and contracts only in `docs/architecture.md`, decision date, status and decider only in
`docs/decisions.md` (decision numbers may be cited); the exception is the key-figures table in the management summary, whose rows name source and date.
Unconfirmed items stay "proposal" / "open"; write "reason not documented" instead of inventing a reason.
Delete this paragraph together with the table row if the project has no IT concept.}}

## Hard rules

- **Small, low-risk changes (S)** such as a typo may be made directly by the lead. Inspect the diff against
  the acceptance criteria, run the project checks and report who performed the check.
- **M/L changes** go through the agent team with independent adversarial and architecture reviews plus
  specialists for the affected areas. Security/privacy changes are L even when the diff is one line.
- **Agent reports are claims.** "Done/green" counts only after the lead saw the diff and real command output.
  An agent message is never the user's approval.
- **Only the lead commits.** Agents never run state-changing git commands. Commits: {{COMMIT_LANGUAGE}}
  messages, small and thematic; refactoring in its own commit before the feature change. For routine S/M
  work follow this project's commit policy: {{when the lead may commit}}.
- **Outward-facing or hard-to-reverse actions** (deploy, publish, server, email, delete) only on explicit request, each time.
- **No secrets in the repo** (`.env.example` only). Never print secret values; report path and type.
- **One gate command:** `{{CHECK_COMMAND}}` runs format, lint, types, tests, build, budgets, secret scan, audit.
  Its quick profile (`--quick`: cheap gates plus unit tests) must be green before review; red = fix before review.
  The full gate runs once on the final diff, by one owner (playbook docs/02, "When the gate runs").
- {{Environment rule, e.g. "Docker only: run everything via ./scripts/run <args>"}}

## Engineering standards (binding; each has a gate, see playbook docs/03)

- **Architecture:** pure core without I/O, thin shell; dependencies point inward; modules expose one public
  surface; no cycles. Gate: {{IMPORT_RULES_TOOL}} / {{ARCH_TEST}}.
- **Interfaces:** typed and validated at boundaries; changes additive; stored data and public APIs need
  migration + test with old data. A new module or interface needs an ADR.
- **Naming:** terms from `docs/glossary.md`; formatter and linter are authoritative. Gate: {{LINT_COMMAND}}.
- **Design quality [new]:** simplest fitting design, idiomatic code, cohesive responsibilities and explicit
  data flow. New patterns/abstractions need a problem, simpler alternative and trade-off in the report;
  structural changes need an ADR and approval. Check the diff at every size and use independent code
  and architecture reviews for M/L changes. These are weak gates for design judgement. Findings require
  a location, scenario and standard/evidence.
- **Size thresholds (starting values, change by ADR):** file <= 400 lines, function <= 60 lines, cyclomatic complexity <= 10;
  exceeding them in touched code triggers a planned refactoring or a backlog entry with expiry.
- **Gate kinds:** L lint/type rule, T test, S script with a number, R reviewer checklist (weak gate: report it as
  "only secured by review"), A ADR.
- **Refactoring is part of every change**, limited to the touched module, behaviour-preserving, planned in the
  plan, separate commit. No patches, no copy-and-tweak, no temporary layer without an expiry date and backlog entry.
  Quality metrics must not get worse (ratchet): {{BASELINE_FILE}}.
- **Errors:** expected errors are values, unexpected ones fail loudly; handle at boundaries; never swallow;
  no personal data or secrets in messages and logs; timeouts everywhere; retry only idempotent operations.
- **Fallbacks:** every dependency (network, service, device feature, file) has a defined, tested fallback and
  user-visible behaviour. A fallback that was never tested does not exist.
- **Performance:** budgets as numbers in `docs/architecture.md`, checked by `{{BUDGET_COMMAND}}`;
  measure before optimizing.
- **Tests:** bugfix = failing test first; new logic ships with tests; failure paths are required cases.
- **Dependencies:** one-line justification in `docs/architecture.md`, pinned exactly, licence checked.

## Quality gates (every milestone)

1. Quick profile (`{{CHECK_COMMAND}} --quick`) green; without one, the full gate.
2. **Adversarial review** (read-only, on the diff) and **architecture review** for M/L changes.
3. {{UX review: only if UI}}  {{Privacy/security review: if storage, accounts, server, payments, analytics}}  {{Domain review: if domain content}}
4. Fix confirmed findings.
5. `{{CHECK_COMMAND}}` (full gate) green on the final diff; real output seen by the lead. {{QA on target environments, e.g. phone sizes, offline/slow network, update test, load test}}
6. Short report to the user, then **wait for approval**.

## Process

When this project uses OpenSpec, link new or changed behaviour to an active change, its scenarios
and implementation tasks. Bugfixes restoring specified behaviour may cite an existing scenario
and regression test. Briefs, the roadmap, ADRs and handovers reference the requirements where
needed. The project check validates the specs. During review trace changed scenarios to the diff
and test or manual evidence. Archive after verification, review and applicable approval, inspect
the resulting spec diff and rerun the full project check. Link the new location in the handover.

For every feature, bugfix or refactor, orient, define, plan, implement, verify and check the diff as
specified above. Fix confirmed findings, rerun the checks and report the result. Wait for approval for
L changes, at milestone completion and before release. Commit under the project's rule and update the handover.
Before every feature, including S,
state a concise plan in the conversation: goal, testable criteria, affected areas and approach. Ask the human to
decide material architecture, data, interface, security/privacy or stack choices before dependent changes;
use stated defaults for small, reversible details. For a new project, confirm the proposed stack, direction
and specification approach before creating project files or installing dependencies. For an unfamiliar
existing project, assess read-only and get approval of the direction before adoption changes. A planning tool or client plan mode is optional;
normal conversation is sufficient. A small bugfix may proceed after reproduction and root cause are clear.
(Skill `gate-run`, if installed; tool-specific invocation is described in the entry point; this file wins over
the skill within the applicable instruction hierarchy.)

## Project-specific rules

{{Domain rules, legal limits, forbidden features, licences, asset rules. Delete this section if empty.}}
