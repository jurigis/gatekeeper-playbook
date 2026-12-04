#!/usr/bin/env python3
"""Check local Markdown link targets, plugin metadata, role adapters and reviewer brief fields (stdlib only).

Checks Markdown under the root, docs/, skills/ and templates/ (including new files).
Code fences and inline code are excluded. Remote URLs and heading fragments are not validated;
this is a file-target check, not a complete Markdown parser or a replacement for plugin validate.
"""
import json
import re
import sys
import tomllib
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r'\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
INLINE_CODE = re.compile(r"(`+).*?\1")
BRIEF_FILES = ("templates/briefs.md", "skills/gate-run/references/brief-template.md")
REVIEW_FIELDS = ("Gate logs:", "Evidence already produced:", "Assigned check:")
REVIEW_BRIEF = re.compile(r"^## ([^\n]*review[^\n]*)\n+```\n(.*?)\n```", re.IGNORECASE | re.MULTILINE | re.DOTALL)


def check_links(root):
    documents = set(root.glob("*.md"))
    for folder in ("docs", "skills", "templates"):
        documents.update((root / folder).rglob("*.md"))
    findings = []
    if not documents:
        findings.append("links: no Markdown documents found")
    for path in sorted(documents):
        fence = None
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.lstrip()
            marker = re.match(r"(`{3,}|~{3,})", stripped)
            if marker:
                token = marker.group(1)
                if fence is None:
                    fence = token
                elif token[0] == fence[0] and len(token) >= len(fence) and not stripped[len(token):].strip():
                    fence = None
                continue
            if fence:
                continue
            for target in LINK.findall(INLINE_CODE.sub("", line)):
                url = urlsplit(target)
                if url.scheme or url.netloc or not url.path or "{{" in target:
                    continue
                base = root if url.path.startswith("/") else path.parent
                destination = base / unquote(url.path).lstrip("/")
                if not destination.exists():
                    findings.append(f"{path.relative_to(root)}:{number}: broken link: {target}")
    return findings, len(documents)


def check_metadata(root):
    findings = []
    try:
        plugin = json.loads((root / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        marketplace = json.loads((root / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [f"metadata: {error}"]
    if not isinstance(plugin, dict) or not isinstance(marketplace, dict):
        return ["metadata: manifests must be JSON objects"]
    entries = marketplace.get("plugins")
    if not isinstance(entries, list) or len(entries) != 1 or not isinstance(entries[0], dict):
        return ["metadata: marketplace must contain exactly one plugin object"]
    entry = entries[0]
    for field in ("name", "version", "license"):
        if not isinstance(plugin.get(field), str) or not plugin[field].strip():
            findings.append(f"metadata: plugin {field} must be a non-empty string")
        elif plugin[field] != entry.get(field):
            findings.append(f"metadata: plugin and marketplace {field} differ")
    version = plugin.get("version")
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        findings.append("metadata: expected a stable major.minor.patch version")
    if entry.get("source") != "./":
        findings.append("metadata: marketplace source must be ./ for this repository")
    if not (root / "LICENSE").is_file():
        findings.append("metadata: LICENSE is missing")
    if not (root / "skills/gate-run/SKILL.md").is_file():
        findings.append("metadata: gate-run skill entry point is missing")
    try:
        portable = json.loads((root / "plugin.json").read_text(encoding="utf-8"))
        if not isinstance(portable, dict):
            findings.append("metadata: portable manifest must be a JSON object")
        else:
            for field in ("name", "version", "license"):
                if portable.get(field) != plugin.get(field):
                    findings.append(f"metadata: portable and Claude {field} differ")
    except (OSError, ValueError) as error:
        findings.append(f"metadata: portable manifest: {error}")
    return findings


def check_adapters(root):
    findings = []
    roles = root / "templates/roles"
    codex = root / "templates/codex/agents"
    claude = root / "templates/agents"
    shared = {path.stem for path in roles.glob("*.md")}
    if not shared:
        return ["adapters: no shared roles found"]
    for folder, suffix in ((codex, ".toml"), (claude, ".md")):
        actual = {path.stem for path in folder.glob("*" + suffix)}
        if actual != shared:
            findings.append(f"adapters: {folder.relative_to(root)} does not match the shared role set")
        for path in sorted(folder.glob("*" + suffix)):
            text = path.read_text(encoding="utf-8")
            if suffix == ".toml":
                try:
                    value = tomllib.loads(text)
                except tomllib.TOMLDecodeError as error:
                    findings.append(f"{path.relative_to(root)}: invalid TOML: {error}")
                    continue
                for key in ("name", "description", "developer_instructions"):
                    if not isinstance(value.get(key), str) or not value[key].strip():
                        findings.append(f"{path.relative_to(root)}: missing agent field {key}")
                text = value.get("developer_instructions", "")
                if not isinstance(text, str):
                    continue
            expected = f"docs/roles/{path.stem}.md"
            if expected not in text:
                findings.append(f"{path.relative_to(root)}: must reference shared role {expected}")
    return findings


def check_briefs(root):
    """Every reviewer brief names gate logs, evidence already produced and its assigned check."""
    findings = []
    for name in BRIEF_FILES:
        briefs = REVIEW_BRIEF.findall((root / name).read_text(encoding="utf-8"))
        if not briefs:
            findings.append(f"{name}: no reviewer brief found")
        for heading, body in briefs:
            lines = [line.strip() for line in body.splitlines()]
            for field in REVIEW_FIELDS:
                if not any(line.startswith(field) for line in lines):
                    findings.append(f"{name}: '{heading}' lacks the field {field}")
    return findings


def main():
    try:
        findings, count = check_links(ROOT)
        findings.extend(check_metadata(ROOT))
        findings.extend(check_adapters(ROOT))
        findings.extend(check_briefs(ROOT))
    except (OSError, UnicodeError, ValueError) as error:
        print(f"repository: unable to complete checks: {error}", file=sys.stderr)
        return 1
    for finding in findings:
        print(finding)
    print(f"repository: {count} Markdown documents, metadata/adapters/briefs checked, {len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
