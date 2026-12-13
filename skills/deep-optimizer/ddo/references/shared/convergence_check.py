#!/usr/bin/env python3
"""Deterministic convergence-exit checker for the optimizer family.

Computes the canonical exit verdict (convergence-and-severity.md, this directory) from the
iteration N-1 and N artifact files plus model-counted severity totals passed as CLI flags.
Edit distance is derived from difflib.SequenceMatcher opcodes (insertions + deletions +
substitutions over the longer artifact) — the one computation the model cannot do reliably.

Character-level matching costs about len(prev) * len(curr) steps, so it runs directly only
while that product fits CHAR_CELL_BUDGET. A larger pair is matched by lines first, then by
words, and only the spans that differ are compared by character with what is left of the
budget. A span that still does not fit counts as changed apart from its common prefix and
suffix, so the ratio can overstate a change but never falls below the true edit distance.

Verdict precedence: CLEAN > STABLE-REWRITE > INSTABILITY > NO-PROGRESS > CONTINUE.
CYCLING (exit condition 3) is model-judged and is NOT computed here; iteration-cap and
budget exits are caller-side.

Exit status: 0 = verdict printed; 2 = unusable input (unreadable file or bad flag value).
"""
import argparse
import difflib
import re
import sys
from pathlib import Path

# About half a second of character-level matching. Pairs up to roughly 8,000 characters
# each are compared exactly as before; larger pairs narrow by lines and words first.
CHAR_CELL_BUDGET = 64_000_000
_LONG_SEQUENCE = 20_000


def _lines(text):
    return text.splitlines(keepends=True)


def _words(text):
    return re.findall(r"\S+\s*|\s+", text)


_SPLITTERS = (_lines, _words)


def _differing(matcher):
    return [(i1, i2, j1, j2) for tag, i1, i2, j1, j2 in matcher.get_opcodes() if tag != "equal"]


def _common_prefix(a, b):
    limit = min(len(a), len(b))
    step = 4096
    start = 0
    while start < limit and a[start:start + step] == b[start:start + step]:
        start += step
    end = min(start + step, limit)
    while start < end and a[start] == b[start]:
        start += 1
    return start


def _changed(prev, curr, budget, level=0):
    """Changed characters between two strings. `budget` is a one-item list of cells left."""
    if not prev or not curr:
        return len(prev) + len(curr)
    cells = len(prev) * len(curr)
    if cells <= budget[0]:
        budget[0] -= cells
        matcher = difflib.SequenceMatcher(None, prev, curr, autojunk=False)
        return sum(max(i2 - i1, j2 - j1) for i1, i2, j1, j2 in _differing(matcher))
    if level == len(_SPLITTERS):
        head = _common_prefix(prev, curr)
        tail = _common_prefix(prev[head:][::-1], curr[head:][::-1])
        return max(len(prev), len(curr)) - head - tail
    a, b = _SPLITTERS[level](prev), _SPLITTERS[level](curr)
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=len(a) + len(b) > _LONG_SEQUENCE)
    return sum(_changed("".join(a[i1:i2]), "".join(b[j1:j2]), budget, level + 1)
               for i1, i2, j1, j2 in _differing(matcher))


def edit_ratio(prev: str, curr: str) -> float:
    if prev == curr:
        return 0.0
    return _changed(prev, curr, [CHAR_CELL_BUDGET]) / max(len(prev), len(curr))


def _count(value):
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a whole number") from None
    if number < 0:
        raise argparse.ArgumentTypeError("must be zero or greater")
    return number


def _threshold(value):
    try:
        number = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a number") from None
    if not 0 < number <= 1:
        raise argparse.ArgumentTypeError("must be above 0 and at most 1")
    return number


def main() -> int:
    p = argparse.ArgumentParser(
        description="Print the canonical convergence verdict for one loop iteration.",
        epilog="Example: convergence_check.py prev.md curr.md --prev-medium 5 --curr-medium 2",
    )
    p.add_argument("prev", help="path to the iteration N-1 artifact")
    p.add_argument("curr", help="path to the iteration N artifact")
    p.add_argument("--prev-medium", type=_count, required=True, help="Medium+ count, iteration N-1")
    p.add_argument("--curr-medium", type=_count, required=True, help="Medium+ count, iteration N")
    p.add_argument("--introduced", type=_count, default=None,
                   help="Medium+ findings introduced this iteration (with --closed, enables INSTABILITY)")
    p.add_argument("--closed", type=_count, default=None,
                   help="Medium+ findings closed this iteration (with --introduced, enables INSTABILITY)")
    p.add_argument("--threshold", type=_threshold, default=0.02,
                   help="stable-rewrite edit-distance ratio (default: 0.02)")
    a = p.parse_args()

    texts = []
    for path in (a.prev, a.curr):
        try:
            texts.append(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as error:
            print(f"convergence_check.py: cannot read {path}: {error}", file=sys.stderr)
            return 2
    ratio = edit_ratio(*texts)

    if a.curr_medium == 0:
        verdict = "CLEAN"
    elif ratio < a.threshold:
        verdict = "STABLE-REWRITE"
    elif (a.introduced is not None and a.closed is not None
          and (a.introduced or a.closed) and a.introduced >= a.closed):
        verdict = "INSTABILITY"
    elif a.curr_medium >= a.prev_medium:
        verdict = "NO-PROGRESS"
    else:
        verdict = "CONTINUE"

    print(f"verdict: {verdict}")
    print(f"edit-distance ratio: {ratio:.4f} (stable-rewrite threshold: {a.threshold})")
    print(f"medium-plus: prev={a.prev_medium} curr={a.curr_medium}")
    if a.introduced is not None and a.closed is not None:
        print(f"introduced={a.introduced} closed={a.closed}")
    print("note: CYCLING (exit condition 3) is model-judged — not computed here.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
