> **Guide `skills-catalog-to-llms` of the `llms-txt-tooling` skill.** Compile a whole installed skill tree into an llms.txt family — a category index, a per-skill card catalog (purpose, when to use, when to skip, path), a byte-budgeted routing table, and atomic routing claims — so an agent whose start-up skill listing is truncated by a context budget can still find and route to every skill on demand. TRIGGER: "build a catalog of my skills", "Codex can't see all my skills", "my skill listing is truncated", "too many skills for the context budget", "make my skills discoverable to another agent", "generate an llms.txt for my skills directory". SKIP: auditing one skill's portability or frontmatter → skill-portability-lint; rewriting a single SKILL.md's triggers or structure → skill-optimizer; reorganizing the tree itself into hubs and spokes → skill-tree-architect; turning ONE reference-dump skill into an llms family → skill-to-llms-txt; condensing a docs site or repo → crawl-to-llms-txt; auditing an llms.txt that already exists → llms-deep-optimizer.
>
> The other guides of this skill are files beside this one. A skill named below that this pack
> does not ship is optional: `SKILL.md` of `llms-txt-tooling` says what to do without it under
> "Outside this pack".

# Skills catalog → llms.txt

## The problem this solves

Agent runtimes inject every installed skill's `name` and `description` at session start, and
that injection has a budget. Codex allots **~2% of the context window, or 8,000 characters**.
When a tree exceeds it, the runtime does not fail loudly — it shortens descriptions, then drops
skills entirely. The agent cannot route to a skill it can no longer see, and nothing tells you
which ones vanished.

Measured on this box: 403 skills carry **~249,000 characters** of names and descriptions —
**31× the budget**. A flat one-line-per-skill table cannot fix this: at this scale the skill
*names alone* exceed 8 KB before any prose.

So the catalog routes in two levels. A small file names the categories; the agent picks one and
reads that category's skills from the full file. Nothing is silently dropped.

## Build it

Write the files by hand to the format in this file and in `references/llms-family-format.md`, and take the counts from your own file listing.

Check the size story first, without writing anything: count the skills (`find <skills-root> -name SKILL.md | wc -l`) and estimate the bytes of each output file. The routing table has a ceiling, default 8,000 characters (matching Codex).

## What it emits

| File | Role |
|---|---|
| `llms.txt` | Category index, held under the 10 KB index ceiling. Each line links to the category's section in the full file. |
| `llms-full.txt` | One Mintlify page block per skill: `Source:`, category, purpose, use-when, skip-when, path. |
| `llms-small.txt` | The routing table, trimmed until it fits the budget. **This is the file you point a budget-constrained runtime at.** |
| `llms-facts.txt` | One-line routing claims — `[actionable]` use it when…, `[problem]` do not use it when… |
| `llms-sitemap.txt` | Every skill's `SKILL.md` path by category, then `## Resources` (see Output format v3). |
| `manifest.json` | Counts, per-file bytes, budget accounting, and any excluded stubs. |

## Output format v3 (shape, sitemap, resources)

Follow `references/llms-family-format.md` (v3); this section lists only what is specific to a skill catalog.

- **Shape decision.** Count the skills first. A tree of at most 200 skills whose whole output fits in 32,000 bytes collapses to a single `llms.txt` (format section 2). Any real installed tree is larger, so the catalog is normally a family. Report the shape you chose and the byte total.
- **`llms-sitemap.txt`.** Header `Kind: store`, `Entries: <N>`. `## Files` lists the `SKILL.md` path of every skill in the catalog, canonical copy only (the same deduped set as `llms-full.txt`), one `- <path> — <skill name>: <category>` line each, grouped under `###` headings by category. `Entries:` equals the skill count in `manifest.json`. Excluded stubs are not listed; they stay in `manifest.json`.
- **`## Resources`.** Related files: the skills root, `catalog.json`, `manifest.json`, the skills store. Scripts: the `llms_lint.py check` command. Websites: the `--base-url` repository. Skills: `skill-tree-architect`, `skill-optimizer`. Agents and tools: the skills relay MCP server's `list_skills` tool, if you have it. Verify each entry or mark it `(unverified)`.
- **`llms.txt`** links every sibling, including `llms-sitemap.txt` and `llms-sitemap.txt#resources`.
- **Self-check.** `Entries:` equals the listed skill lines; resources verified / unverified counts; no `llms-filemap.txt` remains.

## How it decides things

**Category.** A skill folded under `<hub>/references/<name>/` belongs to that hub. Otherwise the
generator falls back to the shared name prefix (`mongodb-*`, `da-*`, `lang-*`) once at least
`MIN_FAMILY` skills share it, so one-offs stay `standalone` rather than inventing a category.

**Purpose / use-when / skip-when.** Lifted from each skill's own `description`, splitting on the
`TRIGGER:` / `SKIP:` markers this tree already uses. A blank field means the skill never declared
one — it is not invented.

**Duplicates.** The same skill often exists several times (top-level, `claude-code/`, a folded
`references/` copy). They are deduped by `name`, keeping the shallowest path as canonical while
still taking the category from whichever copy a hub owns.

**Stubs.** Auto-generated placeholders (`Skill instructions and procedures for …`) carry no
routing signal. They are excluded and listed in `manifest.json` under `excluded_placeholders`,
so the exclusion is visible rather than silent.

## Verify

```bash
.venv/bin/python scripts/llms_lint.py check skills-catalog.llms
```

The generated family is built to the grammar that lint enforces and should report **0 High**.
One medium is expected and structural: the facts/full ratio runs above 0.3 because a routing
claim is short while a skill card is long.

## Known limits

- Skills that share no name prefix and sit in no hub land in `standalone`. On this tree that is
  roughly 250 of 403 — the category index still routes, but coarsely. The durable fix is
  hub membership in frontmatter, not more clever guessing here.
- `Source:` lines require an http(s) `--base-url`; without one the full file is still correct but
  lints as an index rather than a full file.
- The catalog is a generated artifact. Regenerate it after adding or renaming skills, or it
  silently goes stale — `manifest.json` records the generation date so drift is checkable.

## Placement (mandatory last step)

Every run that writes an llms family ends here, so the facts land where an agent looks first:

- Placement rule: defaults, file roles, formulas, commands and `Misbelief:` lines are quick answers in `CLAUDE.md`/`AGENTS.md` (cached, cited, data not rules); everything else stays in the llms files, which remain the source of truth.
