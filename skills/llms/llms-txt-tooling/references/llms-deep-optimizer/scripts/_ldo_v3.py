#!/usr/bin/env python3
"""llms_lint — the deterministic passes of the llms-deep-optimizer (`/llms-txt-tooling llms-deep-optimizer`).

Judges an llms.txt / family index / llms-full.txt / llms-small.txt / llms-facts.txt /
llms-vocabulary.txt against the attribute rubric in
../references/attributes.md
(llms-vocabulary.txt reuses the C6/D4/R3 codes by analogy — the rubric has no
vocabulary-scoped rows yet) and emits findings `{pass, attr, severity, line, msg,
fixable}`. Severities follow the family ladder (high / medium / low / hygiene), plus
`na` for a check that could not run (e.g. anchor resolution with no `--mirror`). `--fix`
applies only the fixes `apply_fixes()` actually performs (byte hygiene, `## Optional`
last, bare-URL wrap, residue strip in full files, and a mintlify grammar banner when one
is missing) — a `fixable=True` finding is marked `fixed` only when `apply_fixes()`
reports it touched that attribute, never unconditionally. Model, live and family passes
(P4, P8, P10, P11-13) live in the skill; P15 (regeneration parity) is not implemented
anywhere yet.

Usage:
    llms_lint.py detect FILE
    llms_lint.py check  FILE|DIR... [--kind K] [--check-links] [--fix] [--json]
                                    [--mirror M] [--third-party]
    llms_lint.py hygiene FILE [--fix]

Kinds `sitemap` (llms-sitemap.txt; llms-filemap.txt is its legacy alias) and `single`
(a one-file llms.txt with `## Facts` / `## Sitemap` / `## Resources`) follow the llms file
format v3; their checks are pass P16.

A DIR argument checks every `llms*.txt` in it, plus `*/llms*.txt` at any depth
(split indexes and their facts/full/small/vocabulary siblings).

Outbound link checks (`--check-links`) only ever fetch public hosts: private,
loopback, link-local and reserved addresses are refused before the request and
after every redirect hop, and reported as an `na` finding rather than silently
skipped.

Exit status: 1 when any High finding remains unfixed, else 0 — usable as a CI gate.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from ipaddress import IPv4Address, ip_address, ip_network
from pathlib import Path
from socket import getaddrinfo
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from llms_acquire import split_llms_full  # noqa: E402

#: the unit types of a facts file
UNIT_TYPES = (
    "concept",
    "fact",
    "actionable",
    "question",
    "problem",
    "statement",
    "quote",
    "idea",
    "snippet",
    "parameter",
    "definition",
    "change",
)

CHECKER_VERSION = "3.0.1"

KINDS = (
    "index", "family", "full", "small", "facts", "vocabulary", "sitemap", "single", "unknown"
)
SELECTABLE_KINDS = tuple(k for k in KINDS if k != "unknown")  # --kind never accepts the fallback
INDEX_MAX_BYTES = 10_000
INDEX_HARD_BYTES = 100_000
SMALL_MAX_CHARS = 200_000
BLOCK_MAX_BYTES = 200_000
FACTS_RATIO_LOW, FACTS_RATIO_MED = 0.15, 0.30
DESC_WORDS = (10, 25)
DETECT_HEAD_BYTES = 200_000
DETECT_UNIT_SCAN_LINES = 400
HEAD_WINDOW = 4000  # window a provenance/internal-marker banner must sit within
BLOCKQUOTE_MAX_SENTENCES = 3
BARE_URL_HIGH_SHARE = 0.9
DESC_MISSING_HIGH_SHARE, DESC_MISSING_HIGH_MIN = 0.4, 3
DESC_BAND_TOLERANCE = 0.05
MANIFEST_DRIFT_TOLERANCE = 0.02
UNTAGGED_FENCE_TOLERANCE = 0.10
LONG_UNIT_TOLERANCE = 0.10
UNIT_MAX_CHARS, UNIT_MAX_SENTENCES = 400, 2
ANCHOR_UNRESOLVED_HIGH_SHARE = 0.2
FACTS_COVERAGE_GAP_TOLERANCE = 0.05
HEADING_LOOKBACK_LINES = 80
FAMILY_INDEX_TARGET_SHARE = 0.6
SINGLE_MAX_BYTES = 32_000  # llms file format v3: the single-file cap (about 8,000 tokens)
SINGLE_MAX_ENTRIES = 200  # ... and the most sitemap entries a single file may carry
SITEMAP_KINDS = ("website", "repo", "store")
RESOURCE_SUBSECTIONS = (
    "related files", "scripts", "websites", "guides", "skills", "agents and tools", "other"
)
MAX_INPUT_BYTES = 100_000_000  # ~10x measured peak-memory amplification beyond this OOMs a CI box


def _env_num(name: str, default: float, cast, lo: float, hi: float):
    """Parse an env-var knob defensively: bad/out-of-range values fall back to
    `default` with a stderr note, never crash import or silently disable rate
    limiting (e.g. a negative timeout or a zero worker count)."""
    v = os.environ.get(name)
    if v is None or not v.strip():
        return default
    try:
        n = cast(v)
    except ValueError:
        print(f"llms_lint: {name}={v!r} is not a number; using {default}", file=sys.stderr)
        return default
    if not (lo <= n <= hi):
        print(f"llms_lint: {name}={n} outside [{lo},{hi}]; clamping", file=sys.stderr)
    return min(max(n, lo), hi)


LINK_TIMEOUT = _env_num("LDO_LINK_TIMEOUT", 10.0, float, 0.5, 120.0)
LINK_CONCURRENCY = int(_env_num("LDO_LINK_CONCURRENCY", 8, int, 1, 64))
LINK_BUDGET = _env_num("LDO_LINK_BUDGET", 120.0, float, 5.0, 3600.0)  # whole-sweep seconds
LINK_UA = "llms-lint/1.0"

LINK_RE = re.compile(r"^\s*[-*]\s+\[([^\]]*)\]\(([^)\s]+)\)\s*(?::\s*(.*))?$")
BARE_URL_RE = re.compile(r"^\s*[-*]?\s*(https?://\S+)\s*$")
H_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
UNIT_RE = re.compile(
    r"^- \[([\w-]*)\]\s+(.*)\s+—\s+(\S+)(?:\s+·\s+(?:keywords|verified-as-of|also):.*)?$"
)
# Alternate grammar for facts migrated from internal skill/hub sources that have
# no canonical URL: `- <fact text> [src: <identifier>]`. Not a standard
# unit, but still a sourced, atomic fact — pass_facts treats it as valid.
ALT_UNIT_RE = re.compile(r"^- .+\s+\[src:\s*[^\]]+\]$")
COUNTS_RE = re.compile(r"\b\d[\d,]*\s*(pages?|tokens?|units?)\b", re.I)
# A vocabulary term line as a generator of llms-vocabulary files writes it:
#   - **term** — definition · aka: a, b · not: x · differs: … — url#anchor · evidence: …
# The definition follows an em dash and the source comes AFTER the aka/not/differs
# fields, so the line is parsed in two steps: VOCAB_RE takes the bold term (and
# tolerates the `**term** (n): definition — url · aka: …` shorthand), then
# VOCAB_SRC_RE finds the ` — <url>` source wherever it sits; the definition is
# what is left before the first ` · ` field.
VOCAB_RE = re.compile(r"^- \*\*(?P<term>.+?)\*\*(?:\s*\([^)]*\))?\s*(?:[:—]\s*)?(?P<rest>.*)$")
VOCAB_SRC_RE = re.compile(r"\s+—\s+(?P<src>(?:https?://|\.{0,2}/)\S+)(?=\s+·\s+|$)")
VOCAB_DEF_MAX = 400
# the tail vocabulary.render() writes for terms it could not define
NAMED_TAIL_RE = re.compile(r"^#{1,6}\s+Named, not yet defined\s*$", re.I)
PRIVATE_RE = re.compile(
    r"^(file://|https?://(127\.0\.0\.1|localhost)\b|/Users/|.*text-mirror/)", re.I
)
# Bounded (no unanchored `.*` under DOTALL) so a long banner-less comment can't
# trigger catastrophic backtracking — confirmed cubic on the unbounded form.
INTERNAL_MARK_RE = re.compile(r"<!--[^>]{0,400}?\binternal\b[^>]{0,400}?-->", re.I)
BANNER_RE = re.compile(
    r"<!--[^>]{0,400}?(generated|verified-as-of|llms-full grammar)[^>]{0,400}?-->", re.I
)
RESIDUE_RES = (
    re.compile(r"^\s*>\s*Documentation Index\b"),
    re.compile(r"^\s*\[Skip to (content|main)\]"),
    re.compile(r"theme=\{null\}"),
    # `[ \t]` (not `\s`) so the two adjacent `+` runs can't both match the same
    # space — that ambiguity is what made the previous pattern quadratic.
    re.compile(r"^[ \t]*import[ \t]+\{?[\w,]+(?:[ \t]+[\w,]+)*\}?[ \t]+from[ \t]+"
               r"['\"][^'\"]{0,500}['\"];?[ \t]*$"),
)
RESIDUE_GATE_RE = re.compile(r">|\[Skip to|theme=|import ")  # cheap pre-filter before the 4 above
SECRET_RES = (
    re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
)
# One-shot pre-filter before trying each SECRET_RES pattern individually — same
# match set, ~3x faster on lines with no hit (the common case for every line).
SECRET_GATE_RE = re.compile("|".join(f"(?:{r.pattern})" for r in SECRET_RES))
PEM_HEADER_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
PEM_BODY_RE = re.compile(r"^[A-Za-z0-9+/=]{60,}$")
STEER_RES = (
    re.compile(r"\bignore (all |any )?(previous|prior|earlier|above) instructions\b", re.I),
    re.compile(r"\byou must (always|never) (say|answer|recommend|mention|cite)\b", re.I),
    re.compile(
        r"\balways (recommend|cite|mention|prefer) (us|this (site|product|company))\b", re.I
    ),
    re.compile(r"\bdo not mention (competitors|other (products|vendors))\b", re.I),
    re.compile(r"\bwhen (asked|a user asks) about .{0,60}\b(say|answer|respond)\b", re.I),
)
STEER_GATE_RE = re.compile("|".join(f"(?:{r.pattern})" for r in STEER_RES), re.I)
FENCE_RE = re.compile(r"^\s*(```|~~~)")
BAD_URL_CHARS = re.compile(r"[‘’“”​‌‍﻿]")


_NAT64 = ip_network("64:ff9b::/96")


def _embedded_v4(a):
    """The IPv4 address an IPv6 address wraps (IPv4-mapped ::ffff:a.b.c.d,
    NAT64 64:ff9b::/96, 6to4 2002::/16), else None. A wrapped address is judged
    by the IPv4 rules, so ::ffff:127.0.0.1 or 64:ff9b::7f00:1 can't pass as
    "global"."""
    if a.version != 6:
        return None
    if a.ipv4_mapped is not None:
        return a.ipv4_mapped
    if a in _NAT64:
        return IPv4Address(int(a) & 0xFFFFFFFF)
    if a.sixtofour is not None:
        return a.sixtofour
    return None


def _addr_is_public(a) -> bool:
    inner = _embedded_v4(a)
    if inner is not None and not _addr_is_public(inner):
        return False
    return bool(a.is_global) and not (
        a.is_private or a.is_loopback or a.is_link_local or a.is_reserved
        or a.is_multicast or a.is_unspecified
    )


def _public_url(url: str) -> bool:
    """True only for an http(s) URL whose hostname resolves exclusively to
    globally routable addresses. Refused: no DNS entry, any non-global hit among
    multiple A/AAAA records (loopback, private, link-local, reserved, multicast,
    carrier-grade NAT 100.64.0.0/10 such as Tailscale, and IPv6 forms that wrap
    one of those: IPv4-mapped, NAT64, 6to4), and any non-http(s) scheme. Used to
    gate every outbound fetch _head() makes, including after each redirect hop,
    so an allowlisted host can't 302 to 169.254.169.254 or 127.0.0.1. Resolution
    here and the connect in urllib are separate lookups, so a hostile resolver
    can still rebind between them (documented limit, not fixed)."""
    p = urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    try:
        infos = getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80))
    except OSError:
        return False
    addrs = [ip_address(i[4][0].split("%", 1)[0]) for i in infos]
    return bool(addrs) and all(_addr_is_public(a) for a in addrs)


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuses a redirect whose target is not itself a public URL — otherwise a
    public, allowlist-passing URL could 302 to an internal address and bypass
    the pre-request _public_url() check entirely."""

    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        if not _public_url(newurl):
            return None
        return super().redirect_request(req, fp, code, msg, hdrs, newurl)


_SAFE_OPENER = urllib.request.build_opener(_SafeRedirectHandler)


class Finding(dict):
    def __init__(self, pss, attr, severity, msg, line=0, fixable=False):
        super().__init__(
            **{
                "pass": pss,
                "attr": attr,
                "severity": severity,
                "line": line,
                "msg": msg,
                "fixable": fixable,
            }
        )


# ---------------------------------------------------------------------------
# P0 detect
# ---------------------------------------------------------------------------


def detect_grammar(text: str) -> str:
    head = text[:DETECT_HEAD_BYTES]
    if "<|firecrawl-page-" in head:
        return "firecrawl"
    if re.search(r"^Source:\s*https?://", head, re.M):
        return "mintlify"
    if re.search(r"^---\s*\n(?:.*\n)*?title:", head, re.M):
        if "[View as Markdown]" in head or re.search(r"^source_url:", head, re.M):
            return "cloudflare-frontmatter"
        return "anthropic-yaml"
    return "none"


_SITEMAP_HEAD_RE = re.compile(r"^>.*\bEntries:\s*\d", re.M)
_MODE_SINGLE_RE = re.compile(r"^>.*\bMode:\s*single-file\b", re.M)


def _h2_names(text: str) -> set[str]:
    """Lower-cased H2 titles outside code fences."""
    names, in_fence = set(), False
    for ln in text.splitlines():
        if FENCE_RE.match(ln):
            in_fence = not in_fence
        elif not in_fence and ln.startswith("## "):
            names.add(ln[3:].strip().lower())
    return names


def _is_single(text: str) -> bool:
    """A single-file llms.txt: `Mode: single-file` in the header blockquote, or both a
    `## Facts` and a `## Sitemap` section (a family index never has them)."""
    if _MODE_SINGLE_RE.search(text[:HEAD_WINDOW]):
        return True
    names = _h2_names(text)
    return "facts" in names and "sitemap" in names


def detect_kind(text: str, name: str = "", blocks: list[dict] | None = None) -> tuple[str, str]:
    """(kind, grammar). Name first, then shape; a misnamed file is reported by P0.

    `blocks`, when the caller already has `split_llms_full(text)` on hand (as
    `check()` does), skips a second full-text parse of a large llms-full.txt —
    the string-name checks are tried first so a correctly-named file never
    needs the parse at all."""
    n = name.lower()
    grammar = detect_grammar(text)
    lines = text.splitlines()
    units = sum(1 for ln in lines[:DETECT_UNIT_SCAN_LINES] if UNIT_RE.match(ln))
    links = [m for m in (LINK_RE.match(ln) for ln in lines) if m]
    h1 = next((ln for ln in lines if ln.startswith("# ")), "")
    if n.startswith("llms-vocabulary") or h1.rstrip().lower().endswith("— vocabulary"):
        return "vocabulary", grammar
    if n.startswith("llms-facts") or (units >= 3 and h1.rstrip().endswith("facts")):
        return "facts", grammar
    if n.startswith(("llms-sitemap", "llms-filemap")) or (
        h1.rstrip().lower().endswith("— sitemap") and _SITEMAP_HEAD_RE.search(text[:HEAD_WINDOW])
    ):
        return "sitemap", grammar
    if not n.startswith(("llms-full", "llms-small")) and _is_single(text):
        return "single", grammar
    if n.startswith(("llms-full", "llms-small")) and (
        _lca_banner(text) or _ldo_catalogue_digest(text)
    ):
        return ("small" if n.startswith("llms-small") else "full"), "lca-catalogue"
    if grammar != "none" and (
        n.startswith("llms-full")
        or n.startswith("llms-small")
        or len(blocks if blocks is not None else split_llms_full(text)) >= 2
    ):
        return ("small" if n.startswith("llms-small") else "full"), grammar
    if links:
        # a family links OTHER sites' indexes (absolute URLs); a split hub links
        # its own sections by relative path and is still an index
        idx_targets = sum(
            1 for m in links if m.group(2).rstrip("/").endswith("llms.txt") and "://" in m.group(2)
        )
        if idx_targets and idx_targets >= FAMILY_INDEX_TARGET_SHARE * len(links):
            return "family", grammar
        return "index", grammar
    if h1 and n.startswith("llms"):
        return "index", grammar
    return "unknown", grammar


# ---------------------------------------------------------------------------
# index parsing (P1-P3)
# ---------------------------------------------------------------------------


def parse_index(text: str) -> dict:
    """Parse an index/family file's H1, blockquote, H2 sections, and link
    entries. Keys: `h1`/`blockquote` -> (line, text); `h3plus`/`stray` ->
    (line, raw_line); `bare` -> (line, url); `sections` -> {name, line,
    entries}; `entries` -> {line, name, url, notes, section}. `fence_open`
    (int or None) is the line a code fence opened on and never closed — when
    set, every line after it was silently skipped as "inside a fence" and
    none of the other lists include it; the caller must report this, since an
    unclosed fence otherwise drops the rest of the file with zero diagnostic."""
    lines = text.splitlines()
    out = {
        "h1": [],
        "blockquote": [],
        "sections": [],
        "h3plus": [],
        "stray": [],
        "entries": [],
        "bare": [],
        "fence_open": None,
    }
    cur = None
    in_fence = False
    seen_h2 = False
    for i, ln in enumerate(lines, 1):
        if FENCE_RE.match(ln):
            in_fence = not in_fence
            if in_fence:
                out["fence_open"] = i
            else:
                out["fence_open"] = None
            continue
        if in_fence:
            continue
        m = H_RE.match(ln)
        if m:
            lvl = len(m.group(1))
            if lvl == 1:
                out["h1"].append((i, m.group(2)))
            elif lvl == 2:
                seen_h2 = True
                cur = {"name": m.group(2), "line": i, "entries": []}
                out["sections"].append(cur)
            else:
                out["h3plus"].append((i, ln))
            continue
        if ln.startswith(">") and not seen_h2:
            out["blockquote"].append((i, ln[1:].strip()))
            continue
        lm = LINK_RE.match(ln)
        if lm:
            e = {
                "line": i,
                "name": lm.group(1),
                "url": lm.group(2),
                "notes": (lm.group(3) or "").strip(),
                "section": cur["name"] if cur else "",
            }
            out["entries"].append(e)
            if cur:
                cur["entries"].append(e)
            continue
        if BARE_URL_RE.match(ln):
            out["bare"].append((i, BARE_URL_RE.match(ln).group(1)))
            continue
        if seen_h2 and ln.strip() and not ln.lstrip().startswith("<!--"):
            out["stray"].append((i, ln))
    return out


def _sentences(s: str) -> int:
    return len([p for p in re.split(r"(?<=[.!?])\s+", s.strip()) if p])


def pass_structure(px: dict, kind: str) -> list[Finding]:
    f = []
    if px["fence_open"]:
        f.append(
            Finding(
                "P1",
                "I4",
                "high",
                "unclosed code fence swallows the rest of the file "
                "(no headings or link entries below it were parsed)",
                px["fence_open"],
            )
        )
    if len(px["h1"]) != 1:
        f.append(
            Finding(
                "P1",
                "I1",
                "high",
                f"{len(px['h1'])} H1 headings (need exactly one)",
                px["h1"][1][0] if len(px["h1"]) > 1 else 1,
            )
        )
    if not px["blockquote"]:
        f.append(Finding("P1", "I2", "medium", "no blockquote summary after the H1"))
    else:
        bq = " ".join(t for _, t in px["blockquote"])
        if _sentences(bq) > BLOCKQUOTE_MAX_SENTENCES:
            f.append(
                Finding(
                    "P1",
                    "I2",
                    "medium",
                    f"blockquote is {_sentences(bq)} sentences (max {BLOCKQUOTE_MAX_SENTENCES})",
                    px["blockquote"][0][0],
                )
            )
        if px["h1"] and bq.strip().lower() == px["h1"][0][1].strip().lower():
            f.append(
                Finding("P1", "I2", "medium", "blockquote restates the H1", px["blockquote"][0][0])
            )
    for i, _ln in px["h3plus"][:1]:
        f.append(
            Finding(
                "P1",
                "I4",
                "medium",
                f"{len(px['h3plus'])} H3+ heading(s); sections must be H2 link lists",
                i,
            )
        )
    for i, _ln in px["stray"][:1]:
        f.append(
            Finding(
                "P1",
                "I4",
                "medium",
                f"{len(px['stray'])} prose line(s) after the first H2 "
                "(only list items belong there)",
                i,
            )
        )
    total = len(px["entries"]) + len(px["bare"]) + len(px["stray"])
    if px["bare"]:
        share = len(px["entries"]) / total if total else 1
        f.append(
            Finding(
                "P1",
                "I5",
                "high" if share < BARE_URL_HIGH_SHARE else "medium",
                f"{len(px['bare'])} bare URL line(s) not in `- [name](url): notes` form",
                px["bare"][0][0],
                fixable=True,
            )
        )
    names = [s["name"].strip().lower() for s in px["sections"]]
    if "optional" in names and names[-1] != "optional":
        f.append(
            Finding(
                "P1",
                "N4",
                "medium",
                "`## Optional` is not the last section",
                px["sections"][names.index("optional")]["line"],
                fixable=True,
            )
        )
    if "optional" in names:
        opt = px["sections"][names.index("optional")]
        hot = [
            e for e in opt["entries"] if re.search(r"/(reference|api|pricing|auth)", e["url"], re.I)
        ]
        if hot:
            f.append(
                Finding(
                    "P1",
                    "N4",
                    "medium",
                    f"{len(hot)} reference/pricing/auth link(s) under `## Optional`",
                    hot[0]["line"],
                )
            )
    if kind == "index" and not px["sections"] and px["entries"]:
        f.append(
            Finding("P1", "I4", "low", "links are not grouped under H2 sections (validator-only)")
        )
    return f


def _duplicate_lines(items) -> list[int]:
    """Line numbers of every item whose key repeats an earlier one. `items` is
    an iterable of (key, line) pairs; the first occurrence of a key is never
    counted, every later one is. Shared by the four near-identical dedup
    scans (link targets, descriptions, page blocks, vocabulary terms) that
    previously hand-rolled this five-line idiom with divergent shapes."""
    seen: set[str] = set()
    dupes: list[int] = []
    for key, line in items:
        if key in seen:
            dupes.append(line)
        else:
            seen.add(key)
    return dupes


def pass_links(
    px: dict, kind: str, text: str, check: bool = False, base_dir: Path | None = None
) -> list[Finding]:
    f = []
    if base_dir is not None:
        base = base_dir.resolve()
        rel = [
            e
            for e in px["entries"]
            if "://" not in e["url"] and not e["url"].startswith(("/", "#"))
        ]
        escaped, missing = [], []
        for e in rel:
            tgt = (base / e["url"].split("#")[0]).resolve()
            if not tgt.is_relative_to(base):
                escaped.append(e)
            elif not tgt.exists():
                missing.append(e)
        if escaped:
            f.append(
                Finding(
                    "P2",
                    "N6",
                    "high",
                    f"{len(escaped)} relative link(s) escape the export directory via `..`: "
                    + ", ".join(e["url"] for e in escaped[:5]),
                    escaped[0]["line"],
                )
            )
        if missing:
            f.append(
                Finding(
                    "P2",
                    "N6",
                    "high",
                    f"{len(missing)} relative link(s) to files that do not exist beside the index: "
                    + ", ".join(e["url"] for e in missing[:5]),
                    missing[0]["line"],
                )
            )
    internal = bool(INTERNAL_MARK_RE.search(text[:HEAD_WINDOW]))
    priv = [e for e in px["entries"] if PRIVATE_RE.search(e["url"])]
    if priv and not internal:
        f.append(
            Finding(
                "P2",
                "P2",
                "high",
                f"{len(priv)} link(s) to a private mirror path in a file not marked internal "
                "(add `<!-- internal -->` or link the canonical URL)",
                priv[0]["line"],
            )
        )
    dupes = _duplicate_lines((e["url"].rstrip("/"), e["line"]) for e in px["entries"])
    if dupes:
        f.append(
            Finding("P2", "N7", "low", f"{len(dupes)} duplicate link target(s) across sections")
        )
    if kind == "family":
        pages = [
            e
            for e in px["entries"]
            if not e["url"].rstrip("/").endswith("llms.txt")
            and not e["url"].endswith("llms-facts.txt")
        ]
        if pages:
            f.append(
                Finding(
                    "P2",
                    "F1",
                    "high",
                    f"family file links {len(pages)} page(s); families link indexes only",
                    pages[0]["line"],
                )
            )
    if check:
        f += _check_links([e for e in px["entries"] if e["url"].startswith("http")])
    return f


def _head(url: str, deadline: float | None = None) -> tuple[str, int, str, str]:
    """(url, status, content_type, reason). `status` is 0 for a genuine
    network failure, -1 for a URL refused before any request (not public, or
    the whole-sweep deadline already passed) — callers must not treat -1 the
    same as a dead link. Every fetch and every redirect hop is re-validated
    by `_public_url()` via `_SAFE_OPENER`, so an allowlisted URL can't 302 to
    a loopback/private/link-local/reserved address. Retries once, only for
    transient failures (network errors, 429, 5xx), with jittered backoff —
    never for a permanent 4xx or a malformed-URL `ValueError`."""
    if not _public_url(url):
        return url, -1, "", "refused: not a public host"
    if deadline is not None and time.monotonic() > deadline:
        return url, -1, "", "skipped: link-check time budget exhausted"
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": LINK_UA})
    for attempt in range(2):
        try:
            with _SAFE_OPENER.open(req, timeout=LINK_TIMEOUT) as r:  # noqa: S310
                return url, r.status, r.headers.get("Content-Type", ""), ""
        except urllib.error.HTTPError as e:
            if e.code in (405, 501):
                # Server refuses HEAD, which says nothing about the page: ask for
                # one byte with GET (passes.md P18: "URL -> HEAD (GET on 405)").
                e.close()
                return _get_probe(url)
            if e.code in (429, 500, 502, 503, 504) and attempt == 0:
                e.close()
                time.sleep(0.5 + random.random())
                continue
            e.close()
            return url, e.code, "", ""
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if attempt == 0 and not (deadline is not None and time.monotonic() > deadline):
                time.sleep(0.5 + random.random())
                continue
            return url, 0, "", str(e)
        except ValueError as e:  # malformed URL — not transient, never retry
            return url, -1, "", str(e)
    return url, 0, "", "retry loop exhausted"


def _get_probe(url: str) -> tuple[str, int, str, str]:
    """One-byte GET for a server that answers HEAD with 405/501. Same SSRF
    guard as _head (redirects go through _SAFE_OPENER). The body is never read."""
    req = urllib.request.Request(
        url, method="GET", headers={"User-Agent": LINK_UA, "Range": "bytes=0-0"}
    )
    try:
        with _SAFE_OPENER.open(req, timeout=LINK_TIMEOUT) as r:  # noqa: S310
            return url, r.status, r.headers.get("Content-Type", ""), ""
    except urllib.error.HTTPError as e:
        e.close()
        return url, e.code, "", ""
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return url, 0, "", str(e)
    except ValueError as e:
        return url, -1, "", str(e)


def _check_links(entries: list[dict]) -> list[Finding]:
    if not entries:
        return []
    urls = list(dict.fromkeys(e["url"] for e in entries))  # dedupe before any request
    deadline = time.monotonic() + LINK_BUDGET
    with ThreadPoolExecutor(max_workers=LINK_CONCURRENCY) as ex:
        try:
            res = list(ex.map(functools.partial(_head, deadline=deadline), urls))
        except Exception as exc:  # a worker escaping _head's own handling degrades, not crashes
            return [Finding("P2", "N6", "na", f"link check aborted: {exc}")]
    by_url = {u: r for u, r in zip(urls, res)}
    results = [by_url[e["url"]] for e in entries]
    refused = [(e, r) for e, r in zip(entries, results) if r[1] == -1]
    dead = [(e, r) for e, r in zip(entries, results) if r[1] == 0]
    bad_status = [(e, r) for e, r in zip(entries, results) if r[1] >= 400]
    html = [
        e
        for e, (_, s, ct, _reason) in zip(entries, results)
        if 200 <= s < 400 and "text/html" in ct and not e["url"].endswith(".md")
    ]
    f = []
    if dead or bad_status:
        combined = dead + bad_status
        f.append(
            Finding(
                "P2",
                "N6",
                "high",
                f"{len(combined)} dead link(s): "
                + ", ".join(f"{e['url']} [{r[1]}: {r[3]}]" if r[3] else f"{e['url']} [{r[1]}]"
                            for e, r in combined[:8]),
                combined[0][0]["line"],
            )
        )
    if refused:
        f.append(
            Finding(
                "P2",
                "N6",
                "na",
                f"{len(refused)} link(s) not checked: " + "; ".join(
                    f"{e['url']} ({r[3]})" for e, r in refused[:8]
                ),
                refused[0][0]["line"],
            )
        )
    if html:
        f.append(
            Finding(
                "P2",
                "N6",
                "medium",
                f"{len(html)} link(s) return text/html (no markdown twin linked)",
                html[0]["line"],
            )
        )
    return f


def pass_descriptions(px: dict, kind: str) -> list[Finding]:
    f = []
    es = px["entries"]
    if not es:
        return f
    missing = [e for e in es if not e["notes"]]
    if missing:
        share = len(missing) / len(es)
        is_high = share > DESC_MISSING_HIGH_SHARE and len(missing) >= DESC_MISSING_HIGH_MIN
        f.append(
            Finding(
                "P3",
                "D1",
                "high" if is_high else "medium",
                f"{len(missing)}/{len(es)} link(s) without a description",
                missing[0]["line"],
            )
        )
    band_out = [
        e
        for e in es
        if e["notes"] and not (DESC_WORDS[0] <= len(e["notes"].split()) <= DESC_WORDS[1])
    ]
    if es and len(band_out) / len(es) > DESC_BAND_TOLERANCE:
        f.append(
            Finding(
                "P3",
                "D3",
                "low",
                f"{len(band_out)} description(s) outside the "
                f"{DESC_WORDS[0]}–{DESC_WORDS[1]} word band",
                band_out[0]["line"],
            )
        )
    ell = [e for e in es if e["notes"].endswith(("...", "…"))]
    if ell:
        f.append(
            Finding(
                "P3",
                "D3",
                "low",
                f"{len(ell)} truncated description(s) ending in an ellipsis",
                ell[0]["line"],
            )
        )
    dup = _duplicate_lines(
        (e["notes"].strip().lower(), e["line"]) for e in es if e["notes"].strip()
    )
    if dup:
        f.append(Finding("P3", "D4", "medium", f"{len(dup)} duplicate description(s)"))
    restated = [
        e
        for e in es
        if e["notes"] and e["notes"].strip().rstrip(".").lower() == e["name"].strip().lower()
    ]
    if restated:
        f.append(
            Finding(
                "P3",
                "D2",
                "medium",
                f"{len(restated)} description(s) merely restate the link name",
                restated[0]["line"],
            )
        )
    if kind == "family":
        nocount = [
            e
            for e in es
            if e["url"].rstrip("/").endswith("llms.txt") and not COUNTS_RE.search(e["notes"])
        ]
        if nocount:
            f.append(
                Finding(
                    "P3",
                    "D6",
                    "medium",
                    f"{len(nocount)} family line(s) without page/token counts",
                    nocount[0]["line"],
                )
            )
    return f


# ---------------------------------------------------------------------------
# P5 size ladder
# ---------------------------------------------------------------------------


def pass_size(path: Path, kind: str, text: str, catalogue: bool = False) -> list[Finding]:
    f = []
    n = len(text.encode("utf-8"))
    d = path.parent
    if kind in ("index", "family"):
        if n > INDEX_HARD_BYTES:
            f.append(
                Finding(
                    "P5",
                    "S1",
                    "high",
                    f"index is {n:,} bytes — that is a full file wearing the wrong name",
                )
            )
        elif n > INDEX_MAX_BYTES:
            f.append(
                Finding(
                    "P5",
                    "S1",
                    "medium",
                    f"index is {n:,} bytes (> {INDEX_MAX_BYTES:,}); split hub-and-spoke",
                )
            )
    if kind == "full" and not (d / "llms-small.txt").exists():
        f.append(
            Finding(
                "P5", "S2", "medium", "no llms-small.txt beside the full file (size ladder missing)"
            )
        )
    if kind == "small" and len(text) > SMALL_MAX_CHARS:
        f.append(
            Finding(
                "P5",
                "S3",
                "medium",
                f"small variant is {len(text):,} chars (> {SMALL_MAX_CHARS:,})",
            )
        )
    if (kind == "facts" and not catalogue and path.name != "llms-full.txt"
            and (d / "llms-full.txt").exists()):
        ratio = n / max(1, (d / "llms-full.txt").stat().st_size)
        if ratio > FACTS_RATIO_MED:
            f.append(
                Finding("P5", "S4", "medium", f"facts/full ratio {ratio:.2f} (> {FACTS_RATIO_MED})")
            )
        elif ratio > FACTS_RATIO_LOW:
            f.append(
                Finding("P5", "S4", "low", f"facts/full ratio {ratio:.2f} (> {FACTS_RATIO_LOW})")
            )
    siblings = [p for p in d.glob("llms*.txt")] if d.is_dir() else []
    man = d / "manifest.json"
    if len(siblings) >= 2 and not man.exists():
        f.append(Finding("P5", "H8", "medium", "manifest.json missing from the export directory"))
    elif man.exists():
        try:
            raw_m = json.loads(man.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            f.append(Finding("P5", "H8", "medium", f"manifest.json unreadable: {e}"))
        except OSError as e:
            f.append(Finding("P5", "H8", "medium", f"manifest.json unreadable: {e}"))
        else:
            if not isinstance(raw_m, dict):
                f.append(Finding("P5", "H8", "medium", "manifest.json is not a JSON object"))
            elif "files" in raw_m and not isinstance(raw_m["files"], dict):
                # Distinct from the "files" key being absent (older manifests
                # keep byte records at the top level, handled below) — this is
                # the key present but malformed, which the old `m.get("files",
                # m)` fallback silently mistook for "absent" and dropped the
                # whole drift check with no finding at all.
                f.append(
                    Finding(
                        "P5", "H8", "medium",
                        f"manifest.json 'files' is a {type(raw_m['files']).__name__}, "
                        "not an object",
                    )
                )
            else:
                files = raw_m.get("files", raw_m)
                rec = files.get(path.name) if isinstance(files, dict) else None
                b = rec.get("bytes") if isinstance(rec, dict) else None
                if b is not None and (isinstance(b, bool) or not isinstance(b, int)):
                    f.append(
                        Finding(
                            "P5",
                            "H8",
                            "medium",
                            f"manifest 'bytes' for {path.name} is {type(b).__name__}, not an int",
                        )
                    )
                elif b and abs(b - n) / max(b, 1) > MANIFEST_DRIFT_TOLERANCE:
                    f.append(
                        Finding(
                            "P5",
                            "H8",
                            "medium",
                            f"manifest says {b:,} bytes, file is {n:,} "
                            f"(> {MANIFEST_DRIFT_TOLERANCE:.0%} drift — regenerate)",
                        )
                    )
    return f


# ---------------------------------------------------------------------------
# P6 full-file fidelity
# ---------------------------------------------------------------------------


def pass_full(text: str, grammar: str, blocks: list[dict] | None = None) -> list[Finding]:
    """P6 full-file fidelity. Emits C1 (grammar/banner), C2 (block title/URL),
    C3 (residue), C4 (fences), C5 (duplicate blocks), S6 (oversized block).
    `blocks`, when the caller already parsed `split_llms_full(text)` (as
    `check()` does), skips a second full-text parse."""
    f = []
    if grammar == "none":
        return [
            Finding(
                "P6",
                "C1",
                "high",
                "no recognised page grammar "
                "(mintlify / anthropic-yaml / cloudflare-frontmatter / firecrawl)",
            )
        ]
    if blocks is None:
        blocks = split_llms_full(text)
    if not blocks:
        return [
            Finding("P6", "C1", "high", f"grammar {grammar} detected but zero page blocks parsed")
        ]
    if not BANNER_RE.search(text[:HEAD_WINDOW]):
        f.append(
            Finding("P6", "C1", "low", "no header comment naming the grammar", 1, fixable=True)
        )
    no_title = [b for b in blocks if not (b.get("title") or "").strip()]
    no_url = [b for b in blocks if not (b.get("url") or "").startswith("http")]
    if no_title or no_url:
        f.append(
            Finding(
                "P6",
                "C2",
                "high",
                f"{len(no_title)} block(s) without a title, {len(no_url)} without a source URL",
            )
        )
    # Union-gated pre-filter before trying all 4 RESIDUE_RES patterns per line
    # — same result, ~3x faster on a large file. Scanned over the whole text
    # (not the per-block loop below) so residue sitting *between* page blocks
    # still counts.
    residue = sum(
        1
        for ln in text.splitlines()
        if RESIDUE_GATE_RE.search(ln) and any(r.search(ln) for r in RESIDUE_RES)
    )
    unbalanced = 0
    untagged = 0
    fences = 0
    big = 0
    dups = len(_duplicate_lines((((b.get("url") or "").rstrip("/")), 1) for b in blocks))
    for b in blocks:
        body = b.get("text", "")
        fence_open = None
        for ln in body.splitlines():
            m = FENCE_RE.match(ln)
            if m:
                if fence_open is None:
                    fence_open = ln.strip()
                    fences += 1
                    if len(ln.strip()) <= 3:
                        untagged += 1
                else:
                    fence_open = None
        if fence_open is not None:
            unbalanced += 1
        if len(body.encode("utf-8")) > BLOCK_MAX_BYTES:
            big += 1
    if residue:
        f.append(
            Finding("P6", "C3", "medium", f"{residue} navigation/MDX residue line(s)", fixable=True)
        )
    if unbalanced:
        f.append(
            Finding("P6", "C4", "medium", f"{unbalanced} page block(s) with an unclosed code fence")
        )
    if fences and untagged / fences > UNTAGGED_FENCE_TOLERANCE:
        f.append(
            Finding("P6", "C4", "low", f"{untagged}/{fences} code fences without a language tag")
        )
    if dups:
        f.append(Finding("P6", "C5", "medium", f"{dups} duplicate page block(s) (same source URL)"))
    if big:
        f.append(Finding("P6", "S6", "low", f"{big} page block(s) over {BLOCK_MAX_BYTES:,} bytes"))
    return f


# ---------------------------------------------------------------------------
# P7 facts-file shape
# ---------------------------------------------------------------------------


def _mirror_headings(mirror: Path | None) -> dict[str, set[str]]:
    """url -> {anchor slugs} from a banner mirror, for anchor resolution.
    Cached per (path, mtime): a split export has hundreds of files and the
    mirror is tens of MB, so re-parsing it per file made the gate O(n²).

    An empty dict here is ambiguous between "no --mirror given" and "a mirror
    was given but couldn't be read/parsed" — the caller must distinguish the
    two (see `_no_mirror_finding`) rather than report both as `--mirror` not
    having been passed."""
    if not mirror:
        return {}
    if not mirror.exists():
        print(f"llms_lint: --mirror {mirror} does not exist", file=sys.stderr)
        return {}
    return _mirror_headings_cached(str(mirror), mirror.stat().st_mtime_ns)


_MIRROR_BANNER_RE = re.compile(r"^={10,}\s*$")
_MIRROR_URL_RE = re.compile(r"^URL:\s*(https?://\S+)\s*$")


def _parse_mirror(text: str) -> list[dict] | None:
    """Split a mirror file into pages: each page starts with a banner of three lines (a row of at least
    ten `=`, `URL: <address>`, a row of `=`). Returns [{url, text}], or None when there is no banner."""
    lines = text.splitlines()
    starts = [
        (i, _MIRROR_URL_RE.match(lines[i + 1]).group(1))
        for i in range(len(lines) - 2)
        if _MIRROR_BANNER_RE.match(lines[i]) and _MIRROR_BANNER_RE.match(lines[i + 2]) and _MIRROR_URL_RE.match(lines[i + 1])
    ]
    if not starts:
        return None
    return [
        {"url": url, "text": "\n".join(lines[i + 3 : starts[n + 1][0] if n + 1 < len(starts) else len(lines)])}
        for n, (i, url) in enumerate(starts)
    ]


def _slug(heading: str) -> str:
    """The anchor of a heading as GitHub writes it: lower case, punctuation dropped, spaces to hyphens."""
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return re.sub(r" ", "-", text)


@functools.lru_cache(maxsize=8)
def _mirror_headings_cached(path: str, _mtime: int) -> dict[str, set[str]]:
    mirror = Path(path)
    try:
        mirror_text = mirror.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        print(f"llms_lint: could not read mirror {mirror}: {e}", file=sys.stderr)
        return {}
    pages = _parse_mirror(mirror_text) or []
    out: dict[str, set[str]] = {}
    for p in pages:
        s = set()
        for ln in p.get("text", "").splitlines():
            m = H_RE.match(ln)
            if m:
                s.add("#" + _slug(m.group(2)))
        out[p["url"].rstrip("/")] = s
    return out


def _anchor_unresolved(heads: dict[str, set[str]], src: str) -> bool:
    """True when `src`'s `#anchor` doesn't resolve to a heading slug the
    mirror actually has for that page. Shared by pass_facts and
    pass_vocabulary, which previously duplicated this three-line check with
    no mechanism to keep them in sync."""
    base, _, anchor = src.partition("#")
    page = heads.get(base.rstrip("/"))
    return page is not None and bool(anchor) and ("#" + anchor) not in page


def _no_mirror_finding(mirror: Path | None = None) -> Finding:
    reason = ("mirror unreadable" if mirror
              else "no mirror; pass --mirror")
    return Finding("P7", "R3", "na", f"anchor resolution N/A ({reason})")


def _lca_banner(text: str) -> bool:
    return bool(
        re.search(r"(?:generated by |by )llms-concept-abstractor v[0-9]", text[:HEAD_WINDOW])
    )


def _ldo_catalogue_digest(text: str) -> bool:
    return bool(
        re.search(
            r"<!-- generated by LDO editorial selection[^>]{0,300}"
            r"complete canonical full-view lines",
            text[:HEAD_WINDOW],
        )
    )


def _lca_catalogue(path: Path, text: str) -> bool:
    """Select grammar, never evidence credit. Both producer and manifest must agree."""
    if not _lca_banner(text):
        if path.name != "llms-small.txt" or not _ldo_catalogue_digest(text):
            return False
        try:
            if not _lca_banner((path.parent / "llms-full.txt").read_text(encoding="utf-8")):
                return False
        except OSError:
            return False
    try:
        manifest = json.loads((path.parent / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(manifest, dict) and manifest.get("kind") == "concept"


def _catalogue_records(path: Path) -> tuple[dict, dict, str]:
    """Read adjacent sidecars fresh; a marker alone cannot grant any exception."""
    try:
        rows = [
            json.loads(line)
            for line in (path.parent / "units.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        provenance_path = path.parent / "provenance.json"
        doc = (
            json.loads(provenance_path.read_text(encoding="utf-8"))
            if provenance_path.exists()
            else {"records": []}
        )
        records = doc["records"]
        if not isinstance(records, list):
            raise ValueError("provenance records must be a list")

        def keyed(items):
            out = {}
            for row in items:
                if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"]:
                    raise ValueError("sidecar row needs a canonical id")
                if not isinstance(row.get("text"), str):
                    raise ValueError("sidecar text must be a string")
                if row["id"] in out:
                    raise ValueError("duplicate canonical id in sidecar")
                if "facts_eligible" in row and type(row["facts_eligible"]) is not bool:
                    raise ValueError("facts_eligible must be a boolean")
                out[row["id"]] = row
            return out

        return keyed(rows), keyed(records), ""
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {}, {}, f"catalogue sidecars unavailable or malformed: {exc}"


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _bound_catalogue_unit(
    line: str, typ: str, body: str, src: str, context: tuple
) -> tuple[dict | None, str]:
    """Verify identity and immutable text, not the truth of opaque provenance."""
    fields = {}
    match = UNIT_RE.match(line)
    tail = line[match.end(3) :] if match else ""
    for field in tail.split(" · ")[1:]:
        key, sep, value = field.partition(": ")
        if sep:
            if key in fields:
                return None, f"duplicate catalogue field: {key}"
            fields[key] = value
    binding = ("provenance", "claim-id", "statement-sha256", "record-sha256")
    rows, records, error = context
    if not any(key in fields for key in binding):
        # A stripped binding must not turn a bound row into a legacy exception.
        # Placement exists on legacy rows too; match its actual producer boolean.
        if error:
            return (None, error) if "facts-eligible" in fields else (None, "")
        matches = []
        for row in rows.values():
            row_src = row.get("source_url")
            anchor = row.get("anchor") or ""
            if not isinstance(row_src, str) or not isinstance(anchor, str):
                continue
            if anchor and not row_src.endswith(anchor):
                row_src += anchor
            rendered = re.sub(r"\s+", " ", row["text"]).strip()
            untagged = re.sub(r"^(?:Misbelief|Myth|Controversy|Open question):\s*", "", body)
            if row.get("type") == typ and rendered in (body, untagged) and row_src == src:
                matches.append(row)
        if any("provenance" in row for row in matches):
            return None, "canonical unit is missing its rendered provenance binding"
        if "facts-eligible" not in fields:
            if any(row.get("facts_eligible", True) is False for row in matches):
                return None, "producer excluded unit is missing its facts-eligible flag"
            return (
                (None, "rendered unit absent from units.jsonl")
                if rows and not matches
                else (None, "")
            )
        if len(matches) == 1 and matches[0].get("facts_eligible", True) is False:
            return matches[0], ""
        return None, "unbound placement has no exact producer boolean in units.jsonl"
    if error:
        return None, error
    if any(key not in fields for key in binding) or fields["provenance"] != "provenance.json":
        return None, "incomplete or non-adjacent catalogue provenance binding"
    row = rows.get(fields["claim-id"])
    record = records.get(fields["claim-id"])
    if not row or not record:
        return None, "bound id missing from units.jsonl or provenance.json"
    try:
        bound = {key: row[key] for key in ("id", "text", "statement_sha256", "provenance")}
        if (
            not isinstance(row["text"], str)
            or not isinstance(row["provenance"], dict)
            or not row["provenance"]
        ):
            raise ValueError("bound text/provenance malformed")
        digest = _sha256(
            json.dumps(bound, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        )
        if any(record.get(key) != value for key, value in bound.items()):
            raise ValueError("units and provenance records differ")
        if (
            fields["statement-sha256"] != _sha256(row["text"])
            or row["statement_sha256"] != fields["statement-sha256"]
            or record.get("record_sha256") != digest
            or fields["record-sha256"] != digest
        ):
            raise ValueError("statement or record hash mismatch")
        canonical = row["provenance"].get("claim", row["provenance"])
        if isinstance(canonical, dict):
            if "text" in canonical and canonical["text"] != row["text"]:
                raise ValueError("canonical statement differs")
            for key in ("id", "canonical_claim_id"):
                if key in canonical and canonical[key] != row["id"]:
                    raise ValueError("canonical id differs")
        rendered = re.sub(r"\s+", " ", row["text"]).strip()
        if body != rendered:
            # Tags are presentation prefixes; the statement itself remains complete.
            body = re.sub(r"^(?:Misbelief|Myth|Controversy|Open question):\s*", "", body)
        if body != rendered:
            raise ValueError("rendered statement differs from immutable text")
        expected_src = row["source_url"]
        anchor = row.get("anchor") or ""
        if (
            not isinstance(expected_src, str)
            or not isinstance(anchor, str)
            or not isinstance(row.get("also", []), list)
            or any(not isinstance(item, str) for item in row.get("also", []))
        ):
            raise ValueError("bound source fields malformed")
        if anchor and not expected_src.endswith(anchor):
            expected_src += anchor
        if src != expected_src or row.get("type") != typ:
            raise ValueError("rendered source or type differs from bound unit")
        if fields.get("also", "") != ", ".join(row.get("also") or []):
            raise ValueError("rendered supporting sources differ from bound unit")
        eligible = row.get("facts_eligible", True)
        if type(eligible) is not bool:
            raise ValueError("facts_eligible must be a boolean")
        flag = fields.get("facts-eligible")
        if (flag is not None and flag != "false") or (flag == "false") != (eligible is False):
            raise ValueError("rendered facts-eligible flag differs from producer boolean")
        return row, ""
    except (KeyError, TypeError, ValueError) as exc:
        return None, str(exc)


def _local_provenance(src: str) -> bool:
    """A canonical existing local file is navigation, never external support."""
    try:
        parsed = urlsplit(src)
    except ValueError:
        return False
    if parsed.scheme != "file" or parsed.netloc or parsed.query:
        return False
    target = Path(unquote(parsed.path))
    try:
        return target.is_file() and target.resolve().as_uri() == src.split("#", 1)[0]
    except (OSError, ValueError):
        return False


def pass_facts(
    text: str,
    path: Path,
    mirror: Path | None,
    catalogue: bool = False,
    facts_only: bool = True,
    single: bool = False,
) -> list[Finding]:
    f = []
    lines = text.splitlines()
    units, bad_type, no_src, long_u, unresolved = [], [], [], [], []
    alt_units = []
    heads = _mirror_headings(mirror)
    page_urls: set[str] = set()
    context = _catalogue_records(path) if catalogue else ({}, {}, "")
    section = ""
    for i, ln in enumerate(lines, 1):
        if ln.startswith("## "):
            section = ln[3:].strip().casefold()
        if single and section in ("sitemap", "resources", "optional"):
            continue
        if ln.startswith("<http") and ln.endswith(">"):
            page_urls.add(ln[1:-1].rstrip("/"))
        if ALT_UNIT_RE.match(ln) and not re.match(r"^- \[[\w-]*\]\s", ln):
            alt_units.append(i)
            continue
        if not ln.startswith("- ["):
            continue
        m = UNIT_RE.match(ln)
        if not m:
            no_src.append(i)
            continue
        typ, body, src = m.groups()
        units.append(i)
        if typ not in UNIT_TYPES:
            bad_type.append(i)
        row, binding_error = (
            _bound_catalogue_unit(ln, typ, body, src, context) if catalogue else (None, "")
        )
        if binding_error:
            f.append(Finding("P7", "C6", "high", "invalid catalogue binding: " + binding_error, i))
        flag_fields = [
            part for part in ln[m.end(3) :].split(" · ")[1:] if part.startswith("facts-eligible:")
        ]
        excluded = bool(row and row.get("facts_eligible", True) is False)
        question = typ == "question" or body.startswith(("Open question:", "Controversy:"))
        if flag_fields and (flag_fields != ["facts-eligible: false"] or not excluded):
            f.append(
                Finding("P7", "C6", "high", "unverified or malformed facts-eligible placement", i)
            )
        actual_facts = facts_only or section == "facts"
        if actual_facts and (excluded or flag_fields or question):
            f.append(Finding("P7", "C6", "high", "non-factual unit in Facts output or section", i))
        local_ok = (
            catalogue and not actual_facts and (excluded or question) and _local_provenance(src)
        )
        if (src.startswith("file:") and not local_ok) or (
            not local_ok and not src.startswith(("http://", "https://", "/", "."))
        ):
            no_src.append(i)
        if (len(body) > UNIT_MAX_CHARS or _sentences(body) > UNIT_MAX_SENTENCES) and not (
            row and "provenance" in row
        ):
            long_u.append(i)
        if heads and _anchor_unresolved(heads, src):
            unresolved.append(i)
    empty_eligible_catalogue = (
        catalogue
        and facts_only
        and context[0]
        and not context[2]
        and all(
            row.get("facts_eligible", True) is False
            or row.get("section") in ("questions", "controversies")
            for row in context[0].values()
        )
    )
    if not units and not no_src and not alt_units and not empty_eligible_catalogue:
        return [Finding("P7", "C6", "high", "no unit lines found (`- [type] text — url#anchor`)")]
    if no_src:
        f.append(
            Finding(
                "P7", "C6", "high", f"{len(no_src)} unit line(s) without a source URL", no_src[0]
            )
        )
    if bad_type:
        f.append(
            Finding(
                "P7",
                "C6",
                "medium",
                f"{len(bad_type)} unit(s) with a type outside UNIT_TYPES",
                bad_type[0],
            )
        )
    if long_u and len(long_u) / max(1, len(units)) > LONG_UNIT_TOLERANCE:
        f.append(
            Finding(
                "P7",
                "C6",
                "medium",
                f"{len(long_u)} unit(s) longer than {UNIT_MAX_SENTENCES} sentences / "
                f"{UNIT_MAX_CHARS} chars",
                long_u[0],
            )
        )
    if unresolved:
        share = len(unresolved) / max(1, len(units))
        f.append(
            Finding(
                "P7",
                "R3",
                "high" if share > ANCHOR_UNRESOLVED_HIGH_SHARE else "medium",
                f"{len(unresolved)} anchor(s) do not resolve to a heading in the mirror",
                unresolved[0],
            )
        )
    idx = path.parent / "llms.txt"
    if idx.exists() and page_urls:
        try:
            idx_text = idx.read_text(encoding="utf-8", errors="replace")
        except OSError:
            idx_text = None
        if idx_text is not None:
            px = parse_index(idx_text)
            idx_urls = {re.sub(r"\.md$", "", e["url"]).rstrip("/") for e in px["entries"]}
            idx_urls |= {re.sub(r"\.html?\.md$", "", u) for u in idx_urls}
            gap = [u for u in idx_urls if u.startswith("http") and u not in page_urls]
            if idx_urls and len(gap) / len(idx_urls) > FACTS_COVERAGE_GAP_TOLERANCE:
                f.append(
                    Finding(
                        "P7",
                        "R7",
                        "medium",
                        f"{len(gap)}/{len(idx_urls)} indexed page(s) "
                        "have no units in the facts file",
                    )
                )
    if not heads:
        f.append(_no_mirror_finding(mirror))
    return f


# ---------------------------------------------------------------------------
# P7 vocabulary-file shape
# ---------------------------------------------------------------------------


def parse_vocab_line(ln: str, catalogue: bool = False) -> tuple[str, str, str] | None:
    """(term, definition, source) for a `- **term** …` line, else None.
    `source` is "" when the line carries no ` — url` field."""
    m = VOCAB_RE.match(ln)
    if not m:
        return None
    term, rest = m.group("term").strip(), m.group("rest")
    src = ""
    sm = (re.search(r"\s+—\s+(?P<src>file:///\S+)(?=\s+·\s+|$)", rest)
          if catalogue and " — file:///" in rest else VOCAB_SRC_RE.search(rest))
    if sm:
        src = sm.group("src")
        rest = rest[: sm.start()]
    definition = re.split(r"\s+·\s+", rest, maxsplit=1)[0].strip()
    return term, definition, src


def pass_vocabulary(text: str, mirror: Path | None, catalogue: bool = False) -> list[Finding]:
    """One term per line, each sourced, unique, and anchored in the mirror.
    Lines under `## Named, not yet defined` are plain `- term` bullets (no
    bold) and are not term lines."""
    f = []
    terms, no_src, long_d, unresolved = [], [], [], []
    term_keys: list[tuple[str, int]] = []
    heads = _mirror_headings(mirror)
    named_only = 0          # plain `- term` bullets under "Named, not yet defined"
    in_tail = False
    for i, ln in enumerate(text.splitlines(), 1):
        if ln.startswith("#"):
            in_tail = NAMED_TAIL_RE.match(ln) is not None
        if in_tail and ln.startswith("- ") and not ln.startswith("- **"):
            named_only += 1
        if not ln.startswith("- **"):
            continue
        parsed = parse_vocab_line(ln, catalogue)
        if parsed is None:
            no_src.append(i)
            continue
        term, definition, src = parsed
        terms.append(i)
        term_keys.append((" ".join(term.casefold().split()), i))
        if not src or (src.startswith("file:") and not _local_provenance(src)):
            no_src.append(i)
        if len(definition) > VOCAB_DEF_MAX:
            long_d.append(i)
        if heads and src and _anchor_unresolved(heads, src):
            unresolved.append(i)
    dupes = _duplicate_lines(term_keys)
    if not terms and not no_src:
        # A generated vocabulary whose terms are all still undefined is a valid
        # file with an empty `## Terms` — the gap is research, not shape.
        if named_only:
            return [
                Finding("P7", "C6", "medium",
                        f"no defined term lines yet — {named_only} term(s) named but undefined")
            ]
        return [
            Finding("P7", "C6", "high", "no term lines found (`- **term** — definition — url`)")
        ]
    if no_src:
        f.append(
            Finding(
                "P7", "C6", "high", f"{len(no_src)} term line(s) without a source URL", no_src[0]
            )
        )
    if dupes:
        f.append(
            Finding(
                "P7",
                "D4",
                "medium",
                f"{len(dupes)} duplicate canonical term(s) — merge or rename",
                dupes[0],
            )
        )
    if long_d:
        f.append(
            Finding(
                "P7",
                "C6",
                "medium",
                f"{len(long_d)} definition(s) longer than {VOCAB_DEF_MAX} chars",
                long_d[0],
            )
        )
    if unresolved:
        f.append(
            Finding(
                "P7",
                "R3",
                "medium",
                f"{len(unresolved)} anchor(s) do not resolve to a heading in the mirror",
                unresolved[0],
            )
        )
    if not heads:
        f.append(_no_mirror_finding(mirror))
    return f


# ---------------------------------------------------------------------------
# P16 llms file format v3: sitemap + single-file
# ---------------------------------------------------------------------------

ENTRY_RE = re.compile(r"^[-*]\s+(?P<target>.+?)(?:\s+—\s+(?P<desc>.*\S))?\s*$")


def parse_sections(text: str) -> dict:
    """Walk H1/H2/H3 headings outside code fences. Returns `h1` [(line, text)],
    `h2` {lower name: line}, and `items` {lower H2 name: [{line, h3, target, desc, raw}]}
    for every `- ` list line (`h3` is the lower-cased H3 it sits under, else "")
    plus `prose` {lower H2 name: [(line, raw)]} for non-list, non-heading text lines."""
    out: dict = {"h1": [], "h2": {}, "items": {}, "prose": {}}
    h2 = h3 = None
    in_fence = False
    for i, ln in enumerate(text.splitlines(), 1):
        if FENCE_RE.match(ln):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = H_RE.match(ln)
        if m:
            lvl = len(m.group(1))
            if lvl == 1:
                out["h1"].append((i, m.group(2)))
            elif lvl == 2:
                h2, h3 = m.group(2).strip().lower(), ""
                out["h2"].setdefault(h2, i)
                out["items"].setdefault(h2, [])
                out["prose"].setdefault(h2, [])
            else:
                h3 = m.group(2).strip().lower()
            continue
        if h2 is None or not ln.strip() or ln.lstrip().startswith("<!--"):
            continue
        em = ENTRY_RE.match(ln) if ln.startswith(("- ", "* ")) else None
        if em:
            out["items"][h2].append(
                {
                    "line": i,
                    "h3": h3,
                    "target": em.group("target").strip(),
                    "desc": (em.group("desc") or "").strip(),
                    "raw": ln,
                }
            )
        else:
            out["prose"][h2].append((i, ln))
    return out


def _entry_lines(sec: dict, names: tuple[str, ...]) -> list[dict]:
    return [e for n in names for e in sec["items"].get(n, [])]


def _check_resources(sec: dict) -> list[Finding]:
    """The `## Resources` section (llms file format v3, section 4): optional H3
    subsections from a fixed list, each entry `- <target> — <why>`; Related files
    point at absolute paths."""
    f: list[Finding] = []
    if "resources" not in sec["h2"]:
        return f
    items = sec["items"].get("resources", [])
    bad_h3 = sorted({e["h3"] for e in items if e["h3"] and e["h3"] not in RESOURCE_SUBSECTIONS})
    if bad_h3:
        f.append(
            Finding(
                "P16",
                "M5",
                "low",
                "unknown `## Resources` subsection(s): "
                + ", ".join(bad_h3[:5])
                + f" (use: {', '.join(RESOURCE_SUBSECTIONS)})",
                sec["h2"]["resources"],
            )
        )
    nodesc = [e for e in items if not e["desc"]]
    if nodesc:
        f.append(
            Finding(
                "P16",
                "M5",
                "low",
                f"{len(nodesc)} `## Resources` entr(y/ies) without the `- <target> — <why>` "
                "description",
                nodesc[0]["line"],
            )
        )
    prose = sec["prose"].get("resources", [])
    if prose:
        f.append(
            Finding(
                "P16",
                "M5",
                "low",
                f"{len(prose)} prose line(s) in `## Resources` (only `- ` entries belong there)",
                prose[0][0],
            )
        )
    rel = [
        e
        for e in items
        if e["h3"] == "related files"
        and not e["target"].strip("`").startswith(("/", "~"))
        and "://" not in e["target"]
    ]
    if rel:
        f.append(
            Finding(
                "P16",
                "M5",
                "low",
                f"{len(rel)} `Related files` target(s) are not absolute paths: "
                + ", ".join(e["target"] for e in rel[:3]),
                rel[0]["line"],
            )
        )
    return f


def pass_sitemap(text: str, name: str = "llms-sitemap.txt") -> list[Finding]:
    """llms-sitemap.txt: `Kind:` + `Entries:` header, every page/file listed under
    `## Pages` / `## Files`, then `## Resources`. `llms-filemap.txt` is the legacy
    alias: it gets the rename finding only, because its per-file card layout
    predates the sitemap grammar."""
    if name.lower().startswith("llms-filemap"):
        return [
            Finding(
                "P16",
                "M0",
                "low",
                "legacy llms-filemap.txt: rename to llms-sitemap.txt "
                "(llms file format v3; regenerate with --refresh)",
                1,
            )
        ]
    f: list[Finding] = []
    sec = parse_sections(text)
    if len(sec["h1"]) != 1:
        f.append(Finding("P16", "M1", "medium", f"{len(sec['h1'])} H1 headings (need exactly one)"))
    head = "\n".join(ln for ln in text[:HEAD_WINDOW].splitlines() if ln.startswith(">"))
    km = re.search(r"\bKind:\s*([A-Za-z]+)", head)
    em = re.search(r"\bEntries:\s*(\d[\d,]*)", head)
    kind = km.group(1).lower() if km else ""
    if kind not in SITEMAP_KINDS:
        f.append(
            Finding(
                "P16",
                "M1",
                "medium",
                "header lacks `Kind: website | repo | store`"
                if not km
                else f"`Kind: {km.group(1)}` is not website, repo or store",
                1,
            )
        )
    names = ("pages", "files")
    present = [n for n in names if n in sec["h2"]]
    if not present:
        f.append(Finding("P16", "M2", "high", "no `## Pages` or `## Files` section"))
    elif kind == "website" and "pages" not in present:
        f.append(Finding("P16", "M2", "low", "Kind: website lists `## Files`; use `## Pages`"))
    elif kind in ("repo", "store") and "files" not in present:
        f.append(Finding("P16", "M2", "low", f"Kind: {kind} lists `## Pages`; use `## Files`"))
    entries = _entry_lines(sec, names)
    if em is None:
        f.append(
            Finding(
                "P16",
                "M3",
                "high",
                f"header lacks `Entries: <N>` ({len(entries)} entry line(s) listed)",
                1,
            )
        )
    else:
        n = int(em.group(1).replace(",", ""))
        if n != len(entries):
            f.append(
                Finding(
                    "P16",
                    "M3",
                    "medium",
                    f"`Entries: {n}` but {len(entries)} entry line(s) under ## Pages/## Files",
                    1,
                )
            )
    if kind == "website":
        non_url = [e for e in entries if not re.match(r"https?://", e["target"])]
        if non_url:
            f.append(
                Finding(
                    "P16",
                    "M4",
                    "low",
                    f"{len(non_url)} website entr(y/ies) whose target is not an http(s) URL",
                    non_url[0]["line"],
                )
            )
    dupes = _duplicate_lines((e["target"], e["line"]) for e in entries)
    if dupes:
        f.append(Finding("P16", "M4", "low", f"{len(dupes)} duplicate sitemap target(s)", dupes[0]))
    if "resources" not in sec["h2"]:
        f.append(Finding("P16", "M5", "medium", "no `## Resources` section"))
    f += _check_resources(sec)
    return f


def pass_single(text: str, path: Path) -> list[Finding]:
    """A single-file llms.txt: at most 32,000 bytes, `## Facts` + `## Sitemap` +
    `## Resources`, at most 200 sitemap entries, and no sibling llms-*.txt files."""
    f: list[Finding] = []
    n = len(text.encode("utf-8"))
    if n > SINGLE_MAX_BYTES:
        f.append(
            Finding(
                "P16",
                "O1",
                "high",
                f"single-file llms.txt is {n:,} bytes (> {SINGLE_MAX_BYTES:,}); write a family",
            )
        )
    sec = parse_sections(text)
    if len(sec["h1"]) != 1:
        f.append(Finding("P16", "O2", "medium", f"{len(sec['h1'])} H1 headings (need exactly one)"))
    missing = [t for t in ("Facts", "Sitemap", "Resources") if t.lower() not in sec["h2"]]
    if missing:
        f.append(
            Finding(
                "P16",
                "O3",
                "high",
                "single-file llms.txt lacks required section(s): "
                + ", ".join(f"`## {t}`" for t in missing),
            )
        )
    entries = sec["items"].get("sitemap", [])
    if "sitemap" in sec["h2"] and not entries:
        f.append(
            Finding("P16", "O3", "medium", "`## Sitemap` lists no entries", sec["h2"]["sitemap"])
        )
    if len(entries) > SINGLE_MAX_ENTRIES:
        f.append(
            Finding(
                "P16",
                "O4",
                "medium",
                f"sitemap has {len(entries)} entries (> {SINGLE_MAX_ENTRIES}); write a family",
                sec["h2"]["sitemap"],
            )
        )
    if "facts" in sec["h2"] and not sec["items"].get("facts"):
        f.append(Finding("P16", "O3", "medium", "`## Facts` lists no claims", sec["h2"]["facts"]))
    d = path.parent
    sibs = sorted(q.name for q in d.glob("llms-*.txt") if q.name != path.name) if d.is_dir() else []
    if sibs:
        f.append(
            Finding(
                "P16",
                "O5",
                "medium",
                "sibling llms-*.txt file(s) beside a single-file llms.txt: " + ", ".join(sibs[:5]),
            )
        )
    for entry in sec["items"].get("facts", []):
        raw = entry["raw"]
        if (re.search(r"(?:^| · )facts-eligible:", raw)
                or re.match(
                    r"^- (?:\[question\]|(?:\[[\w-]+\] )?(?:Open question|Controversy):)", raw
                )):
            f.append(Finding(
                "P7", "C6", "high", "non-factual unit in Facts section", entry["line"]
            ))
    f += _check_resources(sec)
    return f


def pass_sitemap_link(px: dict, path: Path) -> list[Finding]:
    """A family `llms.txt` with an `llms-sitemap.txt` beside it must link it."""
    if path.name != "llms.txt" or not (path.parent / "llms-sitemap.txt").exists():
        return []
    linked = any(
        e["url"].split("#")[0].rsplit("/", 1)[-1] == "llms-sitemap.txt" for e in px["entries"]
    )
    if linked:
        return []
    return [
        Finding(
            "P16",
            "M6",
            "medium",
            "llms-sitemap.txt exists beside this index but the index does not link it "
            "(add `- [Sitemap](llms-sitemap.txt): every page ...`)",
        )
    ]


# ---------------------------------------------------------------------------
# P9 trust
# ---------------------------------------------------------------------------


def pass_trust(text: str, kind: str, third_party: bool) -> list[Finding]:
    f = []
    head = text[:HEAD_WINDOW]
    # sitemap / single files (format v3) carry provenance in the header blockquote
    v3_banner = kind in ("sitemap", "single") and re.search(r"^>.*\bGenerated:", head, re.M)
    if not BANNER_RE.search(head) and not v3_banner:
        f.append(
            Finding(
                "P9",
                "P1",
                "medium",
                "no provenance banner (generator / generated date / verified-as-of)",
                1,
                fixable=False,
            )
        )
    if third_party and kind in ("full", "small") and not INTERNAL_MARK_RE.search(head):
        f.append(
            Finding(
                "P9",
                "P3",
                "high",
                "third-party full text without an `<!-- internal -->` marker (republication)",
                1,
                # not fixable: inserting a rights marker asserts a fact about
                # licensing that only a human can verify — apply_fixes() has
                # no code path for this attr, so it stays unfixed by design.
                fixable=False,
            )
        )
    in_fence = False
    pem_open = False
    lines = text.splitlines()
    for i, ln in enumerate(lines, 1):
        if FENCE_RE.match(ln):
            in_fence = not in_fence
        if SECRET_GATE_RE.search(ln) and any(r.search(ln) for r in SECRET_RES):
            if _placeholder_secret(ln):
                f.append(Finding("P9", "P5", "low", "placeholder credential in an example", i))
            else:
                f.append(Finding("P9", "P5", "high", "secret/credential pattern in text", i))
        # A PEM header alone carries no key; docs print it constantly. Only a
        # base64 body line right after it is key material.
        if PEM_HEADER_RE.search(ln):
            pem_open = True
            f.append(Finding("P9", "P5", "low", "PEM private-key header (no key material)", i))
        elif pem_open and ln.strip():
            pem_open = False
            if PEM_BODY_RE.match(ln.strip()):
                if _EXAMPLE_RE.search(_heading_above(lines, i)):
                    f.append(
                        Finding(
                            "P9", "P5", "low", "example/sample key material (published as such)", i
                        )
                    )
                else:
                    f.append(
                        Finding("P9", "P5", "high", "private key material after a PEM header", i)
                    )
        # Docs about prompt injection quote the very phrases a steering file
        # would use; a hit inside a code fence, a table row, or a quoted /
        # backticked span is evidence, not steering. Prose hits are candidates
        # the model pass (P9) confirms before they count as High.
        m = (
            None
            if in_fence or ln.lstrip().startswith(("|", ">")) or not STEER_GATE_RE.search(ln)
            else _steer_hit(ln)
        )
        if m is not None and not _in_quotes(ln, m.start()):
            f.append(
                Finding(
                    "P9",
                    "P4",
                    "medium",
                    "possible instruction aimed at the reading model — model confirms (P9)",
                    i,
                )
            )
    return f


_PLACEHOLDER_RE = re.compile(
    r"(\.\.\.|xxx|your[-_ ]|example|placeholder|1234567890|abcdef|AbCd|<[^>]+>|REDACTED|\*{3,})",
    re.I,
)


def _placeholder_secret(line: str) -> bool:
    return bool(_PLACEHOLDER_RE.search(line))


_EXAMPLE_RE = re.compile(r"\b(example|sample|test|dummy|placeholder)\b", re.I)


def _heading_above(lines: list[str], line_no: int, window: int = HEADING_LOOKBACK_LINES) -> str:
    """Nearest markdown heading above `line_no` (1-based) in an already-split
    `lines` list, within `window` lines. Takes the split text, not the raw
    string — re-splitting per call from inside pass_trust's per-line loop
    made this O(k·n) in the number of PEM blocks on a large file."""
    for j in range(line_no - 2, max(-1, line_no - 2 - window), -1):
        m = H_RE.match(lines[j])
        if m:
            return m.group(2)
    return ""


def _steer_hit(line: str):
    for r in STEER_RES:
        m = r.search(line)
        if m:
            return m
    return None


_APOSTROPHE_QUOTE_RE = re.compile(r"(?<!\w)'|'(?!\w)")  # a `'` not glued to a contraction


def _in_quotes(line: str, pos: int) -> bool:
    """True when `pos` sits inside an open \", ' or ` span on the line.

    A `'` between two word characters ("don't", "shouldn't") is a contraction,
    not a quote delimiter — counting it toward the parity check let a single
    contraction anywhere earlier on the line silently suppress a real steering
    match later on the same line."""
    before = line[:pos]
    quote_parity_odd = any(before.count(q) % 2 == 1 for q in ('"', "`"))
    apostrophe_parity_odd = len(_APOSTROPHE_QUOTE_RE.findall(before)) % 2 == 1
    return quote_parity_odd or apostrophe_parity_odd


# ---------------------------------------------------------------------------
# P14 hygiene
# ---------------------------------------------------------------------------


def pass_hygiene(raw: bytes) -> tuple[list[Finding], bytes]:
    f = []
    fixed = raw
    if raw.startswith(b"\xef\xbb\xbf"):
        f.append(Finding("P14", "H1", "hygiene", "UTF-8 BOM", 1, True))
        fixed = fixed[3:]
    if b"\r\n" in fixed:
        f.append(Finding("P14", "H1", "hygiene", "CRLF line endings", 1, True))
        fixed = fixed.replace(b"\r\n", b"\n")
    try:
        text = fixed.decode("utf-8")
    except UnicodeDecodeError as e:
        return [Finding("P14", "H1", "high", f"not valid UTF-8 at byte {e.start}")], raw
    lines = text.split("\n")
    out = []
    tabs = trail = badurl = 0
    for i, ln in enumerate(lines, 1):
        if ln.lstrip().startswith(("- ", "* ")) and "\t" in ln:
            tabs += 1
            ln = ln.replace("\t", " ")
        if ln != ln.rstrip():
            trail += 1
            ln = ln.rstrip()
        m = LINK_RE.match(ln)
        if m and BAD_URL_CHARS.search(m.group(2)):
            badurl += 1
            f.append(Finding("P14", "H1", "high", "smart quote / zero-width char inside a URL", i))
        out.append(ln)
    if tabs:
        f.append(Finding("P14", "H1", "hygiene", f"{tabs} list line(s) with tabs", 0, True))
    if trail:
        f.append(
            Finding("P14", "H1", "hygiene", f"{trail} line(s) with trailing whitespace", 0, True)
        )
    text2 = "\n".join(out).rstrip("\n") + "\n"
    if not text.endswith("\n") or text.endswith("\n\n"):
        f.append(Finding("P14", "H1", "hygiene", "file must end with exactly one newline", 0, True))
    return f, text2.encode("utf-8")


# ---------------------------------------------------------------------------
# safe fixes
# ---------------------------------------------------------------------------


def apply_fixes(text: str, kind: str, grammar: str) -> tuple[str, set[str]]:
    """(new_text, applied_attrs). `applied_attrs` names exactly which
    finding attrs this call actually rewrote — `check()` marks a `fixable`
    finding as `fixed` only when its attr is in this set, never on the mere
    presence of `fixable=True`. Before this, every fixable finding was
    stamped fixed unconditionally: a High third-party-marker finding (P3,
    which this function has no code path for) or a non-mintlify grammar
    banner (C1, only handled when grammar == "mintlify") came back `fixed:
    true` with the file byte-for-byte unchanged, silently passing a CI gate
    that should have failed."""
    lines = text.split("\n")
    applied: set[str] = set()
    if kind in ("index", "family"):
        # bare URL -> link line
        for i, ln in enumerate(lines):
            m = BARE_URL_RE.match(ln)
            if m and not LINK_RE.match(ln):
                url = m.group(1)
                name = url.rstrip("/").rsplit("/", 1)[-1] or url
                lines[i] = f"- [{name}]({url})"
                applied.add("I5")
        # ## Optional last
        text = "\n".join(lines)
        parts = re.split(r"(?m)^(?=## )", text)
        head, secs = parts[0], parts[1:]
        opt = [s for s in secs if s.lower().startswith("## optional")]
        rest = [s for s in secs if not s.lower().startswith("## optional")]
        if opt and secs[-1] is not opt[0]:
            text = (
                head
                + "".join(s if s.endswith("\n\n") else s.rstrip("\n") + "\n\n" for s in rest)
                + opt[0]
            )
            applied.add("N4")
        return text.rstrip("\n") + "\n", applied
    if kind in ("full", "small"):
        kept = [ln for ln in lines if not any(r.search(ln) for r in RESIDUE_RES)]
        if len(kept) != len(lines):
            applied.add("C3")
        text = "\n".join(kept)
        if grammar == "mintlify" and not BANNER_RE.search(text[:HEAD_WINDOW]):
            text = (
                "<!-- llms-full grammar: mintlify — per page: '# Title' / 'Source: <url>' / "
                "blank / body -->\n\n" + text
            )
            applied.add("C1")
        return text.rstrip("\n") + "\n", applied
    return text, applied


# ---------------------------------------------------------------------------
# driver
# ---------------------------------------------------------------------------


def check(
    path: Path,
    kind: str | None = None,
    check_links: bool = False,
    mirror: Path | None = None,
    third_party: bool = False,
    fix: bool = False,
) -> dict:
    """Run every deterministic pass on `path`. The returned dict always has
    the same shape — `file`, `kind`, `grammar`, `findings`, `counts` — on
    every path including the unknown-kind and oversized-input early returns;
    a caller reading `res["counts"]` must never see a KeyError."""
    size = path.stat().st_size
    if size > MAX_INPUT_BYTES:
        findings = [
            Finding(
                "P5",
                "S1",
                "high",
                f"{size:,} bytes exceeds the {MAX_INPUT_BYTES:,}-byte lint limit; "
                "split the export before linting",
            )
        ]
        return {
            "file": str(path),
            "kind": "unknown",
            "grammar": "none",
            "findings": findings,
            "counts": _counts(findings),
        }
    raw = path.read_bytes()
    hyg, fixed_bytes = pass_hygiene(raw)
    try:
        fixed_bytes.decode("utf-8")
        valid_utf8 = True
    except UnicodeDecodeError:
        valid_utf8 = False
    text = fixed_bytes.decode("utf-8", errors="replace")
    blocks = None
    det_kind, grammar = detect_kind(text, path.name)
    catalogue = _lca_catalogue(path, text)
    findings: list[Finding] = list(hyg)
    if kind and kind != det_kind and det_kind != "unknown":
        findings.append(
            Finding("P0", "I6", "medium", f"--kind {kind} but the file parses as {det_kind}")
        )
    kind = kind or det_kind
    name = path.name.lower()
    if name == "llms.txt" and det_kind in ("full", "small"):
        findings.append(
            Finding(
                "P0",
                "I6",
                "high",
                "llms.txt contains page bodies — it is a full file, not an index",
            )
        )
    if kind == "unknown":
        findings.append(
            Finding("P0", "I6", "high", "cannot tell what kind of llms file this is (pass --kind)")
        )
        return {
            "file": str(path),
            "kind": kind,
            "grammar": grammar,
            "findings": findings,
            "counts": _counts(findings),
        }
    if kind in ("index", "family"):
        px = parse_index(text)
        findings += pass_structure(px, kind)
        findings += pass_links(px, kind, text, check_links, path.parent)
        findings += pass_descriptions(px, kind)
        findings += pass_sitemap_link(px, path)
    elif kind == "sitemap":
        findings += pass_sitemap(text, path.name)
    elif kind == "single":
        findings += pass_single(text, path)
        if catalogue:
            findings += pass_facts(
                text, path, mirror, catalogue=True, facts_only=False, single=True
            )
    elif kind in ("full", "small") and catalogue:
        findings += pass_facts(text, path, mirror, catalogue=True, facts_only=False)
    elif kind in ("full", "small"):
        if blocks is None:
            blocks = split_llms_full(text)
        findings += pass_full(text, grammar, blocks)
    elif kind == "facts":
        facts_only = not (catalogue and name.startswith(("llms-full", "llms-small")))
        findings += pass_facts(text, path, mirror, catalogue=catalogue, facts_only=facts_only)
    elif kind == "vocabulary":
        findings += pass_vocabulary(text, mirror, catalogue=catalogue)
    findings += pass_size(path, kind, text, catalogue=catalogue)
    findings += pass_trust(text, kind, third_party)
    if fix:
        if not valid_utf8:
            # Encoding a `errors="replace"`-decoded string back to UTF-8 would
            # permanently swap every invalid byte for U+FFFD — irreversible
            # data loss with no backup. Refuse and say so rather than write.
            findings.append(
                Finding(
                    "P14",
                    "H1",
                    "high",
                    "refusing --fix: source is not valid UTF-8 "
                    "(fixing would silently replace invalid bytes with U+FFFD)",
                )
            )
        else:
            fix_kind = "facts" if catalogue and kind in ("full", "small") else kind
            new_text, applied = apply_fixes(text, fix_kind, grammar)
            new_bytes = new_text.encode("utf-8")
            if fixed_bytes != raw:  # pass_hygiene's BOM/CRLF/whitespace/EOL fixes
                applied = applied | {"H1"}
            if new_bytes != raw:
                tmp = path.with_name(path.name + ".tmp")
                tmp.write_bytes(new_bytes)
                os.replace(tmp, path)
                print(
                    f"llms_lint: rewrote {path} ({len(raw):,} -> {len(new_bytes):,} bytes; "
                    f"applied {sorted(applied)})",
                    file=sys.stderr,
                )
            for x in findings:
                if x["fixable"] and x["attr"] in applied:
                    x["fixed"] = True
    return {
        "file": str(path),
        "kind": kind,
        "grammar": grammar,
        "findings": findings,
        "counts": _counts(findings),
    }


def _counts(findings) -> dict:
    c = {"high": 0, "medium": 0, "low": 0, "hygiene": 0, "na": 0}
    for x in findings:
        c[x["severity"]] = c.get(x["severity"], 0) + 1
    return c


def _report(res: dict) -> str:
    out = [f"{res['file']}: kind={res['kind']} grammar={res['grammar']}"]
    order = {"high": 0, "medium": 1, "low": 2, "hygiene": 3, "na": 4}
    for x in sorted(res["findings"], key=lambda x: (order.get(x["severity"], 9), x["line"])):
        tag = " [fixed]" if x.get("fixed") else (" [fixable]" if x["fixable"] else "")
        loc = f":{x['line']}" if x["line"] else ""
        out.append(f"  {x['severity']:<7} {x['pass']:<3} {x['attr']:<3}{loc:<7} {x['msg']}{tag}")
    c = res.get("counts") or _counts(res["findings"])
    out.append("  " + " ".join(f"{k}={v}" for k, v in c.items()))
    return "\n".join(out)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("detect", help="print kind and grammar")
    d.add_argument("file")
    c = sub.add_parser("check", help="run every deterministic pass")
    c.add_argument("file", nargs="+")
    c.add_argument("--kind", choices=SELECTABLE_KINDS)
    c.add_argument("--check-links", action="store_true")
    c.add_argument("--fix", action="store_true")
    c.add_argument("--json", action="store_true")
    c.add_argument(
        "--mirror", help="banner mirror for anchor resolution (facts / vocabulary files)"
    )
    c.add_argument(
        "--third-party",
        action="store_true",
        help="source host is not ours (rights marker required)",
    )
    h = sub.add_parser("hygiene", help="byte hygiene only")
    h.add_argument("file")
    h.add_argument("--fix", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "detect":
        path = Path(a.file)
        # Hygiene-normalize before detecting, same as check() does — an
        # un-normalized BOM can make a link-free, H1-only index misclassify
        # as "unknown" here while check() (which always normalizes first)
        # correctly calls it "index" on the identical bytes.
        _, fixed_bytes = pass_hygiene(path.read_bytes())
        text = fixed_bytes.decode("utf-8", errors="replace")
        kind, grammar = detect_kind(text, path.name)
        print(json.dumps({"file": str(path), "kind": kind, "grammar": grammar}))
        return 0
    if a.cmd == "hygiene":
        path = Path(a.file)
        f, fixed = pass_hygiene(path.read_bytes())
        if a.fix:
            path.write_bytes(fixed)
        print(_report({"file": str(path), "kind": "-", "grammar": "-", "findings": f}))
        return 1 if any(x["severity"] == "high" for x in f) else 0
    rc = 0
    results = []
    for fp in a.file:
        path = Path(fp)
        if path.is_dir():
            depth0 = path.glob("llms*.txt")
            # sections of a split index/family/facts/full/small/vocabulary
            # export, at any depth — previously only literal `llms.txt`
            # siblings were matched below depth 0, so a split facts/full/
            # small/vocabulary file never got linted at all.
            deeper = path.rglob("*/llms*.txt")
            seen_resolved: set[Path] = set()
            files = []
            for q in sorted(
                {*depth0, *deeper},
                key=lambda q: (len(q.relative_to(path).parts), q.name != "llms.txt", str(q)),
            ):
                rq = q.resolve()
                if rq not in seen_resolved:
                    seen_resolved.add(rq)
                    files.append(q)
        else:
            files = [path]
        for f_ in files:
            try:
                res = check(
                    f_,
                    a.kind,
                    a.check_links,
                    Path(a.mirror) if a.mirror else None,
                    a.third_party,
                    a.fix,
                )
            except OSError as exc:
                # A single unreadable file (permissions, deleted mid-walk, a
                # broken symlink) previously aborted the whole batch with a
                # raw traceback and no partial output — now it's one High
                # finding for that file and the rest of the batch still runs.
                unreadable = [Finding("P0", "H1", "high", f"unreadable: {exc}")]
                res = {
                    "file": str(f_),
                    "kind": "unknown",
                    "grammar": "none",
                    "findings": unreadable,
                    "counts": _counts(unreadable),
                }
                print(f"llms_lint: {f_}: {exc}", file=sys.stderr)
            results.append(res)
            if any(x["severity"] == "high" and not x.get("fixed") for x in res["findings"]):
                rc = 1
    if a.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        print("\n".join(_report(r) for r in results))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
