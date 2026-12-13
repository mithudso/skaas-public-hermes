#!/usr/bin/env python3
"""
document_critique_offline.py — zero-token document optimizer.

Companion to the token-costing document-critique/ddo skill: mechanical prose
cleanup (AI-ism sweep, filler removal, whitespace, secret/PII redaction) plus
markdown-structure checks (heading hierarchy, broken relative links,
malformed tables, paragraph-length uniformity) that don't need a model's
judgment. Flags everything that does (fact-checking, argument structure,
voice) for the real skill to handle.

Usage:
  document_critique_offline.py [FILE]
  document_critique_offline.py FILE --report
  document_critique_offline.py FILE --json
  document_critique_offline.py FILE --diff
"""

import argparse
import difflib
import json
import os
import re
import sys

from text_heuristics import (
    EMPTY_QUANTIFIERS,
    HEDGE_WORDS,
    VAGUE_VERBS,
    bullet_density,
    collapse_duplicate_words,
    count_banned_term_flags,
    count_em_dashes,
    count_occurrences,
    count_syllables,  # re-exported for tests
    fix_fillers_and_banned_terms,
    fix_openers_closers,
    flesch_kincaid_grade,
    mask_fences,
    normalize_whitespace,
    redact_secrets,
    token_estimate,
    word_count,
)

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$", re.MULTILINE)
LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")
TABLE_ROW_RE = re.compile(r"^\s*\|(.+)\|\s*$")


def optimize(text, redact=True):
    secret_counts = {}
    if redact:
        text, secret_counts = redact_secrets(text)
    step = fix_openers_closers(text)
    step = fix_fillers_and_banned_terms(step)
    step = collapse_duplicate_words(step)
    step = normalize_whitespace(step)
    return step, secret_counts


def check_heading_hierarchy(text):
    text = mask_fences(text)
    headings = [(len(m.group(1)), m.group(2).strip()) for m in HEADING_RE.finditer(text)]
    skips = []
    prev_level = 0
    for level, title in headings:
        if prev_level and level > prev_level + 1:
            skips.append(f"H{prev_level} -> H{level} ({title!r})")
        prev_level = level
    seen, dupes = {}, []
    for _, title in headings:
        key = title.lower()
        seen[key] = seen.get(key, 0) + 1
    dupes = [t for t, n in seen.items() if n > 1]
    return skips, dupes


def check_broken_links(text, base_dir):
    text = mask_fences(text)
    broken = []
    for m in LINK_RE.finditer(text):
        target = m.group(2).split(" ", 1)[0].strip()
        if not target or target.startswith(("http://", "https://", "mailto:", "#", "//")):
            continue
        path = target.split("#", 1)[0]
        if not path:
            continue
        if base_dir is None:
            continue
        if not os.path.exists(os.path.join(base_dir, path)):
            broken.append(target)
    return broken


def check_malformed_tables(text):
    text = mask_fences(text)
    problems = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        m = TABLE_ROW_RE.match(lines[i])
        if m and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            header_cells = len(m.group(1).split("|"))
            j = i + 2
            while j < len(lines) and TABLE_ROW_RE.match(lines[j]):
                cells = len(TABLE_ROW_RE.match(lines[j]).group(1).split("|"))
                if cells != header_cells:
                    problems.append(f"line {j + 1}: {cells} cells, header has {header_cells}")
                j += 1
            i = j
        else:
            i += 1
    return problems


def check_paragraph_uniformity(text):
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip() and not p.strip().startswith("#")]
    if len(paras) < 3:
        return False
    lengths = [len(p.split()) for p in paras]
    mean = sum(lengths) / len(lengths)
    if mean == 0:
        return False
    return all(abs(l - mean) <= 0.2 * mean for l in lengths)


def compute_flags(optimized_text, base_dir):
    flags = []
    masked = mask_fences(optimized_text)
    words = word_count(masked)

    skips, dupes = check_heading_hierarchy(masked)
    if skips:
        flags.append({
            "category": "structure", "severity": "medium",
            "finding": f"{len(skips)} heading level skip(s)",
            "detail": skips,
        })
    if dupes:
        flags.append({
            "category": "structure", "severity": "low",
            "finding": f"{len(dupes)} duplicate heading(s)",
            "detail": dupes,
        })

    broken = check_broken_links(masked, base_dir)
    if broken:
        flags.append({
            "category": "links", "severity": "high",
            "finding": f"{len(broken)} relative link(s) point to a missing file",
            "detail": broken,
        })

    table_problems = check_malformed_tables(masked)
    if table_problems:
        flags.append({
            "category": "structure", "severity": "medium",
            "finding": f"{len(table_problems)} malformed table row(s)",
            "detail": table_problems,
        })

    banned_hits = count_banned_term_flags(masked)
    if banned_hits:
        flags.append({
            "category": "ai-ism", "severity": "low",
            "finding": "context-dependent AI-ism terms present (not auto-replaced)",
            "detail": banned_hits,
        })

    hedge_count = count_occurrences(masked, HEDGE_WORDS)
    if hedge_count > 3 * (words / 500):
        flags.append({
            "category": "voice", "severity": "medium",
            "finding": f"hedge-adverb density high ({hedge_count} in {words} words)",
            "detail": "collapse into one explicit uncertainty statement or cut",
        })

    eq_count = count_occurrences(masked, EMPTY_QUANTIFIERS)
    if eq_count:
        flags.append({
            "category": "voice", "severity": "low",
            "finding": f"{eq_count} empty quantifier(s) (various/numerous/several/many)",
            "detail": "replace with a count or a named example",
        })

    vague_count = count_occurrences(masked, VAGUE_VERBS)
    if vague_count:
        flags.append({
            "category": "voice", "severity": "low",
            "finding": f"{vague_count} vague verb(s) (handle/deal with/work on/address)",
            "detail": "state the concrete action expected",
        })

    em_dashes = count_em_dashes(masked)
    if em_dashes and em_dashes > 1 * (words / 100):
        flags.append({
            "category": "voice", "severity": "low",
            "finding": f"em-dash density high ({em_dashes} in {words} words)",
            "detail": "recast with commas/periods, or use fewer",
        })

    density = bullet_density(masked)
    if density > 0.4:
        flags.append({
            "category": "structure", "severity": "low",
            "finding": f"bullet density high ({density:.0%} of lines)",
            "detail": "flatten to prose where items aren't genuinely enumerable",
        })

    if check_paragraph_uniformity(masked):
        flags.append({
            "category": "voice", "severity": "low",
            "finding": "every paragraph within 20% of mean length",
            "detail": "suspicious uniformity — vary rhythm intentionally",
        })

    long_sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", masked)
                      if len(s.split()) > 40]
    if long_sentences:
        flags.append({
            "category": "readability", "severity": "medium",
            "finding": f"{len(long_sentences)} sentence(s) over 40 words",
            "detail": [s[:60] + "..." for s in long_sentences[:3]],
        })

    grade = flesch_kincaid_grade(masked)
    if grade is not None and grade >= 14:
        flags.append({
            "category": "readability", "severity": "low",
            "finding": f"Flesch-Kincaid grade level ~{grade:.1f} (dense/technical prose)",
            "detail": "Heuristic only — domain jargon inflates this score. Verify long/complex sentences are load-bearing, not just habit.",
        })

    lines = [ln.strip().lower() for ln in masked.splitlines() if ln.strip()]
    seen, dupe_lines = set(), set()
    for ln in lines:
        if len(ln) > 15:
            if ln in seen:
                dupe_lines.add(ln)
            seen.add(ln)
    if dupe_lines:
        flags.append({
            "category": "duplication", "severity": "medium",
            "finding": f"{len(dupe_lines)} near-duplicate line(s)",
            "detail": [d[:60] + "..." for d in list(dupe_lines)[:3]],
        })

    return flags


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="path to document; omit to read stdin")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--diff", action="store_true")
    ap.add_argument("--no-redact", action="store_true")
    args = ap.parse_args()

    base_dir = None
    if args.file:
        try:
            with open(args.file, "r", encoding="utf-8") as f:
                original = f.read()
            base_dir = os.path.dirname(os.path.abspath(args.file))
        except OSError as e:
            print(f"error: can't read {args.file!r}: {e.strerror}", file=sys.stderr)
            sys.exit(1)
        except UnicodeDecodeError as e:
            print(f"error: {args.file!r} isn't valid UTF-8 text: {e}", file=sys.stderr)
            sys.exit(1)
    else:
        original = sys.stdin.read()

    if not original.strip():
        print("error: empty input", file=sys.stderr)
        sys.exit(1)

    optimized, secret_counts = optimize(original, redact=not args.no_redact)
    flags = compute_flags(optimized, base_dir)
    before_tok, after_tok = token_estimate(original), token_estimate(optimized)
    readability_grade = flesch_kincaid_grade(mask_fences(optimized))

    if args.json:
        print(json.dumps({
            "optimized_document": optimized,
            "token_estimate_before": before_tok,
            "token_estimate_after": after_tok,
            "token_delta": after_tok - before_tok,
            "readability_grade": readability_grade,
            "redactions": secret_counts,
            "flags": flags,
        }, indent=2))
        return

    if args.diff:
        diff = difflib.unified_diff(
            original.splitlines(keepends=True),
            optimized.splitlines(keepends=True),
            fromfile="original", tofile="optimized",
        )
        sys.stdout.writelines(diff)
        return

    sys.stdout.write(optimized)

    if args.report:
        print("\n--- report (offline, zero-token) ---", file=sys.stderr)
        print(f"tokens: {before_tok} -> {after_tok} ({after_tok - before_tok:+d})", file=sys.stderr)
        if readability_grade is not None:
            print(f"readability: Flesch-Kincaid grade ~{readability_grade:.1f}", file=sys.stderr)
        if secret_counts:
            print(f"redacted: {secret_counts}", file=sys.stderr)
        if base_dir is None:
            print("note: reading from stdin — link-existence checks skipped", file=sys.stderr)
        if not flags:
            print("no findings requiring judgment — mechanical pass only", file=sys.stderr)
        for fl in flags:
            print(f"[{fl['category']}/{fl['severity']}] {fl['finding']}", file=sys.stderr)
            if fl.get("detail"):
                print(f"    -> {fl['detail']}", file=sys.stderr)


if __name__ == "__main__":
    main()
