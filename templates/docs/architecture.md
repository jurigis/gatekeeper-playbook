# Architecture: {{PROJECT_NAME}}

Status: {{DATE}}. Describes the **actual** state. Target state and known deviations are listed in §9.

## 1. Principles

{{3–7 bullets: pure core / thin shell, data instead of code for variation, inward dependencies, ... (see playbook docs/03 §1)}}

## 2. Modules and dependency direction

| Module | Responsibility (one sentence) | Public surface | May depend on |
|---|---|---|---|
| `{{core}}` | {{pure logic, no I/O}} | `{{core/index}}` | nothing |
| `{{app}}` | {{UI / server routes / CLI}} | {{...}} | `core` |

Rules: dependencies point inward; no cycles; no access to another module's internals.
Enforced by: `{{IMPORT_RULES_TOOL}}` / `{{ARCH_TEST}}`.

## 3. Interfaces and data model

- Boundary types and schemas live in `{{path}}`; validation happens at the boundary.
- Stored data / public API versions: `{{schema version}}`; migrations in `{{path}}`; test with old data: `{{test}}`.
- Compatibility rule: additive changes only; removal needs a transition period and an ADR.

## 4. Error handling

- Error classes: expected (value) vs unexpected (fail loudly). Handler per boundary: {{list}}.
- Log format: {{structured, correlation id}}; no personal data or secrets.

## 5. Fallbacks and degradation

| Dependency | If missing/slow | Timeout / retry | User sees | Test |
|---|---|---|---|---|
| {{network}} | {{work locally, sync later}} | {{8 s, backoff}} | {{small hint}} | `{{test}}` |

## 6. Performance budgets

| Measure | Budget | Checked by |
|---|---|---|
| {{startup / p95 latency / bundle size / memory}} | {{number}} | `{{BUDGET_COMMAND}}` |

## 7. Dependencies (one line each)

| Dependency | Version (pinned) | Why / alternative / licence |
|---|---|---|

## 8. Build, environment, deploy

Reproducible environment: {{container / lockfile}}. Entry point: `{{scripts/...}}`. Gate: `{{CHECK_COMMAND}}`.
Deploy: {{steps, only on explicit request}}.

## 9. Target state and known deviations (technical debt)

| Deviation | Why | Plan / expiry | Backlog entry |
|---|---|---|---|
