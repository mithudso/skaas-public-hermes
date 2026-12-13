---
name: llms-txt-tooling
description: "Turn a repo, website, document, notes, memory or skills into llms.txt-family files, or audit an existing llms.txt family."
version: "1.4.3"
author: LLMS-Explorer Contributors
license: MIT
tags: [llms-txt, documentation]
---

# llms-txt-tooling

`${HERMES_SKILL_DIR}` is this skill's own directory. Hermes fills it in when it loads this file, and not in the guides under `references/`: there it means the same directory.

## Triggers and scope

llms.txt & LLM-context tooling hub: turning source material into structured llms.txt-family output or installable skills. TRIGGER: crawl a whole repo into an LLM-digestible dossier; crawl a website/docset into llms.txt; distill ONE document/webpage into atomic knowledge units (online or offline/ token-lean variant); abstract ONE concept out of a docset into a concept pack; audit/rewrite an existing llms.txt/llms-full.txt/llms-small.txt/llms-facts.txt family; turn agent memory (MEMORY.md + memory/*.md, a .remember/ pyramid) into llms.txt; turn disorganized notes into llms.txt; turn a pile of dr or deep-research report dumps into llms.txt; convert a reference-dump SKILL.md into llms.txt; compile a whole installed skill tree into a routing-table catalog; SKIP: exhaustively cover a subject end-to-end (concept-family map + saturating research + compiled llms-family output) → the `full-suite` skill, which calls the concept abstractor and the deep optimizer guides of this skill.

Turn raw source material into a structured llms.txt family or an installable skill. 11 former
standalone skills, folded as on-demand references. The LLMS deep optimizer is also published as an independently pinned SKaaS package. Each row names the guide to read; this pack ships no command file for it.

**Task matches a row below → Read the listed file before answering.**

## Sub-skill routing table

| Sub-topic | When to load | Reference file |
| --- | --- | --- |
| `crawl-repo-to-llms` | Whole-repo crawl into an LLM-digestible dossier: condensed docs, per-file cards, importance ranking | `references/crawl-repo-to-llms.md` |
| `crawl-to-llms-txt` | Crawl a whole website/docset (or local repo) into an llms.txt family | `references/crawl-to-llms-txt.md` |
| `document-distiller` | Distill ONE document/webpage into a deduped, source-anchored knowledge-unit list | `references/document-distiller.md` |
| `document-distiller-offline` | Token-lean variant of document-distiller — one irreducible LLM step | `references/document-distiller-offline/document-distiller-offline.md` |
| `llms-concept-abstractor` | Abstract ONE concept out of a docset/resource pile into a source-anchored concept pack | `references/llms-concept-abstractor/llms-concept-abstractor.md` |
| `llms-deep-optimizer` | Audit and rewrite an existing llms.txt/-full/-small/-facts family against a measurable bar | `references/llms-deep-optimizer/llms-deep-optimizer.md` |
| `memory-to-llms-txt` | Turn an agent's persistent memory store into an llms.txt family | `references/memory-to-llms-txt.md` |
| `notes-to-llms-txt` | Turn disorganized notes (scratch file, meeting notes, mixed dump) into llms.txt | `references/notes-to-llms-txt.md` |
| `research-to-llms-txt` | Turn a pile of dr / deep-research report dumps into llms.txt | `references/research-to-llms-txt.md` |
| `skill-to-llms-txt` | Convert a reference-dump SKILL.md into an llms.txt family, or derive small+facts from a good one | `references/skill-to-llms-txt/skill-to-llms-txt.md` |
| `skills-catalog-to-llms` | Compile a whole installed skill tree into an llms.txt routing catalog | `references/skills-catalog-to-llms.md` |
| `full-suite` | The `full-suite` skill (a separate skill, not a guide here) — End-to-end: concept-family map + saturating research + compiled llms-family output | none: load the `full-suite` skill |

**Shared contract — Contested section.** Every llms-writing spoke writes controversies,
open questions and common misbeliefs as tagged lines (`Misbelief: X. Actually: Y.`,
`Controversy:`, `Open question:`) in one `## Contested` section, and only when a source
attests them. `Misbelief:` lines also go to `llms-facts.txt`, so Placement lifts them into
the CLAUDE.md quick answers. Each spoke's "Contested section" lists its source cues;
`llms-deep-optimizer` judges it as C8.

<!-- cross-hub-map -->
## Cross-hub map

| Hub | Owns |
| --- | --- |
| `llms-txt-tooling` | This hub — condensing existing material into llms.txt output |
| `deep-research` | Live web research execution itself (not condensing) |
| `skill-tree-architect` and other skill-tree tooling, if you have it | Managing the skill tree's own hub-and-spoke shape (meta tools, not fold targets) |

## Outside this pack

This guide names skills and tools that this pack does not ship. Each one is optional. When it is not installed, do that part of the work yourself with the tools you have, or tell the person that it is out of scope. Do not stop because it is missing.

- Skills: `ai-mcp-sdk-prompting`, `concept-family-explorer`, `content-ingestion-extraction`, `convergence-loop-runner`, `deep-research`, `deep-strategy-optimizer`, `document-formats`, `firecrawl-crawl`, `firecrawl-deep-research`, `firecrawl-knowledge-ingest`, `firecrawl-parse`, `firecrawl-scrape`, `generative-engine-optimization`, `mongodb-atlas-expert`, `mongodb-expert`, `prompt-helper-optimizer`, `repo-bootstrapper`, `research-methodology`, `research-scout`, `skill-tree-architect`, `writing-expert`.
