#!/usr/bin/env python3
"""
skill_optimizer_offline.py — zero-token SKILL.md validator.

Companion to the token-costing skill-optimizer skill (sko): checks the
mechanical, deterministic half of what sko's structural `--meta` mode and
Pass G (frontmatter audit) look for — frontmatter parses, required fields
present, no duplicate keys, description under the index cap, a discovery
trigger declared, body token budget, and the same markdown-structure /
AI-ism sweep document_critique_offline runs on prose. Complements (does not
replace) meta-validate.mjs, which handles hub/manifest/routing-table wiring
across a consolidated skill library — that's cross-file registry state
this script has no opinion on.

Content-quality judgment (does the description actually trigger correctly,
is the skill's guidance itself sound, are examples good) still needs sko.

Usage:
  skill_optimizer_offline.py <path-to-SKILL.md-or-skill-dir>
  skill_optimizer_offline.py <path> --report
  skill_optimizer_offline.py <path> --json
"""

import argparse
import json
import os
import re
import sys

from document_critique_offline import (
    check_broken_links,
    check_heading_hierarchy,
    check_malformed_tables,
)
from text_heuristics import (
    EMPTY_QUANTIFIERS,
    HEDGE_WORDS,
    VAGUE_VERBS,
    count_banned_term_flags,
    count_occurrences,
    flesch_kincaid_grade,
    mask_fences,
    token_estimate,
    word_count,
)

try:
    import yaml
except ImportError:
    yaml = None

# sko's own documented budget for a skill body (prompt-deep-optimizer
# changelog, Pass J fix note: "under the 10k hard ceiling, at the 6k soft
# budget") — reused here rather than inventing a new number.
BODY_TOKEN_SOFT_BUDGET = 6000
BODY_TOKEN_HARD_CEILING = 10000

DEFAULT_DESC_CAP = 1536  # meta-validate.mjs's per-entry index cap default
# sko's own hard cap (Pass J.1 and Pass M): a description over this is a High
# finding well before the index starts truncating it.
SKILL_DESC_HARD_CAP = 1000

# SKILL.md Pass K banned list. Matched outside code spans; each entry tolerates
# the inflected forms the pass names (leverage/leveraging, seamless/seamlessly).
PASS_K_BANNED_RE = re.compile(
    r"\b(?:delv(?:e|es|ed|ing)|leverag(?:e|es|ed|ing)|robust|paradigm|seamless(?:ly)?"
    r"|unleash(?:es|ed|ing)?|harness the power of|cutting-edge|state-of-the-art"
    r"|comprehensive (?:guide|overview)|a wide range of|a myriad of|tapestry"
    r"|landscape of|realm of|at the heart of|crucial role|pivotal role|transformative"
    r"|it['\u2019]s (?:important to note|worth noting)|in today['\u2019]s \w+)\b",
    re.IGNORECASE,
)

FRONTMATTER_KEY_RE = re.compile(r"^([A-Za-z_][\w-]*):", re.MULTILINE)
TRIGGER_HINT_RE = re.compile(r"\bTRIGGER:|whenToUse\s*:|triggers\s*:", re.IGNORECASE)


def split_frontmatter(text):
    """Returns (frontmatter_block_or_None, body). frontmatter_block excludes
    the '---' fences. body is everything after the closing fence (or the
    whole text if there's no valid frontmatter)."""
    if not text.startswith("---"):
        return None, text
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.DOTALL)
    if not m:
        return None, text
    return m.group(1), m.group(2)


def find_duplicate_keys(frontmatter_block):
    keys = FRONTMATTER_KEY_RE.findall(frontmatter_block)
    seen, dupes = set(), []
    for k in keys:
        if k in seen and k not in dupes:
            dupes.append(k)
        seen.add(k)
    return dupes


def fallback_description(frontmatter_block):
    """Stdlib reading of the `description` scalar, used when PyYAML is not
    installed. Handles plain, quoted and block (`|`, `>`) scalars with their
    indented continuation lines. Returns None when the key is absent. It is a
    length estimate, not a YAML parser: escapes are not interpreted."""
    lines = frontmatter_block.split("\n")
    for i, line in enumerate(lines):
        m = re.match(r"^description:[ \t]*(.*)$", line)
        if not m:
            continue
        first = m.group(1).strip()
        continuation = []
        for nxt in lines[i + 1:]:
            if nxt.strip() and not nxt.startswith((" ", "\t")):
                break
            if nxt.strip():
                continuation.append(nxt.strip())
        if re.fullmatch(r"[|>][+-]?\d?", first):
            return ("\n" if first.startswith("|") else " ").join(continuation)
        value = " ".join([first] + continuation).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        return value
    return None


def resolve_skill_md(path):
    if os.path.isdir(path):
        candidate = os.path.join(path, "SKILL.md")
        if not os.path.exists(candidate):
            return None
        return candidate
    return path


def audit(path):
    findings = []
    skill_md = resolve_skill_md(path)
    if skill_md is None:
        return None, [{"category": "file", "severity": "critical",
                        "finding": f"no SKILL.md found under {path!r}"}]
    try:
        with open(skill_md, "r", encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        return None, [{"category": "file", "severity": "critical",
                        "finding": f"can't read {skill_md!r}: {e.strerror}"}]

    skill_dir = os.path.dirname(os.path.abspath(skill_md))
    fm_block, body = split_frontmatter(text)

    if fm_block is None:
        findings.append({"category": "frontmatter", "severity": "critical",
                          "finding": "no valid --- delimited frontmatter block found"})
        fm_data = {}
    else:
        dupes = find_duplicate_keys(fm_block)
        if dupes:
            findings.append({"category": "frontmatter", "severity": "high",
                              "finding": f"duplicate top-level key(s): {dupes}",
                              "detail": "YAML silently keeps only the last occurrence"})
        fm_data = {}
        if yaml is not None:
            try:
                fm_data = yaml.safe_load(fm_block) or {}
                if not isinstance(fm_data, dict):
                    findings.append({"category": "frontmatter", "severity": "critical",
                                      "finding": "frontmatter did not parse to a mapping"})
                    fm_data = {}
            except yaml.YAMLError as e:
                findings.append({"category": "frontmatter", "severity": "critical",
                                  "finding": f"frontmatter is not valid YAML: {e}"})
        else:
            findings.append({"category": "frontmatter", "severity": "info",
                              "finding": "PyYAML not installed — skipping value-level frontmatter checks",
                              "detail": "presence/duplicate-key checks still ran via regex"})
            # Presence-only fallback so required-field checks still work.
            present_keys = set(FRONTMATTER_KEY_RE.findall(fm_block))
            fm_data = {k: True for k in present_keys}

    for required in ("name", "description"):
        if required not in fm_data or not fm_data[required]:
            findings.append({"category": "frontmatter", "severity": "critical",
                              "finding": f"missing required field: {required}"})

    if isinstance(fm_data.get("name"), str):
        dirname = os.path.basename(skill_dir)
        if fm_data["name"] != dirname:
            findings.append({"category": "frontmatter", "severity": "high",
                              "finding": f"name {fm_data['name']!r} != directory name {dirname!r}"})

    description = fm_data.get("description")
    if not isinstance(description, str) and yaml is None and fm_block is not None:
        description = fallback_description(fm_block)
    if isinstance(description, str):
        desc_len = len(description)
        if desc_len > DEFAULT_DESC_CAP:
            findings.append({"category": "frontmatter", "severity": "medium",
                              "finding": f"description is {desc_len} chars, over the {DEFAULT_DESC_CAP} index cap",
                              "detail": "index truncates over-cap descriptions"})
        if desc_len > SKILL_DESC_HARD_CAP:
            findings.append({"category": "frontmatter", "severity": "high",
                              "finding": f"description is {desc_len} chars, over the {SKILL_DESC_HARD_CAP}-char hard cap",
                              "detail": "sko Pass J.1 and Pass M treat a description over 1000 chars as High"})

    if fm_block is not None and not TRIGGER_HINT_RE.search(fm_block):
        findings.append({"category": "discovery", "severity": "medium",
                          "finding": "no TRIGGER:, whenToUse, or triggers field detected",
                          "detail": "skill may not surface when relevant"})

    for date_field in ("updated",):
        val = fm_data.get(date_field)
        if isinstance(val, str) and not re.match(r"^\d{4}-\d{2}-\d{2}$", val):
            findings.append({"category": "frontmatter", "severity": "low",
                              "finding": f"{date_field!r} field {val!r} isn't YYYY-MM-DD"})

    masked_body = mask_fences(body)
    body_tokens = token_estimate(masked_body)
    if body_tokens > BODY_TOKEN_HARD_CEILING:
        findings.append({"category": "budget", "severity": "high",
                          "finding": f"body ~{body_tokens} tokens, over the {BODY_TOKEN_HARD_CEILING} hard ceiling"})
    elif body_tokens > BODY_TOKEN_SOFT_BUDGET:
        findings.append({"category": "budget", "severity": "low",
                          "finding": f"body ~{body_tokens} tokens, over the {BODY_TOKEN_SOFT_BUDGET} soft budget"})

    skips, heading_dupes = check_heading_hierarchy(body)
    if skips:
        findings.append({"category": "structure", "severity": "medium",
                          "finding": f"{len(skips)} heading level skip(s)", "detail": skips})
    if heading_dupes:
        findings.append({"category": "structure", "severity": "low",
                          "finding": f"{len(heading_dupes)} duplicate heading(s)", "detail": heading_dupes})

    broken = check_broken_links(body, skill_dir)
    if broken:
        findings.append({"category": "links", "severity": "high",
                          "finding": f"{len(broken)} relative link(s) point to a missing file",
                          "detail": broken})

    table_problems = check_malformed_tables(body)
    if table_problems:
        findings.append({"category": "structure", "severity": "medium",
                          "finding": f"{len(table_problems)} malformed table row(s)", "detail": table_problems})

    pass_k_hits = sorted({m.group(0).lower() for m in PASS_K_BANNED_RE.finditer(masked_body)})
    if pass_k_hits:
        findings.append({"category": "ai-ism", "severity": "medium",
                          "finding": f"{len(pass_k_hits)} Pass K banned term(s) outside code",
                          "detail": pass_k_hits})

    banned_hits = count_banned_term_flags(masked_body)
    if banned_hits:
        findings.append({"category": "ai-ism", "severity": "low",
                          "finding": "context-dependent AI-ism terms present", "detail": banned_hits})

    words = word_count(masked_body)
    hedge_count = count_occurrences(masked_body, HEDGE_WORDS)
    if hedge_count > 3 * (words / 500):
        findings.append({"category": "voice", "severity": "low",
                          "finding": f"hedge-adverb density high ({hedge_count} in {words} words)"})

    eq_count = count_occurrences(masked_body, EMPTY_QUANTIFIERS)
    if eq_count:
        findings.append({"category": "voice", "severity": "low",
                          "finding": f"{eq_count} empty quantifier(s)"})

    vague_count = count_occurrences(masked_body, VAGUE_VERBS)
    if vague_count:
        findings.append({"category": "voice", "severity": "low",
                          "finding": f"{vague_count} vague verb(s)"})

    grade = flesch_kincaid_grade(masked_body)
    if grade is not None and grade >= 14:
        findings.append({"category": "readability", "severity": "low",
                          "finding": f"Flesch-Kincaid grade level ~{grade:.1f} (dense skill prose)",
                          "detail": "Heuristic only — jargon inflates it. Skill bodies are read by both the model and human maintainers; verify dense sentences earn their length."})

    return fm_data, findings


SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", help="path to a SKILL.md file or a skill directory containing one")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--report", action="store_true", help="print findings (default when not --json)")
    args = ap.parse_args()

    fm_data, findings = audit(args.path)
    findings.sort(key=lambda f: SEVERITY_ORDER.get(f["severity"], 9))

    if args.json:
        print(json.dumps({"frontmatter": fm_data, "findings": findings}, indent=2, default=str))
        return

    if not findings:
        print("no findings — mechanical pass only")
        return

    for f in findings:
        print(f"[{f['category']}/{f['severity']}] {f['finding']}")
        if f.get("detail"):
            print(f"    -> {f['detail']}")

    if any(f["severity"] == "critical" for f in findings):
        sys.exit(1)


if __name__ == "__main__":
    main()
