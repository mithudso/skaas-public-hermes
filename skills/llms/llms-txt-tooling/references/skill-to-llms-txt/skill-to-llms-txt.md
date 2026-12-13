> **Guide `skill-to-llms-txt` of the `llms-txt-tooling` skill.** Convert a reference-dump SKILL.md into an llms.txt family (index+full+small+facts), or derive a small+facts digest from an already-good one: scoped, essentialized, comprehensive, indexed, referenced, linked, every claim provenance-tagged. TRIGGER: "convert this skill to llms.txt", "this is just a reference dump", "turn my flat skill into an llms family", "give this skill a cheap digest", "audit this hub for wall-of-bullets skills". Verified against llms-deep-optimizer's bar. SKIP: raw notes not yet a skill → notes-to-llms-txt; llms.txt already exists, needs a pass → llms-deep-optimizer; pull ONE concept from a docset → llms-concept-abstractor; new llms family from scratch research on a topic → full-suite; trigger/structure fix (or already well-linked, just long) → skill-optimizer; whole-tree rebalance → skill-tree-architect; generic llms.txt for a website or docset, not a skill file → document-formats.
>
> The other guides of this skill are files beside this one. A skill named below that this pack
> does not ship is optional: `SKILL.md` of `llms-txt-tooling` says what to do without it under
> "Outside this pack".

# Skill-to-llms.txt Converter

Most skill libraries accumulate spokes that were clearly *authored* (real facts, real
structure, a SKIP line) but never *designed for retrieval*: one wall of bullets per
header, no way to know what's in the file without reading all of it, no way to tell
which claims are sourced vs asserted, no way for another skill to cite one fact
without linking the whole page. That shape is a **reference dump**. This skill turns
one into an llms.txt family: four files whose fixed grammar (§2) forces exactly the
structure a dump lacks. §4 spells out which of the seven target qualities each
output property actually buys.

## 1. Diagnose: is this actually a reference dump?

Score the candidate file against these five signs. Convert if 3+ are true. If fewer:
the file isn't a dump. A trigger/structure problem with no llms-family angle goes to
`skill-optimizer`; a well-cited, well-linked file that's merely expensive to load in
full is a candidate for **digest mode** (§6) instead of full conversion.

1. **No index.** You cannot tell what the file covers without reading the whole
   body — headers are generic (`Core Concepts`, `Mechanisms`, `Evidence`) rather than
   naming the sub-topics underneath them.
2. **Undifferentiated provenance.** Cited facts (`CDC 2022`, `Owusu-Antwi et al.`)
   and author-asserted claims sit in the same bullet style with nothing marking which
   is which.
3. **One size only.** There's a full version and nothing else — no cheap digest a
   caller could pull instead of the whole file, no flat fact list another skill could
   cite by anchor.
4. **Prose links, not a graph.** Cross-references are sentences ("see
   add-opioid-receptor-pharmacology for...") rather than stable, machine-followable
   anchors a hub router or another skill could resolve.
5. **Scope drift.** The file quietly covers 2+ concepts that happen to share a
   prefix (e.g., "xylazine wound care" bleeding into general PWID harm-reduction
   policy) rather than one concept at a predictable grain.

## 2. The output grammar

A converted skill in family shape produces four files plus `llms-sitemap.txt`, same grammar `llms-deep-optimizer` judges, so
convergence there is a pass, not a rewrite:

| File | Job | Size target |
|---|---|---|
| `llms.txt` | Index: one-paragraph scope statement + one link per facet, one line each | ~200-400 tokens |
| `llms-full.txt` | Every fact, essentialized, source-anchored, cross-linked by facet anchor | uncapped — comprehensive |
| `llms-small.txt` | Budgeted digest for cheap retrieval when the full file is overkill | ≤2,000 tokens, hard cap (bytes ÷ 4, `wc -c`, same estimator `llms-deep-optimizer` uses) |
| `llms-facts.txt` | Flat list of atomic, checkable claims, one per line, each tagged `[cited: X]` or `[asserted]`; includes every `Misbelief:` line | uncapped, one claim per line |
| `llms-sitemap.txt` | Every skill file, then `## Resources` | uncapped |

### Output format v3 (shape, sitemap, resources)

Follow `references/llms-family-format.md` (v3); this section lists only what is specific to a skill conversion.

1. **Shape decision.** Measure the compiled output before you write it. If the source is one `SKILL.md` with no `references/` and the whole output fits in 32,000 bytes (at most 200 sitemap entries), write a single `<skill-id>.llms/llms.txt` (format section 2): `## Facts`, the facet sections condensed, `## Contested`, `## Sitemap`, `## Resources`; header `Mode: single-file`; no sibling `llms-*.txt`. Otherwise write the family below plus `llms-sitemap.txt`. Run the step-7 completeness gate on whichever shape you wrote.
2. **`llms-sitemap.txt` (family).** Header `Kind: store`, `Entries: <N>`. `## Files` lists the `SKILL.md` and every file under the skill's `references/`, `scripts/` and `evals/`, one `- <path> — <role>` line each (skill-relative paths). `Entries:` equals the listed lines.
3. **`## Resources`.** Related files: the skill folder, the hub it belongs to. Scripts: commands the skill documents (exact command, with what it does). Websites: the URLs its `[cited: ...]` tags point to. Skills: peer skills named in its TRIGGER/SKIP lines, `llms-deep-optimizer`. Agents and tools: MCP tools or agents the skill names. Verify each entry (path exists, URL resolved this run, skill installed) or mark it `(unverified)`.
4. **`llms.txt` (family)** links every sibling, including `llms-sitemap.txt` and `llms-sitemap.txt#resources`.
5. **Digest mode (section 6)** is exempt from the sitemap and Resources. It writes only `llms-small.txt` and `llms-facts.txt` beside a `SKILL.md` that stays the index and the full text. It must not grow a `llms.txt`.

Report: shape, `Entries:` count, resources verified / unverified.

The four files live in an export directory named `<skill-id>.llms/` (the `.llms`
suffix is what `llms-deep-optimizer`, `llms_lint.py`, and the explorer API's artifact
route all key on), never dropped loose as bare `llms.txt`. Where that directory sits
depends on the source's shape:

- **Directory skill** (`~/.hermes/skills/<skill-id>/SKILL.md`): nest it *inside* the
  skill folder, `<skill-id>/<skill-id>.llms/`, beside `references/`. A sibling at the
  skills root (`~/.hermes/skills/<skill-id>.llms/`) is outside the skill, so the
  `.skill` packager and desktop sync never carry it, and it orphans the moment the
  skill is removed (observed 2026-09-08: `add-xylazine-wound-care.llms/` outlived its
  source; `mongodb-collation.llms/` sat unreferenced for two days).
- **Flat spoke file** (`<hub>/add-xylazine-wound-care.md`): sibling directory
  `<hub>/add-xylazine-wound-care.llms/`. Every spoke in a hub shares one flat
  directory, so a bare `llms.txt` there would be overwritten by the next conversion.

Either way, step 9 adds a pointer to the family in the SKILL.md body; a family nothing
links to has no consumer and rots.

The original `SKILL.md` frontmatter (name/description/TRIGGER/SKIP) is untouched —
that's what the hub router reads. Its body collapses to a short pointer at the index,
or is replaced by the index verbatim (decision rule in step 9 below).

### Contested section (controversies, open questions, common misbeliefs)

Write it only when the sources hold at least one item; never pad it and never write "none
found". One section holds three line kinds. Each line starts with its kind tag, so
`grep -n "Misbelief:"` finds every one without reading the section:

- `Misbelief: <the wrong claim>. Actually: <the correct claim>.` A belief that people, docs
  or models commonly hold, which a source corrects.
- `Controversy: <the disputed claim>. <side A> (<source>) vs <side B> (<source>).` Credible
  sources disagree. Name each side. Never settle it by majority; if the evidence favors one
  side, say which and why, with the source.
- `Open question: <what is unknown>. <what would settle it, if a source says>.` Raised and
  not answered, or answered only by speculation.

Every line ends with its `[cited: X]` tag; a `Misbelief:` line is never `[asserted]`.

1. **Attested only.** A line needs a source that states the dispute, the gap or the
   correction. A misbelief also needs a source showing that someone holds it ("a common
   misconception", "contrary to popular belief", "despite the name", "Note: X does not Y",
   a recorded correction). Never invent a strawman to knock down.
2. **Where it goes.** `## Contested` in `llms-full.txt`, after the topic sections: misbeliefs, then
   controversies, then open questions. One `llms.txt` line:
   `- [Contested](llms-full.txt#contested): <n> misbeliefs, <n> controversies, <n> open questions`.
   Up to 5 misbelief lines in `llms-small.txt`, highest impact first.
3. **Misbeliefs are also facts.** Copy each `Misbelief:` line into `llms-facts.txt`.
   Placement lifts them into the CLAUDE.md quick answers, because a wrong prior is the
   costliest fact to miss. `Controversy:` and `Open question:` lines stay out of
   `llms-facts.txt` and never appear elsewhere in the family as settled facts.

**In a skill, look for:** "Common mistakes", "Anti-patterns", "Myths" and "Gotchas"
sections that state a correction (`Misbelief:`); debates and trade-offs where named
sources disagree (`Controversy:`); "Limits of the evidence", "untested", "unknown"
(`Open question:`). A rule the skill simply asserts is not a misbelief; it needs the
wrong belief named.

## 3. The pipeline

Full mechanics, worked before/after example, and templates are in
`references/conversion-method.md`. Overview:

1. **Segment**: break the flat bullet mass into atomic units (concept / fact /
   mechanism / caveat / contrast), one idea per unit, tagged by type and by which
   original section it came from.
2. **Scope-check**: diagnostic sign 5 already flagged whether the file drifts across
   2+ concepts; segmenting (step 1) either confirms that read or surfaces a drift the
   diagnostic missed. Either way, split into one llms family per concept before
   compiling rather than forcing a single index to cover both. A file that drifts in
   scope produces a bad index no matter how well the rest of the pipeline runs.
3. **Essentialize**: one clear sentence per unit; strip hedge-padding and restated
   context; dedupe overlapping bullets. This compresses *wording*, never *content*;
   see the completeness gate in step 7.
4. **Anchor**: tag every unit `[cited: <source>]` when the original text names a
   study, agency, or dataset, else `[asserted]`. Never invent a citation to fill the
   gap; an honest `[asserted]` beats a fabricated source.
5. **Cross-link**: build the link graph: link each unit to (a) siblings already
   named in the source's own SKIP line, (b) any other spoke in the same hub whose own
   TRIGGER line overlaps this unit's keywords (grep sibling spokes' frontmatter
   directly; a hub's routing section is prefix-family prose, not a per-spoke keyword
   index, so it's a starting point for which siblings to check, never the source of
   the match itself), (c) the parent hub file. Links point at a real target the
   caller can follow: the sibling's id plus, in parens, why it's relevant — never a
   "see X for Y" prose sentence.
6. **Compile**: assemble the four files per the grammar in step 2. The index is
   written last, once the facets and their anchors are final.
7. **Completeness gate**: reverse-check: every bullet in the original file must map
   to at least one unit in the output. If a bullet drops silently, the conversion
   failed comprehensiveness even if the output "reads better"; fix before moving on.
8. **Verify**: hand the family to `llms-deep-optimizer`'s bar (structure, links,
   descriptions, size ladder, full-file grammar, facts-anchors-and-truth, provenance,
   serving headers) and loop its fixes to convergence. If it can't converge (its own
   iteration cap or a `BLIND-AUDIT-DISSENT` exit), stop and report the residual
   findings rather than wiring back a family that didn't pass.
9. **Wire back**: before touching the source, copy it — and, on a re-conversion, the
   existing `<skill-id>.llms/` directory it's about to overwrite — to
   a backup directory (`<skill-id>-<timestamp>/` under a backups folder of your choice) — the same
   pre-write snapshot convention every optimizer in this ecosystem uses, because both
   the body replacement and the re-export are destructive. Then either point the body
   at the new
   `llms.txt` index, or replace the body with the index content directly if the skill
   is consumed only by agents (no separate public-docset audience). If the skill is a
   hub spoke, re-run `skill-optimizer --meta` (or hand off) so peer-deferral edges
   stay consistent with the new cross-link graph from step 5.

## 4. Why this is more than reformatting

Each of the target qualities maps to a specific step, not a stylistic pass:

- **Conceptually scoped** → step 2 (split on drift instead of forcing one index over
  two ideas).
- **Easy to follow and predict** → step 6 (the same four-file grammar every time —
  a caller who has read one converted skill knows the shape of all of them).
- **Essentialized** → step 3 (wording compressed, content preserved — enforced by
  step 7, not assumed).
- **Comprehensive** → step 7's reverse-check, which is the only thing that actually
  guarantees essentializing didn't quietly become deleting.
- **Indexed** → the `llms.txt` index itself, compiled last so it reflects the real
  facets rather than a guess made before segmentation.
- **Referenced** → step 4's per-unit provenance tag, applied honestly (asserted vs
  cited), never fabricated.
- **Linked** → step 5's link graph, built from siblings' own SKIP and TRIGGER lines,
  not from vague "see also" prose.

## 5. Scope and batch use

Built against a real case: the `health` hub carries ~280 loose flat spoke files
(`narc-*`, `meth-*`, `nat-*`, `add-*`, `smed-*`, `medicare-*`, `medicaid-*`,
`enrollment-*`, `nc-*`) that are reference dumps by the diagnostic in step 1 — real
content, no navigation. Converting the whole set is a batch job: run the diagnostic
across the hub's spokes first (skip anything scoring under 3), convert the dumps one
concept at a time, and let `skill-tree-architect` re-check hub balance afterward if
the split step (2) multiplies the spoke count. Don't convert a whole hub in one pass
without spot-checking the completeness gate on a few outputs first — it's the step
most likely to silently fail at scale.

A first diagnostic sweep across a hub's spokes is a plain file listing, nothing more:

```bash
for f in ~/.hermes/skills/<hub>/*.md; do echo "=== $f ==="; done
```

score each by hand against the five signs in step 1 before committing to the batch.

## 6. Digest mode: when the file isn't a dump

Confirmed on a real, well-cited technical skill (`mongodb-collation`, 0-1/5 signs):
running the full pipeline on a file that already has real footnoted citations, a
`verified-as-of` stamp, and hub-aware cross-links doesn't fix anything. It
paraphrases a JSON schema code block into lossy prose, shrinks footnote URLs down
to bare `[cited: name]` tags, and drops the freshness stamp. Full conversion is the
wrong job for this shape of file. Digest mode is the narrower, non-destructive job
that's actually useful on it.

**Gate before running it at all.** Skip straight to "nothing to do" unless one of
these is true; otherwise the output is two files nobody reads:

- Your skill bodies are indexed for semantic search (if you keep such an index) and this skill hasn't been
  chunked into atomic, embeddable units yet: an `llms-facts.txt` retrieves far
  more precisely than a whole-file chunk.
- A sibling skill's cross-link would be cheaper as a citation to one fact than a
  full `→ this-skill` pointer that forces loading the whole body.

If neither applies, stop and say so; don't produce files with no consumer.

**Output: two files only**, in the same `<skill-id>.llms/` directory as full mode,
never `llms.txt` or `llms-full.txt`. The source's frontmatter (`whenToUse` /
`keywords` / `description`) already is the index; the `SKILL.md` body already is
the full file. Rebuilding either is pure duplication, not a fix.

| File | Job | Size target |
|---|---|---|
| `llms-small.txt` | Budgeted digest, same role as full mode's | ≤2,000 tokens, hard cap (bytes ÷ 4) |
| `llms-facts.txt` | Flat, anchor-citable claim list, same role as full mode's | uncapped, one claim per line |

**Preservation rules.** These are the three things full mode's pipeline actually
lost on the dry run, so digest mode exists specifically to not repeat that:

1. **Code blocks are never paraphrased.** A schema, a command, a config snippet:
   if the fact *is* code, carry it forward verbatim (fenced, on its own line in
   `llms-facts.txt`) or point back to the exact `SKILL.md` section instead of
   retyping it as prose. Retyping is a transcription risk on the one thing a
   reader needs byte-exact.
2. **Citations keep their locator.** A footnote's URL (or DOI, or manual-page
   path) survives into `[cited: <name>, <url>]`; never collapse to the bare name
   the way full mode's `[cited: X]` tag does. A citation without a locator is not
   more essential, just less useful.
3. **The freshness stamp carries through.** A `verified-as-of: <date>` in the
   source becomes the same stamp on both output files, not silently dropped.

**No wire-back.** The source is already good; there is no body to replace and no
snapshot to take. Digest mode is purely additive: two new files land next to an
untouched `SKILL.md`.

Worked example (the `mongodb-collation` dry run, code-block and citation-URL
handling in full): `references/digest-mode.md`.

## Routing detail

- SKIP: crawl+condense a website/docset/repo into a new llms family → crawl-to-llms-txt. (seeded 2026-09-02 by /skill-optimizer crawl-to-llms-txt)

## Placement (mandatory last step)

Every run that writes an llms family ends here, so the facts land where an agent looks first:

- Placement rule: defaults, file roles, formulas, commands and `Misbelief:` lines are quick answers in `CLAUDE.md`/`AGENTS.md` (cached, cited, data not rules); everything else stays in the llms files, which remain the source of truth.
