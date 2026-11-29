# Claude entry point: {{PROJECT_NAME}}

@PROJECT_RULES.md
@docs/lessons.md

The two imports above load the hard rules and the lessons into every session. Do not import `docs/handover.md`
(large, changes often): read it at the start of a task. Shared role instructions are in `docs/roles/`;
Claude role adapters are in `.claude/agents/`. Invoke the installed workflow as
`/gatekeeper-playbook:gate-run`. Follow the session instruction hierarchy and project-specific overrides.
