# Host adapters [new]

Resolve skill resources relative to the loaded SKILL.md as described in its introduction.
Project paths below are relative to the target repository root, not this installed skill.

| Concern | Claude Code | Codex |
|---|---|---|
| Project entry | CLAUDE.md | AGENTS.md and applicable scoped instructions |
| Shared rules | PROJECT_RULES.md, read explicitly | PROJECT_RULES.md, read explicitly |
| Custom roles | .claude/agents/*.md | .codex/agents/*.toml |
| Shared role text | docs/roles/*.md | docs/roles/*.md |
| Explicit workflow | /gatekeeper-playbook:gate-run | $gate-run or host skill picker |
| Generic delegation | Agent tool; Explore, Plan, general-purpose as available | available collaboration tools; explorer, worker or default as available |
| Continue agent | SendMessage/resume as available | follow-up/message/resume tool exposed by the current client |
| Ask a question | AskUserQuestion if available | available question tool or normal conversation |
| Update the playbook before an upgrade | `/plugin marketplace update`, then `/plugin update` (and `/reload-plugins` where available), then a fresh session; commands as reported from the field, not verified here | export a new bundle, replace the whole skill folder, then a fresh session |

Codex adapters inherit the parent model unless the target project explicitly configures one. Select
supported models per role using the dated project model table; Claude model aliases do not map to Codex
model IDs. Availability differs by client and managed configuration. Do not invent tools or install
review skills merely because a fallback names them.

Read-only role text is a behavioural constraint, not a sandbox. Claude Bash access can write files;
Codex agents inherit the parent's permissions and cannot create a separate read-only sandbox through
their custom agent file. If enforced isolation is required, run a separately restricted session or
environment. Reviewers read the gate logs the lead gives them and do not run the full gate; they run no
checks that write caches into product directories. Implementers and QA use separate output directories.
Report missing isolation as a weak gate.

The host instruction hierarchy, managed restrictions and explicit user instructions take precedence;
neither PROJECT_RULES.md nor this skill can override them. Keep existing project rules when adopting
the playbook and record deliberate deviations in its decision log.
