> **Guide `notes-to-llms-txt` of the `llms-txt-tooling` skill.** Turn disorganized notes — a scratch file, a run of meeting notes, a mixed-topic dump with todos and facts and half-finished thoughts tangled together — into a well-formed llms.txt family (index, full, small, facts). Segments the mess into atomic units, clusters them by topic (notes are rarely about one thing), drafts a source-anchored entry per topic, compiles the family in the same grammar `llms-deep-optimizer` judges, then hands the draft to `llms-deep-optimizer` so the output actually clears the bar rather than stopping at "has headings now." TRIGGER: "turn my notes into an llms.txt", "structure these meeting notes as llms.txt", "clean up this scratch file into an llms family", "organize my notes into llms.txt", "my notes are a mess, make them navigable". SKIP: the notes are already about one well-scoped concept, not a mixed dump → llms-concept-abstractor; an llms.txt file already exists and just needs auditing/fixing → llms-deep-optimizer; the request needs new research, not organizing what's already written down → `dr` (deep research).
>
> The other guides of this skill are files beside this one. A skill named below that this pack
> does not ship is optional: `SKILL.md` of `llms-txt-tooling` says what to do without it under
> "Outside this pack".

# Notes → llms.txt

Raw notes are multi-topic, unordered, and mix genres — a fact next to a todo next to a
half-formed question next to a name. `llms-concept-abstractor` assumes you already know the
one concept to pull out; `llms-deep-optimizer` assumes structure already exists to audit.
This skill sits before both: it takes the mess as-is, finds the topics actually in it, and
drafts a first llms.txt family good enough for the `llms-deep-optimizer` guide to take the rest of the way.

```
notes ─▶ [1] ingest ─▶ [2] segment ─▶ [3] cluster by topic ─▶ [4] draft per topic
                                                                       │
                                              [6] report ◀─ [5] compile + hand to the `llms-deep-optimizer` guide
```

## When not to use

- Notes are already scoped to one concept → `llms-concept-abstractor` (it does the
  lexicon/harvest/classify work this skill skips by assuming single-topic input).
- An llms.txt family already exists and needs auditing, not drafting from scratch → the `llms-deep-optimizer` guide.
- The ask needs genuinely new research, not organizing what's already written → `dr`.

## Non-negotiables

1. **Never invent a fact the notes don't contain.** Every line in `llms-facts.txt` traces to
   a specific note/paragraph; a gap in the notes is a gap in the output, not something to
   fill from general knowledge.
2. **Never silently merge conflicting notes.** Two entries that disagree (a date changed, a
   decision reversed) go side by side as a `Controversy:` line under `## Contested`, same rule `llms-concept-
   abstractor` and `llms-deep-optimizer` both use — averaging or picking one silently drops
   information a reader needed.
3. **Redact anything that looks like a credential or secret before it reaches any output
   file.** Meeting notes and scratch files routinely contain API keys, passwords, and
   tokens someone pasted in passing. Scan every unit for secret-shaped strings (long
   high-entropy tokens, `key=`/`password=`/`token=` patterns, connection strings) before
   Step 4 drafting; redact to `[REDACTED]` in every output file, and say how many were
   redacted in the Step 6 report. This is not optional even when the run is private — output
   families from this skill are the kind of file that gets pasted into a public repo or
   contributed to a shared library later, and a secret that survives to that point is a
   credential leak, not a formatting slip.

## Inputs

- **notes** (required) — pasted text, a file path, or a directory of files. Read all of it;
  don't sample.
- **hint** (optional) — a topic or two the user already knows are in there, to seed
  clustering; never a reason to skip discovering topics they didn't mention.
- **budget-tokens** (optional, default 8000) — size of `llms-small.txt`, same meaning as
  `llms-concept-abstractor`'s flag.

## Step 1 — Ingest

Read every source in full. Note the rough shape (one long scratch file vs. many dated
meeting-note files vs. a chat export) — it affects Step 2's unit boundaries (a meeting-note
file usually has natural per-meeting boundaries already; a scratch file doesn't).

## Step 2 — Segment into atomic units

Split into the smallest units that still make sense alone: a bullet, a paragraph, a
heading-scoped block. Tag each unit's apparent genre — **fact**, **todo**, **decision**,
**question**, **correction** ("actually", "turns out"), **name/entity mention**, **noise** (calendar boilerplate, signatures,
timestamps with nothing else). Drop `noise` units; count them for the Step 6 report rather
than silently discarding without a trace.

## Step 3 — Cluster by topic

Group the surviving units by subject. Notes are rarely about one thing — a single meeting-
notes file might cover three customers and a personal todo; cluster by what the unit is
*about*, not by which file or meeting it came from. Merge clusters that are really the same
topic under different names (a customer mentioned by company name in one place and by
project codename in another); keep clusters distinct when they only share a keyword but
differ in subject (two different "onboarding" processes for two different customers).

A cluster with only one or two surviving units is too thin for its own llms.txt entry —
fold it into `## Miscellaneous` in the index rather than forcing a topic that doesn't
support one.

## Step 4 — Draft per topic

For each cluster with enough content, draft an entry: title, one-line description, the
kept facts (source-anchored to the originating note/unit), any URLs found verbatim (never
constructed or guessed), todos listed as such, and open questions, unresolved conflicts and
self-corrections routed to the Contested section below rather than smoothed into facts. `llms-facts.txt` lines carry their source anchor the same way `llms-concept-
abstractor`'s do — see that skill's `llms-concept-abstractor/references/output-contract.md` for the exact grammar
so this skill's draft and the `llms-deep-optimizer` guide's judgment of it agree on shape.

## Contested section (controversies, open questions, common misbeliefs)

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

Every line ends with its source anchor (the originating note or unit), as `llms-facts.txt` lines do.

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

**In notes, look for:** two notes that disagree and that no later note settles
(`Controversy:`, newer first); questions the notes ask and never answer, "TBD", "not
sure" (`Open question:`); self-corrections such as "actually", "turns out", "I was wrong
about" (`Misbelief:`, with the earlier belief as the wrong claim). To-dos stay to-dos: an
open question is something unknown, not something to do.

## Step 5 — Compile and hand to the `llms-deep-optimizer` guide

Write `llms.txt` (topic index), `llms-full.txt`, `llms-small.txt` (budgeted per
`budget-tokens`), `llms-facts.txt` — same file grammar `llms-deep-optimizer` judges
(`${HERMES_SKILL_DIR}/references/llms-deep-optimizer/references/attributes.md`); don't invent a different
shape only to have the `llms-deep-optimizer` guide flag it. Then run the `llms-deep-optimizer` guide on the compiled family — this skill's
draft turns chaos into *structure*; the `llms-deep-optimizer` guide's multi-pass audit is what turns structure into
something that actually passes the bar (links resolve, facts are anchored, size ladder
holds). Report both stages; don't claim the family "is done" before the `llms-deep-optimizer` guide has run on it.

### Output format v3 (shape, sitemap, resources)

Follow `references/llms-family-format.md` (v3); this section lists only what is specific to a notes pile.

1. **Shape decision first.** If the input is one note or one pasted text, or the whole output is at most 32,000 bytes with at most 200 sitemap entries, collapse to a single `llms.txt`. Otherwise write the family (`llms.txt`, `llms-full.txt`, `llms-small.txt`, `llms-facts.txt`, `llms-sitemap.txt`). A single-file `llms.txt` carries `## Facts`, `## Sitemap`, `## Resources` inline (format section 2), header `Mode: single-file`, and no sibling `llms-*.txt` files.
2. **`llms-sitemap.txt` (family).** Header `Kind: store`, `Entries: <N>`. `## Files` lists every note file read (a pasted text is one entry, `pasted text`), one `- <path> — <role>` line each. Use the topic the note was clustered into as the role.
3. **`## Resources`** (both shapes; format section 4). Related files: the notes directory, the output directory. Websites: URLs the notes cite. Skills: `note-organizer`, `llms-deep-optimizer`. Agents and tools: any search tool you keep for the notes directory. Verify each entry (path exists, URL resolved this run, skill installed) or mark it `(unverified)`. Never write secret values.
4. **`llms.txt` (family)** links every sibling, including `llms-sitemap.txt` and `llms-sitemap.txt#resources`.

Self-check, with numbers in the report: shape matches the rule (single file at most 32,000 B; a family is larger or has more than 200 entries); `Entries:` equals the count of listed lines; resources verified / unverified counts; no `llms-filemap.txt` or separate link list remains.

## Step 6 — Report

Topics found (and how many were folded into Miscellaneous), contested lines by kind,
units kept vs. dropped as
noise, secrets redacted (count, never the values), files written, the `llms-deep-optimizer` guide's verdict on the
compiled family. A run that skips the the `llms-deep-optimizer` guide handoff must say so explicitly rather than
implying the family is finished.

## Trigger examples

**Should trigger:**
- "Here's three weeks of scattered meeting notes — turn this into an llms.txt I can actually navigate."
- "My project scratch file is a disaster, structure it into an llms family."
- "Clean up these notes and give me something the team can reference."

**Should NOT trigger:**
- "Pull everything these docs say about connection pooling" (single concept, existing corpus) → `llms-concept-abstractor`.
- "Audit this llms.txt, something's broken" (structure already exists) → the `llms-deep-optimizer` guide.
- "Research CRDTs from scratch" (no existing notes to organize) → `dr`.

## Routing detail

- SKIP: a repo or docs site, not personal notes → crawl-to-llms-txt. (seeded 2026-09-02 by /skill-optimizer crawl-to-llms-txt)

## Placement (mandatory last step)

Every run that writes an llms family ends here, so the facts land where an agent looks first:

- Placement rule: defaults, file roles, formulas, commands and `Misbelief:` lines are quick answers in `CLAUDE.md`/`AGENTS.md` (cached, cited, data not rules); everything else stays in the llms files, which remain the source of truth.
