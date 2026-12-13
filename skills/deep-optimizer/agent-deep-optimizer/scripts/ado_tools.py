#!/usr/bin/env python3
"""ado_tools.py — deterministic helpers for agent-deep-optimizer (/agent-deep-optimizer).

Every mechanical check the skill relies on runs here, so its result is a value the
auditor did not author. Each subcommand prints one JSON object tagged
"evidence": "EXECUTED" and exits 0 (ok), 2 (schema: at least one High finding;
smoke: the probe replied off-script or failed), or 1 (helper error: unreadable or
blocked target). Invalid arguments exit 2 from argparse, with a usage line on stderr
and no JSON object.

  schema  <agent.md> [--project-dir D] [--meta]       frontmatter contract check + body heuristics
  roster  [--project-dir D]                  every agent across roots: precedence, collisions, budget
  refs    <name> [--project-dir D]           files that mention the agent name (rename-impact set)
  tokens  <agent.md> [--project-dir D]       startup-context estimate: body + preloaded skills + CLAUDE.md
  smoke   <name|agent.md> [--cwd D] [--timeout S] [--agents-json F]
                                             isolated Claude Code candidate prompt probe
  backup  <path> --run-id ID [--iter N --from FILE]
                                             pre-write snapshot into the family backup dir

Strict schema success requires PyYAML. The fallback parser provides diagnostics
when PyYAML is missing or rejects the frontmatter.
The contract the checks encode lives in ../references/agent-contract.md.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path

try:  # optional
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None

HOME = Path.home()
STATE_HOME = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local" / "state")
BACKUP_ROOT = Path(os.environ.get("OPTIMIZER_STATE_DIR") or STATE_HOME / "optimizer").expanduser() / "backups"

# --- contract tables (keep in sync with references/agent-contract.md) ----------
SUPPORTED_KEYS = {
    "name", "description", "tools", "disallowedTools", "model", "permissionMode",
    "maxTurns", "autoCompactWindow", "skills", "mcpServers", "hooks", "memory",
    "background", "omitClaudeMd", "effort", "isolation", "color", "initialPrompt",
    "experimental",
}
# Keys this roster uses as documentation metadata; the harness ignores them silently.
TOLERATED_KEYS = {"version", "last_reviewed", "updated"}
MODEL_ALIASES = {"sonnet", "opus", "haiku", "fable", "inherit"}
PERMISSION_MODES = {"default", "acceptEdits", "auto", "dontAsk", "bypassPermissions", "plan", "manual"}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}
COLORS = {"red", "blue", "green", "yellow", "purple", "orange", "pink", "cyan"}
MEMORY_SCOPES = {"user", "project", "local"}
CACHE_TTLS = {"5m", "1h"}
BUILTIN_AGENTS = {"Explore", "Plan", "general-purpose", "statusline-setup", "claude-code-guide", "fork"}
# Tools a subagent can be granted. The live list varies by session (MCP tools are
# mcp__<server>__<tool>), so an unknown entry is "unresolved", never "dead", unless
# every entry is unresolved.
KNOWN_TOOLS = {
    "Agent", "Artifact", "ArtifactComments", "ArtifactData", "AskUserQuestion", "Bash", "Edit",
    "Glob", "Grep", "ListAgents", "Monitor", "NotebookEdit", "Read", "SendMessage", "SendUserFile",
    "Skill", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "TodoWrite", "ToolSearch",
    "WebFetch", "WebSearch", "Workflow", "Write",
}
WRITE_TOOLS = {"Write", "Edit", "NotebookEdit"}
DESC_SOFT_CHARS = 900     # Pass A Medium
DESC_HARD_CHARS = 1500    # Pass A High
ROSTER_BUDGET_TOKENS = 15000  # Claude Code startup warning threshold (all non-built-in descriptions)
BODY_SOFT_TOKENS = 3000   # Pass N Medium
BODY_HARD_TOKENS = 6000   # Pass N High
PRELOAD_SOFT_TOKENS = 8000
PRELOAD_HARD_TOKENS = 20000

DIAGNOSTIC_REDACTION_RULES = [
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("openai-style-key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("private-key-block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("password-assignment", re.compile(r"(?i)\b(password|passwd|secret|api[_-]?key|token)\s*[:=]\s*['\"][^'\"]{6,}['\"]")),
]
ASK_USER_PATTERNS = re.compile(
    r"(?i)\b(ask the user|ask the caller|wait for (the )?(user|confirmation|approval)|AskUserQuestion|prompt the user for)\b"
)


def est_tokens(text: str) -> int:
    return max(0, round(len(text) / 4))


def redact_diagnostics(value):
    """Keep credential-shaped values out of diagnostic output."""
    if isinstance(value, str):
        for _, pattern in DIAGNOSTIC_REDACTION_RULES:
            value = pattern.sub("[REDACTED]", value)
    elif isinstance(value, list):
        return [redact_diagnostics(item) for item in value]
    elif isinstance(value, dict):
        return {key: redact_diagnostics(item) for key, item in value.items()}
    return value


def emit(obj: dict, code: int = 0) -> None:
    obj.setdefault("evidence", "EXECUTED")
    print(json.dumps(redact_diagnostics(obj), indent=1, sort_keys=False))
    sys.exit(code)


def fail(msg: str) -> None:
    emit({"error": msg}, 1)


# --- frontmatter ---------------------------------------------------------------
def split_frontmatter(text: str) -> tuple[str | None, str]:
    if not text.startswith("---"):
        return None, text
    m = re.match(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", text, re.DOTALL)
    if not m:
        return None, text
    return m.group(1), text[m.end():]


def fallback_parse(fm: str) -> dict:
    """Minimal YAML: `key: value`, `key:` + `- item` lists, `key: [a, b]`, block scalars folded."""
    out: dict = {}
    key = None
    block: list[str] | None = None
    for raw in fm.splitlines():
        if block is not None:
            if raw.startswith((" ", "\t")) or raw.strip() == "":
                block.append(raw.strip())
                continue
            out[key] = " ".join(x for x in block if x).strip()
            block = None
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", raw)
        if m:
            key, val = m.group(1), m.group(2).strip()
            if val in (">", ">-", "|", "|-"):
                block = []
            elif val == "":
                out[key] = []
            elif val.startswith("[") and val.endswith("]"):
                out[key] = [v.strip().strip("'\"") for v in val[1:-1].split(",") if v.strip()]
            else:
                low = val.lower()
                if low in ("true", "false"):
                    out[key] = low == "true"
                elif re.fullmatch(r"-?\d+", val):
                    out[key] = int(val)
                else:
                    out[key] = val.strip("'\"")
            continue
        m = re.match(r"^\s+-\s*(.*)$", raw)
        if m and key is not None and isinstance(out.get(key), list):
            out[key].append(m.group(1).strip().strip("'\""))
    if block is not None and key is not None:
        out[key] = " ".join(x for x in block if x).strip()
    return out


def parse_frontmatter(fm: str) -> tuple[dict, str, str | None]:
    """Return the parsed fields, parser identity and any strict-parse error."""
    if yaml is None:
        return fallback_parse(fm), "fallback", "PyYAML is unavailable"

    class UniqueKeyLoader(yaml.SafeLoader):
        def construct_mapping(self, node, deep=False):
            keys = set()
            merge_seen = False
            for key_node, _ in node.value:
                if key_node.tag == "tag:yaml.org,2002:merge":
                    if merge_seen:
                        raise yaml.YAMLError("duplicate YAML merge key")
                    merge_seen = True
                    continue
                key = self.construct_object(key_node, deep=deep)
                if not isinstance(key, (str, int, float, type(None))):
                    raise yaml.YAMLError("unsupported mapping key")
                if key in keys:
                    raise yaml.YAMLError("duplicate mapping key")
                keys.add(key)
            return super().construct_mapping(node, deep=deep)

    try:
        data = yaml.load(fm, Loader=UniqueKeyLoader)
    except yaml.YAMLError as exc:
        # Parser excerpts can contain credentials from the target.
        reason = str(exc) if type(exc) is yaml.YAMLError else type(exc).__name__
        mark = getattr(exc, "problem_mark", None)
        if mark is not None:
            reason += f" at frontmatter line {mark.line + 1}"
        return fallback_parse(fm), "fallback-after-pyyaml-error", reason
    if not isinstance(data, dict):
        return {}, "pyyaml", "frontmatter is not a mapping"
    return data, "pyyaml", None


def top_level_keys(fm: str) -> list[str]:
    return re.findall(r"^([A-Za-z_][A-Za-z0-9_]*):", fm, re.MULTILINE)


# --- roots ---------------------------------------------------------------------
def project_agent_roots(project_dir: Path) -> list[Path]:
    """`.claude/agents` from project_dir up to the git root (or filesystem root)."""
    roots: list[Path] = []
    cur = project_dir.resolve()
    while True:
        cand = cur / ".claude" / "agents"
        if cand.is_dir():
            roots.append(cand)
        if (cur / ".git").exists() or cur.parent == cur:
            break
        cur = cur.parent
    return roots


def plugin_agent_roots() -> list[Path]:
    cache = HOME / ".claude" / "plugins" / "cache"
    if not cache.is_dir():
        return []
    return [p for p in cache.glob("*/*/*/agents") if p.is_dir()]


def iter_agent_files(root: Path):
    # Report definitions throughout each configured agent root, including archive folders.
    yield from sorted(root.rglob("*.md"))


def load_agent(md: Path) -> dict:
    raw = md.read_bytes()
    fm, body = split_frontmatter(raw.decode("utf-8", errors="replace"))
    data, parser, err = parse_frontmatter(fm) if fm is not None else ({}, "none", "no frontmatter")
    return {
        "path": str(md),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "frontmatter_raw": fm,
        "data": data,
        "body": body,
        "parser": parser,
        "parse_error": err,
        "name": data.get("name") if isinstance(data.get("name"), str) else None,
        "stem": md.stem,
    }


def plugin_cache_path(path: Path) -> bool:
    cache = HOME / ".claude" / "plugins" / "cache"
    return (Path(os.path.abspath(path)).is_relative_to(cache.absolute())
            or path.resolve().is_relative_to(cache.resolve()))


def plugin_name(root: Path) -> str:
    manifest = root.parent / ".claude-plugin" / "plugin.json"
    try:
        name = json.loads(manifest.read_text()).get("name")
    except (OSError, ValueError, AttributeError):
        name = None
    return name if isinstance(name, str) and name.strip() else root.parent.parent.name


def collect_roster(project_dir: Path) -> list[dict]:
    rows: list[dict] = []
    rank = 3
    for root in project_agent_roots(project_dir):
        for md in iter_agent_files(root):
            a = load_agent(md)
            rows.append({**a, "scope": "project", "rank": rank, "root": str(root)})
    user_root = HOME / ".claude" / "agents"
    if user_root.is_dir():
        for md in iter_agent_files(user_root):
            a = load_agent(md)
            rows.append({**a, "scope": "user", "rank": 4, "root": str(user_root)})
    for root in plugin_agent_roots():
        namespace = plugin_name(root)
        for md in iter_agent_files(root):
            a = load_agent(md)
            parent_parts = md.relative_to(root).parts[:-1]
            scoped_name = ":".join((namespace, *parent_parts, a["name"] or md.stem))
            rows.append({**a, "scope": "plugin", "rank": 5, "root": str(root), "scoped_name": scoped_name})
    unique = {}
    for row in rows:
        key = (Path(row["path"]).resolve(), row.get("scoped_name"))
        unique.setdefault(key, row)
    return list(unique.values())


def valid_roster_candidate(entry: dict) -> bool:
    description = entry["data"].get("description")
    return (not entry["parse_error"] and bool(entry["name"])
            and isinstance(description, str) and bool(description.strip()))


def resolve_target(arg: str, project_dir: Path) -> dict | None:
    p = Path(os.path.expanduser(arg))
    if p.is_file():
        a = load_agent(p)
        scope = "project"
        if plugin_cache_path(p):
            scope = "plugin"
        elif p.resolve().is_relative_to((HOME / ".claude" / "agents").resolve()):
            scope = "user"
        return {**a, "scope": scope, "rank": {"project": 3, "user": 4, "plugin": 5}[scope], "root": str(p.parent)}
    # Bare names select file-backed project/user agents. Plugin names are
    # scoped and managed/CLI definitions require separate runtime evidence.
    hits = [r for r in collect_roster(project_dir) if r["scope"] != "plugin"
            and r["name"] == arg and valid_roster_candidate(r)]
    if not hits:
        return None
    first = hits[0]
    if sum(r["root"] == first["root"] for r in hits) > 1:
        raise ValueError("same-root agent name is ambiguous; supply the exact file path")
    return first


# --- schema ----------------------------------------------------------------------
def as_list(v) -> list[str]:
    if v is None:
        return []
    if isinstance(v, str):
        return [x.strip() for x in v.split(",") if x.strip()]
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    return []


SKILL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*")


def skill_path(sid: str, project_dir: Path) -> Path | None:
    # `sid` comes from the audited definition: keep it a single plain path segment
    # so it can neither leave the skills roots nor act as a glob pattern.
    if not SKILL_ID.fullmatch(sid) or ".." in sid:
        return None
    cands = [HOME / ".claude" / "skills" / sid / "SKILL.md", project_dir / ".claude" / "skills" / sid / "SKILL.md"]
    cache = HOME / ".claude" / "plugins" / "cache"
    if cache.is_dir():
        cands += list(cache.glob(f"*/*/*/skills/{sid}/SKILL.md"))
    for c in cands:
        if c.is_file():
            return c
    return None


def configured_mcp_servers(project_dir: Path) -> set[str]:
    names: set[str] = set()
    for f in (HOME / ".claude.json", project_dir / ".mcp.json", HOME / ".claude" / "settings.json",
              project_dir / ".claude" / "settings.json", project_dir / ".claude" / "settings.local.json"):
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            d = None
        if isinstance(d, dict):
            srv = d.get("mcpServers")
            if isinstance(srv, dict):
                names.update(srv.keys())
            projs = d.get("projects")
            if isinstance(projs, dict):
                for pv in projs.values():
                    if isinstance(pv, dict) and isinstance(pv.get("mcpServers"), dict):
                        names.update(pv["mcpServers"].keys())
    return names


def schema(args) -> None:
    project_dir = Path(args.project_dir).resolve()
    path = Path(os.path.expanduser(args.target))
    if not path.is_file():
        fail(f"not a file: {path}")
    a = load_agent(path)
    data, fm, body = a["data"], a["frontmatter_raw"], a["body"]
    findings: list[dict] = []

    def add(p: str, sev: str, check: str, detail: str) -> None:
        findings.append({"pass": p, "severity": sev, "check": check, "detail": detail})

    if fm is None:
        add("L", "High", "frontmatter", "no YAML frontmatter block; the harness cannot read name/description")
    else:
        if "\t" in fm:
            add("L", "High", "frontmatter-tabs", "tab character inside frontmatter (YAML forbids tabs for indentation)")
        keys = top_level_keys(fm)
        dups = sorted({k for k in keys if keys.count(k) > 1})
        if dups:
            add("L", "High", "duplicate-keys", f"duplicate top-level keys: {dups}")
    if a["parser"] == "fallback":
        add("L", "High", "yaml-parser-unavailable", "Strict YAML validation requires PyYAML in the selected Python environment.")
    elif a["parse_error"]:
        add("L", "High", "yaml-parse", f"strict parse failed: {a['parse_error']}")

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        add("B", "High", "name-required", "frontmatter `name` missing or empty (the registry would fall back to the filename stem)")
        name = None
    else:
        if ":" in name:
            add("B", "High", "name-colon", "`name` contains ':' which is reserved for plugin-scoped identifiers")
        if len(name) > 256:
            add("B", "High", "name-length", f"`name` is {len(name)} chars; limit 256")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
            add("B", "Medium", "name-shape", "`name` is not a plain kebab/snake identifier; routing tables and hooks key on it verbatim")
        if name != a["stem"]:
            add("B", "Medium", "name-stem-mismatch", f"`name: {name}` differs from filename stem `{a['stem']}`; roster convention is name == stem")
        if name in BUILTIN_AGENTS:
            add("B", "High", "builtin-name", f"`name: {name}` reuses a built-in agent name")

    desc = data.get("description")
    desc_chars = len(desc) if isinstance(desc, str) else 0
    if not isinstance(desc, str) or not desc.strip():
        add("A", "High", "description-required", "frontmatter `description` missing or empty; the agent cannot be delegated to")
    else:
        if desc_chars > DESC_HARD_CHARS:
            add("A", "High", "description-length", f"description is {desc_chars} chars (> {DESC_HARD_CHARS}); always loaded into every session's context")
        elif desc_chars > DESC_SOFT_CHARS:
            add("A", "Medium", "description-length", f"description is {desc_chars} chars (> {DESC_SOFT_CHARS} soft cap)")
        if re.search(r"(?m)^\s*(\d+\.|-)\s", desc) or re.search(r"\b1\.\s+\S.*\b2\.\s+\S", desc) or re.search(r"\bSteps?\b\s*[:\d]", desc):
            add("A", "Medium", "description-contains-procedure", "description carries numbered or bulleted procedure; move steps to the body")

    if any(not isinstance(key, str) for key in data):
        add("L", "High", "key-type", "frontmatter field names must be strings")
    unknown = sorted(key for key in data if isinstance(key, str) and key not in SUPPORTED_KEYS | TOLERATED_KEYS)
    for k in unknown:
        add("L", "Medium", "unknown-key", f"frontmatter key `{k}` is not in the supported subagent field table; the harness ignores it silently")

    for field in ("model", "permissionMode", "effort", "color", "memory", "isolation",
                  "maxTurns", "autoCompactWindow", "experimental", "initialPrompt",
                  "hooks", "mcpServers"):
        if field in data and data[field] is None:
            add("L", "High", "null-field", f"omit optional {field} or specify a valid value")

    model = data.get("model")
    if model is not None and (
        not isinstance(model, str) or not (model in MODEL_ALIASES or re.fullmatch(r"claude-[a-z0-9.-]+", model))
    ):
        add("M", "High", "model-value", "`model` must be a supported alias or a claude-* model ID")
    pm = data.get("permissionMode")
    if pm is not None:
        if not isinstance(pm, str) or pm not in PERMISSION_MODES:
            add("I", "High", "permissionMode-value", f"`permissionMode` must be one of {sorted(PERMISSION_MODES)}")
        elif pm in {"bypassPermissions", "dontAsk"}:
            add("I", "Medium", "permissionMode-broad", f"`permissionMode: {pm}` needs a stated justification and a narrowed tool grant")
    eff = data.get("effort")
    if eff is not None and (not isinstance(eff, str) or eff not in EFFORTS):
        add("M", "High", "effort-value", f"`effort` must be one of {sorted(EFFORTS)}")
    col = data.get("color")
    if col is not None and (not isinstance(col, str) or col not in COLORS):
        add("I", "Low", "color-value", f"`color` must be one of {sorted(COLORS)}")
    mem = data.get("memory")
    if mem is not None and (not isinstance(mem, str) or mem not in MEMORY_SCOPES):
        add("I", "High", "memory-value", f"`memory` must be one of {sorted(MEMORY_SCOPES)}")
    iso = data.get("isolation")
    if iso is not None and iso != "worktree":
        add("I", "High", "isolation-value", "`isolation` must be `worktree`")
    for bkey in ("background", "omitClaudeMd"):
        if bkey in data and not isinstance(data[bkey], bool):
            add("L", "High", f"{bkey}-type", f"`{bkey}` must be a YAML boolean")
    mt = data.get("maxTurns")
    if mt is not None and (not isinstance(mt, int) or isinstance(mt, bool) or mt <= 0):
        add("F", "High", "maxTurns-type", "`maxTurns` must be a positive integer")
    acw = data.get("autoCompactWindow")
    if acw is not None and (not isinstance(acw, int) or isinstance(acw, bool) or not 100000 <= acw <= 1000000):
        add("H", "High", "autoCompactWindow-range", "`autoCompactWindow` must be an integer in 100000..1000000")
    exp = data.get("experimental")
    if exp is not None:
        if not isinstance(exp, dict):
            add("H", "Medium", "experimental-type", "`experimental` must be a mapping")
        elif "cacheTtl" in exp and (not isinstance(exp["cacheTtl"], str) or exp["cacheTtl"] not in CACHE_TTLS):
            add("H", "Medium", "cacheTtl-value", f"`experimental.cacheTtl` must be one of {sorted(CACHE_TTLS)}")
    ip = data.get("initialPrompt")
    if ip is not None and not isinstance(ip, str):
        add("L", "Medium", "initialPrompt-type", "`initialPrompt` must be a string")
    hooks = data.get("hooks")
    if hooks is not None and (not isinstance(hooks, dict) or any(
        not isinstance(event, str) or not isinstance(entries, list)
        or not all(isinstance(entry, dict) for entry in entries)
        for event, entries in hooks.items()
    )):
        add("I", "High", "hooks-type", "`hooks` must map event names to lists of hook mappings")

    for field in ("tools", "disallowedTools", "skills"):
        value = data.get(field)
        if field not in data:
            continue
        valid_list = isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)
        valid_string = field != "skills" and isinstance(value, str) and bool(value.strip())
        if not (valid_list or valid_string):
            shape = "a YAML string list" if field == "skills" else "a string or YAML string list"
            add("H" if field == "skills" else "G", "High", f"{field}-type", f"{field} must be {shape}")
    tools = as_list(data.get("tools")) if "tools" in data else None
    disallowed = as_list(data.get("disallowedTools")) if "disallowedTools" in data else []
    unresolved: list[str] = []
    if tools is not None:
        if not tools:
            add("G", "High", "tools-empty", "`tools` is present but empty; the subagent would spawn with zero tools")
        for t in tools:
            base = t.split("(", 1)[0]
            if base == "Skill":
                add("G", "Low", "skill-in-tools", "`Skill` grants on-demand invocation. Use `skills:` for preload; keep the tool only if on-demand invocation is required.")
            if base not in KNOWN_TOOLS and not base.startswith("mcp__"):
                unresolved.append(t)
        if tools and len(unresolved) == len(tools):
            add("G", "High", "tools-unresolved-all", f"no `tools` entry resolves to a known tool: {tools}; the agent fails to launch with zero tools")
        elif unresolved:
            add("G", "Medium", "tools-unresolved", f"unresolved `tools` entries (verify against the live tool list): {unresolved}")
    for t in disallowed:
        if "(" in t:
            add("G", "Medium", "disallowed-specifier", f"`disallowedTools` entry `{t}` carries a specifier; the harness removes the whole tool, not the pattern")
    deny_bases = [rule.split("(", 1)[0] for rule in disallowed]
    granted_bases = {tool.split("(", 1)[0] for tool in tools} if tools is not None else WRITE_TOOLS
    effective = {tool for tool in granted_bases if not any(
        fnmatch.fnmatchcase(tool, deny)
        or (deny.startswith("mcp__") and tool.startswith(f"{deny}__"))
        for deny in deny_bases
    )}
    if tools and not effective:
        add("G", "High", "tools-all-denied", "every explicitly allowed tool is removed by disallowedTools")
    if tools and effective and all(tool.startswith("mcp__") for tool in effective):
        add("G", "Medium", "mcp-tools-runtime-required", "verify the MCP-only tool grant against the actual session inventory")
    read_only_claim = bool(re.search(
        r"(?im)^\s*(?:mode:\s*read-only\b|you are (?:a |an )?read-only\b"
        r"|(?:this|the) (?:agent|review) is read-only\b|this is read-only\s*[.!])"
        r"|(?i:\bthis is a read-only (?:agent|review|audit)\b)", body
    ))
    effective_writes = sorted(effective & WRITE_TOOLS)
    if read_only_claim and tools is None:
        add("G", "High", "read-only-inherits-all", "body declares read-only but tools are inherited; declare a read-only allowlist")
    elif read_only_claim and effective_writes:
        add("G", "High", "read-only-with-write-tools", f"body declares read-only but write tools remain granted: {effective_writes}")

    skills = as_list(data.get("skills"))
    preload_tokens = 0
    for sid in skills:
        sp = skill_path(sid, project_dir)
        if sp is None:
            add("H", "High", "skill-preload-missing", f"`skills:` entry `{sid}` resolves to no SKILL.md under ~/.claude/skills, the project, or the plugin cache")
        else:
            preload_tokens += est_tokens(sp.read_text(encoding="utf-8", errors="replace"))
    if preload_tokens > PRELOAD_HARD_TOKENS:
        add("H", "High", "skills-preload-budget", f"preloaded skills inject ~{preload_tokens} tokens at every start (> {PRELOAD_HARD_TOKENS})")
    elif preload_tokens > PRELOAD_SOFT_TOKENS:
        add("H", "Medium", "skills-preload-budget", f"preloaded skills inject ~{preload_tokens} tokens at every start (> {PRELOAD_SOFT_TOKENS})")

    mcp = data.get("mcpServers")
    if mcp is not None:
        configured = configured_mcp_servers(project_dir)
        entries = mcp if isinstance(mcp, list) else ([mcp] if isinstance(mcp, dict) else [])
        for e in entries:
            if isinstance(e, str):
                if e not in configured:
                    add("H", "Medium", "mcp-server-unknown", f"`mcpServers` entry `{e}` is not configured in ~/.claude.json, .mcp.json or settings")
            elif not isinstance(e, dict):
                add("H", "Medium", "mcp-server-entry-type", "MCP server entries must be names or definitions")
        if not isinstance(mcp, (list, dict)):
            add("H", "Medium", "mcp-server-type", "mcpServers must be a list or mapping")

    # Scan original YAML, including hooks and inline MCP, without serializing aliases.
    for label, pattern in DIAGNOSTIC_REDACTION_RULES:
        match = pattern.search(fm or "")
        if match:
            add("J", "High", "secret-in-frontmatter", f"possible {label} in YAML frontmatter")

    # body heuristics
    body_tokens = est_tokens(body)
    if not body.strip():
        add("N", "High", "body-empty", "system-prompt body is empty")
    elif body_tokens > BODY_HARD_TOKENS:
        add("N", "High", "body-length", f"body ~{body_tokens} tokens (> {BODY_HARD_TOKENS}); extract reference material to a preloaded or on-demand skill")
    elif body_tokens > BODY_SOFT_TOKENS:
        add("N", "Medium", "body-length", f"body ~{body_tokens} tokens (> {BODY_SOFT_TOKENS} soft budget)")
    clarify = any(
        not re.search(r"(?i)\b(?:do not|never|must not|cannot|can.t)\b", sentence[:match.start()])
        for sentence in re.split(r"[.!?\n;]+", body)
        for match in ASK_USER_PATTERNS.finditer(sentence)
    )
    if clarify and (data.get("background") is True):
        add("E", "High", "asks-user-in-background", "body asks the user for input but `background: true` means nobody can answer; return status blocked instead")
    elif clarify:
        add("E", "Medium", "asks-user", "body asks the user / waits for confirmation; a subagent should return `blocked` naming the question")
    for _, rx in DIAGNOSTIC_REDACTION_RULES:
        for i, line in enumerate(body.splitlines(), 1):
            if rx.search(line):
                add("J", "High", "secret-in-body", f"possible credential at body line {i}; redact and move to the environment")
                break
    if "Agent" in (tools or []) and not re.search(r"(?i)recurs|do not (re-)?delegate|never (spawn|delegate)|delegate only", body):
        add("F", "High", "agent-tool-without-rule", "`Agent` is granted but the body states no delegation rule (when to delegate, never to itself or its caller)")
    has_version = bool(re.search(r"(?im)^(definition version|version):\s*\S+", body)) or "version" in data
    has_receipt = bool(re.search(r"(?i)receipt|final (report|message)|return (a|the) (summary|report|json)", body))

    meta = getattr(args, "meta", False)
    if meta:
        content_checks = {"description-contains-procedure", "asks-user", "asks-user-in-background",
                          "body-empty", "body-length", "agent-tool-without-rule"}
        findings = [finding for finding in findings if finding["check"] not in content_checks]
    highs = sum(1 for f in findings if f["severity"] == "High")
    emit({
        "subcommand": "schema",
        "mode": "meta" if meta else "full",
        "path": str(path),
        "yaml_parser": a["parser"],
        "name": name,
        "scope_guess": "user" if "/.claude/agents/" in str(path.resolve()) and str(path.resolve()).startswith(str(HOME)) else "project-or-other",
        "keys": sorted(key for key in data if isinstance(key, str)),
        "unknown_keys": unknown,
        "description_chars": desc_chars,
        "description_tokens_est": round(desc_chars / 4),
        "source_sha256": a["sha256"],
        "body_tokens_est": body_tokens,
        "preload_tokens_est": preload_tokens,
        "tools": tools,
        "disallowedTools": disallowed,
        "effective_write_tools": effective_writes,
        "has_version_marker": has_version,
        "mentions_output_contract": has_receipt,
        "findings": findings,
        "counts": {"High": highs, "Medium": sum(1 for f in findings if f["severity"] == "Medium"),
                   "Low": sum(1 for f in findings if f["severity"] == "Low")},
    }, 2 if highs else 0)


# --- roster ----------------------------------------------------------------------
def roster(args) -> None:
    project_dir = Path(args.project_dir).resolve()
    rows = collect_roster(project_dir)
    by_name: dict[str, list[dict]] = {}
    non_agents: list[str] = []
    invalid_agents: list[dict] = []
    for r in rows:
        if valid_roster_candidate(r):
            by_name.setdefault(r.get("scoped_name", r["name"]), []).append(r)
        elif r["frontmatter_raw"] is not None:
            invalid_agents.append({
                "path": r["path"],
                "reason": r["parse_error"] or "missing or invalid name or description",
            })
        else:
            non_agents.append(r["path"])
    agents = []
    total_desc_chars = 0
    for key, lst in sorted(by_name.items()):
        lst.sort(key=lambda r: r["rank"])
        winner = lst[0]
        by_root = {}
        for candidate in lst:
            by_root.setdefault(candidate["root"], []).append(candidate["path"])
        ambiguities = [paths for paths in by_root.values() if len(paths) > 1]
        same_root = by_root[winner["root"]]
        ambiguous = len(same_root) > 1
        # Several plugin-cache copies of one plugin (different cached versions) sit at the
        # same rank and are not shadowing; only a copy of another scope behind the winner is.
        losers = [x for x in lst[1:] if x["rank"] != winner["rank"] or x["scope"] != "plugin"]
        cache_versions = [x["path"] for x in lst[1:] if x["rank"] == winner["rank"] and x["scope"] == "plugin"]
        d = winner["data"].get("description") or ""
        if winner["scope"] != "plugin":
            total_desc_chars += len(d) if isinstance(d, str) else 0
        agents.append({
            "name": key,
            "winner": None if ambiguous or winner["scope"] == "plugin" else winner["path"],
            "scope": winner["scope"],
            "same_root_ambiguity": same_root if ambiguous else [],
            "same_root_collisions": ambiguities,
            "candidate_paths": [x["path"] for x in lst],
            "description_chars": len(d) if isinstance(d, str) else 0,
            "shadowed": [x["path"] for x in losers],
            "plugin_cache_versions": cache_versions,
            "builtin_collision": key in BUILTIN_AGENTS,
            "nested": Path(winner["path"]).parent != Path(winner["root"]),
            "model": winner["data"].get("model") if isinstance(winner["data"].get("model"), str) else None,
            "tools": as_list(winner["data"].get("tools")) if "tools" in winner["data"] else None,
            "parse_error": winner["parse_error"],
        })
    emit({
        "subcommand": "roster",
        "project_dir": str(project_dir),
        "roots": {"project": [str(p) for p in project_agent_roots(project_dir)],
                  "user": str(HOME / ".claude" / "agents"),
                  "plugin": [str(p) for p in plugin_agent_roots()]},
        "agent_count": len(agents),
        "description_total_chars": total_desc_chars,
        "description_total_tokens_est": est_tokens("x" * total_desc_chars),
        "description_budget_tokens": ROSTER_BUDGET_TOKENS,
        "over_budget": est_tokens("x" * total_desc_chars) > ROSTER_BUDGET_TOKENS,
        "shadowing": [a for a in agents if a["shadowed"]],
        "builtin_collisions": [a["name"] for a in agents if a["builtin_collision"]],
        "nested_files": [r["path"] for r in rows if r["name"]
                         and Path(r["path"]).parent != Path(r["root"])],
        "scope_limit": "File survey only: managed, CLI and --add-dir definitions and plugin activation need native evidence.",
        "markdown_in_evals": [r["path"] for r in rows if r["name"]
                             and "evals" in Path(r["path"]).relative_to(r["root"]).parts[:-1]],
        "non_agent_markdown_under_roots": non_agents,
        "invalid_agent_candidates": invalid_agents,
        "agents": agents,
    })


# --- refs ------------------------------------------------------------------------
def refs(args) -> None:
    project_dir = Path(args.project_dir).resolve()
    name = args.name
    targets = [project_dir / name for name in ("AGENTS.md", "CLAUDE.md", "README.md")]
    # Include tracked project entry points outside .claude, without reading
    # arbitrary ignored files or running repository code.
    suffixes = {".md", ".py", ".json", ".toml", ".mjs", ".js", ".ts", ".yaml", ".yml", ".sh"}
    try:
        root = subprocess.run(
            ["git", "-C", str(project_dir), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        listing = subprocess.run(
            ["git", "-C", root, "ls-files", "-z"], capture_output=True, check=False,
        )
        if listing.returncode == 0:
            targets.extend(Path(root) / os.fsdecode(name) for name in listing.stdout.split(b"\x00")
                           if Path(os.fsdecode(name)).suffix in suffixes)
    except (OSError, subprocess.CalledProcessError):
        listing = None
    unreadable = []
    for root in [HOME / ".claude" / "agents", HOME / ".claude" / "rules", HOME / ".claude" / "hooks",
                 HOME / ".claude" / "commands", project_dir / ".claude"]:
        if root.is_dir():
            targets += [p for p in root.rglob("*") if p.is_file() and p.suffix in {".md", ".py", ".json", ".mjs", ".js", ".yaml", ".yml", ".sh"}
                        and "node_modules" not in p.parts]
    skills_root = HOME / ".claude" / "skills"
    if skills_root.is_dir():
        targets += list(skills_root.glob("*/SKILL.md"))
        targets += list(skills_root.glob("*/references/*.md"))
    rx = re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(name) + r"(?![A-Za-z0-9_-])")
    hits: list[dict] = []
    for p in dict.fromkeys(targets):
        if not p.is_file() or p.is_symlink():
            continue
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            unreadable.append(str(p))
            continue
        if p.name == f"{name}.md" and p.parent.name == "agents":
            continue  # the definition itself
        nums = [i for i, ln in enumerate(lines, 1) if rx.search(ln)]
        if nums:
            hits.append({"path": str(p), "lines": nums[:20], "count": len(nums)})
    routing_rule = HOME / ".claude" / "rules" / "workflow-agent-routing.md"
    router_hook = HOME / ".claude" / "hooks" / "workflow-agent-router.py"
    emit({
        "subcommand": "refs",
        "name": name,
        "in_routing_rules_table": bool(routing_rule.is_file() and rx.search(routing_rule.read_text(errors="replace"))),
        "in_router_hook_routes": bool(router_hook.is_file() and rx.search(router_hook.read_text(errors="replace"))),
        "tracked_project_inventory": bool(listing and listing.returncode == 0),
        "unreadable_files": unreadable,
        "reference_count": sum(h["count"] for h in hits),
        "files": hits,
    })


# --- tokens ----------------------------------------------------------------------
def tokens(args) -> None:
    project_dir = Path(args.project_dir).resolve()
    path = Path(os.path.expanduser(args.target))
    if not path.is_file():
        fail(f"not a file: {path}")
    a = load_agent(path)
    data = a["data"]
    description = data.get("description")
    desc_t = est_tokens(description) if isinstance(description, str) else 0
    body_t = est_tokens(a["body"])
    preload = {}
    for sid in as_list(data.get("skills")):
        sp = skill_path(sid, project_dir)
        preload[sid] = est_tokens(sp.read_text(encoding="utf-8", errors="replace")) if sp else None
    claude_md = 0
    if data.get("omitClaudeMd") is not True:
        for f in (HOME / ".claude" / "CLAUDE.md", project_dir / "CLAUDE.md", project_dir / ".claude" / "CLAUDE.md"):
            if f.is_file():
                claude_md += est_tokens(f.read_text(encoding="utf-8", errors="replace"))
    startup = body_t + sum(v or 0 for v in preload.values()) + claude_md
    emit({
        "subcommand": "tokens",
        "path": str(path),
        "description_tokens_est": desc_t,
        "description_valid": isinstance(description, str) and bool(description.strip()),
        "source_sha256": a["sha256"],
        "body_tokens_est": body_t,
        "preloaded_skills_tokens_est": preload,
        "claude_md_tokens_est": claude_md,
        "omitClaudeMd": data.get("omitClaudeMd") is True,
        "startup_context_tokens_est": startup,
        "note": "chars/4 estimate; managed policy files and the harness system prompt are not counted",
    })


# --- smoke -----------------------------------------------------------------------
def unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key in agent JSON")
        result[key] = value
    return result


def smoke_input(args) -> tuple[str, str, str]:
    if args.agents_json:
        source = Path(args.agents_json).expanduser()
        if plugin_cache_path(source) or ":" in args.target:
            raise ValueError("plugin targets are read-only and cannot be probed")
        content = source.read_bytes()
        payload = json.loads(content, object_pairs_hook=unique_json_object)
        entry = payload.get(args.target) if isinstance(payload, dict) else None
        if not isinstance(entry, dict) or not isinstance(entry.get("prompt"), str):
            raise ValueError("JSON does not contain the named agent with a prompt string")
        return args.target, entry["prompt"], hashlib.sha256(content).hexdigest()

    target = resolve_target(args.target, Path(args.cwd).resolve())
    if target is None or not target["name"]:
        raise ValueError("agent definition could not be resolved")
    if target["scope"] == "plugin":
        raise ValueError("plugin targets are read-only and cannot be probed")
    if not valid_roster_candidate(target):
        raise ValueError("agent needs strictly parsed YAML with a name and description before probing")
    return target["name"], target["body"], target["sha256"]


def smoke(args) -> None:
    receipt = {"subcommand": "smoke", "scope": "isolated-prompt"}
    try:
        name, body, source_hash = smoke_input(args)
    except OSError:
        emit({**receipt, "status": "blocked", "reason": "unable to read agent definition"}, 1)
    except ValueError as exc:
        reason = "invalid agent JSON" if isinstance(exc, json.JSONDecodeError) else str(exc)
        emit({**receipt, "status": "blocked", "reason": reason}, 1)
    receipt.update(agent=name, source_sha256=source_hash)
    if any(pattern.search(body) for _, pattern in DIAGNOSTIC_REDACTION_RULES):
        emit({**receipt, "status": "blocked", "reason": "possible secret in candidate prompt"}, 1)
    exe = shutil.which("claude")
    if not exe:
        emit({**receipt, "status": "blocked", "reason": "claude CLI not on PATH"}, 1)

    probe_name = f"ado-probe-{uuid.uuid4().hex[:16]}"
    marker = f"READY-{uuid.uuid4().hex}"
    prompt = f"{body.rstrip()}\n\nFor this isolated diagnostic, return only the marker {marker}"
    override = {probe_name: {"description": "Isolated prompt probe for /agent-deep-optimizer", "prompt": prompt}}
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="ado-smoke-") as temp:
        config = Path(temp) / "agents.json"
        config.write_text(json.dumps(override), encoding="utf-8")
        command = [
            exe, "--bare", "-p", "Return the diagnostic marker defined in your instructions.",
            "--agent", probe_name, "--agents", str(config), "--max-turns", "1",
            "--output-format", "json", "--no-session-persistence", "--tools", "",
            "--disallowedTools", "*", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
            "--setting-sources", "", "--settings", '{"disableAllHooks":true}',
        ]
        try:
            proc = subprocess.run(command, cwd=temp, capture_output=True, text=True, timeout=args.timeout, check=False)
        except subprocess.TimeoutExpired:
            emit({**receipt, "status": "blocked", "reason": "probe timed out", "timeout": args.timeout}, 1)
        except OSError:
            emit({**receipt, "status": "blocked", "reason": "unable to start Claude Code"}, 1)

    try:
        result = json.loads(proc.stdout)
    except ValueError:
        result = None
    valid = isinstance(result, dict) and result.get("type") == "result" and not result.get("is_error")
    reply = result.get("result") if valid else None
    ready = proc.returncode == 0 and isinstance(reply, str) and reply.strip() == marker
    status = "ready" if ready else "off-script" if proc.returncode == 0 and valid else "failed"
    # Raw subprocess output may contain parts of the definition or provider credentials.
    cost = result.get("total_cost_usd") if isinstance(result, dict) else None
    emit({
        **receipt, "status": status, "exit_code": proc.returncode,
        "total_cost_usd": cost if isinstance(cost, (int, float)) else None,
        "seconds": round(time.monotonic() - started, 1),
    }, 0 if ready else 2)


# --- backup ----------------------------------------------------------------------
def backup(args) -> None:
    requested = Path(args.target).expanduser()
    if requested.is_symlink():
        fail("backup requires the authorized real destination rather than a symlink")
    target = requested.resolve()
    source = Path(args.source_override).expanduser() if args.source_override else target
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.run_id):
        fail("run ID must be a single safe path segment")
    run_dir = BACKUP_ROOT / f"agent-deep-optimizer-{args.run_id}"
    identity = hashlib.sha256(os.fsencode(target)).hexdigest()
    snapshot_dir = run_dir / identity
    suffix = f".iter{args.iter}" if args.iter is not None else ""
    destination = snapshot_dir / f"{target.name}{suffix}"
    try:
        content = source.read_bytes()
        run_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        snapshot_dir.mkdir(mode=0o700, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=snapshot_dir) as staged:
            staged.write(content)
            staged.flush()
            os.link(staged.name, destination)
    except FileExistsError:
        fail(f"snapshot already exists: {destination}")
    except OSError as exc:
        fail(f"snapshot failed ({type(exc).__name__}): {source}")
    emit({
        "subcommand": "backup",
        "backup": str(destination),
        "sha256": hashlib.sha256(content).hexdigest(),
        "restore_command": shlex.join(["cp", str(destination), str(target)]),
    })


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("schema"); s.add_argument("target"); s.add_argument("--project-dir", default=os.getcwd())
    s.add_argument("--meta", action="store_true"); s.set_defaults(fn=schema)
    s = sub.add_parser("roster"); s.add_argument("--project-dir", default=os.getcwd()); s.set_defaults(fn=roster)
    s = sub.add_parser("refs"); s.add_argument("name"); s.add_argument("--project-dir", default=os.getcwd()); s.set_defaults(fn=refs)
    s = sub.add_parser("tokens"); s.add_argument("target"); s.add_argument("--project-dir", default=os.getcwd()); s.set_defaults(fn=tokens)
    s = sub.add_parser("smoke"); s.add_argument("target"); s.add_argument("--cwd", default=os.getcwd())
    s.add_argument("--timeout", type=int, default=180); s.add_argument("--agents-json", default=None); s.set_defaults(fn=smoke)
    s = sub.add_parser("backup"); s.add_argument("target")
    s.add_argument("--run-id", default=datetime.now().strftime("%Y%m%d-%H%M%S"))
    s.add_argument("--iter", type=int, default=None); s.add_argument("--from", dest="source_override", default=None); s.set_defaults(fn=backup)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
