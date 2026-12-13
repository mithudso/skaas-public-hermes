> **Guide `memory-to-llms-txt` of the `llms-txt-tooling` skill.** Turn an agent's persistent memory store — Claude Code auto-memory (MEMORY.md index + frontmatter'd memory/*.md files typed user/feedback/project/reference), a `.remember/` time-decay pyramid (now.md/today-*.md/recent.md/archive.md/core-memories.md), a memory pyramid kept as a JSON file with a retrieval tool, or an ad-hoc project MEMORY.md — into a well-formed llms.txt family (index, full, small, facts) so the memory becomes queryable and servable the same way any other docset is, instead of only readable by re-loading the whole store into context. Unlike notes-to-llms-txt, memory files already carry real structure (type/provenance metadata, explicit recency tiers, dated entries) — this skill preserves that structure as facets rather than re-deriving topic clusters from scratch, and flags entries whose recorded facts no longer match the live system (the exact failure mode this ecosystem has hit repeatedly: a memory recording a path/version that later moved). TRIGGER: "turn my memory files into an llms.txt", "make MEMORY.md queryable", "export the .remember pyramid as llms.txt", "build a servable index of what this agent remembers", "compile the memory store into a docset". SKIP: the input is unstructured scratch notes/meeting dumps, not a maintained memory store → notes-to-llms-txt; a repo's code/docs, not its memory files → crawl-repo-to-llms; auditing an llms.txt family that already exists → llms-deep-optimizer.
>
> The other guides of this skill are files beside this one. A skill named below that this pack
> does not ship is optional: `SKILL.md` of `llms-txt-tooling` says what to do without it under
> "Outside this pack".

# Memory → llms.txt

A memory store is not a scratch dump: it already has real structure — a type per entry
(`user`/`feedback`/`project`/`reference`), an index linking entries to files, explicit
recency tiers (`now` vs `today` vs `archive`), and dated entries the memory system itself
already compressed once. `notes-to-llms-txt` assumes none of that exists and re-derives
topic clusters from an unstructured pile; this skill assumes the opposite — the structure
is the input's main asset, and the job is to carry it into the llms.txt grammar without
flattening it away.

```
memory store ─▶ [1] identify shape ─▶ [2] ingest w/ provenance ─▶ [3] verify against reality
                                                                          │
                                          [5] report ◀─ [4] draft + compile, hand to the `llms-deep-optimizer` guide
```

## When not to use

- Input is unstructured scratch notes or meeting dumps with no maintained typing/recency
  structure → `notes-to-llms-txt` (its segment→cluster pipeline is the right tool for mush;
  running it on a structured memory store would throw away metadata this skill keeps).
- Source is a repo's code or docs, not its memory files → `crawl-repo-to-llms`.
- An llms.txt family already exists for this memory store and just needs a fix → the `llms-deep-optimizer` guide.

## Non-negotiables

1. **Never invent a fact the memory doesn't contain.** Every `llms-facts.txt` line traces to
   a specific memory file/entry. A memory that's vague or silent on something stays silent in
   the output — same rule every sibling llms.txt-family skill in this ecosystem uses.
2. **Never silently resolve a disagreement between memory and the live system.** This is the
   single most important behavior this skill adds beyond `notes-to-llms-txt`: memory files in
   this ecosystem have a documented history of drifting from reality (a recorded path, version,
   or file that moved/changed after the memory was written — the exact bug class
   `project-registrar` exists to catch for *projects*; this skill catches it for *memory
   entries themselves*). Step 3 below is not optional. A drifted entry gets exported with its
   claim intact AND a `## Drift flags` line noting what changed and when checked — never
   silently corrected, never silently dropped.
3. **Preserve type/provenance as facets, don't re-cluster them away.** A `feedback`-type memory
   and a `project`-type memory about the same subject are different KINDS of claim (a standing
   behavioral rule vs. a point-in-time fact) — keep that distinction visible in the compiled
   family rather than merging them into one undifferentiated topic entry.
4. **Redact secrets before any output file.** Memory files accumulate incidental credentials
   (a pasted API key in a troubleshooting note, a token in a command example) at least as
   often as scratch notes do. Same scan-and-redact-to-`[REDACTED]` rule as `notes-to-llms-txt`;
   report the count in Step 5.

## Inputs

- **memory-source** (required) — a path: a `MEMORY.md` file, a `.remember/` directory, a
  pyramid file (a JSON file of tracks, + its memory files), or a directory containing
  several of these. Read every linked file the index points to — a `MEMORY.md` that's just an
  index of one-line pointers (per this ecosystem's own auto-memory convention: name/
  description/metadata.type frontmatter, body content in the linked file) is incomplete
  without following those links.
- **verify-against** (optional) — a filesystem root or MCP surface to check drift against
  (e.g. a project-registry lookup for a project the memory references, if you keep one,
  or a plain path-exists check for a file/tool it names). Default: best-effort
  filesystem checks only, no MCP calls assumed.
- **budget-tokens** (optional, default 8000) — size of `llms-small.txt`.

## Step 1 — Identify the shape

Before ingesting, classify what kind of memory store this is — it changes how Step 2 reads it:

- **Claude Code auto-memory**: a `MEMORY.md` index (one-line-per-entry, `- [Title](file.md) —
  hook`) plus per-entry files carrying `name`/`description`/`metadata.type` frontmatter
  (`user`/`feedback`/`project`/`reference`) and `[[wikilink]]`-style cross-references. Follow
  every index line to its file; follow every `[[link]]` at least one hop to build the
  cross-reference graph even if the linked memory doesn't exist yet (a `[[name]]` with no
  matching file is a *marked gap*, not an error — say so, don't silently drop the link).
- **`.remember/` time-decay pyramid**: `now.md` (buffer) → `today-*.md` (daily) → `recent.md`
  (7-day rollup) → `archive.md` (old) → `core-memories.md` (key moments), each successive tier
  already a compression of the previous. Preserve the tier as a facet on every fact (a fact
  from `core-memories.md` is a different confidence/durability class than one from `now.md`
  that hasn't been rolled up yet) rather than treating all tiers as equally current.
- **Pyramid with a retrieval tool**: a JSON pyramid file (concept/topic tracks with record counts) plus
  a retrieval agent. Query it for track/topic listings rather than trying to hand-parse the
  JSON structure blind — use the store's own retrieval tool if one exists (for
  example its `--stats` and `--query` commands) so the export reflects what the store
  itself considers queryable, not a guess at its internal schema.
- **Ad-hoc project MEMORY.md**: hand-maintained, no formal frontmatter — treat like a
  `notes-to-llms-txt` input for structure-finding purposes, but still apply this skill's
  Step 3 drift check, since these are exactly the files most likely to go stale (see
  Non-negotiable 2's precedent).

## Step 2 — Ingest with provenance

Read every file in full, in every linked/cross-referenced file, not just the index. For each
kept unit, record: source file, type (from frontmatter or inferred shape), recency tier (if
applicable), and any embedded `[[links]]` or explicit dates. Do not sample truncate a memory
file to save time — a memory index is already a compression; truncating it further loses
exactly the content the memory system worked to preserve.

## Step 3 — Verify against reality

For every fact that names a concrete, checkable thing — a file path, a version number, a
command, a tool/MCP name, a repo location — do a best-effort check against `verify-against`
or the plain filesystem: does the path still exist? Does a version file still say what the
memory claims? This is the step `notes-to-llms-txt` has no equivalent of, because scratch
notes rarely make durable claims about system state the way a memory file's whole purpose is
to. A claim that can't be checked (no filesystem/MCP access to verify it) is exported as-is,
unflagged — only checked-and-contradicted claims get a drift flag, never "unknown, so
suspicious."

## Step 4 — Draft and compile

Draft per type/tier group (not by re-clustering into new topics unless the source memory has
no typing at all, per Step 1's ad-hoc-MEMORY.md case) — title, source-anchored facts, drift
flags inline where Step 3 found them. Compile `llms.txt` (index by type/tier), `llms-full.txt`,
`llms-small.txt` (budgeted), `llms-facts.txt` — same grammar every sibling skill in this
family uses (`${HERMES_SKILL_DIR}/references/llms-deep-optimizer/references/attributes.md`). Hand the
compiled family to the `llms-deep-optimizer` guide, same handoff `notes-to-llms-txt` makes — this skill's draft
produces structure-preserving *content*, the `llms-deep-optimizer` guide's audit is what verifies the *shape* actually
clears the bar.

### Contested section (controversies, open questions, common misbeliefs)

If the memory records any, compile one `## Contested` H2 in `llms-full.txt`, after the type/tier
sections and before sources. If it records none, omit the section — no "None found" filler.
Every line starts with its kind tag, so `grep -n "Misbelief:"` finds each one, and ends with
its source `path:line`. Order inside the section: misbeliefs, controversies, open questions.

- `Misbelief: <the wrong claim>. Actually: <the correct claim>.` The memory itself records that
  a belief was wrong: "Correction to the last handoff", "was wrong", "turned out", "not X — Y",
  a superseded entry. Cite the correcting entry.
- `Controversy: <the claim>. <entry A path:line> says <A> vs <entry B path:line> says <B>.` Two
  entries or stores disagree and neither says the other is wrong. Never pick a winner by
  majority; name both sides.
- `Open question: <what is unknown or undecided>.` An unresolved decision or unknown recorded as
  such ("undecided", "unverified", "cause unknown", a `## Needs input` item that asks for a
  decision). A to-do stays a to-do; an open question is something nobody knows or has decided.

Attested only: write a line only when a memory entry states the correction, the disagreement, or
the gap — never invent a strawman. A Step 3 drift flag stays under `## Drift flags`: it is a
record contradicted by the live system, not a belief the memory corrected. Misbelief lines are
facts: also write each to `llms-facts.txt` in the same `Misbelief: … Actually: …` form (Placement
copies them to CLAUDE.md quick answers), and put at most 5 in `llms-small.txt`, highest impact
first. Controversies and open questions never appear as settled facts anywhere in the family.
In `llms.txt` add one line: `- [Contested](llms-full.txt#contested): <n> misbeliefs, <n>
controversies, <n> open questions`.

### Output format v3 (shape, sitemap, resources)

Follow `references/llms-family-format.md` (v3); this section lists only what is specific to a memory store.

1. **Shape decision first.** If the memory source is one `MEMORY.md` file, or the whole output is at most 32,000 bytes with at most 200 sitemap entries, collapse to a single `llms.txt`. Otherwise write the family (`llms.txt`, `llms-full.txt`, `llms-small.txt`, `llms-facts.txt`, `llms-sitemap.txt`). A single-file `llms.txt` carries `## Facts`, `## Sitemap`, `## Resources` inline (format section 2), header `Mode: single-file`, and no sibling `llms-*.txt` files.
2. **`llms-sitemap.txt` (family).** Header `Kind: store`, `Entries: <N>`. `## Files` lists every memory file you read: `MEMORY.md`, each linked memory file, `.remember/` files, a pyramid file and its memory files, one `- <path> — <role>` line each. Mark each line with its memory type (`user`, `feedback`, `project`, `reference`) as the role. A `[[link]]` that pointed nowhere is not listed; report it.
3. **`## Resources`** (both shapes; format section 4). Related files: the project the memory describes, the `verify-against` root, and any other memory records for the same project. Scripts: a keyword-search command for the files, if you have one. Skills: `llms-usage-guidance`. Agents and tools: any memory search tool you keep. Verify each entry (path exists, URL resolved this run, skill installed) or mark it `(unverified)`. Never write secret values.
4. **`llms.txt` (family)** links every sibling, including `llms-sitemap.txt` and `llms-sitemap.txt#resources`.

Self-check, with numbers in the report: shape matches the rule (single file at most 32,000 B; a family is larger or has more than 200 entries); `Entries:` equals the count of listed lines; resources verified / unverified counts; no `llms-filemap.txt` or separate link list remains.

## Step 5 — Report

Memory shape identified, entries/files ingested (and any `[[link]]`s that pointed nowhere),
drift flags found (count + one line each — what was claimed, what's actually true now, when
checked), contested lines (count per kind: misbeliefs, controversies, open questions),
secrets redacted (count, never values), files written, the `llms-deep-optimizer` guide's verdict. If the
export found zero drift, say so plainly — an all-clear is a real, useful result, not a
non-finding to omit.

## Trigger examples

**Should trigger:**
- "Export my Claude Code memory as an llms.txt I can query instead of reloading it all."
- "Turn the .remember pyramid for this project into a servable docset."
- "Build a queryable index of what my memory pyramid knows about this codebase."

**Should NOT trigger:**
- "Organize these scattered meeting notes" (no maintained memory structure) → `notes-to-llms-txt`.
- "Crawl this repo's docs and code" (not memory files) → `crawl-repo-to-llms`.
- "Audit this llms.txt, something looks broken" (family already exists) → the `llms-deep-optimizer` guide.

## Routing detail

- If you keep a skill registry, re-sync it after this file is reviewed.

## Placement (mandatory last step)

Every run that writes an llms family ends here, so the facts land where an agent looks first:

- Placement rule: defaults, file roles, formulas, commands and `Misbelief:` lines are quick answers in `CLAUDE.md`/`AGENTS.md` (cached, cited, data not rules); everything else stays in the llms files, which remain the source of truth.
