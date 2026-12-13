# Research method

How a `dr` run is planned, researched and stopped. The evidence rules are in `${HERMES_SKILL_DIR}/references/evidence-contract.md`; the briefs for workers and reviewers are in `${HERMES_SKILL_DIR}/references/worker-brief.md`.

## Depth

The user's words pick the depth: "quick" or "overview" is `quick`, nothing said is `standard`, "exhaustive", "everything", "saturate" or "go all the way" is `saturate`. The script holds the numbers; they are repeated here so that you can plan.

| | quick | standard | saturate |
| --- | --- | --- | --- |
| concepts | up to 3 | up to 8 | up to 15 |
| independent origins per concept | 2 | 3 | 3 or more |
| search for disconfirming evidence | the one or two claims that matter most | every key claim | every key claim, and a second pass on the claims that carry the most weight |
| saturation loop | no | no | yes: another round on new concepts until two quiet rounds |
| workers at once | 1 (work inline) | up to 4 | up to 4 |

A "key claim" is a claim that the finished skill relies on to tell its user what to do. A background fact that nothing depends on is not key.

Every claim is gated and reviewed at every depth, and the prose is checked against its claims (`render` and `prose`). Depth changes how much is researched, never how strictly it is checked.

## Plan

1. **Name the topic and the output.** The output is an installed skill by default. If the user asks for a report only, skip the skill and write `research/<slug>/report.md` instead; the gate, the review and `render` apply to it in the same way.
2. **Check what exists.** Read `research/INDEX.md` if it exists and look for the topic or a close neighbor. A run less than 90 days old on the same topic is a reason to resume it (`init` on the same folder resumes) or to ask once whether to refresh it. Look at `hermes skills list` for a skill that already covers the topic: extend it, or say why a new one is needed. A project skill outranks an agent skill with the same name, so choose a slug that `hermes skills list` does not show.
3. **Is it a family?** If the topic is a whole field ("everything about observability"), say so and offer `cfe` first, which maps the field and decides what is worth researching. If the user wants one narrow thing taken to the bottom, offer `rabbithole`. Otherwise go on.
4. **Choose the concepts.** A concept is a unit that can be sourced on its own: "TCP congestion control", not "networking". Split until each concept has an obvious kind of authoritative source. Stay inside the cap of the depth. A concept needs a one-line scope and the source types that would settle it (specification, vendor documentation, paper, repository, postmortem).
5. **Mark the volatile concepts.** A concept whose facts change with time (versions, limits, prices) needs dated sources and `volatile` claims.
6. **Create the run.** `python3 ${HERMES_SKILL_DIR}/scripts/dr_gate.py init research/<slug> --topic '<topic>' --depth <depth> --concepts '<A>,<B>,<C>'`. The slug is the topic in lower case letters, digits and hyphens, short. Values go in single quotes (see "Shell safety" in `${HERMES_SKILL_DIR}/references/evidence-contract.md`).
7. **Say the plan in one message** (depth, concepts, how many workers, what will be installed where) and go on. Stop to ask only when the depth is `saturate` and the topic is large, or when the user has said what to avoid and the plan touches it.

## Research one concept

This is the work of one worker, or of you for `quick`. The brief in `${HERMES_SKILL_DIR}/references/worker-brief.md` is the whole instruction; this section is the reasoning behind it.

1. **Find the authoritative source first.** Specification, then vendor or project documentation, then the source repository, then a paper, then a postmortem by the people who ran the system. Blogs, forums and news explain and point; they rarely settle.
2. **Pin before you read.** Every page that may be quoted is pinned with `source add` first, and read from the saved file afterwards. Reading it any other way and quoting from that reading will fail the gate.
3. **Reach the floor.** The depth sets the number of independent origins per concept. Two pages of one site are one origin. At least one source for the concept is primary.
4. **Write claims while you read**, not afterwards. Copy the passage, write the sentence that the passage supports, no more. One assertion per claim.
5. **Look for the other side.** For each key claim run at least one search shaped to find disagreement: "<claim> deprecated", "<claim> not true", "<thing> limitations", "<thing> vs <alternative>", "<thing> postmortem". If something comes back, pin it and write its claims with `conflicts_with` on both sides. If nothing comes back, say which searches you ran. "Found nothing" is a result and it goes in the report; it is never recorded as a claim.
6. **Gate, repair once, drop.** Run `gate`. Fix each failing claim once by returning to the saved text. Drop what still fails and list it as a gap.
7. **Return a structured summary**, not findings in prose: counts, sources, gaps, conflicts, child concepts.

When a page has no quotable passage for what you believe (the page implies it, or you remember it), you do not have the claim. Look for a source that says it, or leave it out.

## Retrieval ladder

Use the cheapest route that gives you a pinnable text, and move down only when it fails.

1. Save the page with `hermes_page.py` and pin it. Write the address into a list file with `write_file` (`[{"url": "<address>", "out": "research/<slug>/fetch/<concept>-1.json"}]`), run `from hermes_page import save_listed` in `execute_code` as `${HERMES_SKILL_DIR}/SKILL.md` shows, then `python3 ${HERMES_SKILL_DIR}/scripts/dr_gate.py source add research/<slug> --fetch 'research/<slug>/fetch/<concept>-1.json' --tier <tier> --concept '<concept>'`. This is the default for any ordinary page. The address comes from a search result or a page, so it goes into the list file by `write_file` and never into the code of a call, and it goes into a command in single quotes, with any single quote inside it written as `%27`: an unquoted address can cut the command short or run another one.
2. The same on the address of the raw form of the document: the plain-text RFC, the raw file of a repository, the Markdown source of a documentation page. Raw text pins better than rendered pages.
3. A search to find the address: the `web_search` tool. A search result is a lead, never a source: pin the page before you quote it.
4. A page that needs a script to render, or that is behind a login, is out of reach of `web_extract`. The `browser_exec` tool can reach it, but what the browser shows does not come from `hermes_page.py`: pin it only from a text file that you saved, as the next step says. Do not pin a text that you obtained some other way from memory. If you have a legitimate local copy of the text (a file the user gave you, a PDF converted with a local tool), pin it with `source add research/<slug> --file '<path>' --url 'file:<name>' --tier <tier> --complete`. Its origin is `local-files`, one origin, and the report says that the text is a local copy. A page of the web is never pinned with `--file`.
5. Nothing worked for a concept: record the gap, name the routes that failed, and go on.

Be polite to servers: one fetch at a time per worker, no loops over many pages of one site, and stop when a site answers with a refusal or a rate limit.

## Stop rules

A run stops at the first of these.

- Every concept has reached its floor, its key claims are gated and reviewed, and the disconfirming searches are done. (`COMPLETED`)
- Most concepts cannot reach the authority floor: fewer independent origins than the depth requires (2 for `quick`, 3 otherwise), or no primary source. Stop, report what was found and what blocked it, and install nothing. (`INSUFFICIENT-AUTHORITY`)
- A tool the run needs does not work (no network, no fetch command, no write access) and no route around it exists. Say which, and what the user can do. (`BLOCKED`)
- The user's time or token budget is spent, or round 4 of a `saturate` run is done. Finish the claims that are gated, report what was not researched, and list the unresearched concepts in order of value. (`BUDGET_EXHAUSTED`)
- `saturate` only: `python3 ${HERMES_SKILL_DIR}/scripts/dr_gate.py rounds research/<slug> --through <last round>` prints `SATURATED` (two rounds in a row added under 5 percent new passages and surfaced no new concept, on a base of at least 5 passages).

## The saturation loop

At `saturate`, after the first round:

1. Run `rounds`. If it says `SATURATED`, stop.
2. Collect `child_concepts` from the claims. Judge each: is it inside the topic, is it new, does it have an obvious authoritative source? Add the worthwhile ones with `concept add research/<slug> '<name>' ...`. A name that came from a page is rewritten as plain words first. The cap of 15 concepts holds; when it is reached, list the rest as follow-ups. A concept that cannot be sourced is taken out of the plan with `concept drop research/<slug> '<name>'`, and the report lists it as a gap.
3. Research the added concepts in a new round. Give every claim of that round the same `round` number (1, then 2).
4. Run `rounds` again.

## Hub placement

If the user names an existing skill as the home for the result, do not create a new skill. Write the facts as `references/<slug>.md` inside that skill, add one routing row to it, and run `render` over the new file with `--appendix references/<slug>-claims.md` (when `render` or `prose` read a folder they skip an appendix only while its hash is on record in this run's manifest, whatever its name; a hub that holds the files of other runs is checked by naming only the files of this run). Say that you changed an existing skill and show the row you added. With `init --hub '<name>'` the hub is recorded in the manifest; it need not exist yet, and the first run that writes into it creates its `SKILL.md` with a routing table.

## Report

End with a report, not a story:

- Status, depth, the run folder, the installed skill.
- Concepts researched, with claims gated and claims dropped.
- Sources: how many, how many origins, how many primary, which were incomplete.
- Reviewers: who judged the claims (the labels recorded with the verdicts, and whether any was the same session) and who checked the prose, or why there is none. Any `--waive-floor` reason, word for word.
- Disagreements found, with both sides.
- Searches that looked for disconfirming evidence and found none.
- Gaps: what could not be sourced, and why.
- Volatile facts the skill relies on, with their dates.
- What was not verified. An honest "not checked" beats a confident summary.
