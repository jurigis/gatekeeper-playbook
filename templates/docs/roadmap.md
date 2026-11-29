# Roadmap: {{PROJECT_NAME}}

Status: {{DATE}}

## Common Definition of Done (every milestone)

- Gate command `{{CHECK_COMMAND}}` green (format, lint, types, tests, build, budgets, secret scan, audit).
- Architecture gates green (import rules / architecture test); no new violations against the baseline.
- New dependencies justified in `docs/architecture.md`; new modules/interfaces have an ADR.
- Failure paths tested for every new boundary (timeout, bad input, dependency down).
- Adversarial and architecture review done on the diff; confirmed findings fixed or in the backlog with owner.
- {{If UI: UX review; phone/desktop sizes; offline/slow network; update test.}}
- {{If server/data: privacy/security review; migration test with old data; backup/restore probe.}}
- Docs updated in the same commit as the code; handover current.
- {{If the project has an IT concept: `docs/it-concept.md` updated if the change altered structure, security, privacy, operations or fallbacks; decisions reconciled at milestone end; as-of line, risks and milestone chapters re-checked at milestone end; no number or contract copied except key figures with source and date.}}
- Short report to the user (done / open / decisions needed). **Then wait for approval.**

## Decisions

All decisions live in `docs/decisions.md` (the single log). Reference them here by number (`D<n>`); do not duplicate them.

## Milestones

### M0: Foundation and walking skeleton
**Status:** planned | active | done ({{date}})
**Scope:** gate command, import rules, smallest end-to-end slice (with one failure path and one fallback), docs, team.
**Done when:** common DoD + skeleton builds, runs, is tested, deploys.

### M1: {{title}}
**Status:** planned | active | done ({{date}})
**Scope:** {{...}}
**Out of scope:** {{...}}
**Done when:** {{testable criteria}}

## Open questions (one recommendation each)

- {{Question}} — Recommendation: {{...}}
