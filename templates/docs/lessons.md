# Lessons for agents and the lead (status {{DATE}})

Keep it to about 80 lines. Every agent reads `PROJECT_RULES.md`, then this file, then its role file, then only the files named in the brief; never the whole handover.
The lead adds a lesson when a mistake happens a second time or was expensive.

## Save tokens

- Do not read big files whole; search for the keyword, then read the section.
- Briefs name files and doc sections, not history.
- Resume interrupted agents with the host continuation tool; do not restart them.
- Reviews run on the diff, not on the whole repo; keep each reviewer's scope narrow.
- Count with scripts, not by hand.

## Model choice

| Task | Model | Why |
|---|---|---|
| Adversarial, architecture, security/privacy, server, payment, keys, data model, new interface, domain content | strongest | mistakes are expensive, reasoning matters |
| UX review, text checks, docs, QA runs, mechanical edits, renames | cheaper | reading, measuring, formulating |

## Repeated mistakes (do not repeat)

- {{Mistake — how to avoid. Example: "Parallel agents overwrote each other's build output: each uses its own output dir under tmp/."}}

## Task shapes that worked

- One task, one report: what changed, gates, open questions, what could not be verified.
- Order: build → quick profile green → reviews in parallel (read-only, no full gate) → bundled fixes → quick profile → re-review changed areas → one full gate on the final diff → commit with explicit paths.
- Collect decisions for the user and ask them in one go, with one recommendation each.
