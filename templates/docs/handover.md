# Handover to the next session (status {{DATE}})

Current state only (byte budget in `check_docs.py`). Move history to `docs/handover-archive.md` (search it, never read it whole).
A fresh session must be able to continue from this file alone ("cold start test").

## Where we are

- Milestone: {{...}}; last commit: {{hash message}}; gate command: {{green/red, date}}.
- Done since last handover: {{3–6 bullets}}

## In progress (written before a step starts, cleared in the commit that finishes it)

- {{none | step, agent/brief, files expected to change, how to resume or roll back}}
- {{If using OpenSpec, active change ID and next task; after archiving, link the resulting spec or archived change in Where we are. Delete if inapplicable.}}

## Next steps (ordered)

1. {{...}}

## Open decisions (user) — one recommendation each

- {{...}}

## Not verified / not done

- {{what could not be checked and why}}

## Traps for the next session

- {{non-obvious things: ports, build output dirs, files that belong to one agent, ...}}
