#!/usr/bin/env python3
"""
text_heuristics.py — shared zero-token regex/heuristic building blocks for
the *_optimizer_offline.py family (prompt, document, skill). Pure stdlib,
no network, no subprocess. Import from here instead of copy-pasting these
tables — a fix to a pattern (e.g. the secret-redaction false-positive fix)
should apply everywhere at once, not drift per script.
"""

import re

FENCE_RE = re.compile(r"```.*?```", re.DOTALL)


INLINE_CODE_RE = re.compile(r"`[^`\n]+`")


def mask_fences(text):
    """Blank out fenced code blocks and inline code spans while preserving
    line count, so line-numbered structural checks (heading/link/table
    scanners) stay aligned but don't fire on code content — a bash
    '# comment' looking like a markdown heading, a regex snippet like
    `[A-P](:|\\s+)` inside backticks looking like a markdown link, or a
    word like 'handle' inside an identifier."""
    text = FENCE_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    text = INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), text)
    return text


CODE_RE = re.compile(r"```.*?```|`[^`\n]+`", re.DOTALL)


def apply_outside_fences(text, fn):
    """Run fn(segment) on prose only — code fences and inline code spans pass
    through untouched so filler-word regexes can't mangle example code,
    identifiers or dynamic slots."""
    parts = CODE_RE.split(text)
    fences = CODE_RE.findall(text)
    out = []
    for i, part in enumerate(parts):
        out.append(fn(part))
        if i < len(fences):
            out.append(fences[i])
    return "".join(out)


# --- secret / PII redaction -------------------------------------------------

SECRET_PATTERNS = [
    # Current key formats carry a named segment after the prefix and use dashes and
    # underscores. Requiring the segment keeps hyphenated slugs that start with
    # "sk-" from matching.
    ("API key (sk- prefix)", re.compile(
        r"(?<![\w-])sk-(?:[A-Za-z0-9]{20,}|(?:proj|ant|svcacct|admin)-[A-Za-z0-9_-]{20,})")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("private key block", re.compile(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.DOTALL)),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")),
    ("bearer token", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}\b")),
    # Requires a credential-ish keyword, not just any long random string —
    # a bare 32+ char catch-all also matches UUIDs, git SHAs, and hashes,
    # destructively "redacting" content that was never a secret.
    ("credential assignment", re.compile(
        r"(?i)\b(?:api[_-]?key|secret|password|passwd|access[_-]?token)\b\s*[:=]\s*"
        r"[\"']?[^\s\"'\[\]]{8,}"
    )),
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("phone number", re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
]


def redact_secrets(text):
    counts = {}

    def sub(pattern, label):
        nonlocal text
        def repl(m):
            counts[label] = counts.get(label, 0) + 1
            return f"[REDACTED: {label}]"
        text = pattern.sub(repl, text)

    # Narrowest/highest-confidence shapes first so a later, looser pattern
    # can't re-match text an earlier pattern already redacted.
    for label, pattern in SECRET_PATTERNS:
        sub(pattern, label)
    return text, counts


# --- mechanical fixes (safe to auto-apply) ----------------------------------

FILLER_SUBS = [
    (r"\bin order to\b", "to"),
    (r"\bdue to the fact that\b", "because"),
    (r"\bat this point in time\b", "now"),
    (r"\bin the event that\b", "if"),
    (r"\bfor the purpose of\b", "for"),
    (r"\bwith regard to\b", "about"),
    (r"\bplease note that\s+", ""),
    (r"\bit is important to note that\s+", ""),
    (r"\bit'?s worth noting that\s+", ""),
    (r"\bit'?s important to note that\s+", ""),
]

# Word-for-word replacements safe regardless of surrounding grammar.
# NOT "delve": correct replacement depends on the preposition that follows
# ("delve into" vs "delve deeper") and a blind swap produces broken English
# ("explore into the details") — it lives in BANNED_TERM_FLAG instead.
BANNED_TERM_AUTO = {
    r"\butilize[sd]?\b": "use",
    r"\bcommence[sd]?\b": "start",
    r"\bfacilitate[sd]?\b": "help",
    r"\bfurthermore\b": "also",
}

# Context-dependent AI-isms: flag, don't auto-rewrite (kill-the-AI-ism Tier 1/2).
BANNED_TERM_FLAG = [
    "robust", "paradigm", "seamless", "landscape", "plethora",
    "cutting-edge", "holistic", "game-changer", "ultimately",
    "in conclusion", "navigate", "delve", "transform", "innovative",
    "dynamic", "significant", "comprehensive", "multifaceted", "nuanced",
    "intricate",
]

HEDGE_WORDS = ["potentially", "possibly", "perhaps", "arguably", "somewhat", "relatively"]
EMPTY_QUANTIFIERS = ["various", "numerous", "several", "many"]
VAGUE_VERBS = ["handle", "deal with", "work on", "address"]

OPENER_RE = re.compile(
    r"^\s*(certainly|absolutely|sure|of course|great question|"
    r"i'?d be happy to[^.,\n]*|let me[^.,\n]*|i'?ll go ahead and[^.,\n]*)[!.,]?\s*\n?",
    re.IGNORECASE,
)

CLOSER_RE = re.compile(
    r"\n?\s*(i hope this helps!?|let me know if you have any questions!?|"
    r"feel free to ask!?|don'?t hesitate to ask!?)\.?\s*$",
    re.IGNORECASE,
)


def fix_openers_closers(text):
    text = OPENER_RE.sub("", text, count=1)
    text = CLOSER_RE.sub("", text, count=1)
    return text


def _sub_keep_case(pattern, repl, text):
    """re.sub(IGNORECASE) that keeps sentence case: a match that starts with a
    capital capitalises its replacement, and a deleted lead-in ("Please note
    that ") capitalises the word that follows it."""
    regex = re.compile(pattern, re.IGNORECASE)
    out, pos = [], 0
    for m in regex.finditer(text):
        out.append(text[pos:m.start()])
        end = m.end()
        capital = m.group(0)[:1].isupper()
        if repl:
            out.append(repl[:1].upper() + repl[1:] if capital else repl)
        elif capital and end < len(text):
            out.append(text[end].upper())
            end += 1
        pos = end
    out.append(text[pos:])
    return "".join(out)


def fix_fillers_and_banned_terms(text):
    def run(segment):
        for pat, repl in FILLER_SUBS:
            segment = _sub_keep_case(pat, repl, segment)
        for pat, repl in BANNED_TERM_AUTO.items():
            segment = _sub_keep_case(pat, repl, segment)
        return segment
    return apply_outside_fences(text, run)


def collapse_duplicate_words(text):
    return apply_outside_fences(
        text, lambda s: re.sub(r"\b(\w+)( \1\b)+", r"\1", s, flags=re.IGNORECASE)
    )


def normalize_whitespace(text):
    text = re.sub(r"[ \t]+\n", "\n", text)
    # Lookbehind requires a non-space char right before the run, so this
    # only collapses accidental mid-line double-spacing — leading
    # indentation (nested markdown lists, unfenced code, YAML nesting)
    # starts at column 0 with nothing before it and is left alone.
    text = re.sub(r"(?<=\S)[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


# --- counting helpers for report-only flags ---------------------------------

def word_count(text):
    return max(len(text.split()), 1)


def count_occurrences(text, words):
    total = 0
    for w in words:
        total += len(re.findall(r"\b" + re.escape(w) + r"\b", text, re.IGNORECASE))
    return total


def count_banned_term_flags(text):
    hits = {t: len(re.findall(r"\b" + re.escape(t) + r"\b", text, re.IGNORECASE))
            for t in BANNED_TERM_FLAG}
    return {k: v for k, v in hits.items() if v}


def count_em_dashes(text):
    return text.count("—")


def bullet_density(text):
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return 0.0
    bullets = sum(1 for ln in lines if re.match(r"^\s*([-*+]|\d+[.)])\s", ln))
    return bullets / len(lines)


def token_estimate(text):
    return round(len(text) / 4)


_VOWEL_GROUP_RE = re.compile(r"[aeiouy]+")
_WORD_RE = re.compile(r"[A-Za-z']+")


def count_syllables(word):
    """Heuristic vowel-group syllable count (no dictionary, no dependency)."""
    word = re.sub(r"[^a-z]", "", word.lower())
    if not word:
        return 0
    syllables = len(_VOWEL_GROUP_RE.findall(word))
    if word.endswith("e") and not word.endswith("le") and syllables > 1:
        syllables -= 1
    return max(syllables, 1)


def flesch_kincaid_grade(text):
    """Flesch-Kincaid Grade Level over prose. Caller masks fences/inline code first."""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    words = _WORD_RE.findall(text)
    if not sentences or not words:
        return None
    syllables = sum(count_syllables(w) for w in words)
    return 0.39 * (len(words) / len(sentences)) + 11.8 * (syllables / len(words)) - 15.59
