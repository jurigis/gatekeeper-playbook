# Backlog (not decided)

Everything here is a **proposal**, not a decision. Implementation only after the user decides, via the standard process.

## Ideas

| Id | Idea | Source | Status |
|---|---|---|---|

## Technical debt (with location and expiry)

| Id | Debt (what, where `path:line`) | Why it matters | Expiry (YYYY-MM-DD, condition optional) | Found by |
|---|---|---|---|---|

Rules: every temporary layer, flag or workaround gets an entry with an expiry date (YYYY-MM-DD; a trigger condition
may stand next to it, e.g. "2026-06-30 or before the first deploy script"). Refactoring triggers from
the triggers in `PROJECT_RULES.md` (oversized file/function, repeated bugfix at the same place) land here if not done in the change.
