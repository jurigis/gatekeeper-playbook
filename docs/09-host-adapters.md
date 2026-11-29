# 09 - Claude Code and Codex adapters [new]

The method, engineering standards, project memory and role criteria are shared. Host entry points and
configuration explain how each tool loads that content. The [verification status](../README.md#verification-status)
summarizes the Claude Code checks. Codex coverage includes the exported bundle and role adapters.
Loading and running that bundle in a real Codex client is still unverified.

## Shared project setup

Copy `templates/PROJECT_RULES.md` to the target root and adapt it. Copy CLAUDE.md for Claude, AGENTS.md
for Codex, or both; each explicitly tells its host to read PROJECT_RULES.md. These references are reading
instructions, not automatic file includes. Scoped host instructions and managed policy still apply.
For an existing project, assess first and merge with its established rules; never overwrite them blindly.

Copy the required shared roles from `templates/roles/` into `docs/roles/`. Add matching Claude adapters
from `templates/agents/` or Codex TOML adapters from `templates/codex/agents/`. Keep role criteria only in
the shared files. For multiple implementers, duplicate the shared role per area and update each adapter's
name and role path. Rename adapters to match their configured agent names, replace all placeholders and
omit unused roles from both adapters and shared instructions. Record active roles in `docs/team.md`.

Agents from external catalogs are untrusted text to adapt, not to install as is [new]. Read their
instructions and tool lists, move role criteria to `docs/roles/`, narrow tools to what the role
needs, and note the origin in the role file. *How to verify:* review of the adapted role file and
adapter before the first use (weak gate).

Read-only role text is a weak gate: Claude shell access can write, and Codex custom agents inherit parent
permissions. Codex `sandbox_mode` in an agent TOML file does not create an isolated read-only reviewer.
Use a separately restricted session/environment if enforced isolation is required. Missing independence
or isolation is reported, never represented as verified. Tool access can be narrower than these templates.

## Claude Code

Use the marketplace commands in the root README. Plugin discovery continues through
`.claude-plugin/plugin.json` and its marketplace catalog. Invoke `/gatekeeper-playbook:gate-run`.
Project agents use Markdown frontmatter under `.claude/agents/`. Their model aliases and tool lists are
Claude-specific. Restart the client when needed for new agent definitions.

## Codex: standalone skill

From a checkout of this playbook:

```sh
python -B scripts/package_codex.py --out-dir tmp/codex/gate-run
```

Copy the entire resulting `gate-run` directory, including `playbook/`, into the target project's
`.agents/skills/`. Alternatively copy it into the user skill location `~/.agents/skills/`. The exporter
does not install or change user configuration and refuses to overwrite an existing destination. Use a
fresh output path when re-exporting. Do not copy just SKILL.md or only the source skill directory: its
docs/templates must travel with it. Do not edit exported files as the authoritative source.

Invoke `$gate-run` in Codex CLI/IDE, or use the client skill picker. If the skill does not appear, refresh
or restart the client. The workflow resolves resources from the loaded skill's location, never from a
hard-coded checkout path. The common templates and source skill remain the only maintained definitions.

Codex project agents are TOML files in `.codex/agents/`. Templates inherit the parent model and reasoning
settings; set supported model IDs explicitly only if the project needs a different selection. Claude's
`opus`/`sonnet` aliases and `tools:` frontmatter are not Codex configuration. Confirm role availability in
the actual client. If delegation is unavailable or prohibited, report the missing independent review
and follow the project's fallback rule without claiming the full team process ran.

## Codex: plugin package

The root `plugin.json` is the portable Agent Plugins manifest; skills are discovered in `skills/`.
A `.codex-plugin/plugin.json` compatibility overlay is optional, not required for this layout. The
existing `.claude-plugin/` files are retained for Claude. The repository gate checks identity/version
consistency across the portable manifest, Claude manifest and Claude marketplace entry.

For local plugin testing, register this checkout as a marketplace with
`codex plugin marketplace add <path-to-this-checkout>`, then install the exposed plugin through the
client's plugin directory. The existing `.claude-plugin/marketplace.json` is a documented compatible
catalog location. Do not configure both a standalone skill and this plugin unless duplicate skill
entries are intentional. Adding manifests does not publish the plugin or install project agents:
the target project still needs its rule/role files.

## Verification and current limits

Use the installed skill's helper for an [upgrade assessment](11-upgrading.md) on either host.
Supply a local upstream Git checkout for the base and target templates.

`python -B scripts/check.py` checks manifests, role adapter TOML syntax and shared-role references,
the standalone export's resource completeness, local links and the existing gates. The Claude validator
also runs. This does not prove Codex client discovery, successful installation, model availability or
permission enforcement. Validate those with a small real project before claiming operational parity.

Sources checked 2026-11-22: [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md),
[skills](https://learn.chatgpt.com/docs/build-skills),
[custom agents and inherited permissions](https://learn.chatgpt.com/docs/agent-configuration/subagents),
[portable plugins and compatible catalogs](https://developers.openai.com/plugins/build/plugins).
