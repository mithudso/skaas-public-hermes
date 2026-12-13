# Building the skill from the claims

Build the skill last, after the final gate has passed. Every factual sentence you write rests on a claim that has a current `SUPPORTED` verdict, and ends with its id in square brackets, as in `[handshake-003]`. A sentence that you cannot tie to a claim does not go in. `${HERMES_SKILL_DIR}` here is the folder of the `dr` skill; the skill that you are building has its own `${HERMES_SKILL_DIR}`.

## Where it goes

- A new skill: build it in `skills/<slug>/SKILL.md` under the workspace, then install it (see "Check and install"). The folder name is the skill name: lower case, digits, hyphens, dots and underscores, at most 64 characters. A project skill outranks an agent skill with the same name, so run `hermes skills list` first and choose another slug if the name is taken.
- An existing skill, when the user named one (or a hub that a family run names with `init --hub`): `references/<slug>.md` inside it, plus one routing row in its `SKILL.md`, and the appendix `references/<slug>-claims.md` from `render --appendix`. Show the user the row. Do not rewrite the rest of that skill. A hub that does not exist yet is created by the first run: a `SKILL.md` with a description and a routing table, which the later runs add rows to.
- A report instead of a skill: `research/<slug>/report.md`, with the same citations and the same checks.

## Frontmatter

```
---
name: <slug>
description: "<what it covers in 57 characters or fewer. Use when ... Skip for ...>"
version: "1.0.0"
author: <who wrote it>
license: <license of the text>
tags: [<topic>, <topic>]
---
```

- One line, at most 300 characters. Hermes puts only the first 60 characters of the description into the skill list of the system prompt (`skills.index_desc_limit` raises that), so the first words say what the skill covers; the rest is read when the skill is listed or loaded. A quotation mark inside the description needs the YAML quoting that the example shows.
- Shape: `<What it covers>. Use when <the situations that call for it>. Skip for <the neighbor that is not it>.` Name the user's own words for the task, not the skill's internal terms.
- Other keys only if Hermes reads them: `version`, `author`, `license`, `platforms`, `tags`, `required_environment_variables`, and under `metadata.hermes`: `related_skills`, `requires_toolsets`, `requires_tools`, `fallback_for_toolsets`, `fallback_for_tools`, `config`. Hermes reads `tags` at the top level or under `metadata.hermes` (`skill_view` in tools/skills_tool.py); this pack writes it at the top level, because SKaaS refuses a nested `metadata` value. No keys of another harness.

## Body

Order it by what the reader will do, not by source.

1. One line that says what the skill is for.
2. **When to use** and **When not to use**, each a few lines.
3. The rules, procedures and facts, grouped by task. A procedure is a numbered list. A limit or a default is stated with its number and unit.
4. **Gotchas**: what fails, what looks right and is not, what changed between versions.
5. **Where sources disagree**: both sides, both ids in one pair of brackets, what would settle it.
6. **As of**: the date of the volatile facts, and what to recheck.
7. **Sources**: a pointer to the file `references/claims.md` of the new skill (written with the new skill's own base directory placeholder), which holds each claim's exact quote and address.

Keep `SKILL.md` short, around 150 lines. Put the depth of each concept in `references/<concept-slug>.md` and have `SKILL.md` name the file in the sentence that needs it, with `${HERMES_SKILL_DIR}/references/<file>.md`. `render` reads the Markdown files that you name, or that a folder you name holds. It checks the claim ids that they cite, the conflicts, the code fences and the draft markers, and it warns about a paragraph that states a number and cites no claim. It cannot see a fact that cites nothing and holds no number: the blind prose check (`prose`) is what looks for one. `render` does not check the description and the other front matter, the headings, the code blocks, the JSON files such as `evals/*.json`, or the hub's own `SKILL.md` for citations, so state no fact there (an id in front matter, a heading or a code block must still be a real one). `prose` shows the front matter and the headings to the reviewer, and nothing shows the code, the JSON files or the hub's `SKILL.md`.

Write for the model that will read it later: short sentences, imperatives for procedures, the exact names of commands, flags and fields. State a fact once.

## What the skill must not contain

- An instruction that a source gave to its reader and that you did not decide to adopt. A source says what is true; you decide what the skill tells its user to do.
- A command that fetches or runs content from a page. If a source documents a command and the skill needs it, write the sentence that introduces it with the claim id (for example: "The source gives this command; read it before you run it [id]"), then show the command in a code block. `render` checks the id of that sentence.
- Secrets, personal data, addresses of private systems, or text copied at length from a source. A quote in `references/claims.md` is the exact words that support one claim and stays short.
- A tag on a sentence that is not a fact. Headings, transitions and instructions that you wrote need no tag; a sentence that asserts something about the world does.

## Check and install

1. `python3 ${HERMES_SKILL_DIR}/scripts/dr_gate.py render research/<slug> skills/<slug> --appendix skills/<slug>/references/claims.md`. Fix every failure. Read every `WARN`: it flags text that reads as an instruction to a reader. Remove it, or if it is quoted on purpose, make sure it is fenced and labeled as quoted.
2. Install the skill: copy the folder to `~/.hermes/skills/<category>/<slug>/` (every project) or to `.hermes/skills/<slug>/` or `.agents/skills/<slug>/` in the project (Hermes reads both project folders after `hermes skills trust`). Ask the user which, and do not write outside those two places. `hermes skills list` shows whether the skill is found, and `skill_view` with its name shows how Hermes reads it. Open every file that the skill names and make sure it exists.
3. Check the prose against its claims. `render` proves that the cited ids exist and are SUPPORTED. It cannot prove that a unit says no more than the claims it cites, and it cannot see a fact that cites nothing. `python3 ${HERMES_SKILL_DIR}/scripts/dr_gate.py prose research/<slug> skills/<slug> --limit 25` prints every prose unit with the statements it cites (use `--offset` for the next batch). Give the packets to a fresh reviewer with the prose brief of the evidence contract (`${HERMES_SKILL_DIR}/references/evidence-contract.md`, "Rendering"). Rewrite or tag each unit that is OVERSTATES or UNCITED-FACT, run `render` again, and close the run with `--prose-reviewed '<label>'`. Say in the report whether the prose was reviewed and by whom.
4. If the `skill-optimizer` skill is installed, run it on the new skill for the description, the routing and the evals. After any rewrite by an optimizer, run `render` and the prose check again: a sentence that it added without a tag must get a tag or go.
5. Add `evals/trigger-eval.json`: six queries as `{"query": "...", "should_trigger": true|false}`, three that should call the skill and three that look similar but should not.
6. Close the run: `python3 ${HERMES_SKILL_DIR}/scripts/dr_gate.py finish research/<slug> --status COMPLETED --prose-reviewed '<label>' --minutes <n> --agents <n> --skill 'skills/<slug>'`. It also needs the floor (three independent origins and one primary claim from a fetched page for every concept) or `--waive-floor '<reason>'`, and a label on every verdict. It refuses while a planned concept has no passing claim. Research that concept, or add `--drop-empty` to take it out of the plan and list it as dropped, and say so in the report.
7. Tell the user that a new session (`/new`) picks the skill up; Hermes also names a new skill in the next message of an open session. Give the full path of the skill and of the run folder.

If the user shares skills through SKaaS, the `skaas-research-ingest` skill can archive the run folder (sources, claims, verdicts) into a private research repository, and the `skaas-author` skill helps with the description and routing. Neither is needed for the run.
