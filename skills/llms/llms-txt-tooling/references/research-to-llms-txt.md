> **Guide `research-to-llms-txt` of the `llms-txt-tooling` skill.** Turn a pile of research report dumps — dr and firecrawl-deep-research output, deep-dive memos, competitive-analysis writeups, a directory of dated `research-*.md` files — into a well-formed llms.txt family (index, full, small, facts). Reports arrive individually structured but collectively redundant: overlapping executive summaries, the same finding restated across five files, citation URLs that are expiring search-engine redirects, and per-report metadata (confidence, knowledge gaps, rerun inputs) that belongs in provenance rather than in the body. This skill dedupes across reports, resolves or demotes each citation, splits findings from a Contested section (controversies, open questions, common misbeliefs) instead of flattening them, compiles the family in the grammar `llms-deep-optimizer` judges, then hands the draft to the `llms-deep-optimizer` guide. TRIGGER: "clean up these research dumps", "turn my research reports into an llms.txt", "structure this research folder", "these dr reports are a mess", "dedupe and index my research output". SKIP: unstructured personal or meeting notes → notes-to-llms-txt; a single report or one document to inventory → document-distiller; the ask needs new research → dr; an llms family already exists and needs auditing → the `llms-deep-optimizer` guide.
>
> The other guides of this skill are files beside this one. A skill named below that this pack
> does not ship is optional: `SKILL.md` of `llms-txt-tooling` says what to do without it under
> "Outside this pack".

# Research reports → llms.txt

Research dumps are the opposite failure mode from raw notes. Each file is already
well-formed prose with headings; the mess is *between* files — the same claim appears in
four reports with different wording and different confidence, citations point at
search-engine redirect URLs that will 404 within months, and each report carries a
methodology/rerun-inputs tail that is provenance, not content. `notes-to-llms-txt` assumes
the input has no structure to preserve; this skill assumes it has too much of the wrong
kind.

```
reports ─▶ [1] ingest ─▶ [2] classify files ─▶ [3] atomize + type ─▶ [4] cross-report dedupe
                                                                             │
                        [7] report ◀─ [6] compile + the `llms-deep-optimizer` guide ◀─ [5] citation triage
```

## When not to use

- Input is a scratch file, meeting notes, or a mixed capture inbox → `notes-to-llms-txt`.
- Input is one document and the ask is a deduped reference inventory, not a served family →
  `document-distiller` (or `document-distiller-offline` for a token-lean run).
- An llms family already exists and the ask is auditing → the `llms-deep-optimizer` guide.
- The ask needs facts the reports don't contain → `dr` first, then come back.

## Non-negotiables

1. **Never invent a fact, a number, or a URL.** Every `llms-facts.txt` line traces to a
   named report and section. A gap in the reports is a gap in the output.
2. **Never silently reconcile conflicting reports.** Two reports that disagree — different
   benchmark numbers, opposite recommendations, one report's finding contradicted by
   another's "contrarian views" — go side by side as `Controversy:` lines under `## Contested` with both
   anchors. Research corpora written weeks apart disagree routinely; picking one silently
   destroys the signal that the question is open.
3. **Never launder an unresolvable citation into a canonical URL.** See Step 5.
4. **Preserve epistemic status.** A report's "Contrarian Views", "Open Questions",
   "Knowledge Gaps", and confidence rating are load-bearing. A finding presented as
   contested must stay contested in the output; flattening everything into `## Facts`
   converts hedged research into false certainty.
   A report's myth-busting ("a common misconception is…") is load-bearing too: it
   becomes a `Misbelief:` line, not a plain finding.
5. **Redact credential-shaped strings before they reach any output file.** Research reports
   quote config snippets and API examples; scan every unit for `key=`/`token=`/`password=`
   patterns, long high-entropy strings, and connection strings. Redact to `[REDACTED]` and
   report the count, never the values.

## Inputs

- **reports** (required) — a file, a list of files, or a directory. Read all of it; don't
  sample. A directory scan includes `.md`, `.txt`, and `.json` sidecars.
- **name** (optional) — the family/product name for the H1. If omitted, derive it from what
  the reports are collectively *about*, not from the directory name.
- **budget-tokens** (optional, default 8000) — size of `llms-small.txt`.
- **out** (optional, default `<dir>/<slug>.llms/`) — output directory.

## Step 1 — Ingest

Read every file in full, including the tails (`## Methodology`, `## Sources`,
`## Rerun Inputs`). Record per file: title, generated/verified-as-of date, declared
confidence, declared source count, and the generating workflow if stated (`dr`,
`firecrawl-deep-research`, hand-written). These become the family's provenance table and
are the only place this metadata belongs.

## Step 2 — Classify each file

Research directories accumulate three things that are not all the same kind of input:

| Class | Looks like | Disposition |
|---|---|---|
| **Report** | Exec summary + numbered sections + sources | Feeds Steps 3–6 |
| **Pipeline artifact** | A crawl mirror, a distill preview, a `.index.json` | Excluded from the family; a separate family if the content is substantive, otherwise reported and left in place |
| **Orphan pointer** | An index/README listing deliverables that aren't present | Never treated as content; report the dangling names so the user can find or delete them |

State the classification before drafting. Silently folding a 500 KB crawl mirror into a
research family is the most common way a run produces a family nobody can use.

If reports split into two or more unrelated subjects, produce one family per subject plus a
family index that links them — don't force unrelated research under one H1.

## Step 3 — Atomize and type

Split each report into atomic units (1–2 sentences), typed:

- **finding** — a claim the report asserts
- **mechanism** — how a thing works
- **comparison** — an A-vs-B judgment, with the axis named
- **number** — a benchmark figure, dataset size, threshold, cost
- **recommendation** — a "use X when Y" call
- **caveat** — a limitation or risk
- **controversy** — a contrarian view, or a claim the reports dispute
- **open-question** — a stated gap
- **misbelief** — a belief the report calls common and wrong, with its correction
- **provenance** — methodology, rerun inputs, source lists (routed to the header, not the body)

Anchor every unit `report-stem.md § Section`. Numbers get their own type because they are
the units most likely to be silently averaged during dedupe and the most damaging when
wrong.

## Step 4 — Cross-report deduplication

This is the step that justifies the skill. Reports commissioned on adjacent questions
restate each other heavily — an extraction-pipeline corpus will define "hallucination"
in five files.

For each cluster of near-identical units:

1. **Identical claim, identical strength** → keep the most specific phrasing; list every
   anchor on the kept line. Never drop the extra anchors: the fact that four independent
   reports converged is itself evidence.
2. **Identical claim, different numbers** → keep both, side by side, with anchors and dates.
   Never average, never prefer the newer file by default.
3. **Identical topic, opposite conclusion** → a `Controversy:` line under `## Contested`.
4. **One report's finding is another's caveat** → keep as finding + caveat pair, not as a
   softened single line.

Do this on meaning, not string overlap; the same claim shows up as "constrained decoding
eliminates malformed JSON" in one report and "schema enforcement solves structural
hallucination" in another.

## Step 5 — Citation triage

Deep-research output is full of citations that cannot be published as-is. Grade every one:

| Grade | Shape | Handling |
|---|---|---|
| **Canonical** | A real publisher URL to a specific page | Keep verbatim |
| **Redirect** | Search-grounding proxy (`vertexaisearch…/grounding-api-redirect/…`, tracking wrappers) | Strip the wrapper; keep the publisher label from the citation text; do **not** synthesise a canonical URL. Mark the line `source: <publisher> (redirect, unresolved)` |
| **Bare domain** | `[arXiv](https://arxiv.org)` — a domain standing in for a paper | Keep as an attribution label, never as a link in `llms.txt`. Mark `source: <publisher> (unspecific)` |
| **Prose-only** | "LangChain documentation", "NVIDIA technical blogs" | Attribution label only |

Only Canonical citations may appear as `- [name](url)` link entries in `llms.txt`. Anything
else lives as a source label on the fact line. Publishing a redirect URL as though it were
canonical is the provenance failure the `llms-deep-optimizer` guide P2 exists to catch, and a redirect that resolves
today will be dead when the family is read.

Report the grade distribution. A corpus that is 80% redirect is a corpus whose claims cannot
be re-verified, and the user needs to know that before relying on it.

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

Every line ends with the unit's anchor (`report-stem.md § Section`) and its Step 5 source label.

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

**In research reports, look for:** a report's "Contrarian Views" and reports that
reach opposite conclusions (`Controversy:`); "Open Questions" and "Knowledge Gaps"
(`Open question:`); myth-busting passages such as "a common misconception is…"
(`Misbelief:`). A report's confidence rating stays on the line it qualifies.

## Step 6 — Compile and hand to the `llms-deep-optimizer` guide

Write into `out/`:

- **`llms.txt`** — one H1 (the subject, not a filename), a 1–3 sentence blockquote saying
  what the corpus covers and who it's for, then H2 sections grouped by *question the reader
  has* (e.g. `## Parsing and layout`, `## Deduplication`, `## Evaluation`), each a link list
  with 10–25-word descriptions. Canonical external citations plus the local report files.
  `## Optional` last, holding superseded reports and pipeline artifacts. The
  `- [Contested](llms-full.txt#contested)` line sits just before `## Optional`.
- **`llms-full.txt`** — one block per report: title, source path, generated date, confidence,
  then the deduped body. Declare the page grammar in a header comment. `## Contested`
  follows the report blocks.
- **`llms-small.txt`** — budgeted digest: the deduped findings and recommendations only,
  caveats compressed to one line each, then up to 5 `Misbelief:` lines.
- **`llms-facts.txt`** — typed, anchored units from Steps 3–4, including every `Misbelief:`
  line. `Controversy:` and `Open question:` lines stay out of it: they live in
  `llms-full.txt` `## Contested`, so no quick-answer extractor reads them as settled facts.
- **`manifest.json`** — per-report provenance (path, date, confidence, declared source
  count, citation grade counts), unit counts by type, dedupe counts.

Match the grammar in
`${HERMES_SKILL_DIR}/references/llms-deep-optimizer/references/attributes.md` — don't invent a shape only
to have the `llms-deep-optimizer` guide flag it. Then run the `llms-deep-optimizer` guide on the compiled family and report its verdict. A run
that skips the handoff must say so; don't imply the family is finished.

Run the bundled deterministic linter too:
`python3 ${HERMES_SKILL_DIR}/references/llms-deep-optimizer/scripts/llms_lint.py check <out> --json` — exit 1 on any High is the gate.

### Output format v3 (shape, sitemap, resources)

Follow `references/llms-family-format.md` (v3); this section lists only what is specific to a research dump.

1. **Shape decision first.** If the input is one report, or the whole output is at most 32,000 bytes with at most 200 sitemap entries, collapse to a single `llms.txt`. Otherwise write the family (`llms.txt`, `llms-full.txt`, `llms-small.txt`, `llms-facts.txt`, `llms-sitemap.txt`). A single-file `llms.txt` carries `## Facts`, `## Sitemap`, `## Resources` inline (format section 2), header `Mode: single-file`, and no sibling `llms-*.txt` files.
2. **`llms-sitemap.txt` (family).** Header `Kind: store`, `Entries: <N>`. `## Files` lists every source report file and pipeline artifact classified in Step 2, one `- <path> — <role>` line each. Use `report`, `pipeline artifact` or `orphan pointer` plus the report title as the role.
3. **`## Resources`** (both shapes; format section 4). Websites: the canonical external citations that survived Step 5, with their citation grade. Related files: the `dr` output directory. Skills: `deep-research`, `research-methodology`. Agents and tools: `firecrawl_search`. Verify each entry (path exists, URL resolved this run, skill installed) or mark it `(unverified)`. Never write secret values.
4. **`llms.txt` (family)** links every sibling, including `llms-sitemap.txt` and `llms-sitemap.txt#resources`.

Self-check, with numbers in the report: shape matches the rule (single file at most 32,000 B; a family is larger or has more than 200 entries); `Entries:` equals the count of listed lines; resources verified / unverified counts; no `llms-filemap.txt` or separate link list remains.

## Step 7 — Report

- Files classified: reports / pipeline artifacts / orphan pointers (name them).
- Units by type; units dropped as duplicates; contested lines by kind (misbeliefs,
  controversies, open questions).
- Citation grade distribution and how many claims are therefore unverifiable.
- Secrets redacted (count only).
- Files written, the `llms-deep-optimizer` guide verdict, linter exit code.

## Trigger examples

**Should trigger:**
- "My research folder has ten `dr` reports that all say the same thing — clean it up into an llms.txt."
- "These deep-research dumps are unusable, structure and dedupe them."
- "Turn this research directory into something an agent can navigate."

**Should NOT trigger:**
- "Here's three weeks of meeting notes" (no report structure) → `notes-to-llms-txt`.
- "Inventory every fact in this one PDF" → `document-distiller`.
- "Research cross-encoder reranking for me" (no existing reports) → `dr`.
- "This llms.txt has broken links" → the `llms-deep-optimizer` guide.

## Placement (mandatory last step)

Every run that writes an llms family ends here, so the facts land where an agent looks first:

- Placement rule: defaults, file roles, formulas, commands and `Misbelief:` lines are quick answers in `CLAUDE.md`/`AGENTS.md` (cached, cited, data not rules); everything else stays in the llms files, which remain the source of truth.
